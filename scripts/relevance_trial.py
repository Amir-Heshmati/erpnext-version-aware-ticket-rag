"""Calibrate a fallback relevance check on development data only."""

import json
import re

PROMPT = """Classify whether the documented fix answers the user's actual support question.
A = the fix addresses the same defect or requested action, including paraphrases and Persian.
B = the fix addresses a different defect, different action, or only the same feature.
A fix for the exact symptom is enough when the user asks how to resolve that symptom.
A fix for displaying a quantity does not explain how to copy a row.
Reply with just A or B."""

EXAMPLES = (
    ("The document is fully invoiced but still says partly billed after changing ordered quantity.",
     "An edited sales order keeps a stale billing status.",
     "Recompute billing status after updating the billed percentage.", "A"),
    ("Rows are visible but I need to export them on a schedule.",
     "Rows are missing from the list.",
     "Show the missing rows in the list.", "B"),
    ("اعداد در گزارش با واحد انبار برچسب می‌خورند ولی باید واحد همان ردیف نمایش داده شود.",
     "The report uses a stock unit where a row-specific unit is expected.",
     "Show the unit stored on the row next to its quantity.", "A"),
    ("The stock unit is correct. How do I convert this report to a PDF automatically?",
     "The report shows a stock unit instead of the row unit.",
     "Display the row unit alongside its quantity.", "B"),
)

# Predefined cutoffs. The original gate still accepts what it accepted previously.
CUTOFFS = (0.0, 0.5, 1.0, 1.5, 2.0, 3.0)


def message(question, issue, resolution):
    return f"Question: {question}\nReported defect: {issue}\nDocumented fix: {resolution}\nClass:"


def support_margin(scope, question, issue, resolution):
    tokenizer = scope["verifier_tokenizer"]
    messages = [{"role": "system", "content": PROMPT}]
    for q, i, r, label in EXAMPLES:
        messages.extend([{"role": "user", "content": message(q, i, r)},
                         {"role": "assistant", "content": label}])
    messages.append({"role": "user", "content": message(question, issue, resolution)})
    prompt = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    inputs = tokenizer(prompt, return_tensors="pt", add_special_tokens=False, truncation=True, max_length=2048)
    a, = tokenizer.encode("A", add_special_tokens=False)
    b, = tokenizer.encode("B", add_special_tokens=False)
    with scope["torch"].inference_mode():
        logits = scope["verifier_model"](**inputs, use_cache=False).logits[0, -1]
    return float(logits[a] - logits[b])


def audit(scope, tickets, case, archived=None):
    question, release = case["question"], case["version"]
    candidates = scope["rank_rag_evidence"](release, question)
    result = {"id": case["id"], "answerable": case["answerable"], "margin": None,
              "reference": False, "original_accepts": False, "action": None}
    if candidates.empty:
        return result
    top = candidates.iloc[0]
    result.update(ticket_id=top.ticket_id, cosine=float(top.similarity), reference=any(
        ref["ticket_id"] == top.ticket_id and ref["fix_url"] == top.fix_url
        for ref in case["acceptable_references"]
    ))
    if top.similarity < scope["RAG_MIN_SIMILARITY"]:
        return result
    issue = tickets.loc[tickets["ticket_id"].eq(top.ticket_id)
                        & tickets["affected_version"].eq(release), "problem"].item()
    defect = f"{top.title}. {issue}"
    if archived is not None:
        if archived["candidate_ticket_id"] != top.ticket_id or abs(archived["cosine"] - float(top.similarity)) > 1e-5:
            raise ValueError(f"{case['id']}: archived development candidate changed")
        general, action = archived["general_relevance"], archived["requested_action"]
    else:
        general = scope["verify_ticket_answer_before_action_check"](question, defect, top.resolution)
        action = scope["fix_supports_requested_action"](question, top.resolution)
    result.update(general=general, action=action, original_accepts=bool(general and action))
    if not general and action:
        result["margin"] = support_margin(scope, question, defect, top.resolution)
    return result


def is_new_action_request(question):
    return bool(re.search(r"\b(?:how\s+(?:can|do|could|would)\b|can\s+(?:i|we)\b)|چطور|چگونه",
                          question, re.IGNORECASE))


def calibrate(scope, tickets, evaluation, destination, previous=None):
    dev = [json.loads(line) for line in (evaluation / "dev.jsonl").read_text(encoding="utf-8").splitlines()]
    probes = [json.loads(line) for line in (evaluation / "dev-relevance-probes.jsonl").read_text(encoding="utf-8").splitlines()]
    archived = {r["id"]: r for r in map(json.loads, (evaluation / "dev-diagnostics/dev-decisions.jsonl")
                                                .read_text(encoding="utf-8").splitlines())}
    all_cases = dev + probes
    case_questions = {case["id"]: case["question"] for case in all_cases}
    if previous is None:
        audits = []
        for case in all_cases:
            row = audit(scope, tickets, case, archived.get(case["id"]))
            audits.append(row)
            print(f"Calibration {row['id']}: margin={row['margin']}", flush=True)
    else:
        source = json.loads(previous.read_text(encoding="utf-8"))
        audits = source["dev_audits"]
        if (source["prompt"] != PROMPT or source["examples"] != [list(x) for x in EXAMPLES]
                or [row["id"] for row in audits] != list(case_questions)):
            raise ValueError("Archived development margins do not match this trial")

    def gain(cutoff, restrict_action_requests):
        rescues = [r for r in audits if r["margin"] is not None and r["margin"] >= cutoff
                   and not (restrict_action_requests and is_new_action_request(case_questions[r["id"]]))]
        return {"cutoff": cutoff, "restrict_action_requests": restrict_action_requests,
                "correct_rescues": sum(r["reference"] for r in rescues),
                "incorrect_rescues": sum(not r["reference"] for r in rescues)}

    grid = [gain(cutoff, restrict) for restrict in (False, True) for cutoff in CUTOFFS]
    viable = [r for r in grid if not r["incorrect_rescues"] and r["correct_rescues"]]
    selected = max(viable, key=lambda r: (r["correct_rescues"], r["restrict_action_requests"], r["cutoff"])) if viable else None
    outcome = {"selection_rule": "Most correct dev rescues with zero incorrect rescues; prefer restricted rescue, then highest cutoff, to break ties.",
               "selected": selected, "grid": grid, "dev_audits": audits, "prompt": PROMPT, "examples": EXAMPLES}
    destination.write_text(json.dumps(outcome, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print("Selected development policy:", selected, flush=True)
    if selected:
        original = scope["verify_ticket_answer_before_action_check"]
        cutoff = selected["cutoff"]

        def relevance(question, issue, resolution):
            if original(question, issue, resolution):
                return True
            if selected["restrict_action_requests"] and is_new_action_request(question):
                return False
            return support_margin(scope, question, issue, resolution) >= cutoff

        scope["verify_ticket_answer_before_action_check"] = relevance
    return outcome
