"""Compare a test-v1 diagnostic replay against the original baseline predictions."""

import argparse
from collections import Counter
import json
from pathlib import Path


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, required=True)
    results = parser.parse_args().results
    evaluation = Path(__file__).resolve().parents[1] / "eval"
    labels = read_jsonl(evaluation / "test-v1.jsonl")
    baseline = read_jsonl(evaluation / "baseline-v1/predictions.jsonl")
    replay = read_jsonl(results / "test-decisions.jsonl")
    keys = [row["id"] for row in labels]
    if keys != [row["id"] for row in baseline] or keys != [row["id"] for row in replay]:
        raise ValueError("Baseline and replay must cover the frozen set in order")

    config = json.loads((results / "diagnostic-config.json").read_text(encoding="utf-8"))
    old_config = json.loads((evaluation / "baseline-v1/baseline-config.json").read_text(encoding="utf-8"))
    for name in ("notebook_sha256", "corpus_sha256", "test_sha256", "cosine_threshold",
                 "implementation_source_sha256", "package_versions"):
        if config[name] != old_config[name]:
            raise ValueError(f"{name} differs from the original baseline")
    if config["diagnostic_set"] != "test-v1.jsonl" or config["diagnostic_sha256"] != config["test_sha256"]:
        raise ValueError("Diagnostic inputs do not match test-v1")
    if any(config["models"][key] != old_config["models"][key] for key in ("embedding", "verifier")):
        raise ValueError("Diagnostic model revisions differ from the original baseline")

    cases = []
    differences = []
    for label, before, now in zip(labels, baseline, replay):
        ranking = before["rankings"]["RAG reranker"]
        if (now["candidate_ticket_id"] != (ranking[0] if ranking else None)
                or now["reference_rank"] != before["reference_ranks"]["RAG reranker"]
                or (now["outcome"] == "accepted") != bool(before["prediction"])):
            differences.append(label["id"])
        if (label["answerable"] and not before["prediction"]
                and before["reference_ranks"]["RAG reranker"] == 1
                and before["top_candidate_cosine"] >= config["cosine_threshold"]):
            if not now["candidate_is_reference"]:
                raise ValueError(f"{label['id']}: reference mismatch in diagnostic candidate")
            cases.append({key: now[key] for key in (
                "id", "language", "candidate_ticket_id", "cosine", "general_relevance",
                "requested_action", "action_reached_in_production", "outcome",
            )})
    summary = {
        "cases": len(labels),
        "replay_differences": differences,
        "positive_outcomes": dict(Counter(row["outcome"] for row in replay if row["answerable"])),
        "negative_outcomes": dict(Counter(row["outcome"] for row in replay if not row["answerable"])),
        "baseline_false_rejections_with_correct_top_reference": cases,
        "first_failing_stage": dict(Counter(row["outcome"] for row in cases)),
        "stage_pairs": dict(Counter(
            f"general={row['general_relevance']}, action={row['requested_action']}" for row in cases
        )),
    }
    text = json.dumps(summary, indent=2) + "\n"
    (results / "summary.json").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
