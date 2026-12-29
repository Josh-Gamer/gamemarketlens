"""Independent full-collection audit and compact reports keyed by case ordinal.

Order modules and their node IDs lexically. Bind that order to the complete
collection digest. Store every deviation from an ordinary three-phase pass.
Recompute the digest over *all* executed positions before accepting that encoding.
No parameter values, skip reasons or failure messages enter Actions outputs.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from typing import Any

PASS = ["setup:passed:False", "call:passed:False", "teardown:passed:False"]
MAX_RECEIPT_BYTES = 12_288
# Eight group strings and one collection in toJSON(needs). Reserve 11 KiB
# for metadata, indentation and the variable name on 4 KiB-page Linux.
MAX_QUOTED_BYTES = 13_312


def require_transport(text: str) -> None:
    if (
        len(text.encode()) > MAX_RECEIPT_BYTES
        or len(json.dumps(text).encode()) > MAX_QUOTED_BYTES
    ):
        raise ValueError("Oversized pytest evidence.")


def fingerprint(value: object) -> str:
    data = json.dumps(value, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(data.encode()).hexdigest()


def validate_outcomes(nodes: list[str], outcomes: Mapping[str, list[str]]) -> None:
    if set(outcomes) != set(nodes):
        raise ValueError("Missing or unexpected pytest reports.")
    for reports in outcomes.values():
        phases = [report.partition(":")[0] for report in reports]
        skipped = reports and reports[0].startswith("setup:skipped:")
        expected = ["setup", "teardown"] if skipped else ["setup", "call", "teardown"]
        if phases != expected or not all(
            re.fullmatch(r"(setup|call|teardown):(passed|skipped):(True|False)", r)
            for r in reports
        ):
            raise ValueError("Incomplete, duplicated or failed pytest phases.")


def coverage(positions: Sequence[int]) -> str:
    return f"{len(positions)}:{fingerprint(sorted(positions))}"


def results(reports: Mapping[int, list[str]]) -> str:
    return f"{len(reports)}:{fingerprint(sorted(reports.items()))}"


def case_record(
    reports: Mapping[int, list[str]], timings: Sequence[int], bits: int
) -> dict[str, object]:
    return {
        "assigned": format(bits, "x"),
        "started": coverage(list(reports)),
        "results": results(reports),
        "exceptions": {str(i): row for i, row in reports.items() if row != PASS},
        "ms": list(timings),
    }


def balanced_bits(
    names: Sequence[str], weights: Mapping[str, float], parts: int
) -> int:
    totals = [0.0] * parts
    counts = [0] * parts
    bits = 0
    ranked = sorted(enumerate(names), key=lambda pair: (-weights[pair[1]], pair[1]))
    for index, module in ranked:
        group = min(range(parts), key=lambda i: (totals[i], counts[i], i))
        totals[group] += weights[module]
        counts[group] += 1
        bits |= group << (index * (parts - 1).bit_length())
    return bits


def assign(sizes: list[int], bits: int, parts: int) -> list[list[int]]:
    width = (parts - 1).bit_length()
    if bits < 0 or bits.bit_length() > width * len(sizes):
        raise ValueError("Incorrect assignment size.")
    assignments: list[list[int]] = [[] for _ in range(parts)]
    for index in range(len(sizes)):
        slot = (bits >> (index * width)) & ((1 << width) - 1)
        if slot >= parts:
            raise ValueError("Unknown assignment.")
        assignments[slot].append(index)
    if not all(assignments):
        raise ValueError("Empty assignment.")
    return assignments


def positions(sizes: list[int]) -> list[range]:
    start = 0
    ranges = []
    for size in sizes:
        ranges.append(range(start, start + size))
        start += size
    return ranges


def phase_digest(
    inventory: Mapping[str, object],
    order: str,
    run: str,
    group: int,
    plan: str,
    rows: Sequence[tuple[int, int, int]],
) -> str:
    """Bind ordered (global position, case count, milliseconds) to this run."""
    return fingerprint([inventory, order, run, group, plan, rows])


def audit(
    independent: dict[str, Any],
    receipts: list[dict[str, Any]],
    run: str,
    bits: int,
) -> tuple[dict[int, list[str]], list[int]]:
    """Rejoin actual reports against a separate unfiltered collection."""
    skipped = independent.get("skipped_collectors")
    sizes = independent.get("sizes")
    if (
        independent.get("run") != run
        or not isinstance(skipped, list)
        or not all(isinstance(tag, str) for tag in skipped)
        or skipped != sorted(set(skipped))
        or len(skipped) != int(independent["collection_skips"].partition(":")[0])
        or not isinstance(sizes, list)
        or not all(type(n) is int and 0 < n <= 100_000 for n in sizes)
        or sum(sizes) > 500_000
        or len(sizes) != int(independent["modules"].partition(":")[0])
        or sum(sizes) != int(independent["suite"].partition(":")[0])
    ):
        raise ValueError("Invalid independent pytest inventory.")
    slots = assign(sizes, bits, len(receipts))
    ranges = positions(sizes)
    durations = [0] * len(sizes)
    joined: dict[int, list[str]] = {}
    keys = ("sha", "environment", "suite", "modules", "collection_skips")
    for group, receipt in enumerate(receipts):
        cases = receipt.get("cases")
        if (
            receipt.get("run") != run
            or receipt.get("group") != group
            or receipt.get("skipped_collectors") != skipped
            or not isinstance(cases, dict)
            or any(independent.get(k) != receipt["inventory"].get(k) for k in keys)
        ):
            raise ValueError("Group disagrees with independent collection.")
        order = [i for module in slots[group] for i in ranges[module]]
        exceptions = cases.get("exceptions")
        ms = cases.get("ms")
        if (
            not isinstance(ms, list)
            or len(ms) != len(slots[group])
            or not all(type(n) is int and 0 < n <= 10**9 for n in ms)
            or not isinstance(exceptions, dict)
            or not all(
                isinstance(row, list) and all(isinstance(r, str) for r in row)
                for row in exceptions.values()
            )
        ):
            raise ValueError("Bad module durations or case exceptions.")
        reports = {i: exceptions.get(str(i), PASS) for i in order}
        if (
            cases != case_record(reports, ms, bits)
            or len(reports) != int(receipt["coverage"].partition(":")[0])
            or joined.keys() & reports.keys()
        ):
            raise ValueError("Missing, duplicate or changed case evidence.")
        mapped = {str(k): v for k, v in reports.items()}
        validate_outcomes(list(mapped), mapped)
        joined.update(reports)
        measured = [
            (i, sizes[i], elapsed) for i, elapsed in zip(slots[group], ms, strict=True)
        ]
        timing_order = independent.get("timing_order")
        if (
            not isinstance(timing_order, str)
            or not re.fullmatch(r"[0-9a-f]{64}", timing_order)
            or receipt.get("phase_digest")
            != phase_digest(
                receipt["inventory"],
                timing_order,
                run,
                group,
                receipt["plan"],
                measured,
            )
        ):
            raise ValueError("Missing or inconsistent pytest phase timing.")
        for module, _, elapsed in measured:
            durations[module] = elapsed
    if len(joined) != sum(sizes) or not all(durations):
        raise ValueError("Incomplete merged reports.")
    return joined, durations
