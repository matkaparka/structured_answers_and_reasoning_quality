# Generating new structured answers

This optional client covers the 2,240 follow-up requests. The adjacent analysis package replays saved outcomes offline. New inference is separate and may produce different outputs.

| Study argument | Items per checkpoint | Formats | Seeds | Requests across both checkpoints |
|---|---:|---|---|---:|
| validation | 84 ledger variants and 32 reports | F1, F3, J1 | 42, 142 | 1,392 |
| challenge | 32 different financial tables | F1, F3, J1 | 42, 142 | 384 |
| prefix | Same 116 validation items | CONTROL, SPACE | 42 | 464 |

The validation and challenge grids cover label-first CSV, numeric-first CSV and label-first compact JSON. Prefix CONTROL reproduces F3 at seed 42. SPACE changes only the output grammar, adding one required ASCII space. The original prompt still forbids whitespace. The parser removes that single space only after a whole-string match. The two prefix conditions are interleaved in their original planned order. The challenge and prefix comparisons are descriptive.

## Offline checks

Use standard Python 3.10 or newer. Run these commands from the directory containing `infer.py`. The input files are read from `../data/` by default. For a separate copy, pass `--data` followed by the data directory. The offline tests also use the adjacent `../tables/` directory.

```sh
python -B infer.py check
python -B test_infer.py
python -B infer.py plan --model qwen8 --study prefix --limit 2 --out example.jsonl
```

The first command verifies the case grid and prompt digests. The tests compare payloads across the prefix conditions, reject malformed mock responses and independently score the archived final answers against the delivery and prefix tables. The plan command writes a new file with each request under `request`, alongside its identifiers. Only the nested request is sent during inference. The file contains task texts, including public financial excerpts. Retain the attribution and reuse notices in the parent README.

The program reads format suffixes, regexes, sampling settings and model revisions from `settings.json`. It uses `observations.jsonl` as a schedule, reading identifiers, model choices, format, seed, budget and prompt digest. Only the task body and exact suffix form the user message. Reference answers and runtime checks remain local. The generated payloads were checked against all 2,240 original request definitions.

## Optional live run

The study used a dedicated vLLM 0.34.0 server with BF16 weights. The two checkpoint aliases are `qwen8` for Qwen3-8B and `llama8` for DeepSeek-R1-Distill-Llama-8B. Run one checkpoint at a time in an appropriately provisioned environment. These commands print shell commands for the matching revisions and parser without starting a server.

```sh
python -B infer.py serve-command --model qwen8
python -B infer.py serve-command --model llama8
```

Set `BIND_ADDRESS` to a private loopback binding and `PORT` to an available port on the inference machine before running the printed command there. The original setup used the qwen3 reasoning parser with both models. Set `CHAT_URL` to the full trusted server endpoint ending in `/v1/chat/completions`. The client accepts no embedded credentials, follows no redirects and bypasses environment proxies. Only the explicit `run` action sends requests. It uses 48 workers by default.

```sh
python -B infer.py run --model qwen8 --study validation --endpoint "$CHAT_URL" --out validation-qwen8.jsonl
python -B infer.py run --model qwen8 --study challenge --endpoint "$CHAT_URL" --out challenge-qwen8.jsonl
python -B infer.py run --model qwen8 --study prefix --endpoint "$CHAT_URL" --out prefix-qwen8.jsonl
```

After starting the second checkpoint, repeat with `--model llama8` and different output filenames. Use `--limit 1 --workers 1` for a small connectivity check. A limited run draws from the formal schedule and must be kept separate. The original technical calibration requests, development collection and server provisioning are outside this client. Fixed seeds do not guarantee identical completions under different scheduling or hardware.

## Saved results

Each output path must be new. The original request options ask the server for diagnostic fields, including reasoning and token diagnostics. The client processes responses in memory, saves only validated final strings and selected scalar fields, and never saves raw response bodies or server identifiers. Check the server's own logging policy separately.

The output includes the strict parse status, final fields scored as hits, full-record correctness (`exact`), incorrect admission (`wrong_pass`), review referral (`referred`), token usage and whether the reported reasoning count reached the 4,096-token allowance. The total generation limit is 6,144 tokens. Missing usage stays null. Errors and malformed or length-limited completions retain their place in the schedule as referrals with zero hits and no saved text. A nonzero exit signals failed or nonconforming requests. Inspect failure types before interpreting any new run. The original observations and offline reproduction tables remain unchanged.
