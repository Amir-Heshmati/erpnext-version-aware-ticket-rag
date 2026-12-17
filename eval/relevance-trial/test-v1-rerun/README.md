# Limited relevance fallback on test-v1

Colab reran all 24 frozen questions with the original corpus, model revisions,
dependency versions and cosine threshold. The replay selected the 0.5 fallback
cutoff from archived development margins before running test-v1. The fallback
excluded explicit new-action requests. All per-question rankings and all 14
answerable outputs matched the baseline, so their text grades were reused.

| Metric | Baseline | Fallback |
| --- | ---: | ---: |
| Complete answer with correct citation | 2/14 | 2/14 |
| Correct abstention on unsupported questions | 10/10 | 8/10 |
| Abstention on answerable questions | 10/14 | 10/14 |
| Citation from the wrong corpus version | 0/4 | 0/6 |

The fallback supplied irrelevant fixes for two questions whose documented fixes
were indexed only under other versions. For test-v1-018, it cited a discount
validation fix (#70092, PR #70175) in response to a Job Card operating cost
question. For test-v1-019, it cited a Job Card costing fix (#70027, PR #70192)
for an Accounting Dimension picker question. The citations belonged to the
requested versions, but neither supported the requested fix. The baseline
correctly abstained in both cases.

Keep the baseline. This replay measures the effect of the development-selected
rule on the same frozen inputs and gives no independent estimate on fresh cases.
