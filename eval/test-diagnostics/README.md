# Verification diagnostic replay on test-v1

Replayed the 24 frozen test-v1 questions in private Colab with the same corpus, embedding and verifier revisions, package versions, prompts and cosine threshold (0.35) as the recorded baseline. The [comparison](summary.json) found no differences in top candidate, reference rank or accept/abstain outcome across the 24 inputs. This run diagnosed the existing pipeline and skipped answer generation.

| First outcome in pipeline order | Answerable (14) | Unsupported (10) |
| --- | ---: | ---: |
| No indexed candidate | 0 | 2 |
| Below cosine threshold | 0 | 2 |
| General relevance rejected | 10 | 6 |
| Requested-action check rejected | 0 | 0 |
| Candidate accepted | 4 | 0 |

All nine baseline false abstentions with a correct top reference and cosine above 0.35 failed general relevance. When evaluated separately, the requested-action function returned true in all nine cases, including any built-in bypass. In normal execution it was not reached. The tenth answerable abstention (test-v1-006) also stopped at general relevance, after retrieval ranked its reference second.

The general relevance gate also blocked six unsupported questions that reached it. Removing that gate would change those six outcomes. Tune any revision using development cases, then report a re-run of test-v1 as regression if its results informed the revision.

## Reproduce

```bash
python scripts/evaluate.py --hub-cache /path/to/huggingface/hub --output /path/to/test-run --diagnose-test
python scripts/compare_test_diagnostics.py --results /path/to/test-run
```

[Per-case decisions](test-decisions.jsonl) · [Run configuration](diagnostic-config.json)
