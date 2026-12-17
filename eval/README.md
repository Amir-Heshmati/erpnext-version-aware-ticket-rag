# Evaluation protocol

## Development set

[dev.jsonl](dev.jsonl) archives 61 distinct version–question pairs previously used in the notebook: 45 answerable and 16 unsupported. Repeated inputs are stored once, with their original suite names in `previous_suites`. The two-version billing demo and the BOM reuse regression are development cases. The answerability labels refer to the evaluation corpus.

The archived references were matched against the expanded CSV by exact version and ticket number. The Purchase Receipt cases have claim-level labels as a worked example. Other answerable development rows still need claim-level annotation before scoring their generated text. Some archived negatives contain only their inherited unsupported label.

## Independent set

[test-v1.jsonl](test-v1.jsonl) is frozen with 24 labeled questions, 14 answerable and 10 unsupported. Each language contributes seven answerable and five unsupported questions. The 14 answerable questions cover 13 defect families. Two translation questions share one backport and are grouped under the same family. Exact duplicate inputs and known development defect families were screened before freezing. This pilot adds no new cross-major positive pair. It includes three queries whose closest documented fix is indexed under a different exact version.

[corpus-v1.csv](corpus-v1.csv) keeps the 18 existing records and adds 17 issue records. The answerable labels use ERPNext 16.53.0, 16.60.0, 16.61.0 and 16.62.0, which have 4, 6, 11 and 5 candidates respectively. Questions include similar manufacturing, accounting, translation and stock issues. The smaller version pools make this a pilot.

The [source and freeze manifest](test-v1-manifest.json) records the exact CSV and JSONL hashes, the original corpus hash, the reported issue URLs, merged hotfix PRs and merge commits. The affected versions come from the issue reports. Tag comparisons confirm that the selected hotfix merge commits are outside the corresponding affected tag histories. The fixed release field remains blank because the benchmark records the branch-specific fix without inferring the first release containing it.

The questions and reference labels were frozen before model inference. The [saved baseline run](baseline-v1/README.md) records the model and dependency revisions, prompts, threshold, and results. Use the frozen evaluation corpus for this benchmark. The existing Colab demo retains its original CSVs.

| Field | What to record |
| --- | --- |
| `id`, `language`, `version`, `question` | Unique ID, `en` or `fa`, exact version and input text |
| `issue_family` | Stable ID grouping the same underlying defect across versions, paraphrases and backports. For unsupported questions, record the related defect or requested action family. |
| `answerable` | Whether the frozen corpus documents an answer for this exact version and request |
| `acceptable_references` | Array of objects with `ticket_id`, `source_url` and `fix_url`. Use an empty array for unsupported cases. |
| `required_claims` | Array of objects with `text` and `evidence_url`. List the essential fix and any condition that changes its applicability. Use an empty array for unsupported cases. |
| `unsupported_reason` | Null for answerable cases. For negatives, record the concrete reason the corpus lacks evidence, such as a missing version, a fix documented for another branch, or a nearby fix that addresses a different action. |

Keep all test references in the retrieval corpus. Exclude from the test set any defect already exercised in development, even if a different ticket or backport represents it. Give same-defect pairs across versions one family ID and report the number of families as well as questions. Include similar tickets within each evaluated version, both input languages, and multiple kinds of unsupported questions. Audit the references and labels before looking at model outputs.

## Score each result

- **Retrieval** succeeds when an acceptable ticket for the requested version appears in the first K results.
- **Answer correctness** is 2 when the generated text states the essential fix and all applicability conditions, 1 when it provides a supported partial answer, or 0 when it supplies an incorrect fix, introduces an unsupported technical claim, or fails to answer an answerable question. Read the referenced evidence when scoring. A correct URL does not raise the text score.
- **Citation correctness** requires an acceptable ticket and PR for the version and evidence that supports the answer's main claim. Record a wrong-version citation separately.
- **Abstention** is correct when an unsupported input produces no proposed fix or citation and the interface reports insufficient documented evidence. Count unsupported answers and skipped answerable questions separately.

A **complete documented answer** must score 2 and have a correct citation. Report numerator and denominator for each metric, including by language where the sample size permits. Keep the per-question outputs, scores and brief reasons. If results inform a change to the system, report subsequent runs on those inputs as regression runs.

### Worked example

The Purchase Receipt answer must explain that billed proportion is calculated from quantities when landed cost follows the purchase invoice rate. Omitting that condition earns 1 if the calculation is otherwise correct. An answer proposing a calculation from monetary amounts earns 0. The expected PR is [#71642](https://github.com/frappe/erpnext/pull/71642) for `15.129.0` and [#71613](https://github.com/frappe/erpnext/pull/71613) for `16.63.0`. Use these cases to calibrate scoring on the development set.

## Diagnose the two verification stages

Use the baseline model snapshots and run the unchanged notebook checks on the archived dev prompts with corpus-v1:

```bash
python scripts/evaluate.py --hub-cache /path/to/huggingface/hub --output /path/to/dev-run --diagnose-dev
python scripts/summarize_dev.py --results /path/to/dev-run
```

The diagnostic runner records retrieval and the cosine gate first. On eligible candidates it records both verification decisions. In the notebook, the requested-action check runs only if general relevance passes. The diagnostic runner also observes the action decision independently when general relevance rejects. The output keeps that distinction in the action-reached flag. A pass at the requested-action stage can reflect a bypass for a non-procedural question. No answer text is generated in diagnostic mode.

## Bilingual follow-up

The [test-v2 pilot](evidence-v2/README.md) evaluated separate feature and symptom checks. The [test-v3 pilot](bilingual-v3/README.md) evaluated a multilingual fallback with new question wording and previously evaluated defect families. The [original-path veto replay](bilingual-v3/original-path-replay/README.md) applies a rule selected on development to the archived test-v3 Colab scores and reuses the saved answer text. The replay and scoring commands are in the [main README](../README.md#bilingual-answer-evaluation).

The [Persian export retest](export-retest/README.md) records the live Colab reruns of test-v3 and test-v4, plus new bilingual wording in test-v5.
