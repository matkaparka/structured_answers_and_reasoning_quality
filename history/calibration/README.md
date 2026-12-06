# Early synthetic calibration runs

This supplement preserves numeric outcomes from four protocol-development batches.
All 216 planned conversations are represented once in calibration_outcomes.csv.
They produced 419 actual turns out of 432 possible turns. Thirteen follow-up
requests were never sent. There were no retries within these planned jobs.
Keep these data separate from the formal experiments and the later order study.

| Batch | Source | Groups | Planned conversations | Sent turns | Parsed turns | Both turns parsed |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| rd1_free | S4 plan 01, free generation | 9 | 54 | 99 | 2 | 1 |
| rd1_structured | S4 plan 02, JSON schema | 9 | 54 | 104 | 99 | 49 |
| rd1_compact | S4 plan 03, compact JSON | 6 | 36 | 72 | 72 | 36 |
| rd2_compact | RD2 calibration 01, compact JSON | 12 | 72 | 144 | 144 | 72 |
| Total | Four batches | 21 distinct groups | 216 | 419 | 317 | 158 |

The first two batches used the same nine prompt pairs and group IDs across protocols.
The third reused six of those underlying groups and changed both the task depth
and output constraints. Its observed differences cannot isolate a protocol effect.
The twelve RD2 groups were separate. Each group within each batch was run with
Qwen3 at three sizes and two budgets. All used seed 42, temperature 0.6, top-p 0.95,
no hints and a maximum generation length of 2,048 plus the reasoning budget.
An individual row is a condition on a group. Counting rows as independent tasks
would overstate the sample size.

## Reading the CSV

- Group labels are local pseudonyms, stable across the three early RD1 batches.
  K and D are the original generator's nominal integration width and operation
  depth. Budget 0 means thinking off and 1024 indicates the reasoning-token cap.
- Round statuses distinguish valid structured output, an otherwise completed
  response rejected by the frozen parser (format_error), truncation, an unusable
  visible response (invalid_visible), and an unattempted turn (unsent).
  There were 87 format errors, 14 truncations and one invalid visible response.
- A field score is 1 for a correct match and 0 for an incorrect match. It is
  blank when the turn could not be scored. Use the count of nonblank fields as the
  denominator for conditional accuracy. Claims and ledger each require every
  subitem correct. Actions and evidence require an accepted full set.
- paired_valid is 1 when both turns parsed. The last column tests simultaneous
  correctness of every second-turn field within those pairs. No pair met that
  criterion (0 of 158). Do not convert empty cells into wrong answers.

## Provenance and boundaries

The export matched each frozen job against its recorded response and checked
the bank and evaluator hashes. Every user message was regenerated and compared
verbatim, using the original depth-4 bank for the first two batches, the revised
depth-2 renderer for the third, and the RD2 renderer for the fourth. The matching
frozen evaluator was applied only to completed responses without repairing text.
Group identities, job IDs and complete prompt pairs were checked for overlap with
the RD1 core, RD1 diagnostics and RD2 formal runs. No overlap was found.

The CSV contains status labels and scores only. It excludes raw prompts, answer
text, infrastructure logs, private metadata and nonexperimental smoke tests.
This permits recomputing the counts above, but independent regrading would
require the original calibration records.
