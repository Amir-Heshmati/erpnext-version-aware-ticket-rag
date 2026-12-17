# Unseen ERPNext defect families

The corpus adds four issue and branch-fix pairs. The eight answerable cases use
four new defect families, with one Persian and one English question per family.
Six nearby unsupported cases cover other requested operations or a version
without the matching indexed fix. Questions and labels were frozen in 94f25d0
before Colab executed either policy. The version labels use releases preceding
the documented backports, and unsupported means absent from this corpus.

| Metric | Notebook baseline | Experimental policy |
| --- | ---: | ---: |
| Complete answer with correct issue and PR | 4/8 | 6/8 |
| Complete Persian answer | 1/4 | 2/4 |
| Complete English answer | 3/4 | 4/4 |
| Correct abstention on unsupported prompts | 2/6 | 5/6 |

The action guard rejected the proposed grouping and copying operations. The
remaining false acceptance was test-v4-009. The question asks in Persian for
a batch export of historic bank exchange rates. The answer instead identifies
a missing rate when creating a Bank Reconciliation Journal Entry. The request
uses a Persian expression for export outside the current action patterns.
The other two misses are answerable Persian questions for which the correct
issue ranked first but the relevance decision abstained.

The release target was at least six complete answers, at least two in each
language, and abstention on all six unsupported prompts. The last condition
failed. This experimental run does not replace the public demo.

Source fixes: [missing exchange rate](https://github.com/frappe/erpnext/pull/71210),
[unreconciliation](https://github.com/frappe/erpnext/pull/71205),
[repair valuation](https://github.com/frappe/erpnext/pull/69542),
and [repair bundle reset](https://github.com/frappe/erpnext/pull/69540).
