# Persian verification analysis and bilingual test-v3

The archived development set and probes were supplemented with six positive
Persian paraphrases and six nearby unsupported Persian prompts. Across the 93
development questions, the correct candidate ranked first for 15 Persian and 46
English positives. The baseline accepted 13 of the Persian positives. It rejected
the Persian POS question at the 0.35 cosine gate (0.334) and the Persian Job Card
question at general relevance despite cosine 0.672 and a passing action check.
The sole missed English top-ranked candidate failed general relevance as well.

The experimental fallback compares the query with the candidate's documented
resolution and with other resolutions indexed for that exact version. It keeps
the original accepted path and still requires the action check. The initial
shared threshold grid offered no safe policy on development. The second grid,
chosen before test predictions, compared rescue and veto policies by language
with a baseline option. It selected a rescue for each language. Correct
candidate acceptance on development rose from 13/15 to 14/15 for Persian and
from 45/46 to 46/46 for English. Unsupported abstentions stayed at 27/32.
The Persian POS example remained below the calibrated rescue threshold.

The test contains 12 newly written questions. The three positive defect families
were present in test-v1, so the results measure new formulations rather than
generalization to unseen defects. Labels and hashes were committed before
execution in 050bb12. The Colab run verified the test-v3 manifest. The archived
configuration's generic test hash refers to test-v1, which the shared runner
also validates during initialization.

| Metric | Baseline | Calibrated fallback |
| --- | ---: | ---: |
| Complete text and correct citation | 2/6 | 6/6 |
| Complete Persian answers | 1/3 | 3/3 |
| Complete English answers | 1/3 | 3/3 |
| Correct abstention on unsupported questions | 4/6 | 4/6 |

All four recovered answers had the correct issue and PR and retained the
required claims. Both systems incorrectly answered questions about Appointment
reminder recipients and grouping Pick Lists by aisle. The fixes concern saving
Appointment assignees and importing standalone lists, respectively. Neither fix
addresses the requested behavior. No additional unsupported answers were
introduced by the fallback.

Positive references are [PR 71406](https://github.com/frappe/erpnext/pull/71406),
[PR 70190](https://github.com/frappe/erpnext/pull/70190), and
[PR 69805](https://github.com/frappe/erpnext/pull/69805). The comparison shares
the corpus, models, package versions, test cases and generator across both
policies.
