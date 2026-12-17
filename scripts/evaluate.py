"""Run the notebook's unchanged retrieval and answer functions on frozen test-v1."""

import argparse
import hashlib
from importlib.metadata import version
import json
from pathlib import Path
import platform
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
EVAL = ROOT / "eval"
MODEL_IDS = {
    "embedding": "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
    "generator": "google/flan-t5-small",
    "verifier": "Qwen/Qwen2.5-0.5B-Instruct",
}


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def position_of_ticket(ids, expected):
    return next((rank for rank, ticket in enumerate(ids, 1) if ticket in expected), None)


def diagnose_stages(scope, tickets, cases, destination):
    threshold = scope["RAG_MIN_SIMILARITY"]
    with destination.open("w", encoding="utf-8", newline="\n") as output:
        for case in cases:
            question, release = case["question"], case["version"]
            candidates = scope["rank_rag_evidence"](release, question)
            expected = {ref["ticket_id"] for ref in case["acceptable_references"]}
            top = candidates.iloc[0] if not candidates.empty else None
            if top is not None and top.affected_version != release:
                raise ValueError(f"{case['id']}: candidate came from another version")
            similarity = float(top.similarity) if top is not None else None
            record = {
                "id": case["id"], "version": release, "language": case["language"],
                "answerable": case["answerable"],
                "reference_rank": position_of_ticket(candidates["ticket_id"], expected),
                "candidate_ticket_id": top.ticket_id if top is not None else None,
                "candidate_fix_url": top.fix_url if top is not None else None,
                "candidate_is_reference": bool(top is not None and any(
                    top.ticket_id == ref["ticket_id"] and top.fix_url == ref["fix_url"]
                    and top.source_url == ref["source_url"] for ref in case["acceptable_references"]
                )),
                "cosine": similarity, "general_relevance": None,
                "requested_action": None, "action_reached_in_production": False,
            }
            if similarity is None:
                record["outcome"] = "no_candidate"
            elif similarity < threshold:
                record["outcome"] = "below_cosine"
            else:
                problem = tickets.loc[tickets["ticket_id"].eq(top.ticket_id)
                                      & tickets["affected_version"].eq(release), "problem"].item()
                general = scope["verify_ticket_answer_before_action_check"](
                    question, f"{top.title}. {problem}", top.resolution
                )
                action = scope["fix_supports_requested_action"](question, top.resolution)
                record.update(general_relevance=general, requested_action=action,
                              action_reached_in_production=general)
                if not general:
                    record["outcome"] = "general_relevance_rejected"
                elif not action:
                    record["outcome"] = "requested_action_rejected"
                else:
                    record["outcome"] = "accepted"
            output.write(json.dumps(record, ensure_ascii=False) + "\n")
            output.flush()
            print(case["id"], record["outcome"], flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hub-cache", type=Path, required=True, help="Local Hugging Face hub snapshots")
    parser.add_argument("--output", type=Path, required=True)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--diagnose-dev", action="store_true")
    modes.add_argument("--diagnose-test", action="store_true")
    modes.add_argument("--relevance-trial", action="store_true")
    modes.add_argument("--evidence-trial", action="store_true")
    modes.add_argument("--bilingual-trial", action="store_true")
    modes.add_argument("--action-guard-trial", action="store_true")
    parser.add_argument("--unseen", action="store_true", help="Use test-v4 with the action guard trial")
    parser.add_argument("--fresh-actions", action="store_true", help="Run test-v5 with the action guard")
    parser.add_argument("--dev-audit", type=Path, help="Reuse recorded development margins for a relevance trial")
    parser.add_argument("--polite-fresh", action="store_true")
    args = parser.parse_args()
    if args.dev_audit and not args.relevance_trial:
        parser.error("--dev-audit requires --relevance-trial")
    if args.fresh_actions and not args.unseen:
        parser.error("--fresh-actions requires --unseen")
    if args.unseen and not args.action_guard_trial:
        parser.error("--unseen requires --action-guard-trial")
    args.output.mkdir(parents=True, exist_ok=True)
    corpus = EVAL / ("corpus-v6.csv" if args.polite_fresh else "corpus-v4.csv" if args.unseen else "corpus-v1.csv")
    test = EVAL / ("test-v6.jsonl" if args.polite_fresh else "test-v5.jsonl" if args.fresh_actions else "test-v4.jsonl" if args.unseen else "test-v1.jsonl")
    notebook = ROOT / "erpnext_ticket_rag.ipynb"
    manifest = json.loads(test.with_name(f"{test.stem}-manifest.json").read_text(encoding="utf-8"))
    for path, key in [(corpus, "corpus_sha256"), (test, "test_sha256")]:
        if sha256(path) != manifest[key]:
            raise ValueError(f"{path.name} differs from its frozen hash")

    inputs = EVAL / "dev.jsonl" if args.diagnose_dev else test
    diagnostic = args.diagnose_dev or args.diagnose_test
    models = {}
    revisions = {}
    for role, repo in MODEL_IDS.items():
        if diagnostic and role == "generator":
            continue
        snapshots = args.hub_cache / ("models--" + repo.replace("/", "--"))
        reference = snapshots / "refs/main"
        if reference.exists():
            revision = reference.read_text(encoding="utf-8").strip()
        else:
            revision, = (child.name for child in (snapshots / "snapshots").iterdir()
                         if (child / "model.safetensors").is_file())
        models[role] = (snapshots / "snapshots" / revision).resolve()
        if not (models[role] / "model.safetensors").is_file():
            raise FileNotFoundError(models[role] / "model.safetensors")
        revisions[role] = {"repo": repo, "revision": revision}

    cells = json.loads(notebook.read_text(encoding="utf-8"))["cells"]
    code = {i: "".join(cells[i]["source"]) for i in [2, 4, 5, 8, 10, 13, 15]}
    cuts = {2: 'csv_path = Path(', 8: 'assert hybrid_search(', 13: 'verified_rows = []',
            15: 'baseline_unseen = '}
    for i, cut in cuts.items():
        if code[i].count(cut) != 1:
            raise ValueError(f"Notebook implementation boundary changed in cell {i}")
        code[i] = code[i].split(cut, 1)[0]
    code[8] = "\n".join(line for line in code[8].splitlines() if not line.startswith("%"))
    packages = ("chromadb", "sentence-transformers", "transformers", "torch", "pandas",
                "rank-bm25", "numpy", "huggingface-hub", "tokenizers", "sentencepiece")
    installed = {package: version(package) for package in packages}
    if diagnostic or args.relevance_trial or args.evidence_trial or args.bilingual_trial or args.action_guard_trial:
        expected_config = json.loads((EVAL / "baseline-v1/baseline-config.json").read_text(encoding="utf-8"))
        if any(model != expected_config["models"][role] for role, model in revisions.items()):
            raise ValueError("Model revisions differ from the baseline")
        if installed != expected_config["package_versions"]:
            raise ValueError(f"Package versions differ from baseline: {installed}")
    write_json(args.output / ("diagnostic-config.json" if diagnostic else "baseline-config.json"), {
        "notebook_sha256": sha256(notebook), "corpus_sha256": sha256(corpus),
        "test_sha256": sha256(test), "models": revisions,
        **({"diagnostic_set": inputs.name, "diagnostic_sha256": sha256(inputs),
            "generator_loaded": False} if diagnostic else {}),
        "package_versions": installed,
        "python": platform.python_version(), "platform": platform.platform(),
        "device": "cpu", "torch_threads": 4, "cosine_threshold": 0.35,
        "prompt_source": "Unmodified notebook cells 10, 13 and 15; source hashes below.",
        "implementation_source_sha256": {
            str(i): hashlib.sha256(text.encode("utf-8")).hexdigest() for i, text in code.items()
        },
        "retrieval_depth": 10, "answer_candidate_depth": 3,
    })
    import torch

    torch.set_num_threads(4)
    scope = {}
    exec(compile(code[2], "<notebook cell 2>", "exec"), scope)
    tickets = scope["pd"].read_csv(corpus, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    if len(tickets) != (41 if args.polite_fresh else 39 if args.unseen else 35) or tickets.duplicated(["ticket_id", "affected_version"]).any():
        raise ValueError("Unexpected corpus records")
    scope.update(csv_path=corpus, tickets=tickets, expanded=tickets)
    replacements = {
        4: [(f'SentenceTransformer("{MODEL_IDS["embedding"]}")',
             f"SentenceTransformer({str(models['embedding'])!r}, device='cpu')")],

        13: [("from_pretrained(verifier_id", f"from_pretrained({str(models['verifier'])!r}")],
    }
    if not diagnostic:
        replacements[10] = [("from_pretrained(rag_model_id)", f"from_pretrained({str(models['generator'])!r})")]
    for i in [4, 5, 8, 10, 13, 15]:
        source = code[i]
        if i == 10 and diagnostic:
            source = source.split("\nproblem = ", 1)[0]
            source = "\n".join(line for line in source.splitlines()
                               if not line.startswith(("rag_tokenizer =", "rag_model =")))
        for old, new in replacements.get(i, []):
            if old not in source:
                raise ValueError(f"Notebook model initializer changed in cell {i}")
            source = source.replace(old, new)
        print(f"Loading notebook cell {i}", flush=True)
        exec(compile(source, f"<notebook cell {i}>", "exec"), scope)

    cases = [json.loads(line) for line in inputs.read_text(encoding="utf-8").splitlines()]
    if diagnostic:
        diagnose_stages(scope, tickets, cases, args.output / ("dev-decisions.jsonl" if args.diagnose_dev else "test-decisions.jsonl"))
        return
    if args.action_guard_trial:
        from action_guard_trial import compare

        compare(scope, tickets, EVAL, args.output, write_json, sha256, unseen=args.unseen, test_version="v6" if args.polite_fresh else "v5" if args.fresh_actions else None)
        return
    if args.bilingual_trial:
        from bilingual_trial import compare

        compare(scope, tickets, EVAL, args.output, write_json, sha256)
        return
    if args.evidence_trial:
        from evidence_trial import compare

        compare(scope, tickets, EVAL, args.output, write_json, sha256)
        return
    if args.relevance_trial:
        from relevance_trial import calibrate

        calibration = args.output / "calibration.json"
        calibrate(scope, tickets, EVAL, calibration, previous=args.dev_audit)
        configuration = args.output / "baseline-config.json"
        details = json.loads(configuration.read_text(encoding="utf-8"))
        details.update(relevance_calibration_sha256=sha256(calibration),
                       dev_probes_sha256=sha256(EVAL / "dev-relevance-probes.jsonl"))
        write_json(configuration, details)
    with (args.output / "predictions.jsonl").open("w", encoding="utf-8", newline="\n") as output:
        for case in cases:
            question, release = case["question"], case["version"]
            vector = scope["search_tickets"](question, release, k=10)
            hybrid = scope["hybrid_search"](question, release, k=10)
            for results in (vector, hybrid):
                if not results["affected_version"].eq(release).all():
                    raise ValueError("Retrieval included a candidate from another version")
            candidates = scope["rank_rag_evidence"](release, question)
            expected = {ref["ticket_id"] for ref in case["acceptable_references"]}
            rankings = {
                "BM25": scope["bm25_rank"](question, release, 10),
                "Vector": vector["ticket_id"].tolist(),
                "Hybrid": hybrid["ticket_id"].tolist(),
                "RAG reranker": candidates["ticket_id"].tolist(),
            }
            start = perf_counter()
            answer = scope["answer_ticket"](release, question)
            elapsed = (perf_counter() - start) * 1000
            cited_row = None
            if answer:
                match = tickets[(tickets["ticket_id"] == answer["ticket_id"]) &
                                (tickets["fix_url"] == answer["fix_url"]) &
                                (tickets["source_url"] == answer["ticket_url"])]
                cited_row = sorted(set(match["affected_version"]))
            record = {
                "id": case["id"], "version": release, "language": case["language"],
                "rankings": rankings,
                "reference_ranks": {name: position_of_ticket(ids, expected) for name, ids in rankings.items()},
                "top_candidate_cosine": float(candidates.iloc[0].similarity) if not candidates.empty else None,
                "prediction": answer, "cited_corpus_versions": cited_row, "answer_ms": elapsed,
            }
            output.write(json.dumps(record, ensure_ascii=False) + "\n")
            output.flush()
            print(case["id"], answer["ticket_id"] if answer else "abstained", flush=True)


if __name__ == "__main__":
    main()
