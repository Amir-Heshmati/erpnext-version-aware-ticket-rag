"""Summarize dev-stage decisions against the recorded development labels."""

import argparse
from collections import Counter
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, required=True)
    results = parser.parse_args().results
    rows = [json.loads(line) for line in (results / "dev-decisions.jsonl").read_text(encoding="utf-8").splitlines()]
    dev_path = Path(__file__).resolve().parents[1] / "eval/dev.jsonl"
    labels = [json.loads(line) for line in dev_path.read_text(encoding="utf-8").splitlines()]
    if [row["id"] for row in rows] != [label["id"] for label in labels]:
        raise ValueError("Decisions do not cover the dev set in order")
    for row, label in zip(rows, labels):
        if any(row[key] != label[key] for key in ("answerable", "version", "language")):
            raise ValueError(f"{row['id']}: decision metadata differs from dev")
    positives = [row for row in rows if row["answerable"]]
    negatives = [row for row in rows if not row["answerable"]]
    correct_top = [row for row in positives if row["candidate_is_reference"]]
    eligible = [row for row in correct_top if row["general_relevance"] is not None]
    summary = {
        "cases": len(rows),
        "positive_outcomes": dict(Counter(row["outcome"] for row in positives)),
        "negative_outcomes": dict(Counter(row["outcome"] for row in negatives)),
        "correct_top_reference": [len(correct_top), len(positives)],
        "correct_top_reference_outcomes": dict(Counter(row["outcome"] for row in correct_top)),
        "incorrect_top_reference_accepted": sum(
            not row["candidate_is_reference"] and row["outcome"] == "accepted" for row in positives
        ),
        "correct_top_eligible_stage_pairs": dict(Counter(
            f"general={row['general_relevance']}, action={row['requested_action']}" for row in eligible
        )),
        "correct_top_general_rejection_ids": [
            row["id"] for row in eligible if row["outcome"] == "general_relevance_rejected"
        ],
        "correct_top_action_rejection_ids": [
            row["id"] for row in eligible if row["outcome"] == "requested_action_rejected"
        ],
    }
    text = json.dumps(summary, indent=2) + "\n"
    (results / "summary.json").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
