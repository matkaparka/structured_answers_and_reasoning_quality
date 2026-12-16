"""Small hand-checked examples and data integrity tests."""
import itertools
import json
import unittest

import reproduce as r


class Checks(unittest.TestCase):
    def test_ledger_threshold(self):
        gate = {"kind": "threshold", "threshold": 20, "total": 39}
        self.assertTrue(r.passes(dict(L="M01", A=19, B=20), gate))
        self.assertFalse(r.passes(dict(L="M02", A=19, B=20), gate))
        self.assertFalse(r.passes(dict(L="M01", A=19, B=19), gate))
        self.assertFalse(r.passes(None, gate))

    def test_wrong_accepted(self):
        case = {"task": "finance", "constraints": {"total": 60, "kind": "dominance"},
                "truth": dict(L="P1", A=42, B=18)}
        z = dict(L="P1", A=45, B=20)
        self.assertFalse(r.passes(z, case["constraints"]))
        new = r.adjusted(z, "A", case)
        self.assertTrue(r.passes(new, case["constraints"]))
        self.assertNotEqual(new, case["truth"])
        self.assertEqual(r.adjusted(new, "B", case), new)
        large = dict(z, B=99)
        self.assertEqual(r.adjusted(large, "A", case), large)

    def test_retry(self):
        first = {("x", seed): dict(passed=int(seed == 42), calls=1, prompt_tokens=10,
                 completion_tokens=16, cap_hits=0, choice=seed) for seed in r.SEEDS}
        other = {("x", 42): dict(first["x", 42], prompt_tokens=30, choice="alt")}
        result = r.retry(first, other)
        self.assertEqual(result["x", 42], first["x", 42])
        self.assertEqual(result["x", 142]["choice"], "alt")
        self.assertEqual(result["x", 142]["calls"], 2)
        self.assertEqual(result["x", 142]["prompt_tokens"], 40)

    def test_flip(self):
        for v in ((0, 0), (1, -1, 0, 2), (2, 3, -1, 1, 2), (1, 1, 1, 1, 1)):
            observed = abs(sum(v))
            flips = itertools.product((-1, 1), repeat=len(v))
            exact = sum(abs(sum(s*x for s, x in zip(signs, v))) >= observed for signs in flips)
            self.assertEqual(r.sign_test(v), exact/2**len(v))

    def test_paired_single_pass(self):
        bank = {"a": dict(group="i"), "b": dict(group="j")}
        keys = [(item, seed) for item in bank for seed in r.SEEDS]
        base = {k: dict(calls=1, exact=0, wrong_pass=0, referred=1, prompt_tokens=10,
                        completion_tokens=20) for k in keys}
        j1 = {k: dict(base[k], exact=int(k[1] == 42), referred=int(k[1] != 42),
                      prompt_tokens=12, completion_tokens=15 if k[1] == 42 else 21)
              for k in keys}
        rows = {a["outcome"]: a for a in r.single_pass(j1, base, bank)}
        # Both clusters have identical totals despite different seed responses.
        for field, d in (("exact", 50), ("wrong_pass", 0), ("referred", -50),
                         ("combined_tokens", 0)):
            row = rows[field]
            self.assertEqual((row["n_groups"], row["n_item_seeds"]), (2, 4))
            for column in ("delta", "lower", "upper"):
                self.assertEqual(row[column], d)
        tok = rows["combined_tokens"]
        self.assertEqual((tok["J1_higher"], tok["J1_lower"], tok["equal"]), (2, 2, 0))
        self.assertEqual(tok["J1_mean"], 30)
        self.assertEqual(tok["unit"], "tokens_per_request")
        del j1[keys[0]]
        with self.assertRaisesRegex(ValueError, "Unpaired comparison"):
            list(r.single_pass(j1, base, bank))

    def test_original_selection_and_complete_pairs(self):
        bank = r.load_items()
        settings = json.loads((r.DATA / "settings.json").read_bytes())
        cells = r.read_cells(bank, settings)
        for task, expected_groups, items_per_group in (("ledgers", 42, 2), ("finance", 32, 1)):
            items = {i for i, v in bank.items() if v["sample"] == "validation" and v["task"] == task}
            groups = r.Counter(bank[i]["group"] for i in items)
            self.assertEqual(len(groups), expected_groups)
            self.assertEqual(set(groups.values()), {items_per_group})
            for model in r.MODELS:
                _, record = r.selected(cells, settings, task, model)
                self.assertEqual(record, "F1")
                for fmt in ("F1", "J1"):
                    cell = cells["validation", task, model, 4096, fmt]
                    self.assertEqual(set(cell), set(itertools.product(items, r.SEEDS)))

    def test_literal_prefix(self):
        settings = json.loads((r.DATA / "settings.json").read_bytes())
        for task, grammar in settings["formats"].items():
            self.assertEqual(grammar["SPACE"]["suffix"], grammar["F3"]["suffix"])
            self.assertEqual(grammar["CONTROL"], grammar["F3"])
            self.assertEqual(grammar["SPACE"]["regex"], " " + grammar["F3"]["regex"])
            label = "M02" if task == "ledgers" else "P1"
            text = "21,20," + label
            for fmt, pad in [("SPACE", " "), ("CONTROL", "")]:
                obj = r.parse(dict(status="valid", visible=pad+text), task, fmt, grammar)
                self.assertEqual(obj, dict(L=label, A=21, B=20))
                with self.assertRaises(ValueError):
                    r.parse(dict(status="valid", visible=" "+pad+text), task, fmt, grammar)

    def test_reference_records_and_splits(self):
        bank = r.load_items()
        self.assertEqual(len(bank), 332)
        for code, n in (("VL", 42), ("VF", 32), ("CF", 32)):
            self.assertEqual(len({b["group"] for i,b in bank.items() if i.startswith(code)}), n)
        bad = dict(bank["VF002"], cells=dict.fromkeys(bank["VF002"]["cells"], "0"))
        with self.assertRaises(ValueError):
            r.solve_finance(bad)


if __name__ == "__main__":
    unittest.main()
