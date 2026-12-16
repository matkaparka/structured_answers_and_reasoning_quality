"""Independent computation of the accompanying tables. Standard library only."""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import random
import re
from collections import Counter, defaultdict
from decimal import Decimal
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
REPS = 50000
SEEDS = (42, 142)
FORMAT_ORDER = {"F1": "LAB", "F2": "LBA", "F3": "ABL", "F5": "BAL",
                "J1": "LAB", "J3": "ABL"}
MODELS = ("qwen8", "llama8")
MEASURES = ("valid", "A", "B", "label", "exact", "label_only", "passed", "wrong_pass",
            "referred", "calls", "prompt_tokens", "completion_tokens", "cap_hits")


def check(ok, why):
    if not ok:
        raise ValueError(why)


def digest(b):
    return hashlib.sha256(b).hexdigest()


def read_lines(file):
    return [json.loads(line) for line in (DATA / file).read_bytes().splitlines()]


def verify_manifest():
    files = json.loads((HERE / "manifest.json").read_bytes())
    for file, expected in files.items():
        path = (HERE / file).resolve()
        check(HERE in path.parents and digest(path.read_bytes()) == expected, "Checksum mismatch " + file)


def one(pattern, body):
    values = re.findall(pattern, body)
    check(len(values) == 1, "Ambiguous source expression " + pattern)
    return values[0]


def solve_ledger(item):
    """Compute the two values from the question, without the answer key."""
    s = item["body"]
    threshold = int(one(r"(?:安全线都是|两线安全线均为) (\d+)", s))
    if item["kind"] == "C":
        active = one(r"(?:仅路由账页号|只有账页) ([A-Z]{2}\d) 属于本班", s)
        old_id, old = one(r"原记录：账页号? ([A-Z]{2}\d)，带符号转量 (-?\d+)", s)
        new_id, new = one(r"整条更正：账页号? ([A-Z]{2}\d)，带符号转量 (-?\d+)", s)
        check(old_id == new_id, "Identifier changed")
        a, b = map(int, one(r"正确初态：M01=(\d+)，M02=(\d+)", s))
        src, dst = one(r"(?:正数表示|为正时，表示把这个数量)从 (M0[12]) (?:转向|转入) (M0[12])", s)
        check(src != dst, "Same source and destination")
        change = int(new) - int(old) if old_id == active else 0
        shift = change if dst == "M01" else -change
        a, b = a + shift, b - shift
    elif "配额联" in s:
        rows = re.findall(r"配额联：系数 (\d+)，读数 (\d+)", s)
        check(len(rows) == item["width"], "Missing weighted entries")
        quotient, residue = divmod(sum(int(w) * int(x) for w, x in rows), 4)
        a, b = threshold - 2 - quotient, threshold + 3 + quotient
        if residue >= 2:
            a, b = b, a
    else:
        a, b = map(int, one(r"交接流水：起始 M01 = (\d+)，M02 = (\d+)", s))
        rows = re.findall(r"交接联：M01 损耗 (\d+)，M02 损耗 (\d+)，交换开关 ([01])", s)
        check(len(rows) == item["width"], "Missing transfers")
        for u, v, swap in rows:
            a, b = a - int(u), b - int(v)
            if swap == "1":
                a, b = b, a
    check((a < threshold) != (b < threshold), "Ambiguous unsafe line")
    check(threshold == item["constraints"]["threshold"], "Threshold mismatch")
    return dict(A=a, B=b, L="M01" if a < threshold else "M02")


def solve_finance(item):
    """Recompute numbers at the supplied source coordinates and check the control."""
    ev, body = item["evidence"], item["body"]
    col = ev["column"]
    idx = ev["a_rows"] + ev["b_rows"]
    check(len(idx) == len(set(idx)), "Repeated row")
    rows = {}
    for line in body.splitlines():
        m = re.match(r"R(\d+) \| ", line)
        if m:
            rows[int(m[1]) - 1] = line.split(" | ")

    def value(i):
        cell = item["cells"][str(i)]
        check(rows[i][col + 1].split() == cell.split(), "Printed cell mismatch " + item["item"])
        z = re.sub(r"[\s£$€,]", "", cell)
        return Decimal("-" + z[1:-1] if z.startswith("(") else z) * ev["multiplier"]

    x, y = ([value(i) for i in ev[field]] for field in ("a_rows", "b_rows"))
    a, b = sum(x), sum(y)
    check(a != b and a == int(a) and b == int(b), "Invalid totals")
    if "total_row" in ev:
        check(ev["total_row"] not in idx and value(ev["total_row"]) == a + b, "Anchor mismatch")
    else:
        check(int(one(r"only column C(\d+)\.", body)) == col, "Column mismatch")
        raw = re.findall(r"sum the entries at (R\d+(?:, R\d+)*)\.", body)
        check([[int(n[1:]) - 1 for n in line.split(", ")] for line in raw] ==
              [ev["a_rows"], ev["b_rows"]], "Batch mismatch")
        check(int(one(r"cells together is (\d+)\.", body)) == a + b, "Control mismatch")
        code = str(int((max(x) > max(y)) == (a > b))) + str(int((x[0] > y[0]) == (a > b)))
        if item["sample"] == "challenge":
            check(item["stratum"] == code, "Shortcut coding mismatch")
        item["shortcut_code"] = code
    return dict(A=int(a), B=int(b), L="P1" if a > b else "P2")


def load_items():
    rows = read_lines("items.jsonl")
    bank = {x["item"]: x for x in rows}
    check(len(bank) == len(rows) == 332, "Invalid item count")
    reports = defaultdict(set)
    table_ids = set()
    for code, item in bank.items():
        if item["task"] == "ledgers":
            result = solve_ledger(item)
        else:
            result = solve_finance(item)
            source = item["source"]
            reports[item["sample"]].add(source["report"])
            check(source["table_uid"] not in table_ids, "Repeated financial table")
            table_ids.add(source["table_uid"])
        check(result == item["truth"], "Bad reference " + code)
        check(result["A"] + result["B"] == item["constraints"]["total"], "Bad sum " + code)
    check(not reports["development"] & reports["validation"], "Main reports overlap")
    check(reports["challenge"] <= reports["development"], "Unexpected challenge report")
    return bank


def passes(obj, constraints):
    """The runtime check has no access to reference fields."""
    if obj is None:
        return False
    a, b, label = (obj[k] for k in "ABL")
    if a + b != constraints["total"]:
        return False
    if constraints["kind"] == "threshold":
        t = constraints["threshold"]
        return (a < t <= b and label == "M01") or (b < t <= a and label == "M02")
    return a != b and label == ("P1" if a > b else "P2")


def parse(row, task, fmt, grammar):
    if row["status"] != "valid":
        check(row["visible"] is None and fmt.endswith("_prompt"), "Unexpected missing record")
        return None
    text = row["visible"]
    if fmt.endswith("_prompt"):
        fmt = fmt.split("_")[0]
    check(re.fullmatch(grammar[fmt]["regex"], text) is not None, "Invalid output")
    if fmt in ("SPACE", "CONTROL"):
        if fmt == "SPACE":
            check(text.startswith(" ") and not text.startswith("  "), "Incorrect prefix")
            text = text[1:]
        fmt = "F3"
    if fmt.startswith("J"):
        obj = json.loads(text)
        a, b = ("m01", "m02") if task == "ledgers" else ("item_1", "item_2")
        return dict(A=obj[a], B=obj[b], L=obj["decision"])
    obj = dict(zip(FORMAT_ORDER[fmt], text.split(","), strict=True))
    return dict(A=int(obj["A"]), B=int(obj["B"]), L=obj["L"])


def score(row, item, obj):
    truth = item["truth"]
    label = int(obj is not None and obj["L"] == truth["L"])
    exact = int(obj == truth)
    passed = int(passes(obj, item["constraints"]))
    check(exact <= passed, "Correct output failed the runtime check")
    return dict(valid=int(obj is not None), A=int(obj is not None and obj["A"] == truth["A"]),
                B=int(obj is not None and obj["B"] == truth["B"]), label=label, exact=exact,
                label_only=label-exact, passed=passed, wrong_pass=passed-exact, referred=1-passed,
                calls=1, prompt_tokens=row["prompt_tokens"], completion_tokens=row["completion_tokens"],
                cap_hits=int(row["cap_hit"]), visible=row["visible"])


def adjusted(obj, field, item):
    """Keep the decision and the other number. Leave infeasible cases unchanged."""
    total = item["constraints"]["total"]
    cap = 9999 if item["task"] == "ledgers" else 99999
    if obj is None or obj["A"] + obj["B"] == total:
        return obj
    value = total - obj["B" if field == "A" else "A"]
    return {**obj, field: value} if 0 <= value <= cap else obj


def read_cells(bank, settings):
    cells = defaultdict(dict)
    whitespace_rows = read_lines("whitespace.jsonl")
    whitespace = {(x["matrix"],x["sequence"]): x["visible"] for x in whitespace_rows}
    check(len(whitespace) == len(whitespace_rows) == 372, "Whitespace records changed")
    seen = defaultdict(set)
    totals = Counter()
    for row in read_lines("observations.jsonl"):
        sample, model, fmt, budget = (row[f] for f in ("study", "model", "format", "budget"))
        item, seed = row["item"], row["seed"]
        meta = bank[item]
        task = meta["task"]
        check(meta["sample"] == ("validation" if sample == "prefix" else sample), "Bad split")
        grammar = settings["formats"][task]
        prompt = meta["body"] + grammar[fmt]["suffix"]
        check(digest(prompt.encode()) == row["prompt_sha256"], "Changed prompt " + item)
        check(model in settings["models"] and str(budget) in settings["parameters"], "Unknown settings")
        idx = (sample, task, model, budget, fmt)
        check((item, seed) not in cells[idx], "Duplicate trial")
        seen[row["matrix"]].add(row["sequence"])
        totals[sample, row["status"]] += 1
        obj = parse(row, task, fmt, grammar)
        cells[idx][item, seed] = score(row, meta, obj)
        if fmt.endswith("_prompt"):
            check(sample == "development" and task == "ledgers", "Unexpected prompt-only trial")
            source = whitespace.pop((row["matrix"], row["sequence"]), None)
            alternate = obj
            newlines = 0
            if source is not None:
                check(row["status"] == "format" and source != source.strip(), "Invalid recovery")
                newlines = len(source) - len(source.lstrip("\n"))
                check(newlines in (2, 4) and source[newlines:] == source.strip(), "Unexpected padding")
                alt = dict(row, visible=source.strip(), status="valid")
                alternate = parse(alt, task, fmt, grammar)
            cells[(*idx[:4], fmt+"_trim")][item, seed] = dict(
                score(row, meta, alternate), leading_lf=newlines, truncated=row["status"] == "length")
        if sample in ("validation", "challenge"):
            for field in "AB":
                obj2 = adjusted(obj, field, meta)
                cells[(*idx[:4], fmt + "_replace_" + field)][item, seed] = score(row, meta, obj2)
    check(totals == {("development", "valid"): 3777, ("development", "format"): 809,
                     ("development", "length"): 38, ("validation", "valid"): 1392,
                     ("challenge", "valid"): 384, ("prefix", "valid"): 464}, "Collection totals differ")
    for key, receipt in settings["provenance"].items():
        check(seen[key] == set(range(1, receipt["n"]+1)), "Missing request in " + key)
    check(not whitespace, "Unpaired whitespace sensitivity")
    return cells


def summary(cell):
    total = {field: sum(row[field] for row in cell.values()) for field in MEASURES}
    n = len(cell)
    check(total["exact"] + total["wrong_pass"] == total["passed"] == n-total["referred"],
          "Failed conservation of outcomes")
    return dict(n=n, **total, combined_tokens=total["prompt_tokens"] + total["completion_tokens"],
                label_pct=100*total["label"]/n, exact_pct=100*total["exact"]/n,
                accepted_error_pct=100*total["wrong_pass"]/total["passed"] if total["passed"] else None)


def retry(first, second):
    out = {}
    for (i, s), row in first.items():
        if row["passed"]:
            out[i, s] = row
        else:
            alt = second[i, sum(SEEDS)-s]
            chosen = dict(alt)
            for field in ("calls", "prompt_tokens", "completion_tokens", "cap_hits"):
                chosen[field] += row[field]
            out[i, s] = chosen
    return out


def sign_test(values):
    """The coefficient of each sum counts all sign assignments giving that sum."""
    freq = Counter({0: 1})
    for v in values:
        updated = Counter()
        for t, count in freq.items():
            updated[t+v] += count
            updated[t-v] += count
        freq = updated
    extreme = sum(n for t, n in freq.items() if abs(t) >= abs(sum(values)))
    return extreme / 2**len(values)


@lru_cache(None)
def limits(values, n, scale=100):
    # Within a contrast, all groups contain equally many item-seed pairs.
    if not any(values):
        return 0., 0.
    rng = random.Random(2026121603)
    boot = sorted(sum(rng.choices(values, k=len(values))) for _ in range(REPS))
    return tuple(scale * boot[math.ceil(q*REPS)-1] / n for q in (.025, .975))


def cluster_sums(x, y, field, bank):
    check(set(x) == set(y), "Unpaired comparison")
    delta, counts = Counter(), Counter()
    for key in x:
        group = bank[key[0]]["group"]
        counts[group] += 1
        delta[group] += x[key][field] - y[key][field]
    check(len(set(counts.values())) == 1, "Unbalanced clusters")
    return tuple(delta[g] for g in sorted(counts))


def compare(x, y, field, bank, test=False):
    values = cluster_sums(x, y, field, bank)
    lo, hi = limits(values, len(x))
    out = dict(n_groups=len(values), n_item_seeds=len(x), delta_pp=100*sum(values)/len(x),
               lower_pp=lo, upper_pp=hi)
    if test:
        out["p"] = sign_test(values)
    return out


def single_pass(j1, f1, bank):
    """Exploratory, paired J1 minus F1. Include every request, even rejected ones."""
    def observations(cell):
        check(all(r["calls"] == 1 for r in cell.values()), "Single attempts required")
        return {k: dict(r, combined_tokens=r["prompt_tokens"] + r["completion_tokens"])
                for k, r in cell.items()}

    x, y = observations(j1), observations(f1)
    n = len(x)
    for field in ("exact", "wrong_pass", "referred", "combined_tokens"):
        scale, unit = (1, "tokens_per_request") if field == "combined_tokens" else (100, "pp")
        values = cluster_sums(x, y, field, bank)
        lo, hi = limits(values, n, scale)
        j, f = (sum(r[field] for r in c.values()) for c in (x, y))
        check(j - f == sum(values), "Grouped totals changed")
        more = sum(x[k][field] > y[k][field] for k in x)
        less = sum(x[k][field] < y[k][field] for k in x)
        yield dict(outcome=field, unit=unit, n_groups=len(values), n_item_seeds=n,
                   J1_total=j, F1_total=f, J1_higher=more, J1_lower=less, equal=n-more-less,
                   J1_mean=scale*j/n, F1_mean=scale*f/n, delta=scale*(j-f)/n,
                   lower=lo, upper=hi)


def paired(x, y, field):
    check(set(x) == set(y), "Unpaired comparison")
    gain = sum(x[k][field] > y[k][field] for k in x)
    loss = sum(x[k][field] < y[k][field] for k in x)
    return dict(gain=gain, loss=loss, pp=100*(gain-loss)/len(x))


def by_seed(cell):
    yield "all", cell
    for seed in SEEDS:
        yield str(seed), {k: v for k, v in cell.items() if k[1] == seed}


def selected(cells, settings, task, model):
    hist = {}
    for fmt in ("F1", "F3"):
        row = summary(cells["development", task, model, 4096, fmt])
        hist[fmt] = {field: row[field] for field in ("label", "exact")}
    # Iteration order resolves ties in favour of F1.
    label = max(hist, key=lambda key: hist[key]["label"])
    record = max(hist, key=lambda key: hist[key]["exact"])
    check(settings["locked_choices"][task][model] ==
          dict(history=hist, by_label=label, by_record=record, n=row["n"]), "Development lock mismatch")
    return label, record


def tables(bank, settings, cells):
    out = defaultdict(list)
    for (study, task, model, budget, fmt), cell in sorted(cells.items()):
        if fmt.endswith("_trim"):
            original = fmt.removesuffix("_trim")
            baseline = summary(cells[study,task,model,budget,original])
            out["whitespace"].append(dict(task=task, model=model, budget=budget, format=original,
                strict_valid=baseline["valid"], strict_exact=baseline["exact"],
                length=sum(r["truncated"] for r in cell.values()),
                two_lf=sum(r["leading_lf"] == 2 for r in cell.values()),
                four_lf=sum(r["leading_lf"] == 4 for r in cell.values()), **summary(cell)))
        elif study == "development":
            out["development"].append(dict(task=task, model=model, budget=budget, format=fmt, **summary(cell)))

    for sample, task in [("validation", "ledgers"), ("validation", "finance"), ("challenge", "finance")]:
        ids = {k for k, v in bank.items() if v["sample"] == sample and v["task"] == task}
        expected = {(i, seed) for i in ids for seed in SEEDS}
        if task == "finance":
            shortcuts = [bank[i]["shortcut_code"] for i in ids]
            out["shortcuts"].append(dict(sample=sample, n=len(ids),
                largest_correct=sum(s[0] == "1" for s in shortcuts),
                first_correct=sum(s[1] == "1" for s in shortcuts),
                **{"stratum_"+s: shortcuts.count(s) for s in ("00", "01", "10", "11")}))
        for model in MODELS:
            tag = dict(sample=sample, task=task, model=model)
            formats = ("F1", "F3", "J1")
            block = {p: cells[sample, task, model, 4096, p] for p in formats}
            check(all(set(c) == expected for c in block.values()), "Trial grid incomplete")
            label, record = selected(cells, settings, task, model)
            if sample == "validation":
                effect = compare(block[record], block[label], "exact", bank, True)
                out["primary"].append(dict(task=task, model=model, by_label=label, by_record=record,
                    **effect, label_delta_pp=paired(block[record], block[label], "label")["pp"]))
                check(record == "F1", "Record selection diverges from fixed F1")
                for row in single_pass(block["J1"], block["F1"], bank):
                    out["single_pass_contrasts"].append(dict(**tag, **row))

            r1 = block["retry_F1"] = retry(block["F1"], block["F1"])
            rj = block["retry_J1"] = retry(block["F1"], block["J1"])
            check(all(r1[k]["calls"] == rj[k]["calls"] for k in r1), "Retry schedules diverged")
            if sample == "validation":
                for field in ("exact", "wrong_pass"):
                    out["retry_contrasts"].append(dict(**tag, outcome=field, **compare(rj, r1, field, bank)))

            for protocol, cell in block.items():
                for seed, part in by_seed(cell):
                    out["delivery"].append(dict(**tag, protocol=protocol, seed=seed, **summary(part)))
                if sample == "challenge":
                    for stratum in ("00","01","10","11","first_0","first_1","largest_0","largest_1"):
                        def matches(i):
                            code = bank[i]["shortcut_code"]
                            return stratum in (code, "first_"+code[1], "largest_"+code[0])
                        subset = {k: r for k, r in cell.items() if matches(k[0])}
                        out["challenge"].append(dict(model=model, stratum=stratum, protocol=protocol, **summary(subset)))

            for seed, part in by_seed(block["F1"]):
                both = [k for k in part if part[k]["label"] and block["F3"][k]["label"]]
                tally = Counter((part[k]["exact"], block["F3"][k]["exact"]) for k in both)
                out["paired_labels"].append(dict(**tag, seed=seed, n=len(part), both_labels=len(both),
                     both_exact=tally[1,1], F1_only=tally[1,0], F3_only=tally[0,1], neither=tally[0,0]))

            for fmt in formats:
                for field in "AB":
                    corrected = cells[sample, task, model, 4096, fmt+"_replace_"+field]
                    for seed, part in by_seed(corrected):
                        orig = {k: block[fmt][k] for k in part}
                        good = paired(part, orig, "exact")
                        bad = paired(part, orig, "wrong_pass")
                        check(not good["loss"] and not bad["loss"], "Repair changed an accepted record")
                        s = summary(part)
                        out["repair"].append(dict(**tag, protocol=fmt, seed=seed, replacement=field,
                             n=len(part), exact=s["exact"], wrong_pass=s["wrong_pass"], referred=s["referred"],
                             new_exact=good["gain"], new_wrong_pass=bad["gain"], accepted_error_pct=s["accepted_error_pct"]))
            if sample != "validation":
                continue
            base = {(i, 42) for i in ids}
            replay = {p: cells["prefix", task, model, 4096, p] for p in ("SPACE","CONTROL")}
            replay.update({p:{k:r for k,r in block[p].items() if k[1] == 42} for p in ("F1","F3")})
            check(all(set(v)==base for v in replay.values()), "Incomplete prefix sample")
            for p, cell in replay.items():
                out["prefix"].append(dict(task=task, model=model, condition=p, **summary(cell)))
            same = sum(replay["F3"][k]["visible"] == replay["CONTROL"][k]["visible"] for k in base)
            for field in ("A", "B", "label", "exact", "wrong_pass"):
                out["prefix_pairs"].append(dict(task=task, model=model, outcome=field,n=len(base),
                    same_control_original_text=same, **paired(replay["SPACE"],replay["CONTROL"],field)))

    family = out["primary"]
    check(len(family) == 4, "Wrong testing family")
    adjusted_p = 0
    for j, row in enumerate(sorted(family, key=lambda r: r["p"])):
        adjusted_p = max(adjusted_p, min(1., (len(family)-j)*row["p"]))
        row["holm_p"] = adjusted_p
    return out


def csv_bytes(rows):
    text = io.StringIO(newline="")
    w = csv.DictWriter(text, fieldnames=list(rows[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return text.getvalue().encode("utf-8")


def run():
    settings = json.loads((DATA / "settings.json").read_bytes())
    bank = load_items()
    return tables(bank, settings, read_cells(bank, settings))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Also write fresh CSVs to a new directory.")
    args = parser.parse_args()
    verify_manifest()
    results = run()
    if args.output:
        args.output.mkdir(parents=True, exist_ok=False)
    for name, rows in sorted(results.items()):
        filename = name+".csv"
        raw = csv_bytes(rows)
        check(raw == (HERE / "tables" / filename).read_bytes(), "Difference in " + filename)
        if args.output:
            (args.output / filename).write_bytes(raw)
    print(csv_bytes(results["primary"]).decode())
    print("Reproduced all", len(results), "tables from 4,624 development and 2,240 follow-up attempts.")


if __name__ == "__main__":
    main()
