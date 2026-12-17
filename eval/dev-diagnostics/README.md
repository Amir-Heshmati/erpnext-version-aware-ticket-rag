# Verification diagnostics on development cases

Ran the 61 archived development inputs on CPU in Colab with the same 35-record corpus, embedding and verifier revisions, package versions, prompts and cosine threshold (0.35) as the independent baseline. The [run configuration](diagnostic-config.json) records the inputs. The answer generator was skipped.

| First outcome in the notebook's decision order | Answerable (45) | Unsupported (16) |
| --- | ---: | ---: |
| No indexed candidate | 0 | 1 |
| Below cosine threshold | 0 | 7 |
| General relevance rejected | 0 | 7 |
| Requested-action check rejected | 0 | 1 |
| Candidate accepted | 45 | 0 |

All 45 answerable cases had the correct reference as their top reranked candidate. Both checks passed on all 45. In these diagnostics, acceptance means that the candidate passed verification.

For the BOM reuse example, dev-054, general relevance accepted ticket 70416. The requested-action check correctly rejected it because the fix describes the displayed unit and supplies no evidence for reusing a component. The per-case file also records the standalone action decision where the notebook would have stopped after general relevance. A standalone pass can include the check's built-in bypass for non-procedural prompts.

The dev set did not reproduce the independent baseline's false rejections. Attribution of those failures to a specific verifier stage requires a diagnostic replay on the frozen independent inputs with unchanged settings. The following tuning cycle should use additional development examples and a fresh independent test for the resulting version.

[Per-case decisions](dev-decisions.jsonl) · [Counts](summary.json)
