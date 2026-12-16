# Equal decision accuracy can conceal large differences in financial record accuracy

**The decision was right 62 times out of 64 in both orders. The complete record was right 60 times in one order and 14 in the other.** Qwen3-8B answered one reconciliation task per issuer for 32 issuers with two sampling seeds. The unit of inference is the issuer.

| Output order | Correct decision | Correct decision and both amounts |
| --- | ---: | ---: |
| Decision, amount A, amount B | 62/64 | 60/64 |
| Amount A, amount B, decision | 62/64 | 14/64 |

The [paired difference](analysis/tables/primary.csv) in record accuracy was 71.88 percentage points (95% paired interval 56.25 to 85.94). In [61 pairs](analysis/tables/paired_labels.csv) both decisions were correct. Of these, 14 had two correct records, 45 were correct only with the decision first, none only with the amounts first and two had neither record correct.

The underlying design compares field orders chosen from historical responses by decision accuracy or by full-record accuracy. New validation covers 84 ledger problems in 42 groups and 32 financial tables, two checkpoints, two seeds and three formats. A single JSON request matched or exceeded the record-selected CSV format in all four comparisons. A [separate one-seed test](analysis/tables/prefix_pairs.csv) found sensitivity to a required leading space. The observed gaps do not isolate field order as a universal cause.

## Reproduce the current study

[Download the offline archive](https://github.com/matkaparka/structured_answers_and_reasoning_quality/releases/download/record-evaluation-v2/structured-records-v2.zip) or open [analysis](analysis). From that directory run the following with Python 3.10+ and its standard library.

```sh
python -B reproduce.py
python -B test_reproduction.py
```

These commands verify 4,624 development and 2,240 follow-up attempts, regenerate twelve tables and test the scoring and selection rules. No model or network access is required. The root-level script reproduces the earlier study below. The samples overlap across studies.

| Question | Files |
| --- | --- |
| What did each selection rule deliver? | [Scoring definitions and sources](analysis/README.md) · [primary contrasts](analysis/tables/primary.csv) · [single-pass comparisons](analysis/tables/single_pass_contrasts.csv) |
| Do retry and correction also let wrong records through? | [Delivery counts](analysis/tables/delivery.csv) · [retry comparisons](analysis/tables/retry_contrasts.csv) · [corrections](analysis/tables/repair.csv) |
| How can I recreate the plots? | Run `python figures.py` in [analysis/figures](analysis/figures) with Matplotlib. [Delivery](analysis/figures/Fig1.pdf) · [First character](analysis/figures/Fig2.pdf) |
| How can I generate new responses? | [Optional inference client](analysis/inference). The 2,240 planned payloads were checked against the original request definitions. Serving and batching can change outputs. |

The [tagged source](https://github.com/matkaparka/structured_answers_and_reasoning_quality/releases/tag/record-evaluation-v2) includes the plotting and inference code. The smaller release attachment contains only the offline analysis, tables and supporting data. AI tools assisted with implementation, analysis and documentation. The archived outcomes, including failed attempts, are the basis for the reported comparisons.

The ledgers are synthetic. Financial tasks include adapted [TAT-QA](https://aclanthology.org/2021.acl-long.254/) excerpts and report identifiers linked through [TAT-DQA](https://huggingface.co/datasets/next-tat/TAT-DQA). Some excerpts retain names and figures from public corporate filings. See the [source revisions, modifications and CC BY 4.0 notices](analysis/README.md#sources-and-limitations). Third-party rights remain with the respective holders. No model weights, hidden reasoning traces or manuscript files are included.

---

## Earlier study on structured answers and reasoning quality

**Does a more accurate decision mean a more accurate answer?** In a paired Qwen3 experiment, moving a decision from the first to the last field gave 32B **21 more correct decisions and 20 fewer fully correct records** on the same 84 inputs. The difference matters whenever a consumer relies on the two reported quantities as well as the decision.

| Checkpoint | Decision first | Decision last | Difference in percentage points (95% paired interval) |
| --- | ---: | ---: | ---: |
| 32B · correct decision | 43/84 | 64/84 | +25.0 [+11.5, +38.2] |
| 32B · all three fields correct | 27/84 | 7/84 | −23.8 [−36.8, −11.9] |
| 8B · correct decision | 51/84 | 54/84 | +3.6 [−8.5, +15.9] |
| 8B · all three fields correct | 19/84 | 4/84 | −17.9 [−26.7, −9.5] |

The 84 inputs share 37 base IDs. These exploratory intervals resample IDs within width strata. Both the instruction and the constrained output grammar change with field order. The data cover one model family, synthetic tasks in Chinese and a single configured seed. The observations cannot establish a universal position effect or reveal the model's internal reasoning.

## Reproduce the analysis

Use Python 3.10 or newer with the standard library. From the repository root, run

```sh
python reproduce.py
python reproduce.py --out rebuild
```

The first command verifies the file manifest, solves each distinct RD3 and RD3.1 prompt independently, scores saved answers, checks earlier results and recomputes the paired analysis. The second also writes per-response scores, cell counts, intervals and sensitivity results to a new directory. Choose a different directory on later runs. Neither command runs inference or needs a network connection.

## Where to start

| Material | Contents |
| --- | --- |
| [Study design and data dictionary](METHODS.md) | Protocols, denominators, matching keys, generation settings and limitations |
| [Cell counts](results/cells.csv) · [paired statistics](results/audit.json) · [sensitivity](results/sensitivity.json) | Machine-readable results computed from visible responses |
| [Single-turn data](data) | Original Chinese prompts, answer keys, settings, 5,532 visible answers and 48 unsubmitted extension jobs |
| [Earlier experiments](history) · [early calibration](history/calibration) | 1,188 two-turn synthetic conversations, historical scores, anonymous transfer totals and outcomes of 419 early calibration calls |
| [RD3 tables](results/TABLES_RD3.md) · [RD3.1 tables](results/TABLES_RD31.md) | Archived analysis tables in Chinese and [original figures](results) |
| [Reference solver](verify_tasks.py) · [paired audit](audit.py) · [subset checks](independence.py) | Independent prompt verification and analysis code |

The audit reads 3,960 responses. Only the 840 responses in phase D provide a matched comparison of output protocols. The other batches document development, calibration, repeatability and checks on additional inputs. They must not be pooled as independent replications.

## Release boundary

This repository contains the experimental materials for the field-order analysis and its synthetic predecessor studies. Early calibration failures are preserved as status codes. A separate creative-writing transfer study is reported in aggregate to protect unpublished source material. Private reasoning text, account information, deployment records, billing details, personal correspondence and manuscript drafts are excluded. The release supports offline verification of the reported data and analysis. It does not recreate the original inference environment.
