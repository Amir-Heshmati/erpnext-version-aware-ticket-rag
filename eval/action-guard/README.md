# Explicit requested action regression

Colab reran all 12 frozen test-v3 questions with the same model revisions,
dependencies, corpus, and calibrated policies. The new guard compares explicit
requested actions against the documented fix before generating an answer.

| Metric | Previous experimental policy | Policy with action guard |
| --- | ---: | ---: |
| Complete text and correct citation | 6/6 | 6/6 |
| Correct abstention on unsupported questions | 5/6 | 6/6 |

For test-v3-010 the user asked to group picks by aisle before printing. The
retrieved change imports standalone Pick Lists into a Delivery Note and
provides no evidence of aisle grouping. The guard detected the missing grouping
operation and abstained. The six returned answers and citations matched the
previous scored answers exactly. The baseline column in summary.json denotes
the previous experimental policy.

This is a regression on the same questions used to identify the failure.
The guard covers its enumerated operations when a recognized request phrase is
present. Other phrasing and operations require separate evaluation.
