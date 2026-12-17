"""Rerun the frozen bilingual regression with the explicit-action guard."""

import json

from bilingual_trial import audit, decision
from evidence_trial import load_cases
from replay_original_path import keep
from requested_action_guard import missing_operations
from timestamp_evidence import supports_timestamp_order


def compare(scope, tickets, evaluation, output, write_json, sha256, *, unseen=False, test_version=None):
    version = test_version or ("v4" if unseen else "v3")
    test = evaluation / f"test-{version}.jsonl"
    manifest = json.loads((evaluation / f"test-{version}-manifest.json").read_text(encoding="utf-8"))
    if sha256(test) != manifest["test_sha256"] or sha256(evaluation / ("corpus-v6.csv" if version=="v6" else "corpus-v4.csv" if unseen else "corpus-v1.csv")) != manifest["corpus_sha256"]:
        raise ValueError("Frozen benchmark hashes changed")
    old = evaluation / "bilingual-v3"
    rescue = json.loads((old / "development.json").read_text(encoding="utf-8"))["selected"]
    veto = json.loads((old / "original-path-replay/selection.json").read_text(encoding="utf-8"))
    previous = {row["id"]: row for row in load_cases(old / "original-path-replay/paired-predictions.jsonl")}
    fixes = {}
    for pair, vector in zip(tickets.itertuples(index=False),
                            scope["model"].encode(tickets["resolution"].tolist(), normalize_embeddings=True)):
        fixes.setdefault(pair.affected_version, {})[pair.ticket_id] = vector
    def timestamp_review(row, case):
        if row["stage"] != "general_relevance" or row["language"] != "fa":
            return False, []
        resolution = tickets.loc[tickets["ticket_id"].eq(row["ticket"])
                                    & tickets["affected_version"].eq(case["version"]), "resolution"].item()
        missing = missing_operations(case["question"], resolution)
        return bool(not missing and supports_timestamp_order(row, case["question"], resolution)), missing

    if version == "v6":
        development = []
        for case in load_cases(evaluation / "dev-timestamp-order.jsonl"):
            row = audit(scope, tickets, fixes, case)
            rescued, missing = timestamp_review(row, case)
            row.update(timestamp_rescued=rescued, missing_operations=missing)
            development.append(row)
        write_json(output / "timestamp-dev.json", development)
        if any(row["timestamp_rescued"] and not row["reference"] for row in development):
            raise ValueError("Timestamp retry accepted unsupported development evidence")

    audit_rows = []
    with (output / "paired-predictions.jsonl").open("w", encoding="utf-8", newline="\n") as file:
        for case in load_cases(test):
            row = audit(scope, tickets, fixes, case)
            lang = row["language"]
            would_answer = decision(row, rescue[lang]["policy"])
            if row["baseline"]:
                would_answer = would_answer and keep(row, veto[lang]["checks"])
            timestamp_rescued, _ = timestamp_review(row, case) if not would_answer else (False, [])
            before = (scope["answer_ticket_before_verification"](case["version"], case["question"])
                      if unseen and (row["baseline"] or would_answer or timestamp_rescued) else
                      (None if unseen else previous[row["id"]]["evidence_answer"]))
            if not unseen and bool(before) != would_answer:
                raise ValueError(f"{row['id']}: previous acceptance did not reproduce")
            missing = []
            if would_answer or timestamp_rescued:
                fixes_for_ticket = tickets.loc[tickets["ticket_id"].eq(row["ticket"])
                                               & tickets["affected_version"].eq(case["version"]), "resolution"]
                missing = missing_operations(case["question"], fixes_for_ticket.item())
            answer = ((before if unseen else scope["answer_ticket_before_verification"](case["version"], case["question"]))
                      if (would_answer or timestamp_rescued) and not missing else None)
            if answer is not None and answer != before:
                raise ValueError(f"{row['id']}: previously accepted answer changed")
            row.update(before_action_guard=before if would_answer else None, baseline_answer=before if not unseen or row["baseline"] else None,
                       evidence_answer=answer, missing_operations=missing, timestamp_rescued=timestamp_rescued)
            file.write(json.dumps(row, ensure_ascii=False) + "\n")
            file.flush()
            audit_rows.append(dict(id=row["id"], would_answer=would_answer, missing_operations=missing,
                                   answered=bool(answer)))
            print(row["id"], bool(before), bool(answer), missing, flush=True)
    write_json(output / "regression.json", dict(test_sha256=manifest["test_sha256"], decisions=audit_rows))
