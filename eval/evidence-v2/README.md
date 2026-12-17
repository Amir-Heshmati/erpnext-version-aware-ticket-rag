# Feature and symptom verification on test-v2

The frozen bilingual pilot contains four answerable questions across two defect
families and six unsupported questions. Labels were committed before model
execution. The Colab run used the same corpus, model revisions, dependency
versions and cosine gate as the archived baseline.

The primary development search allowed a fallback as well as mandatory
verification. It selected a fallback that made no changes on the 81 development
questions or the 10 test questions. We also replayed a mandatory rule using the
same logged feature and symptom scores. Its thresholds were selected from the
development grid alone, prioritizing zero newly accepted incorrect candidates,
then correct candidates and fewer total mistakes. This secondary replay used
the saved outcomes and needed no new generated text. It is an analysis of the
same frozen test run.

| Result | Baseline | Optional fallback | Mandatory feature and symptom checks |
| --- | ---: | ---: | ---: |
| Complete text and correct citation | 0/4 | 0/4 | 0/4 |
| Correct abstention on unsupported questions | 5/6 | 5/6 | 6/6 |
| Answerable questions abstained | 4/4 | 4/4 | 4/4 |

On development, mandatory checks retained 47 of 53 correct candidate
acceptances and still abstained on 25 of 26 unsupported questions. These are
candidate-level results. On test-v2, retrieval placed the expected ticket first
for all four answerable questions. Verification rejected all four. Mandatory
verification prevented the baseline from suggesting the Complete Job dialog
rounding fix for a question about corrective-operation cost allocation
(test-v2-010).

References for the two answerable families are [PR 69093](https://github.com/frappe/erpnext/pull/69093)
and [PR 68864](https://github.com/frappe/erpnext/pull/68864). The small sample and
loss of correct development acceptances do not support adopting the candidate.
