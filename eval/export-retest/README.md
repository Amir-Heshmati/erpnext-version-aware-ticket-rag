# Persian export requests

Colab executed the models on 32 questions. The test-v3 and test-v4 reruns
preserved the text and citations of all correct answers. Test-v5 uses fresh
question wording and new unsupported export requests on the test-v4 corpus.
Its cases were frozen before live evaluation.

| Suite | Complete answers | Correct abstentions for unsupported questions |
| --- | ---: | ---: |
| test-v3 rerun | 6/6 | 6/6 |
| test-v4 rerun | 6/8 | 6/6 |
| test-v5 fresh wording | 1/2 | 4/4 |

The earlier policy answered the unsupported Persian request to export historic
exchange rates. The new guard detected the requested export and abstained.
On test-v5, the legacy baseline also produced two unsupported responses
(2/4 correct abstentions). Both were rejected by the updated policy. The
positive English Asset Repair question in test-v5 was unanswered by either
policy. The two positive Persian misses in test-v4 also remain.

The guard recognizes a bounded set of explicit actions and request phrases.
The fresh wording test reuses previously indexed defect families.

A fresh Colab runtime executed the demo cells with the original two CSVs staged before the run. The two-version citation assertions passed. The manual-input branch returned issue 71595 and PR 71613 for the supported example and abstained on a manual request without evidence. [Smoke test result](demo-smoke.json).
