"""Summarize frozen predictions and manual answer-text review."""

import argparse
import csv
import json
from pathlib import Path
from statistics import median


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def read_scores(path):
    with path.open(newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    scores = {}
    for row in rows:
        key = row["id"]
        score = int(row["text_score"])
        if key in scores or score not in (0, 1, 2) or not row["reason"].strip():
            raise ValueError(f"Invalid grade: {key}")
        scores[key] = score
    return scores


def summarize(cases, predictions, scores):
    positives = [case for case in cases if case["answerable"]]
    negatives = [case for case in cases if not case["answerable"]]
    ids = [case["id"] for case in positives]
    methods = next(iter(predictions.values()))["reference_ranks"]
    retrieval = {}
    for method in methods:
        ranks = [predictions[key]["reference_ranks"][method] for key in ids]
        retrieval[method] = {
            "recall_at_1": [sum(rank == 1 for rank in ranks), len(ranks)],
            "recall_at_3": [sum(rank is not None and rank <= 3 for rank in ranks), len(ranks)],
            "mrr_at_10": round(sum(1 / rank for rank in ranks if rank and rank <= 10) / len(ranks), 4),
        }

    def citation_correct(case):
        answer = predictions[case["id"]]["prediction"]
        return bool(answer and any(
            answer["ticket_id"] == ref["ticket_id"] and answer["ticket_url"] == ref["source_url"]
            and answer["fix_url"] == ref["fix_url"] and answer["version"] == case["version"]
            for ref in case["acceptable_references"]
        ))

    answered = [predictions[case["id"]] for case in cases if predictions[case["id"]]["prediction"]]
    return {
        "retrieval": retrieval,
        "text_scores_on_answerable": {str(score): sum(scores[key] == score for key in ids)
                                      for score in (0, 1, 2)},
        "correct_reference_pair": [sum(citation_correct(case) for case in positives), len(positives)],
        "full_text_and_correct_citation": [sum(scores[case["id"]] == 2 and citation_correct(case)
                                               for case in positives), len(positives)],
        "unsupported_abstained": [sum(not predictions[case["id"]]["prediction"] for case in negatives),
                                  len(negatives)],
        "answerable_abstained": [sum(not predictions[key]["prediction"] for key in ids), len(ids)],
        "wrong_version_citation": [sum(row["version"] not in row["cited_corpus_versions"] for row in answered),
                                   len(answered)],
        "median_answer_pipeline_ms": round(median(predictions[case["id"]]["answer_ms"] for case in cases), 1),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, required=True)
    path = parser.parse_args().results
    test = Path(__file__).resolve().parents[1] / "eval/test-v1.jsonl"
    cases = read_jsonl(test)
    raw = read_jsonl(path / "predictions.jsonl")
    predictions = {row["id"]: row for row in raw}
    scores = read_scores(path / "text-review.csv")
    if len(predictions) != len(raw) or {row["id"] for row in cases} != predictions.keys():
        raise ValueError("Predictions do not match test IDs exactly")
    if {row["id"] for row in cases if row["answerable"]} != scores.keys():
        raise ValueError("Text grades must cover exactly the answerable test cases")
    summary = {"overall": summarize(cases, predictions, scores)}
    for language in ("fa", "en"):
        summary[language] = summarize([row for row in cases if row["language"] == language], predictions, scores)
    result = json.dumps(summary, indent=2) + "\n"
    (path / "summary.json").write_text(result, encoding="utf-8")
    print(result)


if __name__ == "__main__":
    main()
