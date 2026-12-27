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
from dataclasses import dataclass
from functools import cache
from importlib.metadata import distributions
from pathlib import Path
from statistics import median

import pytest

from tools.verification.ci_pytest_plan import (
    MAX_PLAN_BYTES,
    TRIAL_GROUPS,
    indices,
    read_plan,
    reference_id,
)


@cache
def environment() -> str:
    packages = sorted((d.name, d.version) for d in distributions())
    image = [os.environ.get(name) for name in ("ImageOS", "ImageVersion")]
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


def module_weights(
    modules: Mapping[str, list[str]], history: Mapping[str, tuple[int, int]]
) -> dict[str, float]:
    """Scale measured module times by case count, with a stable new-file prior."""
    rates = {name: ms / size for name, (size, ms) in history.items()}
    fallback = median(rates.values()) if rates else 1.0
    weights = {}
    for name, nodes in modules.items():
        if name in history and len(nodes) == history[name][0]:
            weights[name] = float(history[name][1])
        else:
            weights[name] = rates.get(name, fallback) * len(nodes)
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


def current_bits(modules: Mapping[str, list[str]], parts: int) -> int:
    # Adopt only reviewed timing rows from an accepted serial CI, never its tests.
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
    return balanced_bits(list(modules), module_weights(modules, history), parts)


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
            {"sha": sha, "milliseconds": timing_rows(inventory(nodes), durations)}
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


class Coverage:
    def __init__(
        self, sha: str, plan: str, group: int, *, current: bool = False
    ) -> None:
        if current and plan:
            raise ValueError("Current and serial-reference partitions are exclusive.")
        self.current = current
        self.layout: dict[str, object] = {}
        self.sha = sha
        self.plan = read_plan(plan, sha) if plan else {}
        self.parts = len(indices(sha, plan, current=current))
        self.plan_id = hashlib.sha256(plan.encode()).hexdigest()
        self.environment = environment()
        if group not in range(self.parts):
            raise ValueError("Unknown pytest group.")
        self.group = group
        self.outcomes: dict[str, list[str]] = defaultdict(list)
        self.collection_skips: list[str] = []
        self.selected: list[str] = []
        self.started: list[str] = []

    @pytest.hookimpl(trylast=True)
    def pytest_collection_modifyitems(
        self, config: pytest.Config, items: list[pytest.Item]
    ) -> None:
        nodes = [item.nodeid for item in items]
        whole = Manifest.measure(nodes).pack()
        modules = inventory(nodes)
        if self.parts == 1:
            groups = [nodes]
        else:
            bits = (
                current_bits(modules, self.parts)
                if self.current
                else int(str(self.plan["bits"]), 16)
            )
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
            "groups": [Manifest.measure(part).pack() for part in groups],
        }
        if self.plan and any(self.plan[k] != v for k, v in self.layout.items()):
            raise ValueError("Environment or partition differs from the serial run.")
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

    def finish(self, durations: Mapping[str, float]) -> None:
        executed = Manifest.measure(self.started).pack()
        if executed != Manifest.measure(self.selected).pack():
            raise ValueError("Executed tests differ from the selected manifest.")
        validate_outcomes(self.started, self.outcomes)
        actual = outcome_manifest(self.started, self.outcomes)
        skipped = Manifest.measure(self.collection_skips).pack()
        self.layout["collection_skips"] = skipped
        if self.plan:
            outcomes = self.plan["outcomes"]
            if not isinstance(outcomes, list) or outcomes[self.group] != actual:
                raise ValueError("Per-test outcomes differ from the serial run.")
            if skipped != self.plan["collection_skips"]:
                raise ValueError("Skipped collectors differ from the serial run.")
        elif not self.current:
            self._serial_reference(durations)
        receipt = json.dumps(
            {
                "mode": "push" if self.current else "trial" if self.plan else "serial",
                "group": self.group,
                "plan": self.plan_id,
                "inventory": self.layout,
                "coverage": executed,
                "outcome": actual,
            },
            separators=(",", ":"),
        )
        if len(receipt.encode()) > MAX_PLAN_BYTES:
            raise ValueError("Oversized pytest receipt.")
        print("GMI pytest receipt " + receipt)
        if output := os.environ.get("GITHUB_OUTPUT"):
            with Path(output).open("a", encoding="utf-8", newline="\n") as stream:
                stream.write(f"receipt{self.group}={receipt}\n")

    def _serial_reference(self, durations: Mapping[str, float]) -> None:
        facts = _serial_facts(
            self.sha,
            self.started,
            durations,
            self.outcomes,
            Manifest.measure(self.collection_skips).pack(),
        )
        reference = reference_id(facts)
        plans: dict[str, str] = {}
        for parts in TRIAL_GROUPS:
            if len(durations) >= parts:
                plan = measured_plan(
                    self.sha,
                    self.started,
                    durations,
                    self.outcomes,
                    self.collection_skips,
                    parts,
                    reference=reference,
                )
                plans[str(parts)] = hashlib.sha256(plan.encode()).hexdigest()
                print(f"GMI measured {parts}-group partition " + plan)
        index = {"facts": facts, "plans": plans}
        print("GMI serial comparison index " + json.dumps(index, sort_keys=True))
        # Keep timings outside Actions outputs. Publish only module-level metadata.
        rows = list(timing_rows(inventory(self.started), durations).items())
        for offset in range(0, len(rows), 20):
            record = {
                "reference": reference,
                "milliseconds": dict(rows[offset : offset + 20]),
            }
            print("GMI timing rows " + json.dumps(record, separators=(",", ":")))
