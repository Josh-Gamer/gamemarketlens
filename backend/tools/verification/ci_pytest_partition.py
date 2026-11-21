"""Partition the current pytest suite and verify both execution receipts."""

from __future__ import annotations

import hashlib
import json
import os
import re
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

import pytest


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
    if parts not in (2, 3) or group not in range(parts):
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


def current_bits(modules: Mapping[str, list[str]]) -> int:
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
    counts = {name: float(len(nodes)) for name, nodes in modules.items()}
    return balanced_bits(list(modules), counts, 2)


def measured_plan(
    sha: str,
    nodes: list[str],
    durations: Mapping[str, float],
    outcomes: Mapping[str, list[str]],
    collection_skips: Iterable[str],
    parts: int = 2,
) -> str:
    modules = inventory(nodes)
    if parts not in (2, 3) or len(modules) < parts or set(durations) != set(modules):
        raise ValueError("Missing per-module timing for serial comparison.")
    if any(value < 0 for value in durations.values()):
        raise ValueError("Invalid module timing.")
    bits = balanced_bits(list(modules), durations, parts)
    selections = [group_nodes(modules, bits, i, parts) for i in range(parts)]
    return json.dumps(
        {
            "sha": sha,
            "parts": parts,
            "suite": Manifest.measure(nodes).pack(),
            "modules": Manifest.measure(modules).pack(),
            "bits": format(bits, "x"),
            "groups": [Manifest.measure(part).pack() for part in selections],
            "outcomes": [outcome_manifest(part, outcomes) for part in selections],
            "collection_skips": Manifest.measure(collection_skips).pack(),
        },
        separators=(",", ":"),
    )


def read_plan(text: str, sha: str) -> dict[str, object]:
    if len(text) > 4096 or not re.fullmatch(r"[0-9a-f]{40}", sha):
        raise ValueError("Invalid trial input.")
    value = json.loads(text)
    if not isinstance(value, dict) or value.get("sha") != sha:
        raise ValueError("A measured plan must belong to this exact commit.")
    groups = value.get("groups")
    if (
        not isinstance(groups, list)
        or len(groups) not in (2, 3)
        or value.get("parts", 2) != len(groups)
    ):
        raise ValueError("Two or three matching group manifests are required.")
    expected = value.get("outcomes")
    skips = value.get("collection_skips")
    if not isinstance(expected, list) or len(expected) != len(groups):
        raise ValueError("Missing per-group outcomes.")
    if not isinstance(skips, str) or not re.fullmatch(r"[0-9]+:[0-9a-f]{64}", skips):
        raise ValueError("Invalid collection skips.")
    for item in (value.get("modules"), value.get("suite"), *groups, *expected):
        if not isinstance(item, str) or not re.fullmatch(
            r"[1-9][0-9]*:[0-9a-f]{64}", item
        ):
            raise ValueError("Invalid test manifest.")
    bits = value.get("bits")
    if not isinstance(bits, str) or not re.fullmatch(r"[0-9a-f]+", bits):
        raise ValueError("Invalid module bitmap.")
    combined = sum(int(s.partition(":")[0]) for s in groups)
    if combined != int(value["suite"].partition(":")[0]):
        raise ValueError("The group counts do not cover the serial suite.")
    return value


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
        parts = int(str(self.plan.get("parts", 2)))
        if group not in range(parts):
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
        if self.current:
            bits = current_bits(modules)
            groups = [group_nodes(modules, bits, i) for i in range(2)]
            combined = Manifest.measure(groups[0] + groups[1]).pack()
            if not all(groups) or combined != whole:
                raise ValueError("Current groups must cover every collected test once.")
            self.layout = {
                "sha": self.sha,
                "suite": whole,
                "groups": [Manifest.measure(part).pack() for part in groups],
            }
        elif not self.plan:
            self.selected = nodes
            return
        elif (
            whole != self.plan["suite"]
            or Manifest.measure(modules).pack() != self.plan["modules"]
        ):
            raise ValueError("The collected suite differs from the serial run.")
        else:
            bits = int(str(self.plan["bits"]), 16)
            parts = int(str(self.plan.get("parts", 2)))
            groups = [group_nodes(modules, bits, i, parts) for i in range(parts)]
            manifests = [Manifest.measure(part).pack() for part in groups]
            if manifests != self.plan["groups"]:
                raise ValueError("The partition differs from the serial reference.")
        self.selected = groups[self.group]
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
        if self.current:
            skipped = Manifest.measure(self.collection_skips).pack()
            self.layout["collection_skips"] = skipped
            whole = self.layout["suite"]
            print(f"GMI current group {self.group} executed {executed} of {whole}")
        elif not self.plan:
            plan = measured_plan(
                self.sha, self.started, durations, self.outcomes, self.collection_skips
            )
            print("GMI measured partition " + plan)
            if len(durations) >= 3:
                triple = measured_plan(
                    self.sha,
                    self.started,
                    durations,
                    self.outcomes,
                    self.collection_skips,
                    3,
                )
                print("GMI measured three-group partition " + triple)
        else:
            outcomes = self.plan["outcomes"]
            actual = outcome_manifest(self.started, self.outcomes)
            if not isinstance(outcomes, list) or outcomes[self.group] != actual:
                raise ValueError("Per-test outcomes differ from the serial run.")
            skipped = Manifest.measure(self.collection_skips).pack()
            if skipped != self.plan["collection_skips"]:
                raise ValueError("Skipped collectors differ from the serial run.")
            print(f"GMI group {self.group} executed {executed}")
        if output := os.environ.get("GITHUB_OUTPUT"):
            with Path(output).open("a", encoding="utf-8", newline="\n") as stream:
                output_name = f"coverage{self.group}" if self.group else "coverage"
                if self.current:
                    name = "inventory1" if self.group else "inventory"
                    receipt = json.dumps(self.layout, separators=(",", ":"))
                    stream.write(f"{name}={receipt}\n")
                stream.write(f"{output_name}={executed}\n")
