# Polite requests and unseen defect families

Colab reran the 32 questions in test-v3 through test-v5 on their original
corpora, and eight frozen questions in test-v6 on a corpus with two new
documented defect families. The current action guard was used with the same
model revisions and verification thresholds.

| Suite | Complete documented answers | Correct abstention on unsupported questions |
| --- | ---: | ---: |
| test-v3 regression | 6/6 | 6/6 |
| test-v4 regression | 6/8 | 6/6 |
| test-v5 regression | 1/2 | 4/4 |
| test-v6 baseline | 0/4 | 3/4 |
| test-v6 updated pipeline | 3/4 | 4/4 |

Every final answer, citation, and abstention on test-v3 through test-v5
matched the previous Colab run exactly. Both Pick List prompts in test-v6
retrieved issue 70017 and were rejected by general relevance before the
final action guard. A separate direct check using that retrieved resolution
flagged the missing grouping operation for both prompts. The final action
guard did intervene on the unsupported Persian request to group manual rates.
The missed documented question was the Persian stock-ledger case. It
retrieved the correct issue but did not pass verification.

The two new references are [PR 69781](https://github.com/frappe/erpnext/pull/69781)
and [PR 69088](https://github.com/frappe/erpnext/pull/69088). The new-family
comparison measures the updated pipeline against the original notebook
baseline. It does not isolate a contribution from the polite phrases alone.
