# Design and data dictionary

## One decision and two quantities

Two distribution lines, M01 and M02, have a common threshold. Exactly one line is below it. A complete visible answer contains the identifier of that line and both final quantities, called A and B in the code. Task B asks for integration of verified records. Task C provides a correct initial state and a corrected ledger entry. Task A, used in the earlier RD3 study, asks for the relevant records as a 24-bit mask.

| Protocol | Visible record | Additional instruction |
| --- | --- | --- |
| F0 | line,A,B | A concrete example |
| F1 | line,A,B | No example |
| F2 | line,B,A | Swapped quantities |
| F3 | A,B,line | Decision last |
| F4 | line,A,B;END | A required literal suffix |

The identifier is M01 or M02. Counts are decimal integers from 0 to 9,999, without leading zeros. The example in F0 does not provide the correct answer. The five protocols vary both the instruction and the corresponding grammar. Each call receives a single Chinese user message. Reasoning uses a separate channel. The order study used Qwen3-8B and Qwen3-32B, BF16, vLLM 0.34.0, seed 42, temperature 0.6, top-p 0.95, 1,024 thinking tokens and a maximum of 3,072 generated tokens. The individual records specify checkpoint revisions and settings for every batch.

## Matching and dependence

Phase D consists of 48 integration inputs and 36 revision inputs, each answered by two models in all five formats. Integration uses modular arithmetic or a sequence of losses and swaps. Revision changes either the active ledger or an archived ledger. The 42 task-specific pairs share five base IDs across tasks. This leaves 37 base IDs. The same 84 inputs were previously used in RD3. They were selected without consulting earlier model scores.

Within a model, pair F1 with F3 using the same `world`, `task` and `v`. The audit verifies equality of the task body. It scores the label alone (L), each quantity, both quantities and the full record (joint). The intervals use 10,000 paired bootstrap draws, resampling whole base IDs within nominal width strata with seed 711931. Each input gets equal weight. Width is only a sampling index for revision. The results include equal-ID weighting, cluster sign-flip statistics and an exploratory four-contrast Holm adjustment on the indicated field-asymmetry tests only.

The main endpoints and error decompositions highlighted here were selected after inspecting results. A sensitivity check removes the five shared IDs, then enumerates every way to keep one matched input per remaining ID. Even the selection most favorable to F3 yields five fewer exact records for 32B and one fewer for 8B across 32 IDs. These overlapping subsets measure sensitivity to input selection. They do not yield replication probabilities.

Among 168 repeated F0 requests with matching request hashes, 52 produced identical text and 52 changed joint correctness. The two counts describe different events. The intervals condition on observed generations. Seed and serving variability remain unmeasured by these intervals. The 240 additional inputs in BC were answered under F3 only, so they cannot independently test the order comparison.

## Checking the quantities

The sum in the modular task must equal twice the threshold plus one. A swap preserves the sum in the relay task, while stated losses reduce it. Ledger corrections preserve the sum in the revision task. A second check requires precisely one reported line below threshold and a matching identifier. Either violation proves an error. Passing both checks still permits incorrect values.

For example, the initial counts on an archived-ledger item were 327 and 296, with threshold 309. The archive edit leaves them unchanged. Under F1, 32B returned `M01,327,296`. Under F3 it returned `112,359,M02`. Only the latter earns the decision point. Its sum is 471 instead of 623 and its reported quantities put M01 below 309. Of 29 newly correct 32B decisions, 24 violated a necessary condition, three were consistent errors and two were fully correct.

## Files and denominators

Each compressed file is UTF-8 JSON Lines inside gzip. Match responses to [prompts](data/prompts.jsonl.gz) by `prompt_sha256`, the SHA-256 of the exact UTF-8 prompt. The 1,206 distinct prompt texts include protocol-specific instructions. Variants and formats of the same input need not share a hash. Each prompt entry has `task`, `prompt` and `truth`. The solver derives its answer directly from the prompt before comparison with the stored key.

| File under data/ | Calls | Use |
| --- | ---: | --- |
| D.jsonl.gz | 840 | Five-format paired comparison |
| BC.jsonl.gz | 960 | F3 on 240 additional inputs, two models and two budgets |
| RD3.jsonl.gz | 3,240 | Historical A, B and C, 1,080 each. The audit uses B and C only |
| extension.jsonl.gz | 48 | 8B only, 8,192 thinking tokens, width 12 |
| RD3-cal.jsonl.gz | 324 | Earlier single-turn calibration |
| RD31-cal.jsonl.gz | 120 | Later single-turn calibration |
| unsubmitted.jsonl | 0 | 48 planned 32B extension rows without responses. Excluded from denominators |

Each response row includes a phase-local job ID, base ID (`world`), task, nominal width (`k`), variant (`v`), configuration, prompt hash, request hash, visible answer, available reasoning-token count and completion status. The request hash is an opaque equality key for comparing exact historical requests. A zero budget disables thinking. The absence of a format key in RD3 implies F0 for B and C. All included single-turn responses stopped and parsed. The default reconstruction exports the analysis to the console. With `--out` it also exports row-level scores and counts. In CSV output, blank fields are inapplicable. The 24-bit answers must be imported as text to preserve leading zeros and precision.

```python
import audit
prompts = audit.items()
row = next(audit.jsonl("D"))
item = prompts[row["prompt_sha256"]]
print(item["prompt"], row["visible_answer"], item["truth"], sep="\n")
```

In [cell counts](results/cells.csv), `exact` means full-record accuracy for B and C or an exact mask for A. Other columns contain counts, with `tp`, `fp` and `fn` pooled over mask positions. The historical Markdown tables and SVGs are snapshots, including secondary diagnostics. The reproduction script verifies their checksums and recomputes the primary results. It does not re-render the historical figures or repeat every historical diagnostic.

The [earlier two-turn experiments](history/README.md) have distinct schemas, intervention rules and denominators. Their verifier regrades the archived synthetic answers against stored references. Early calibration summaries and the private transfer aggregates permit count checks only. No data from those experiments enter the paired field-order comparison.
