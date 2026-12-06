# Earlier experiments and development results

These archived runs predate the field-order comparison. They document the development
sequence and its negative results. Do not combine them with the later study as new
order replications. Each JSONL line is one two-turn conversation. All 2,376 formal
turns in these three batches parsed successfully. There are no retries here.

| File | Frozen source and reference analysis | Conversations | Design |
| --- | --- | ---: | --- |
| rd1_core.jsonl.gz | S5 core frozen 01, depth-2 bank 01, original analysis 01 | 540 | 90 worlds × 3 Qwen3 models × 2 budgets |
| rd1_diagnostic.jsonl.gz | S5 optional frozen 02, same bank and analysis | 108 | Nine of the core worlds with model, budget or hint variations. |
| rd2_core.jsonl.gz | RD2 formal frozen 01, bank 03, analysis 02 | 540 | 90 redesigned worlds × 3 models × 2 budgets |

The RD1 inputs admitted simple rules for the unsafe metric, update and evidence.
RD2 still allowed evidence identification from fixed codes. Some counterexamples
fell outside the effective sampling support. Historical K is the generator's
nominal width. It is not an independently established reasoning depth.

## How to read the data

World numbers are release-local, shared between RD1 batches and separate for RD2.
The config records public checkpoint and revision, seed, thinking budget in tokens
(0 means off), sampling and response settings. C0 is unaided. C0-Audit adds a
general review instruction. C1 supplies the metric, C2 adds the relevant records,
and C3 also supplies the operation order. The summaries omit the supplied targets.
The user messages and visible model outputs are verbatim UTF-8 strings. The second
turn follows the first user message and visible assistant response. Per-turn hashes
cover only the user message. No private reasoning text is included.

Truth gives the required metric, quantity, reserve and admissible minimum-cost
action sets. Evidence is a list of acceptable complete sets. Claims are necessary
truth, necessary falsehood or underdetermination. Each ledger list contains the
acceptable responses for its claim. Set order is ignored. Each field flag in score
is an absolute match, including for supplied fields. Joint exact requires both
answers to parse and all second-turn fields to be correct.

In summary.json each cell groups one model, condition and budget. All fractions
are [numerator, denominator]. Field accuracy uses one observation per conversation.
Claims and ledger accuracy require every subitem. Missing updates and wrong
revisions divide by initially correct fields that must change. They distinguish
copying an obsolete answer from changing it to another wrong answer. A first-turn
action still optimal after the update need not change. Changed-invariant errors
use initially correct invariant fields. Active wrong actions use initially correct
actions that can still be kept. Overclaims divide by genuinely undetermined claims.
Zero denominators mean no eligible opportunities.

RD2 additionally reports the following conditional diagnostics. Unknown and
known-not-unknown count correct uncertainty classification within each truth type,
ignoring polarity for determinate claims. Delta match tests the change in quantity
where both rounds identified the same correct metric and the initial quantity was
wrong. Empty1 and empty2 count empty answers when action was required. Retention
errors use initially correct metrics, reserves and actions that remained valid.
Active wrong any pools these three denominators at the field level. Hold versus
flip can be recovered by comparing the two reference metric labels.

## Transfer development data

transfer_summary.json aggregates the original analysis 01 numeric ratings. Six
development events contribute 180 conversations, including 12 reused conversations.
Four other reused diagnostic conversations are pooled separately. Each has two automated
blind ratings. D, E and U count strict scores of 2 for discovery, evidence and
update. M, A and O count missed updates, active incorrect changes and overclaims
on eligible ratings. Agreement uses paired ratings, with n eligible pairs and
exact the number agreeing. These are automated judgments without human validation.
No private narrative, event identifiers or item-level ratings are distributed.

## Verification and exclusions

Run python verify_history.py with the standard library to recompute every synthetic
score from visible answers and reference keys, compare the aggregate tables and
check transfer denominators. The private transfer observations cannot be rescored
from aggregates. The export excludes non-submitted designs, calibration, infrastructure
and billing data, credentials, private author notes and private creative material.
This directory contains formal model responses and their reference-based scores.
It does not rerun inference or independently solve the synthetic tasks.
