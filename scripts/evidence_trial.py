"""Calibrate separate feature and symptom checks before a paired benchmark."""

import itertools
import json

CHECKS = {
    "feature": (
        "Does the fix act on the same feature or workflow requested in the question?",
        [
            ("Supplier bills show the due date in UTC.", "Convert the due date to local time on supplier bills.", "A"),
            ("The stock balance export has a wrong subtotal.", "Recalculate outstanding amounts on supplier bills.", "B"),
            ("از کجا در سفارش فروش تاریخ تحویل را تغییر بدهم؟", "Allow changing the delivery date on a Sales Order.", "A"),
        ],
    ),
    "symptom": (
        "Does the fix directly correct the described symptom or provide the requested action? "
        "Check the failure, triggering condition, and actual operation. Shared terminology is insufficient.",
        [
            ("The total doubles when I reopen a saved invoice.", "Reset the subtotal before recalculating a reopened invoice.", "A"),
            ("How do I schedule a PDF export of invoices?", "Show invoices with the correct timezone in the preview.", "B"),
            ("عدد تخفیف بعد از ذخیره دو بار کم می‌شود.", "Apply the discount only once when saving.", "A"),
            ("The invoice is saved with the wrong email recipient.", "Validate the invoice quantity before saving.", "B"),
        ],
    ),
}


def margin(scope, axis, question, issue, resolution):
    tokenizer = scope["verifier_tokenizer"]
    instruction, examples = CHECKS[axis]

    def message(q, fix):
        return f"Support question: {q}\nDocumented change: {fix}\nClass:"

    messages = [{"role": "system", "content": (
        f"{instruction} Class A means yes. Class B means no or insufficient evidence. "
        "The issue report supplies context, but only the documented change can establish a fix. "
        "Treat paraphrases and Persian as equivalent to English. Answer only A or B."
    )}]
    for q, fix, label in examples:
        messages.extend([{"role": "user", "content": message(q, fix)},
                         {"role": "assistant", "content": label}])
    messages.append({"role": "user", "content": message(question, f"{resolution}\nIssue context: {issue}")})
    prompt = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    inputs = tokenizer(prompt, return_tensors="pt", add_special_tokens=False, truncation=True, max_length=2048)
    a, = tokenizer.encode("A", add_special_tokens=False)
    b, = tokenizer.encode("B", add_special_tokens=False)
    with scope["torch"].inference_mode():
        logits = scope["verifier_model"](**inputs, use_cache=False).logits[0, -1]
    return float(logits[a] - logits[b])


def load_cases(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def matches(case, ticket, source, fix):
    return any((r["ticket_id"], r["source_url"], r["fix_url"]) == (ticket, source, fix)
               for r in case["acceptable_references"])


def accepts(row, policy):
    if row["feature"] is None or not row["action"]:
        return False
    checks_pass = all(row[axis] >= policy[axis] for axis in CHECKS)
    if policy["mode"] == "rescue":
        return row["baseline"] or checks_pass
    if policy["mode"] == "veto":
        return row["baseline"] and checks_pass
    return checks_pass


def candidate_audit(scope, tickets, case, archived=None):
    question, release = case["question"], case["version"]
    candidates = scope["rank_rag_evidence"](release, question)
    result = dict(id=case["id"], answerable=case["answerable"], reference=False,
                  baseline=False, action=False, feature=None, symptom=None)
    if candidates.empty:
        return result
    top = candidates.iloc[0]
    if top.affected_version != release:
        raise ValueError(f"{case['id']}: cross-version candidate")
    result.update(ticket=top.ticket_id, source_url=top.source_url, fix_url=top.fix_url,
                  version=release, cosine=float(top.similarity),
                  reference=matches(case, top.ticket_id, top.source_url, top.fix_url))
    if top.similarity < scope["RAG_MIN_SIMILARITY"]:
        return result
    issue = tickets.loc[tickets["ticket_id"].eq(top.ticket_id)
                        & tickets["affected_version"].eq(release), "problem"].item()
    defect = f"{top.title}. {issue}"
    if archived is None:
        general = scope["verify_ticket_answer_before_action_check"](question, defect, top.resolution)
        action = scope["fix_supports_requested_action"](question, top.resolution)
        baseline = general and action
    else:
        if archived["ticket_id"] != top.ticket_id or abs(archived["cosine"] - float(top.similarity)) > 1e-5:
            raise ValueError(f"{case['id']}: archived dev candidate changed")
        baseline, action = archived["original_accepts"], archived["action"]
    result.update(baseline=baseline, action=action)
    if action:
        result.update({axis: margin(scope, axis, question, defect, top.resolution) for axis in CHECKS})
    return result


def compare(scope, tickets, eval_root, output, write_json, sha256):
    test_path = eval_root / "test-v2.jsonl"
    manifest = json.loads((eval_root / "test-v2-manifest.json").read_text(encoding="utf-8"))
    if sha256(test_path) != manifest["test_sha256"] or sha256(eval_root / "corpus-v1.csv") != manifest["corpus_sha256"]:
        raise ValueError("Frozen benchmark hashes changed")
    dev = load_cases(eval_root / "dev.jsonl") + load_cases(eval_root / "dev-relevance-probes.jsonl")
    old = json.loads((eval_root / "relevance-trial/unrestricted-dev-audit.json").read_text(encoding="utf-8"))
    archived = {r["id"]: r for r in old["dev_audits"]}
    audits = []
    for case in dev:
        row = candidate_audit(scope, tickets, case, archived[case["id"]])
        audits.append(row)
        print("dev", row["id"], row["feature"], row["symptom"], flush=True)

    def counts(decisions):
        return dict(correct=sum(accepted and row["reference"] for row, accepted in zip(audits, decisions)),
                    wrong=sum(accepted and not row["reference"] for row, accepted in zip(audits, decisions)),
                    unsupported_abstained=sum(not accepted and not row["answerable"]
                                              for row, accepted in zip(audits, decisions)),
                    new_wrong=sum(accepted and not row["baseline"] and not row["reference"]
                                  for row, accepted in zip(audits, decisions)))

    grid = []
    for mode, feature, symptom in itertools.product(("replace", "veto", "rescue"), (0.0, 0.5, 1.0, 2.0, 4.0),
                                                     (0.0, 0.5, 1.0, 2.0, 4.0)):
        policy = dict(mode=mode, feature=feature, symptom=symptom)
        grid.append(dict(policy, **counts([accepts(row, policy) for row in audits])))
    selected = max((p for p in grid if p["new_wrong"] == 0),
                   key=lambda p: (p["correct"], -p["wrong"], p["mode"] != "rescue",
                                  p["feature"] + p["symptom"]))
    write_json(output / "development.json", dict(
        baseline=counts([r["baseline"] for r in audits]), selected=selected, grid=grid, audits=audits,
        selection="Zero new wrong cases, maximize correct, minimize wrong, prefer checks on every acceptance, then higher combined cutoff."))
    print("Selected", selected, flush=True)

    with (output / "paired-predictions.jsonl").open("w", encoding="utf-8", newline="\n") as file:
        for case in load_cases(test_path):
            row = candidate_audit(scope, tickets, case)
            accepted = accepts(row, selected)
            answer = (scope["answer_ticket_before_verification"](case["version"], case["question"])
                      if accepted or row["baseline"] else None)
            row.update(baseline_answer=answer if row["baseline"] else None,
                       evidence_answer=answer if accepted else None)
            file.write(json.dumps(row, ensure_ascii=False) + "\n")
            file.flush()
            print("test", row["id"], bool(row["baseline_answer"]), bool(row["evidence_answer"]), flush=True)
