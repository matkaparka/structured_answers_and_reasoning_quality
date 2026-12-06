# Structured answers and reasoning quality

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
