# Reproducing the structured-record evaluation

This archive contains the task texts, reference records, structured model outputs and an offline analysis. It recomputes scores and tables from recorded attempts. A new generation run may differ even at the same seed.

## Quick start

Extract the archive, open its directory and run the following command with Python 3.10 or newer. The program needs only the Python standard library. It runs without a network connection, credentials, a model or a GPU.

```sh
python -B reproduce.py
```

The program checks SHA-256 digests, verifies the reference answers from the ledger text and designated financial cells, reconstructs the prompts, replays the policies, checks the four development comparisons, recalculates the paired results and compares all twelve CSV files byte for byte. Success prints the four primary contrasts and a completion message. To save a second set of files to a directory that does not yet exist, run `python -B reproduce.py --output fresh_tables`. To run the small regression suite, use `python -B test_reproduction.py`.

## Inventory

| Sample | Questions | Generation design | Attempts |
|---|---:|---|---:|
| Development ledgers | 84 | Two larger protocol grids for Qwen and two smaller ones for the other checkpoints | 3,024 |
| Development financial reports | 100 | Four checkpoints, two CSV orders and two JSON orders | 1,600 |
| Validation ledgers | 84 | Two checkpoints, two seeds, three formats | 1,008 |
| Validation financial reports | 32 | Two checkpoints, two seeds, three formats | 384 |
| Financial challenge | 32 | Two checkpoints, two seeds, three formats | 384 |
| Prefix diagnostic | Same 116 validation items | Two checkpoints, seed 42, two interleaved conditions | 464 |

Each development condition uses seed 42. The historical ledger grid includes 13 conditions per Qwen checkpoint and five per other checkpoint. Exact combinations and budgets are listed in `tables/development.csv`. The 2,240 subsequent requests exclude 24 technical calibration attempts. The validation ledgers contain two variants from each of 42 groups. Each of the 32 validation reports contributes one item from a distinct issuer. The challenge selects a different table from each of 32 development reports. The challenge and the prefix diagnostic are separate descriptive analyses. Neither adds independent groups to the primary family.

## Input records

All JSON and CSV files use UTF-8. JSON Lines files contain one object per line. A question is identified by `item`. Its first character denotes development (D), validation (V) or challenge (C), and the second denotes ledger (L) or financial (F). The prefix diagnostic reuses the validation identifiers. Groups have been assigned short identifiers in the original sort order to preserve the exact resampling results.

- `data/items.jsonl` contains the 332 distinct input items, question bodies, grouping, answer keys and constraints. The key `L` is the decision, `A` and `B` are the two integers in their logical order. The ledger key `kind` identifies integration (B) and revision (C) tasks. The financial source metadata give the table ID, split and report filename. Row and column indices in `evidence` are zero based in the source array, where column 0 is the description. The prompt displays row 0 as R1. The first numeric column is C1. The `cells` object lists printed cells in the designated source column with their original row indices.
- `data/settings.json` contains model identifiers and revisions, generation limits, sampling settings, prompt suffixes, full-match regular expressions, and the two development choices per validation comparison. The exact user message is the item body followed immediately by the suffix with no extra separator. The script verifies the digest of each message. Regex null denotes prompt-only generation. The provenance digests identify the original acquisition matrices and journals, which were reduced to analysis fields for this archive. Only the distributed files are checked against `manifest.json`.
- `data/observations.jsonl` stores one row per formal generation attempt. The study, model, budget, item, format and seed identify a trial. The matrix and one-based sequence specify the planned order before concurrent execution. The prompt and completion counts are reported token usage. The completion count includes internal computation. `cap_hit` records whether the inference budget was reached. No private reasoning is included.
- The 2,240 validation and follow-up responses are complete and strictly parsed. Of the 4,624 development attempts, 3,777 have complete grammar-conforming output. A further 809 fail the strict grammar and 38 reach the generation limit. In those 847 prompt-only attempts, `visible` in the main file is null and the failure category is retained. These attempts stay in the denominator and score zero in the strict evaluation.
- `data/whitespace.jsonl` separately supplies the 372 otherwise conforming prompt-only records recovered by trimming surrounding whitespace. Each row links to an original attempt through its matrix and sequence. All 372 differed from valid output by two or four leading line feeds. The sensitivity checks those prefixes and parses the trimmed responses separately. The archive omits remaining free text, raw truncations and internal reasoning. It cannot support arbitrary new free-text parsers or internal-trace analysis.

For example, the following code prints the exact message, grammar and final answer for one request. The answer key and the runtime constraints are separate metadata, never appended to the message.

```python
from pathlib import Path
import json

data = Path("data")
def rows(name):
    return map(json.loads, (data / name).read_bytes().splitlines())

settings = json.loads((data / "settings.json").read_bytes())
items = {x["item"]: x for x in rows("items.jsonl")}
trial = next(x for x in rows("observations.jsonl")
             if x["study"] == "prefix" and x["item"] == "VF002"
             and x["model"] == "qwen8" and x["format"] == "SPACE")
item = items[trial["item"]]
grammar = settings["formats"][item["task"]][trial["format"]]
print(item["body"] + grammar["suffix"])
print(repr(grammar["regex"]), repr(trial["visible"]))
```

## Analysis definitions

For constrained CSV, F1 uses L,A,B and F3 uses A,B,L. Development also includes F2 with L,B,A and F5 with B,A,L. The suffix `_prompt` denotes prompt-only CSV. J1 and J3 use ordered compact JSON in the same logical orders as F1 and F3. CONTROL repeats F3 in the prefix experiment. SPACE prepends one literal ASCII space to its regex, with exactly the same prompt, including the instruction to avoid whitespace. The script consumes that character only after a full match. It never trims responses to improve a score.

The two CSV selection rules maximize label hits and whole-record hits separately, breaking ties in favor of F1. Only the matching checkpoint and task at the 4,096-token development budget enter each choice. The higher-is-better primary effect is the change in complete records for the record-based choice relative to the label-based choice. Each item contributes two repeated seeds. The independent unit of resampling is the ledger group or report. Each group has equal size within a contrast.

The two-sided exact randomization calculation enumerates all sign flips of paired cluster sums using the multiplicity of each possible total. It assumes sign symmetry. The four p values receive Holm adjustment, including the identical-choice contrast. Each 95% interval uses 50,000 draws of whole paired groups with replacement. The generator is reset to 2026121603 per contrast and the limits use nearest ranks. Intervals are marginal. The secondary and diagnostic comparisons receive no additional hypothesis tests.

### Exploratory comparison of fixed single-pass formats

The original protocol specified J1 as a fixed descriptive alternative. Historical ledger runs lacked J1 at the matching 4,096-token budget. Only F1 and F3 entered selection, with every development item included. The record-based rule chose F1 in all four cells. It thus has exactly the same validation outcomes as fixed F1. The paired J1 minus F1 intervals were added after the outcomes were known. The original four-test family is unchanged.

Within each task and checkpoint, the paired comparison retains all validation items, both seeds, all records rejected by the check and all observed token usage. Only first attempts enter. The two ledger variants and their two seeds move together in each of 42 resampled scenarios. Both seeds move together for each of 32 financial issuers. The same 50,000-draw method gives marginal 95% intervals for the differences. A zero-width interval when neither format admits any wrong records reflects the observed sample alone. It places no upper bound on the population risk.

In `single_pass_contrasts.csv`, totals are raw counts or total tokens. For the three mutually exclusive outcomes, means are percentages of all requests and the difference and limits are percentage points. For combined tokens, means, differences and limits are prompt plus completion tokens per request. The columns `J1_higher`, `J1_lower` and `equal` compare the two observed values within each item and seed. A higher value is desirable only for exact records. The protocols also differ in their prompt suffixes and grammars, so this contrast cannot isolate an effect of punctuation.

### Runtime checks and retries

The runtime check requires the predicted numbers to sum to the available total and to yield the reported decision. In the ledgers exactly one line must be strictly below its threshold. The finance decision identifies the larger integer, rejecting ties. The ledger total follows from the arithmetic rules. In development finance it is a designated printed total. In the two subsequent finance samples it is the sum computed from the selected cells for this task. These checks can pass an incorrect split.

Retries consume the other seed for the same item only if the initial F1 failed the check. Each comparison starts once with seed 42 and once with 142. One replay keeps F1 and one switches to J1. The trial counts and tokens describe policies replayed on shared observations. They do not represent additional collected requests. The repair analysis independently replaces either number with the control total minus the other number only if the initial sum is wrong and the replacement lies in the allowed range. The original decision is kept. The unchanged original state provides the comparison.

## Output tables

| File in tables | Contents |
|---|---|
| development.csv | Single-pass scores and token counts by historical condition |
| whitespace.csv | Prompt-only sensitivity after trimming, alongside original strict hits, truncations and recoveries with two or four leading line feeds |
| primary.csv | Four locked selection contrasts, differences in percentage points, cluster intervals and adjusted probabilities |
| single_pass_contrasts.csv | Exploratory paired J1 minus F1 differences and cluster intervals for correct records, wrong admissions, referrals and tokens per request, by validation task and checkpoint |
| delivery.csv | Single-pass and retry outcomes by sample, model and starting seed, with pooled rows |
| retry_contrasts.csv | Change in correct records and wrong admissions when switching to J1 for the retry |
| paired_labels.csv | Whole-record outcomes when both F1 and F3 labels are correct |
| repair.csv | Outcomes after independently replacing A or B and counts of newly correct and newly admitted wrong records |
| shortcuts.csv | Counts for the largest-cell and first-entry heuristics |
| challenge.csv | Fixed formats and retries by challenge stratum |
| prefix.csv | Fresh CONTROL and SPACE outcomes, with the earlier F1 and F3 at seed 42 for context |
| prefix_pairs.csv | Within-item gains and losses under SPACE relative to CONTROL, with rerun stability |

Columns A, B, label and exact are hit counts. A `label_only` hit has the right label and at least one wrong number. A `wrong_pass` is an incorrect record accepted by the check. A `referred` record does not pass. The accepted error percentage is blank when no records pass. Suffixes `_pct` and `_pp` denote percentages and percentage-point differences. Rows with seed `all` pool the same attempts shown in individual seed rows. Shortcut codes give the success of comparing the two maximum entries (first bit) and the two first entries (second bit). The overlapping marginal strata in the challenge table must not be added together.

## Sources and limitations

The Chinese ledger tasks are synthetic. The financial tables and selected development notes adapt the public train and development portions of [TAT-QA by Zhu et al. (2021)](https://aclanthology.org/2021.acl-long.254/) from this [source revision](https://github.com/NExTplusplus/TAT-QA/tree/870accc41953dcde885aabeb963d94aabdc0fbc3). Adaptations include excerpting, indexing, whitespace normalization, new row groupings, question instructions, expected integer units, calculated control sums and derived targets. The [TAT-DQA dataset by Zhu et al. (2022)](https://huggingface.co/datasets/next-tat/TAT-DQA) provided report filenames through matched question, answer and derivation tuples. The [TAT-QA project](https://nextplusplus.github.io/TAT-QA/) and the TAT-DQA data card identify [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) as the license for the respective datasets. These notices concern the upstream datasets. Other materials retain their respective rights. The archive contains no report PDFs, document images or model weights.

The two follow-up checkpoints had shown field-order effects during development. The results describe these samples, protocols and inference settings. They do not estimate prevalence across models, deployed systems or real reporting volumes. The original matrix hashes record provenance and do not establish external preregistration. No conclusions about hidden computation follow from these final records alone.
