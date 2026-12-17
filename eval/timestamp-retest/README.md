# Persian stock-ledger timestamp regression

Colab tested five development probes before rerunning all 40 questions in
test-v3 through test-v6. The narrow fallback requires a Persian timestamp tie,
an ordering or repost symptom, matching evidence from the indexed fix, and
minimum issue similarity, fix similarity, and fix margin.

| Suite | Complete answers before | Complete answers after | Correct unsupported abstentions after |
| --- | ---: | ---: | ---: |
| test-v3 | 6/6 | 6/6 | 6/6 |
| test-v4 | 6/8 | 6/8 | 6/6 |
| test-v5 | 1/2 | 1/2 | 4/4 |
| test-v6 | 3/4 | 4/4 | 4/4 |

The only changed final output was test-v6-003. The answer cited issue 68718
and PR 69088 and preserved the distinction between same-time entries ordered
by creation and vouchers without existing entries. This was a targeted
regression replay after observing the original failure.

The narrow fallback did not recover either separately worded positive
development probe. One was below the issue-similarity floor and the other
was below the fix-margin floor. The fallback added no acceptance among the
three negative development probes. The result supports this regression fix
and leaves broader Persian paraphrase coverage unresolved.
