# Original-path acceptance replay

Select the veto on development only. Preserve every correct original-path
acceptance, maximize rejected wrong acceptances, then prefer fewer checks and
lower cutoffs. The Persian original path must have issue cosine at least 0.47 or
a fix-score margin of at least 0.04 over the best other fix in the same version.
The English original path has no additional veto because no candidate rule in
the grid rejected its development error while retaining all correct results.
The previously calibrated rescue path is outside the veto.

| Metric on test-v3 | Original baseline | Bilingual rescue | Rescue plus original-path veto |
| --- | ---: | ---: | ---: |
| Complete answer with correct citation | 2/6 | 6/6 | 6/6 |
| Correct abstention on unsupported questions | 4/6 | 4/6 | 5/6 |

The veto blocked the unsupported Appointment reminder question. It still
accepted the unsupported Pick List print grouping question. On development,
correct candidate acceptances stayed at 60/61 after rescue, and unsupported
abstentions increased from 27/32 to 29/32.

This regression replay reuses the saved Colab scores and generated answers.
It needs no new inference because the additional rule can only suppress an
existing original-path answer. Positive outputs match the previous Colab run,
so the answer-text grades are reused.
