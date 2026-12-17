# ERPNext test-v1 baseline

Ran all 24 frozen questions on CPU in a separate Colab notebook using the repository notebook's retrieval, generation and verification logic. The threshold was 0.35. Model revisions, package versions, notebook cell fingerprints and input hashes are in [baseline-config.json](baseline-config.json). The original Colab demo and the frozen input files were used as recorded.

## Retrieval

Retrieval metrics use the 14 answerable questions. The Hybrid comparator requests up to 10 fused results. The production answer path reranks at most three candidates by cosine and checks the top candidate.

| Method | Recall@1 | Recall@3 | MRR@10 |
| --- | ---: | ---: | ---: |
| BM25 | 10/14 | 12/14 | 0.7857 |
| Vector | 11/14 | 14/14 | 0.8810 |
| Hybrid | 12/14 | 14/14 | 0.9286 |
| RAG reranker | 11/14 | 14/14 | 0.8810 |

## Answers

| Metric | Overall | Persian questions | English questions |
| --- | ---: | ---: | ---: |
| Complete text and correct citation | 2/14 | 2/7 | 0/7 |
| Correct ticket and PR pair | 2/14 | 2/7 | 0/7 |
| Correct abstention on unsupported questions | 10/10 | 5/5 | 5/5 |
| Incorrect abstention on answerable questions | 10/14 | 5/7 | 5/7 |
| Wrong-version citations among emitted answers | 0/4 | 0/2 | 0/2 |

The answer-text review applied the frozen rubric against the required claims. Two answers earned 2, none earned 1, and 12 earned 0, including the ten answerable abstentions. Review was performed in one pass without a second reviewer. The output language remains English for both input languages. Median pipeline time was 5.735 s over the 24 mixed queries on this Colab CPU, including abstentions.

## Failure analysis

- All ten answerable abstentions had a top candidate above 0.35. Nine had the correct reference at rank one after reranking. These nine passed retrieval and the cosine threshold, then stopped at the verification gate. The run did not record which of the verifier's two checks triggered each refusal.
- For test-v1-001, Hybrid returned the correct issue 70838 first. The cosine reranker promoted issue 70837, whose fix concerns UI strings instead of list-view status context. The two issues share PR 71038.
- For test-v1-007, the model answered from issue 69603 about linking General Ledger dimensions. The question concerns the duplicate name in the picker, documented by issue 70034.
- The evaluation uses small per-version candidate pools. Several claims were recorded from the same reference wording used to construct the corpus resolution. The result measures preservation of the supplied fix and routing on this pilot.

## Reproduce

With Python packages and Hugging Face snapshots matching the run configuration, use:

```bash
python scripts/evaluate.py --hub-cache /path/to/huggingface/hub --output /path/to/run
```

The evaluator verifies the frozen input hashes before loading the models. Review the generated texts against the frozen claims and save the scores in the format of [text-review.csv](text-review.csv). The following command summarizes the saved run from the repository root:

```bash
python scripts/summarize.py --results eval/baseline-v1
```

[Per-question predictions](predictions.jsonl) and [machine-readable metrics](summary.json) are included.
