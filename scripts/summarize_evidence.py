"""Summarize paired predictions with a manually reviewed answer-text score."""

import argparse
import csv
import json
from pathlib import Path

from evidence_trial import load_cases, matches


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--test", type=Path, default=Path(__file__).resolve().parents[1] / "eval/test-v2.jsonl")
    args = parser.parse_args()
    path, test = args.results, args.test
    cases = {case["id"]: case for case in load_cases(test)}
    raw = load_cases(path / "paired-predictions.jsonl")
    predictions = {row["id"]: row for row in raw}
    if predictions.keys() != cases.keys() or len(raw) != len(cases):
        raise ValueError("Predictions must cover every frozen case exactly once")

    with (path / "text-review.csv").open(newline="", encoding="utf-8-sig") as file:
        reviews = list(csv.DictReader(file))
    grades = {(r["id"], r["mode"]): int(r["text_score"]) for r in reviews}
    if len(grades) != len(reviews) or any(not r["reason"].strip() for r in reviews):
        raise ValueError("Duplicate grades or missing review reasons")

    modes = ("baseline", "evidence")
    positives = [c for c in cases.values() if c["answerable"]]
    negatives = [c for c in cases.values() if not c["answerable"]]
    if grades.keys() != {(c["id"], mode) for c in positives for mode in modes} or set(grades.values()) - {0, 1, 2}:
        raise ValueError("Grade all answerable cases from both modes on the 0–2 rubric")

    results = {}
    for mode in modes:
        def answer(case):
            return predictions[case["id"]][f"{mode}_answer"]

        def cited(case):
            result = answer(case)
            return bool(result and result["version"] == case["version"] and matches(
                case, result["ticket_id"], result["ticket_url"], result["fix_url"]))

        results[mode] = {
            "complete_with_citation": [sum(cited(c) and grades[c["id"], mode] == 2 for c in positives), len(positives)],
            "correct_citation": [sum(cited(c) for c in positives), len(positives)],
            "unsupported_abstained": [sum(answer(c) is None for c in negatives), len(negatives)],
            "answerable_abstained": [sum(answer(c) is None for c in positives), len(positives)],
            "partial_text": [sum(grades[c["id"], mode] == 1 for c in positives), len(positives)],
        }
    report = json.dumps(results, indent=2) + "\n"
    (path / "summary.json").write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
