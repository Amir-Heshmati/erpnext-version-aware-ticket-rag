# ERPNext Version-Aware Ticket RAG

Find a documented ERPNext fix from an exact software version and a natural-language problem description. The notebook returns the source ticket and the fix pull request for that version. When the retrieved evidence does not answer the question, it reports that no documented solution was found.

## Two-version demo

In the final Colab cell, select the first numbered option (the two-version example) and run the cell. The demo sends the same question with two different version values:

> Purchase Receipt shows an incorrect billed percentage when landed cost follows the purchase invoice rate. How should the billed proportion be calculated?

| ERPNext version | Source ticket | Fix for the branch |
| --- | --- | --- |
| `15.129.0` | [#71595](https://github.com/frappe/erpnext/issues/71595) | [#71642](https://github.com/frappe/erpnext/pull/71642) |
| `16.63.0` | [#71595](https://github.com/frappe/erpnext/issues/71595) | [#71613](https://github.com/frappe/erpnext/pull/71613) |

The documented fix calculates the billed proportion from quantities when landed cost follows the purchase invoice rate. The demo checks the ticket number and branch-specific fix URL for both versions.

## Run in Google Colab

1. Open the [demo notebook in Google Colab](https://colab.research.google.com/github/Amir-Heshmati/erpnext-version-aware-ticket-rag/blob/main/erpnext_ticket_rag.ipynb). You can also download [erpnext_ticket_rag.ipynb](erpnext_ticket_rag.ipynb) and upload it from Colab's **File** menu.
2. In Colab's **Files** panel, upload [erpnext_tickets.csv](erpnext_tickets.csv) and [erpnext_tickets_expanded.csv](erpnext_tickets_expanded.csv) to the runtime's root working directory. Keep their original names.
3. Choose **Runtime → Run all**. The first run installs Python dependencies and downloads the embedding and language models. Upload the CSVs again after starting a fresh runtime.
4. The last cell runs all preset examples by default. To ask your own question, choose the last option in the mode menu (manual input), fill in `version` and `question`, and run that cell again. Use an exact version from the `affected_version` column.

## How it works

The notebook converts ticket titles and problem descriptions into multilingual MiniLM embeddings and stores them in ChromaDB with version metadata. Retrieval applies the exact version filter. The hybrid method combines vector and BM25 rankings using reciprocal rank fusion (RRF). For answer generation, the notebook reranks the hybrid candidates by cosine similarity, applies a similarity threshold of 0.35, and checks whether the documented fix addresses the requested action. Qwen2.5 checks the evidence and FLAN-T5 Small summarizes the fix. Citations come from the selected CSV record.

## Evaluation

### Current bilingual answer results

The [latest live Colab regression](eval/timestamp-retest/README.md) covers 40 questions. The earlier [export evaluation](eval/export-retest/README.md) covered 32 questions. A complete answer must preserve the required claims and cite the correct ticket and branch pull request.

| Suite | Complete documented answers | Correct abstentions on unsupported questions |
| --- | ---: | ---: |
| `test-v3` regression | 6/6 | 6/6 |
| `test-v4` four new defect families | 6/8 | 6/6 |
| `test-v5` new wording on known families | 1/2 | 4/4 |
| `test-v6` targeted timestamp regression | 4/4 | 4/4 |

The latest run preserved all 16 previously correct answers, recovered one documented Persian stock-ledger answer, and abstained on all 20 unsupported questions. Two separately worded positive timestamp development probes still received no answer.

A [fresh Colab smoke test](eval/timestamp-retest/demo-smoke.json) passed the preset demo assertions and exercised the manual-input path. The billing and stock-ledger questions cited PRs #71613 and #69088, respectively. The unsupported BOM export question received an abstention.

The policy rejected the unsupported Pick List grouping and historical exchange rate export requests. It abstained on two documented Persian questions in `test-v4` and one documented English question in `test-v5`. The [evaluation protocol](eval/README.md) provides the frozen labels, scoring rubric, and earlier experiments.

### Retrieval and early notebook tests

Retrieval was evaluated on 22 queries with one reference ticket per query, using 17 distinct tickets and 18 version-specific records. Recall@K is the fraction of queries whose reference ticket appeared in the first K results.

| Retrieval method | Recall@1 | Recall@2 | Recall@3 | Median retrieval time |
| --- | ---: | ---: | ---: | ---: |
| Vector | 100% (22/22) | 100% | 100% | 90.714 ms |
| Hybrid (Vector + BM25 + RRF) | 95.5% (21/22) | 100% | 100% | 101.822 ms |

Times are from the saved Colab run and cover retrieval only. Each query is timed over repeated runs, and the reported value is the median of the per-query medians. On the multi-part delivery return query for `15.129.0`, the hybrid method put the reference ticket [#71694](https://github.com/frappe/erpnext/issues/71694) second, while vector retrieval put it first.

| Answer regression suite | Before the BOM fix | After the BOM fix |
| --- | ---: | ---: |
| Documented bugs answered correctly | 6/6 | 6/6 |
| Unsupported questions rejected | 5/6 | 6/6 |

The BOM example was used to refine the relevance check and then rerun as part of the same suite. These results describe the included cases and dataset.

### Previous bilingual regression

The [evaluation protocol](eval/README.md) records the source tickets, frozen questions, scoring rubric, and Colab results. The [earlier regression report](eval/bilingual-v3/original-path-replay/README.md) compares the notebook baseline with two experimental verification policies on the same 12 questions.

| Metric | Notebook baseline | Bilingual rescue | Rescue with original-path veto |
| --- | ---: | ---: | ---: |
| Complete answer with the correct ticket and PR | 2/6 | 6/6 | 6/6 |
| Correct abstention when the corpus lacks evidence | 4/6 | 4/6 | 5/6 |

In this earlier run, the veto variant still answered a request to group Pick Lists by aisle. The later explicit-action check rejected that request.

To reproduce the regression comparison with the saved Colab scores and manual text grades, run these commands from the repository root with Python 3.10 or later. This replay requires no model downloads.

```bash
python scripts/replay_original_path.py --results eval/bilingual-v3
python scripts/summarize_evidence.py --results eval/bilingual-v3/original-path-replay --test eval/test-v3.jsonl
```

## Data

- [erpnext_tickets.csv](erpnext_tickets.csv) is the initial collection used in the first notebook sections.
- [erpnext_tickets_expanded.csv](erpnext_tickets_expanded.csv) adds similar ticket descriptions and is used in the final evaluation and demo.

The records summarize public [ERPNext issues and pull requests](https://github.com/frappe/erpnext). Each row links to the original issue and the fix. Use the linked pull request to review the change for its branch.

**Author** Amir Heshmati
