"""Replay a conservative veto of original-path answers using saved model scores."""

import argparse
import itertools
from pathlib import Path
import json

from bilingual_trial import decision
from evidence_trial import load_cases


def keep(row, checks):
    return not checks or any(row[feature] >= cutoff for feature, cutoff in checks)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, required=True)
    args = parser.parse_args()
    source = args.results
    destination = source / "original-path-replay"
    destination.mkdir(exist_ok=True)
    dev = json.loads((source / "development.json").read_text(encoding="utf-8"))
    features = {
        "cosine": [i / 100 for i in range(35, 66)],
        "fix_cosine": [i / 100 for i in range(20, 66)],
        "fix_gap": [i / 100 for i in range(-10, 31)],
    }
    options = [()]
    for size in (1, 2):
        for names in itertools.combinations(features, size):
            options.extend(tuple(zip(names, cutoffs))
                           for cutoffs in itertools.product(*(features[name] for name in names)))
    selected = {}
    for language in ("fa", "en"):
        originals = [row for row in dev["audits"] if row["language"] == language and row["baseline"]]
        positives = [row for row in originals if row["reference"]]
        wrong = [row for row in originals if not row["reference"]]
        viable = [option for option in options if all(keep(row, option) for row in positives)]
        checks = max(viable, key=lambda rule: (sum(not keep(row, rule) for row in wrong),
                                               -len(rule), -sum(cutoff for _, cutoff in rule)))
        selected[language] = dict(checks=checks, correct_retained=len(positives),
                                  wrong_before=len(wrong), wrong_after=sum(keep(row, checks) for row in wrong))
    (destination / "selection.json").write_text(json.dumps(selected, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(selected, indent=2))

    path = destination / "paired-predictions.jsonl"
    with path.open("w", encoding="utf-8", newline="\n") as file:
        for row in load_cases(source / "paired-predictions.jsonl"):
            old = row["evidence_answer"]
            if bool(old) != decision(row, dev["selected"][row["language"]]["policy"]):
                raise ValueError(f"{row['id']}: archived answer and decision disagree")
            if row["baseline_answer"] and not keep(row, selected[row["language"]]["checks"]):
                row["evidence_answer"] = None
            if old != row["evidence_answer"]:
                print("Vetoed", row["id"])
            file.write(json.dumps(row, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
