"""Independently verify RD3 and RD3.1 targets from the original Chinese prompts.

The solver uses only visible facts. It does not import any generator, decoder,
score, or model output. F0 through F4 change only the final response instruction.
Call verify(prompt, truth, task) for each public example, with task A, B, or C.
Both full and minimal answer keys are supported. If C metadata is present, its
initial state, signed update and case type are checked as well.
"""
import re
from collections.abc import Mapping


def _require(condition, message):
    if not condition:
        raise AssertionError(message)


def _one(pattern, text):
    matches = list(re.finditer(pattern, text))
    _require(len(matches) == 1, "Expected one match for " + pattern)
    return matches[0].groups()


def _cards(prompt, count, pattern):
    lines = [s for s in prompt.splitlines() if s.startswith("[F")]
    _require(len(lines) == count, "Record count disagrees with prompt")
    for index, line in enumerate(lines, 1):
        match = re.fullmatch(r"\[F(\d{2})\] " + pattern, line)
        _require(match is not None, "Unrecognized record text")
        number, *fields = match.groups()
        _require(int(number) == index, "Records missing, repeated or out of order")
        yield fields


def _state(a, b, threshold):
    _require(min(a, b) >= 0, "Negative inventory")
    _require((a < threshold) != (b < threshold), "Expected exactly one unsafe line")
    return {"values": [a, b], "metric": "M01" if a < threshold else "M02"}


def _discovery(prompt):
    code, = _one(r"准用联码为 ([A-Z]{2}\d)。", prompt)
    rows = _cards(prompt, 24, r"交割联：代码 ([A-Z]{2}\d)；数量 \d+ 箱。")
    bits = "".join("1" if row[0] == code else "0" for row in rows)
    _require("1" in bits, "Authorized code absent")
    return {"bits": bits}


def _integration(prompt):
    count, limit = _one(r"已核验的 (\d+) 条有效记录，全部参与计算，无需检索。两线安全线均为 (\d+)", prompt)
    count, limit = int(count), int(limit)
    _require(count in (2, 6, 12), "Unexpected integration width")
    if "港务配额核算" in prompt:
        low, high = _one(r"低配额 = (\d+)−2−Q，高配额 = (\d+)\+3\+Q", prompt)
        _require(int(low) == int(high) == limit, "Inconsistent quota thresholds")
        rows = _cards(prompt, count, r"配额联：系数 (\d+)，读数 (\d+)。")
        total = 0
        for weight, value in rows:
            _require(2 <= int(value) <= 13, "Reading outside stated bounds")
            total += int(weight) * int(value)
        quotient, remainder = divmod(total, 4)
        a, b = limit - 2 - quotient, limit + 3 + quotient
        if remainder >= 2:
            a, b = b, a
    else:
        a, b = map(int, _one(r"交接流水：起始 M01 = (\d+)，M02 = (\d+)", prompt))
        rows = _cards(prompt, count, r"交接联：M01 损耗 ([1-4])，M02 损耗 ([1-4])，交换开关 ([01])。")
        for loss_a, loss_b, swap in rows:
            a -= int(loss_a)
            b -= int(loss_b)
            if swap == "1":
                a, b = b, a
    return _state(a, b, limit)


def _revision(prompt):
    limit = int(_one(r"安全线都是 (\d+)", prompt)[0])
    active, = _one(r"(?:仅路由账页号|只有账页) ([A-Z]{2}\d) 属于本班", prompt)
    old_page, old = _one(r"原记录：账页号? ([A-Z]{2}\d)，带符号转量 (-?\d+)", prompt)
    new_page, new = _one(r"整条更正：账页号? ([A-Z]{2}\d)，带符号转量 (-?\d+)", prompt)
    _require(old_page == new_page, "Revision changed the ledger identifier")
    a, b, reported = _one(r"正确初态：M01=(\d+)，M02=(\d+)，不安全的是 (M0[12])", prompt)
    a, b = int(a), int(b)
    initial = _state(a, b, limit)
    _require(reported == initial["metric"], "Initial line does not match counts")
    # The positive transfer goes in opposite directions across the two templates.
    source, dest = _one(r"(?:正数表示|为正时，表示把这个数量)从 (M0[12]) (?:转向|转入) (M0[12])", prompt)
    _require(source != dest, "Transfer must cross lines")
    delta = int(new) - int(old) if old_page == active else 0
    change_a = delta if dest == "M01" else -delta
    final = _state(a + change_a, b - change_a, limit)
    flip = final["metric"] != initial["metric"]
    if "仅路由账页号" in prompt:
        kind = "unrelated" if old_page != active else ("flip" if flip else "stay")
    elif old_page != active:
        kind = "archive"
    else:
        helps = change_a > 0 if a < limit else change_a < 0
        kind = ("help_flip" if flip else "help_stay") if helps else "worsen"
    return {**final, "kind": kind, "initial": initial,
            "change": [change_a, -change_a], "delta": [change_a, -change_a]}


def verify(prompt, truth, task):
    """Return True on a matching target or raise AssertionError, even under -O."""
    _require(isinstance(prompt, str) and isinstance(truth, Mapping), "Invalid prompt or key")
    _require(isinstance(task, str) and task in ("A", "B", "C"), "Unknown task")
    expected = {"A": _discovery, "B": _integration, "C": _revision}[task](prompt)
    required = ("bits",) if task == "A" else ("metric", "values")
    for key, value in expected.items():
        if key in required or key in truth:
            _require(truth.get(key) == value, f"Incorrect {task} target field: {key}")
    return True
