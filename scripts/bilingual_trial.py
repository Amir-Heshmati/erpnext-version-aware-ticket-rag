"""Diagnose bilingual verifier misses and compare a calibrated semantic fallback."""

import itertools
import json
import re

from evidence_trial import load_cases, matches


def language(case):
    return case.get("language") or ("fa" if re.search(r"[\u0600-\u06ff]", case["question"]) else "en")


def audit(scope, tickets, fixes, case, archived=None):
    question, release = case["question"], case["version"]
    candidates = scope["rank_rag_evidence"](release, question)
    row = dict(id=case["id"], language=language(case), answerable=case["answerable"],
               reference=False, baseline=False, stage="no_candidate", action=False)
    if candidates.empty:
        return row
    top = candidates.iloc[0]
    if top.affected_version != release:
        raise ValueError(f"{case['id']}: cross-version candidate")
    cosine = float(top.similarity)
    row.update(ticket=top.ticket_id, source_url=top.source_url, fix_url=top.fix_url, version=release,
               cosine=cosine, reference=matches(case, top.ticket_id, top.source_url, top.fix_url))
    if archived is not None and (archived.get("ticket_id") != top.ticket_id
                                 or abs(archived["cosine"] - cosine) > 1e-5):
        raise ValueError(f"{case['id']}: archived dev configuration changed")
    query = scope["model"].encode(question, normalize_embeddings=True)
    fix_scores = {key: float(query @ value) for key, value in fixes[release].items()}
    fix_score = fix_scores[top.ticket_id]
    other = max((value for key, value in fix_scores.items() if key != top.ticket_id), default=-1.0)
    row.update(fix_cosine=fix_score, fix_gap=fix_score-other)
    if cosine < 0.30:
        row["stage"] = "below_cosine"
        return row
    if archived is not None and cosine >= scope["RAG_MIN_SIMILARITY"]:
        general, action = archived.get("general"), archived["action"]
    else:
        issue = tickets.loc[tickets["ticket_id"].eq(top.ticket_id)
                            & tickets["affected_version"].eq(release), "problem"].item()
        general = scope["verify_ticket_answer_before_action_check"](question, f"{top.title}. {issue}", top.resolution)
        action = scope["fix_supports_requested_action"](question, top.resolution)
    row.update(action=bool(action))
    if cosine < scope["RAG_MIN_SIMILARITY"]:
        row["stage"] = "below_cosine"
    elif not general:
        row["stage"] = "general_relevance"
    elif not action:
        row["stage"] = "requested_action"
    else:
        row.update(stage="accepted", baseline=True)
    return row


def decision(row, policy):
    if not policy:
        return row["baseline"]
    supported = bool(row["action"] and row["cosine"] >= policy["issue"]
                     and row["fix_cosine"] >= policy["fix"] and row["fix_gap"] >= policy["gap"])
    if policy["mode"] == "veto":
        return row["baseline"] and supported
    return row["baseline"] or supported


def measure(rows, policy=None):
    return dict(correct=sum(decision(r, policy) and r["reference"] for r in rows),
                wrong=sum(decision(r, policy) and not r["reference"] for r in rows),
                new_wrong=sum(decision(r, policy) and not r["baseline"] and not r["reference"] for r in rows),
                negative_abstentions=sum(not decision(r, policy) and not r["answerable"] for r in rows))


def compare(scope, tickets, evaluation, output, write_json, sha256):
    test = evaluation / "test-v3.jsonl"
    manifest = json.loads((evaluation / "test-v3-manifest.json").read_text(encoding="utf-8"))
    if sha256(test) != manifest["test_sha256"] or sha256(evaluation/"corpus-v1.csv") != manifest["corpus_sha256"]:
        raise ValueError("Frozen benchmark hashes changed")
    encoded = scope["model"].encode(tickets["resolution"].tolist(), normalize_embeddings=True)
    fixes = {}
    for pair, vector in zip(tickets.itertuples(index=False), encoded):
        fixes.setdefault(pair.affected_version, {})[pair.ticket_id] = vector
    archived = {r["id"]:r for r in json.loads(
        (evaluation/"relevance-trial/unrestricted-dev-audit.json").read_text(encoding="utf-8"))["dev_audits"]}
    dev = []
    for name in ("dev.jsonl", "dev-relevance-probes.jsonl", "dev-persian-diagnostics.jsonl"):
        for case in load_cases(evaluation/name):
            row = audit(scope, tickets, fixes, case, archived.get(case["id"]))
            dev.append(row)
            print("dev", row["id"], row["language"], row["stage"], flush=True)
    policy_grid = [
        dict(mode=mode, issue=issue, fix=fix, gap=gap)
        for mode, issue, fix, gap in itertools.product(
            ("rescue", "veto"), (.30, .35, .45, .55, .65), (.10, .20, .30, .40, .50, .60, .70),
            (-.10, 0, .05, .10, .15, .20, .30))
    ]
    selected, grid, baseline = {}, {}, {}
    for lang in ("fa", "en"):
        subset = [r for r in dev if r["language"] == lang]
        baseline[lang] = measure(subset)
        options = [dict(policy=policy, **measure(subset, policy)) for policy in [None, *policy_grid]]
        selected[lang] = max((option for option in options if option["new_wrong"] == 0),
                             key=lambda option: (option["correct"], -option["wrong"], option["policy"] is None))
        grid[lang] = options
    write_json(output/"development.json",dict(selected=selected,grid=grid,audits=dev,baseline=baseline,
        selection="Per language: zero new wrong, maximize correct, minimize wrong, prefer baseline on ties."))
    print("Selected", selected, flush=True)
    with (output/"paired-predictions.jsonl").open("w",encoding="utf-8",newline="\n") as file:
        for case in load_cases(test):
            row=audit(scope,tickets,fixes,case)
            accepted=decision(row,selected[row["language"]]["policy"])
            answer=(scope["answer_ticket_before_verification"](case["version"],case["question"])
                    if row["baseline"] or accepted else None)
            row.update(baseline_answer=answer if row["baseline"] else None,
                       evidence_answer=answer if accepted else None)
            file.write(json.dumps(row,ensure_ascii=False)+"\n")
            file.flush()
            print("test",row["id"],row["stage"],bool(answer),flush=True)
