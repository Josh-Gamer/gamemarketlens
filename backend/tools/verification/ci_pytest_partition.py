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
    require_transport,
    results,
    validate_outcomes,
)
from tools.verification.ci_pytest_plan import (
    TRIAL_GROUPS,
    automatic_parts,
    indices,
    read_plan,
    reference_id,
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


# Only these four independently exercised cases may cross worker boundaries.
_CELL = "tests/unit/test_experiment_panel_cell.py"
_PARAMETERS = tuple(
    f"{_CELL}::test_complete_cell_is_referenced_once_without_replaying_old_ballots"
    f"[{key}]"
    for key in ("R5", "R6", "independent R6", "independent inline R6")
)
_PAIRS = ((_PARAMETERS[0], _PARAMETERS[3]), (_PARAMETERS[1], _PARAMETERS[2]))


def _schedule(
    nodes: Sequence[str], *, split: bool, selected: bool = False
) -> dict[str, list[str]]:
    modules = inventory(nodes)
    if not split or _CELL not in modules:
        return modules
    cell = tuple(sorted(modules.pop(_CELL)))
    if cell != _PARAMETERS and not (selected and cell in _PAIRS):
        raise ValueError("Changed panel parameter inventory.")
    # Retain the physical collection order for cross-layout outcome checks.
    return dict(sorted({**modules, **{key: [key] for key in cell}}.items()))


def _placement(
    modules: Mapping[str, list[str]],
    history: Mapping[str, tuple[int, int]],
    parts: int,
) -> tuple[int, dict[str, float], Mapping[str, list[str]]]:
    if not set(_PARAMETERS).intersection(modules):
        costs = module_weights(modules, history)
        return balanced_bits(list(modules), costs, parts), costs, modules
    if (
        parts != 8
        or _CELL in modules
        or any(modules.get(k) != [k] for k in _PARAMETERS)
    ):
        raise ValueError("Invalid split layout.")
    physical = {k: v for k, v in modules.items() if k not in _PARAMETERS}
    physical[_CELL] = list(_PARAMETERS)
    costs = module_weights(physical, history)
    weights = {
        k: costs[_CELL] / len(_PARAMETERS) if k in _PARAMETERS else costs[k]
        for k in modules
    }
    # Balance two bundles, then restore all four original case ordinals.
    jobs: dict[str, tuple[str, ...]] = {
        k: (k,) for k in modules if k not in _PARAMETERS
    }
    jobs.update({pair[0]: tuple(pair) for pair in _PAIRS})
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
    width = (parts - 1).bit_length()
    bits = sum(owner[k] << (i * width) for i, k in enumerate(modules))
    return bits, weights, physical


def current_bits(
    modules: Mapping[str, list[str]], parts: int, *, describe: bool = False
) -> int:
    # Historical weights only influence automatic placement.
    path = Path(__file__).with_name("ci_pytest_timings.json")
    history: dict[str, tuple[int, int]] = {}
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
        data = json.loads(path.read_text(encoding="utf-8"))
        if (
            not isinstance(data, dict)
            or not re.fullmatch(r"[0-9a-f]{40}", str(data.get("sha")))
            or not isinstance(data.get("milliseconds"), dict)
            or not data["milliseconds"]
        ):
            raise ValueError("Invalid CI timing snapshot.")
        for name, row in data["milliseconds"].items():
            if (
                not isinstance(row, list)
                or len(row) != 2
                or not all(type(n) is int and 0 < n <= 10**9 for n in row)
            ):
                raise ValueError("Invalid historical module size or duration.")
            history[name] = (row[0], row[1])
        expected = reference_id({"sha": data["sha"], "milliseconds": history})
        if data.get("timings") != expected:
            raise ValueError("Changed or incomplete historical module snapshot.")
    bits, weights, physical = _placement(modules, history, parts)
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
        self.cell_seconds: dict[str, float] = defaultdict(float)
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
        if self.split and report.nodeid in _PARAMETERS:
            self.cell_seconds[report.nodeid] += report.duration

    def _timings(self, durations: Mapping[str, float]) -> dict[str, tuple[int, int]]:
        groups = _schedule(self.started, split=self.split, selected=True)
        if not self.split or not groups.keys() & set(_PARAMETERS):
            return timing_rows(groups, durations)
        if _CELL not in durations:
            raise ValueError("Missing panel module timing.")
        seconds = dict(durations)
        total = seconds.pop(_CELL)
        expected = groups.keys() & set(_PARAMETERS)
        if self.cell_seconds.keys() != expected or seconds.keys() & set(_PARAMETERS):
            raise ValueError("Missing or repeated panel case timing.")
        if not math.isclose(
            sum(self.cell_seconds.values()), total, rel_tol=1e-12, abs_tol=1e-9
        ):
            raise ValueError("Inconsistent per-case timing.")
        return timing_rows(groups, seconds | self.cell_seconds)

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
        cases = case_record(records, [ms for _, ms in rows.values()], self.bits)
        run = os.environ.get("GITHUB_RUN_ID", "local")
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


if __name__ == "__main__":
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
    payload = json.dumps(row, separators=(",", ":"))
    require_transport(payload)
    print("GMI independent collection " + payload)
    with Path(os.environ["GITHUB_OUTPUT"]).open(
        "a", encoding="utf-8", newline="\n"
    ) as stream:
        stream.write(f"collection={payload}\n")
