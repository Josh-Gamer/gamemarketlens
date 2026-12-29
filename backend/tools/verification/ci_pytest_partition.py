"""Bind module scheduling and executed pytest outcomes to one collection."""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import sys
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from contextlib import redirect_stdout
from dataclasses import dataclass
from functools import cache
from importlib.metadata import distributions
from pathlib import Path
from statistics import median

import pytest

from tools.verification.ci_pytest_cases import (
    assign,
    balanced_bits,
    case_record,
    coverage,
    fingerprint,
    phase_digest,
    require_transport,
    results,
    validate_outcomes,
)
from tools.verification.ci_pytest_plan import (
    TRIAL_GROUPS,
    _unique,
    automatic_parts,
    indices,
    read_plan,
    reference_id,
    timing_snapshot,
)


@cache
def environment() -> str:
    packages = sorted((d.name, d.version) for d in distributions())
    image = [os.environ.get(name) for name in ("ImageOS", "ImageVersion")]
    if os.environ.get("GITHUB_ACTIONS") == "true":
        from game_market_intel.runtime_dependencies import attest

        if not all(image):
            raise ValueError("Missing hosted image identity.")
        print("GMI verified runtime", attest(), flush=True)
    record = json.dumps([sys.platform, sys.version, image, packages])
    return hashlib.sha256(record.encode()).hexdigest()


@dataclass(frozen=True)
class Manifest:
    count: int
    digest: str

    @classmethod
    def measure(cls, names: Iterable[str]) -> Manifest:
        ordered = sorted(names)
        if len(set(ordered)) != len(ordered):
            raise ValueError("Duplicated pytest manifest entry.")
        digest = hashlib.sha256()
        for name in ordered:
            digest.update(name.encode("utf-8") + b"\0")
        return cls(len(ordered), digest.hexdigest())

    def pack(self) -> str:
        return f"{self.count}:{self.digest}"


def inventory(nodes: Sequence[str]) -> dict[str, list[str]]:
    modules: dict[str, list[str]] = defaultdict(list)
    for node in nodes:
        modules[node.partition("::")[0]].append(node)
    return dict(sorted(modules.items()))


def group_nodes(
    modules: Mapping[str, list[str]], bits: int, group: int, parts: int = 2
) -> list[str]:
    if parts not in TRIAL_GROUPS or group not in range(parts):
        raise ValueError("Invalid group count or index.")
    width = (parts - 1).bit_length()
    if bits <= 0 or bits.bit_length() > width * len(modules):
        raise ValueError("Invalid module partition.")
    return [
        node
        for index, nodes in enumerate(modules.values())
        if ((bits >> (index * width)) & ((1 << width) - 1)) == group
        for node in nodes
    ]


def outcome_manifest(nodes: Iterable[str], outcomes: Mapping[str, list[str]]) -> str:
    return Manifest.measure(
        json.dumps([node, sorted(outcomes[node])], separators=(",", ":"))
        for node in nodes
    ).pack()


def module_weights(
    modules: Mapping[str, list[str]], history: Mapping[str, tuple[int, int]]
) -> dict[str, float]:
    """Scale measured module times by case count, with a stable new-file prior."""
    rates = {name: ms / size for name, (size, ms) in history.items()}
    fallback = median(rates.values()) if rates else 1.0
    weights = {}
    for name, nodes in modules.items():
        key = name if name in history else fingerprint(name)
        if key in history and len(nodes) == history[key][0]:
            weights[name] = float(history[key][1])
        else:
            weights[name] = rates.get(key, fallback) * len(nodes)
    return weights


def timing_rows(
    modules: Mapping[str, list[str]], durations: Mapping[str, float]
) -> dict[str, tuple[int, int]]:
    if set(modules) != set(durations):
        raise ValueError("Missing per-module timing.")
    if any(not math.isfinite(s) or not 0 <= s <= 10**6 for s in durations.values()):
        raise ValueError("Invalid module timing.")
    return {
        name: (len(nodes), max(1, round(1000 * durations[name])))
        for name, nodes in modules.items()
    }


# Only these exact inventories have independent-run evidence for splitting.
_CELL = "tests/unit/test_experiment_panel_cell.py"
_CITED = "tests/unit/test_experiment_cited_panel.py"
_PARAMETERS = tuple(
    f"{_CELL}::test_complete_cell_is_referenced_once_without_replaying_old_ballots"
    f"[{key}]"
    for key in ("R5", "R6", "independent R6", "independent inline R6")
)
_CITATIONS = tuple(
    f"{_CITED}::test_mixed_review_requires_distinct_closed_targets[{key}]"
    for key in ("False", "True", "combined", "ordered")
)
_SPLITS = {_CELL: _PARAMETERS, _CITED: _CITATIONS}
_CASES = frozenset(_PARAMETERS + _CITATIONS)


def _pairs(nodes: tuple[str, ...]) -> tuple[tuple[str, str], ...]:
    return ((nodes[0], nodes[3]), (nodes[1], nodes[2]))


def _schedule(
    nodes: Sequence[str], *, split: bool, selected: bool = False
) -> dict[str, list[str]]:
    modules = inventory(nodes)
    if not split:
        return modules
    for module, params in _SPLITS.items():
        if module not in modules:
            if selected:
                continue
            raise ValueError("Missing panel parameter inventory.")
        actual = tuple(sorted(modules.pop(module)))
        allowed = _pairs(params) if selected else (params,)
        if actual not in allowed:
            raise ValueError("Changed panel parameter inventory.")
        modules.update({key: [key] for key in actual})
    # Keep lexical node order across physical and split layouts.
    return dict(sorted(modules.items()))


def _shares(samples: object, size: int) -> list[float]:
    """Normalize within each run first so a slow runner cannot dominate."""
    if not isinstance(samples, dict) or not samples:
        raise ValueError("Missing panel timing profile.")
    rows: list[list[float]] = []
    for sha, row in samples.items():
        if (
            not re.fullmatch("[0-9a-f]{40}", sha)
            or not isinstance(row, list)
            or len(row) != size
            or not all(type(ms) is int and 0 < ms <= 10**9 for ms in row)
        ):
            raise ValueError("Invalid panel timing profile.")
        total = sum(row)
        rows.append([ms / total for ms in row])
    ratios = [median(column) for column in zip(*rows, strict=True)]
    scale = sum(ratios)
    return [value / scale for value in ratios]


# CI1400 and CI1401. Bind both modules, source SHAs and measured rows
# independently of the snapshot digest renewed on physical weight refresh.
_REVIEWED_SPLIT = "5dac0597c7f24f69209cda00e92bf2ee3c917a9549bd83b611a22dc9ab6677f2"


def _profiles(split_ms: object) -> tuple[list[float], list[float]]:
    cell_key = fingerprint(_PARAMETERS)
    cited_key = fingerprint(_pairs(_CITATIONS))
    if not isinstance(split_ms, dict) or split_ms.keys() != {cell_key, cited_key}:
        raise ValueError("Invalid split timing bindings.")
    shares = _shares(split_ms[cell_key], 4), _shares(split_ms[cited_key], 2)
    if fingerprint(split_ms) != _REVIEWED_SPLIT:
        raise ValueError("Unreviewed split timing sources.")
    return shares


def _physical_timing(row: object) -> tuple[int, int]:
    if (
        not isinstance(row, list)
        or len(row) != 2
        or not all(type(n) is int and 0 < n <= 10**9 for n in row)
    ):
        raise ValueError("Invalid historical module size or duration.")
    return row[0], row[1]


def _require_physical_panels(rows: object) -> None:
    """A split scales one reviewed module weight, never a per-case fallback."""
    if not isinstance(rows, dict):
        raise ValueError("Missing physical timing history.")
    for module, params in _SPLITS.items():
        key = fingerprint(module)
        if (
            key not in rows
            or _physical_timing(rows[key])[0] != len(params)
            or module in rows
            or any(node in rows or fingerprint(node) in rows for node in params)
        ):
            raise ValueError("Changed physical panel inventory.")


def refresh_split_timings(
    index: str, chunks: Sequence[str], prior: Mapping[str, object]
) -> dict[str, object]:
    """Refresh physical weights only. Retain each reviewed split sample's SHA."""
    sha, weights = prior.get("sha"), prior.get("milliseconds")
    if not re.fullmatch("[0-9a-f]{40}", str(sha)) or not isinstance(weights, dict):
        raise ValueError("Missing physical timing history.")
    old = reference_id({"sha": sha, "milliseconds": weights})
    samples = prior.get("split_ms")
    if prior.get("timings") != old or prior.get("split_digest") != reference_id(
        {"timings": old, "split_ms": samples}
    ):
        raise ValueError("Invalid prior split timings.")
    _profiles(samples)
    _require_physical_panels(weights)
    updated = timing_snapshot(index, chunks)
    _require_physical_panels(updated["milliseconds"])
    updated["split_ms"] = samples
    updated["split_digest"] = reference_id(
        {"timings": updated["timings"], "split_ms": samples}
    )
    return updated


def _placement(
    modules: Mapping[str, list[str]],
    history: Mapping[str, tuple[int, int]],
    parts: int,
    split_ms: object = None,
) -> tuple[int, dict[str, float], Mapping[str, list[str]]]:
    if not _CASES.intersection(modules):
        costs = module_weights(modules, history)
        return balanced_bits(list(modules), costs, parts), costs, modules
    if (
        parts != 8
        or modules.keys() & _SPLITS.keys()
        or any(modules.get(k) != [k] for k in _CASES)
    ):
        raise ValueError("Invalid split layout or timing bindings.")
    cell_shares, cited_shares = _profiles(split_ms)
    physical = {k: v for k, v in modules.items() if k not in _CASES}
    jobs: dict[str, tuple[str, ...]] = {k: (k,) for k in physical}
    for name, params in _SPLITS.items():
        physical[name] = list(params)
        jobs.update({pair[0]: pair for pair in _pairs(params)})
    costs = module_weights(physical, history)
    weights = {name: costs.get(name, 0.0) for name in modules}
    for node, share in zip(_PARAMETERS, cell_shares, strict=True):
        weights[node] = costs[_CELL] * share
    # Cited timings are measured per pair. Charge each indivisible job once
    # at its first ordinal. Actual receipts still measure both nodes separately.
    for pair, share in zip(_pairs(_CITATIONS), cited_shares, strict=True):
        weights[pair[0]] = costs[_CITED] * share
    keys = sorted(jobs)
    loads = {k: sum(weights[x] for x in jobs[k]) for k in keys}
    mask = balanced_bits(keys, loads, parts)
    groups = assign([1] * len(keys), mask, parts)
    owner = {
        name: group
        for group, slot in enumerate(groups)
        for index in slot
        for name in jobs[keys[index]]
    }
    for params in _SPLITS.values():
        if len({owner[k] for k in params}) != 2:
            raise ValueError("Both bundles assigned to one worker.")
    width = (parts - 1).bit_length()
    bits = sum(owner[k] << (i * width) for i, k in enumerate(modules))
    return bits, weights, physical


def current_bits(
    modules: Mapping[str, list[str]], parts: int, *, describe: bool = False
) -> int:
    # Historical weights only influence automatic placement.
    path = Path(__file__).with_name("ci_pytest_timings.json")
    history: dict[str, tuple[int, int]] = {}
    split_ms: object = None
    if not path.exists() and parts == 2:
        # CI968 measured this layout. Only module placement carries across commits.
        if Manifest.measure(modules).pack() == (
            "934:231f6d4ab37ba6a0cc8cd5de17a8816515d1b12f06c24016642dec949b201feb"
        ):
            return int(
                "2dccceb9ba4b14701f6427250eeda90dffac1593af2b6dc709e850eacd1b8ba94da8"
                "0fa18421e4bdd57cb3edc3cf30e065d274719530f7536275c11571073f1892eb7458"
                "4c3da9b84d540d3ac4bad529bfa27edb779f826ae7d03f833cc45d28d4700a03c6de"
                "632d528dd5193fccab5a0081418acb",
                16,
            )
    elif path.exists():
        data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_unique)
        if (
            not isinstance(data, dict)
            or not re.fullmatch(r"[0-9a-f]{40}", str(data.get("sha")))
            or not isinstance(data.get("milliseconds"), dict)
            or not data["milliseconds"]
        ):
            raise ValueError("Invalid CI timing snapshot.")
        history = {
            name: _physical_timing(row) for name, row in data["milliseconds"].items()
        }
        expected = reference_id({"sha": data["sha"], "milliseconds": history})
        if data.get("timings") != expected:
            raise ValueError("Changed or incomplete historical module snapshot.")
        if _CASES.intersection(modules):
            _require_physical_panels(data["milliseconds"])
            split_ms = data.get("split_ms")
            digest = reference_id({"timings": expected, "split_ms": split_ms})
            if data.get("split_digest") != digest:
                raise ValueError("Changed or incomplete split timings.")
    bits, weights, physical = _placement(modules, history, parts, split_ms)
    if describe:
        rows = [
            history.get(name) or history.get(fingerprint(name)) for name in physical
        ]
        scaled = sum(
            row is not None and row[0] != len(nodes)
            for row, nodes in zip(rows, physical.values(), strict=True)
        )
        slots = assign([len(group) for group in modules.values()], bits, parts)
        durations = list(weights.values())
        forecast = {
            "parts": parts,
            "exact": len(rows) - rows.count(None) - scaled,
            "scaled": scaled,
            "fallback": rows.count(None),
            "estimated_ms": [round(sum(durations[i] for i in slot)) for slot in slots],
        }
        print("GMI automatic pytest weights " + json.dumps(forecast))
    return bits


def _serial_facts(
    sha: str,
    nodes: list[str],
    durations: Mapping[str, float],
    outcomes: Mapping[str, list[str]],
    skips: str,
) -> dict[str, str]:
    return {
        "run": os.environ.get("GITHUB_RUN_ID", "local"),
        "attempt": os.environ.get("GITHUB_RUN_ATTEMPT", "local"),
        "sha": sha,
        "environment": environment(),
        "suite": Manifest.measure(nodes).pack(),
        "collection_skips": skips,
        "outcomes": outcome_manifest(nodes, outcomes),
        "timings": reference_id(
            {
                "sha": sha,
                "milliseconds": {
                    fingerprint(k): v
                    for k, v in timing_rows(inventory(nodes), durations).items()
                },
            }
        ),
    }


def measured_plan(
    sha: str,
    nodes: list[str],
    durations: Mapping[str, float],
    outcomes: Mapping[str, list[str]],
    collection_skips: Iterable[str],
    parts: int = 2,
    *,
    reference: str | None = None,
) -> str:
    modules = inventory(nodes)
    if parts not in TRIAL_GROUPS or len(modules) < parts:
        raise ValueError("Missing per-module timing for serial comparison.")
    weights = module_weights(modules, timing_rows(modules, durations))
    bits = balanced_bits(list(modules), weights, parts)
    selections = [group_nodes(modules, bits, i, parts) for i in range(parts)]
    skips = Manifest.measure(collection_skips).pack()
    if reference is None:
        reference = reference_id(_serial_facts(sha, nodes, durations, outcomes, skips))
    text = json.dumps(
        {
            "sha": sha,
            "reference": reference,
            "environment": environment(),
            "parts": parts,
            "suite": Manifest.measure(nodes).pack(),
            "modules": Manifest.measure(modules).pack(),
            "bits": format(bits, "x"),
            "groups": [Manifest.measure(part).pack() for part in selections],
            "outcomes": [outcome_manifest(part, outcomes) for part in selections],
            "collection_skips": skips,
        },
        separators=(",", ":"),
    )
    read_plan(text, sha)
    return text


class Coverage:
    def __init__(
        self,
        sha: str,
        plan: str,
        group: int,
        *,
        current: bool = False,
        push: bool = False,
    ) -> None:
        if current and plan:
            raise ValueError("Current and comparison partitions are exclusive.")
        self.current = current
        self.layout: dict[str, object] = {}
        self.sha = sha
        self.plan = read_plan(plan, sha) if plan else {}
        self.parts = len(indices(sha, plan, current=current, push=push))
        self.split = current and push and self.parts == 8
        self.case_seconds: dict[str, float] = defaultdict(float)
        self.plan_id = hashlib.sha256(plan.encode()).hexdigest()
        self.environment = environment()
        if group not in range(self.parts):
            raise ValueError("Unknown pytest group.")
        self.group = group
        self.outcomes: dict[str, list[str]] = defaultdict(list)
        self.collection_skips: list[str] = []
        self.selected: list[str] = []
        self.started: list[str] = []
        self.ordinal: dict[str, int] = {}
        self.module_numbers: dict[str, int] = {}
        self.bits = 0
        self.calls: list[tuple[str, str, float]] = []

    @pytest.hookimpl(tryfirst=True)
    def pytest_runtest_makereport(
        self, item: pytest.Item, call: pytest.CallInfo[None]
    ) -> None:
        # Observe the phase before report formation. Leave the report to pytest.
        self.calls.append((item.nodeid, call.when, call.duration))

    @pytest.hookimpl(trylast=True)
    def pytest_collection_modifyitems(
        self, config: pytest.Config, items: list[pytest.Item]
    ) -> None:
        nodes = [item.nodeid for item in items]
        whole = Manifest.measure(nodes).pack()
        modules = _schedule(nodes, split=self.split)
        self.module_numbers = {name: i for i, name in enumerate(modules)}
        ordered = [n for group in modules.values() for n in sorted(group)]
        self.ordinal = {node: i for i, node in enumerate(ordered)}
        if self.parts == 1:
            groups = [nodes]
        else:
            bits = (
                current_bits(modules, self.parts)
                if self.current
                else int(str(self.plan["bits"]), 16)
            )
            self.bits = bits
            groups = [
                group_nodes(modules, bits, i, self.parts) for i in range(self.parts)
            ]
        combined = Manifest.measure(n for group in groups for n in group).pack()
        if not all(groups) or combined != whole:
            raise ValueError("Groups must cover every collected test once.")
        self.layout = {
            "sha": self.sha,
            "environment": self.environment,
            "parts": self.parts,
            "suite": whole,
            "modules": Manifest.measure(modules).pack(),
            "groups": [
                coverage([self.ordinal[node] for node in part])
                if "basis" in self.plan
                else Manifest.measure(part).pack()
                for part in groups
            ],
        }
        if self.plan and any(self.plan[k] != v for k, v in self.layout.items()):
            raise ValueError("Environment or allocation differs from the reference.")
        self.selected = groups[self.group]
        if self.parts == 1:
            return
        wanted = set(self.selected)
        rejected = [item for item in items if item.nodeid not in wanted]
        items[:] = [item for item in items if item.nodeid in wanted]
        config.hook.pytest_deselected(items=rejected)

    def pytest_runtest_logstart(self, nodeid: str) -> None:
        self.started.append(nodeid)

    def pytest_collectreport(self, report: pytest.CollectReport) -> None:
        if report.skipped:
            self.collection_skips.append(report.nodeid)

    def pytest_runtest_logreport(self, report: pytest.TestReport) -> None:
        label = f"{report.when}:{report.outcome}:{hasattr(report, 'wasxfail')}"
        self.outcomes[report.nodeid].append(label)
        if self.split and report.nodeid in _CASES:
            self.case_seconds[report.nodeid] += report.duration

    def _timings(self, durations: Mapping[str, float]) -> dict[str, tuple[int, int]]:
        groups = _schedule(self.started, split=self.split, selected=True)
        if not self.split:
            return timing_rows(groups, durations)
        expected = groups.keys() & _CASES
        if self.case_seconds.keys() != expected or durations.keys() & _CASES:
            raise ValueError("Missing or repeated panel case timing.")
        seconds = dict(durations)
        for name, params in _SPLITS.items():
            picked = expected.intersection(params)
            if not picked:
                continue
            if name not in seconds:
                raise ValueError("Missing panel module timing.")
            subtotal = sum(self.case_seconds[key] for key in picked)
            if not math.isclose(
                subtotal, seconds.pop(name), rel_tol=1e-12, abs_tol=1e-9
            ):
                raise ValueError("Inconsistent per-case timing.")
        return timing_rows(groups, seconds | self.case_seconds)

    def _check_calls(self, rows: dict[str, tuple[int, int]], run: str) -> str:
        """Rebuild each scheduled duration independently of TestReport totals."""
        phases: dict[str, list[str]] = defaultdict(list)
        counts: dict[str, int] = defaultdict(int)
        totals: dict[str, float] = defaultdict(float)
        for node, when, duration in self.calls:
            if not math.isfinite(duration) or duration < 0:
                raise ValueError("Invalid pytest phase duration.")
            phases[node].append(when)
            name = node if node in self.module_numbers else node.partition("::")[0]
            counts[name] += int(when == "setup")
            totals[name] += duration
        if phases != {
            node: [s.partition(":")[0] for s in labels]
            for node, labels in self.outcomes.items()
        }:
            raise ValueError("Pytest calls differ from reported phases.")
        measured = [
            (i, counts[name], max(1, round(1000 * totals[name])))
            for i, name in enumerate(self.module_numbers)
            if name in totals
        ]
        if measured != [
            (self.module_numbers[name], size, ms) for name, (size, ms) in rows.items()
        ]:
            raise ValueError("Reported timings differ from pytest calls.")
        order = fingerprint([fingerprint(name) for name in self.module_numbers])
        return phase_digest(self.layout, order, run, self.group, self.plan_id, measured)

    def finish(self, durations: Mapping[str, float]) -> None:
        executed = Manifest.measure(self.started).pack()
        if executed != Manifest.measure(self.selected).pack():
            raise ValueError("Executed tests differ from the selected manifest.")
        validate_outcomes(self.started, self.outcomes)
        records = {self.ordinal[n]: self.outcomes[n] for n in self.started}
        if "basis" in self.plan:
            executed = coverage(list(records))
        actual = (
            results(records)
            if self.current or "basis" in self.plan
            else outcome_manifest(self.started, self.outcomes)
        )
        skipped = Manifest.measure(self.collection_skips).pack()
        self.layout["collection_skips"] = skipped
        if self.plan:
            outcomes = self.plan["outcomes"]
            if not isinstance(outcomes, list) or outcomes[self.group] != actual:
                raise ValueError("Per-test outcomes differ from the reference.")
            if skipped != self.plan["collection_skips"]:
                raise ValueError("Skipped collectors differ from the reference.")
        rows = self._timings(durations)
        run = os.environ.get("GITHUB_RUN_ID", "local")
        checked = self._check_calls(rows, run)
        cases = case_record(records, [ms for _, ms in rows.values()], self.bits)
        if not self.plan:
            ordered = [
                (f"{self.module_numbers[name]:08d}-{fingerprint(name)}", row)
                for name, row in rows.items()
            ]
            for offset in range(0, len(rows), 20):
                chunk = {
                    "sha": self.sha,
                    "run": run,
                    "milliseconds": dict(ordered[offset : offset + 20]),
                }
                label = "parallel timing rows" if self.current else "timing rows"
                print(f"GMI {label} " + json.dumps(chunk))
        mode = "current" if self.current else "trial" if self.plan else "serial"
        receipt = json.dumps(
            {
                "run": run,
                "cases": cases,
                "phase_digest": checked,
                "skipped_collectors": sorted(map(fingerprint, self.collection_skips)),
                "mode": mode,
                "group": self.group,
                "plan": self.plan_id,
                "inventory": self.layout,
                "coverage": executed,
                "outcome": actual,
            },
            separators=(",", ":"),
        )
        require_transport(receipt)
        print("GMI pytest receipt " + receipt)
        if output := os.environ.get("GITHUB_OUTPUT"):
            with Path(output).open("a", encoding="utf-8", newline="\n") as stream:
                stream.write(f"receipt{self.group}={receipt}\n")


class CompleteCollection:
    """Record every collected ID without the scheduling plugin or its filters."""

    def __init__(self) -> None:
        self.items: list[str] = []
        self.skips: list[str] = []
        self.failed: list[str] = []
        self.retained: list[str] = []

    def pytest_itemcollected(self, item: pytest.Item) -> None:
        self.items.append(item.nodeid)

    def pytest_collectreport(self, report: pytest.CollectReport) -> None:
        if report.skipped:
            self.skips.append(report.nodeid)
        if report.failed:
            self.failed.append(fingerprint(report.nodeid))

    def pytest_collection_finish(self, session: pytest.Session) -> None:
        self.retained = [item.nodeid for item in session.items]

    def record(self, sha: str, run: str, *, push: bool = False) -> dict[str, object]:
        if not self.items or sorted(self.items) != sorted(self.retained):
            raise ValueError("Independent collection lost tests.")
        # Manual trials bind to the paired or serial reference inventory.
        parts = automatic_parts(push=push)
        modules = _schedule(self.items, split=push and parts == 8)
        rows = list(modules.values())
        sizes = [len(nodes) for nodes in rows]
        bits = current_bits(modules, parts, describe=push)
        # Build node manifests from the unfiltered inventory without relying
        # on group_nodes() or on the execution jobs agreeing with one another.
        default_groups = [
            Manifest.measure(node for module in slot for node in rows[module]).pack()
            for slot in assign(sizes, bits, parts)
        ]
        return {
            "run": run,
            "sha": sha,
            "suite": Manifest.measure(self.items).pack(),
            "modules": Manifest.measure(modules).pack(),
            "collection_skips": Manifest.measure(self.skips).pack(),
            "skipped_collectors": sorted(map(fingerprint, self.skips)),
            "environment": environment(),
            "sizes": sizes,
            "timing_order": fingerprint([fingerprint(name) for name in modules]),
            "default_bits": format(bits, "x"),
            "default_groups": default_groups,
        }


def linux_outcomes(collector: CompleteCollection) -> str:
    """Predict hosted outcomes from unfiltered IDs without group reports."""
    # Two Windows-only paths and four noncommercial cases without a phase.
    setup = (
        "tests/unit/test_local_json_storage.py::"
        "test_windows_containment_reresolves_root_and_preserves_resolved_io_path"
    )
    calls = {
        "tests/unit/test_strategy_source_snapshot.py::"
        "test_owned_capture_matches_independent_snapshot_or_refuses"
        f"[{shared}-missing_phase-{competition}-False]"
        for shared in (False, True)
        for competition in (False, True)
    }
    calls.add(
        "tests/unit/test_account_export_files.py::"
        "test_cli_real_publication_outcomes[collision]"
    )
    ids = set(collector.items)
    if (
        collector.skips
        or len(ids) != len(collector.items)
        or not (calls | {setup}) <= ids
    ):
        raise ValueError("Unexpected hosted pytest inventory or collection skip.")
    ordered = sorted(ids, key=lambda node: (node.partition("::")[0], node))
    reports = {}
    for i, node in enumerate(ordered):
        if node == setup:
            reports[i] = ["setup:skipped:False", "teardown:passed:False"]
        else:
            outcome = "skipped" if node in calls else "passed"
            reports[i] = [
                "setup:passed:False",
                f"call:{outcome}:False",
                "teardown:passed:False",
            ]
    return results(reports)


if __name__ == "__main__":
    # Retain the independent roster until its expected outcomes are bound.
    collector = CompleteCollection()
    environment()
    base = Path(os.environ["RUNNER_TEMP"]) / "gmi-independent-collection"
    # Even quiet --collect-only can print raw IDs. This independent job
    # publishes only inventory proof and a failure category with opaque tags.
    with open(os.devnull, "w", encoding="utf-8") as sink, redirect_stdout(sink):
        status = pytest.main(
            ["--collect-only", "-qq", "--basetemp", str(base)], plugins=[collector]
        )
    if status != pytest.ExitCode.OK:
        print("GMI collection failed", int(status), collector.failed[:10])
        raise SystemExit(status)
    row = collector.record(
        os.environ["GITHUB_SHA"],
        os.environ["GITHUB_RUN_ID"],
        push=os.environ["GITHUB_EVENT_NAME"] == "push",
    )
    row["expected_outcomes"] = linux_outcomes(collector)
    payload = json.dumps(row, separators=(",", ":"))
    require_transport(payload)
    print("GMI independent collection " + payload)
    with Path(os.environ["GITHUB_OUTPUT"]).open(
        "a", encoding="utf-8", newline="\n"
    ) as stream:
        stream.write(f"collection={payload}\n")
