"""Check balanced assignment, disjoint manifests and the deploy gate for trial jobs."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from unittest.mock import Mock

import pytest

from tools.verification.ci_contract import verify_pytest_groups
from tools.verification.ci_pytest_partition import (
    Coverage,
    Manifest,
    group_nodes,
    inventory,
    measured_plan,
    read_plan,
)

SHA = "a" * 40
NODES = ["a.py::x", "a.py::y[0]", "b.py::x", "c.py::z", "d.py::skip"]
WEIGHTS = {"a.py": 8.0, "b.py": 5.0, "c.py": 3.0, "d.py": 1.0}
OUTCOMES = {
    node: ["setup:passed:False", "call:passed:False", "teardown:passed:False"]
    for node in NODES
}
OUTCOMES["d.py::skip"] = ["setup:skipped:False", "teardown:passed:False"]


def plan(parts: int = 2) -> str:
    return measured_plan(SHA, NODES, WEIGHTS, OUTCOMES, ["platform.py"], parts)


def test_longest_first_module_partition_is_disjoint_and_order_independent() -> None:
    reference = plan()
    assert (
        measured_plan(SHA, list(reversed(NODES)), WEIGHTS, OUTCOMES, ["platform.py"])
        == reference
    )
    data = json.loads(reference)
    modules = inventory(NODES)
    groups = [group_nodes(modules, int(data["bits"], 16), i) for i in (0, 1)]
    assert set(groups[0]).isdisjoint(groups[1])
    assert sorted(groups[0] + groups[1]) == sorted(NODES)
    assert (NODES[0] in groups[0]) == (NODES[1] in groups[0])
    loads = [sum(WEIGHTS[p] for p in inventory(group)) for group in groups]
    assert sorted(loads) == [8, 9]
    triple = json.loads(plan(3))
    parts = [group_nodes(modules, int(triple["bits"], 16), i, 3) for i in range(3)]
    assert sorted(node for group in parts for node in group) == sorted(NODES)
    assert sorted(sum(WEIGHTS[p] for p in inventory(group)) for group in parts) == [
        4,
        5,
        8,
    ]
    with pytest.raises(ValueError, match="Duplicated"):
        Manifest.measure(NODES + NODES[:1])
    with pytest.raises(ValueError, match="timing"):
        measured_plan(SHA, NODES, {}, OUTCOMES, [])


@pytest.mark.parametrize(
    "fault", ["none", "omitted", "duplicate", "reclassified", "collector"]
)
def test_executed_node_and_outcome_manifest(
    fault: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("GITHUB_OUTPUT", raising=False)
    for parts, group in ((2, 0), (2, 1), (3, 0), (3, 1), (3, 2)):
        cover = Coverage(SHA, plan(parts), group)
        items: list[Any] = [Mock(nodeid=node) for node in NODES]
        config = Mock()
        cover.pytest_collection_modifyitems(config, items)
        assert [item.nodeid for item in items] == cover.selected
        config.hook.pytest_deselected.assert_called_once()
        cover.collection_skips = ["platform.py"]
        for item in items:
            cover.pytest_runtest_logstart(item.nodeid)
            cover.outcomes[item.nodeid] = OUTCOMES[item.nodeid].copy()
        if fault == "none":
            cover.finish({})
            continue
        if fault == "omitted":
            cover.started.pop()
        elif fault == "duplicate":
            cover.started.append(cover.started[0])
        elif fault == "reclassified":
            cover.outcomes[cover.started[0]] = ["setup:skipped:False"]
        else:
            cover.collection_skips = []
        with pytest.raises(ValueError):
            cover.finish({})


@pytest.mark.parametrize("field", ["sha", "suite", "modules", "bits", "groups"])
def test_changed_serial_manifest_or_selection_fails(field: str) -> None:
    data = json.loads(plan())
    updates = {
        "sha": "b" * 40,
        "suite": Manifest.measure(NODES[:-1]).pack(),
        "modules": Manifest.measure(["foreign.py"]).pack(),
        "bits": "ffff",
        "groups": list(reversed(data["groups"])),
    }
    data[field] = updates[field]
    with pytest.raises(ValueError):
        observer = Coverage(SHA, json.dumps(data), 0)
        observer.pytest_collection_modifyitems(Mock(), [Mock(nodeid=n) for n in NODES])


def test_current_push_covers_added_tests_and_rejects_stale_receipts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    nodes = [*NODES, "a.py::new", "new.py::case"]
    jobs: dict[str, Any] = {}
    selected: list[str] = []
    for group, job in enumerate(("backend", "backend_peer")):
        output = tmp_path / job
        monkeypatch.setenv("GITHUB_OUTPUT", str(output))
        observer = Coverage(SHA, "", group, current=True)
        items = [Mock(nodeid=node) for node in reversed(nodes)]
        observer.pytest_collection_modifyitems(Mock(), list(items))
        selected.extend(observer.selected)
        for node in observer.selected:
            observer.pytest_runtest_logstart(node)
        observer.collection_skips = ["platform.py"]
        observer.finish({})
        lines = output.read_text(encoding="utf-8").splitlines()
        jobs[job] = {
            "result": "success",
            "outputs": dict(line.split("=", 1) for line in lines),
        }
    assert sorted(selected) == sorted(nodes)
    verify_pytest_groups(jobs, SHA, "", current=True)
    with pytest.raises(ValueError):
        verify_pytest_groups(jobs, "b" * 40, "", current=True)
    peer = jobs["backend_peer"]["outputs"]
    for key, value in (
        ("inventory1", ""),
        ("coverage1", jobs["backend"]["outputs"]["coverage"]),
    ):
        original = peer[key]
        peer[key] = value
        with pytest.raises(ValueError):
            verify_pytest_groups(jobs, SHA, "", current=True)
        peer[key] = original
    with pytest.raises(ValueError):
        Coverage(SHA, plan(), 0, current=True)


def test_final_requires_the_two_original_manifests() -> None:
    reference = plan(2)
    first, second = json.loads(reference)["groups"]
    jobs: dict[str, Any] = {
        "backend": {"result": "success", "outputs": {"coverage": first}},
        "backend_peer": {"result": "success", "outputs": {"coverage1": second}},
    }
    verify_pytest_groups(jobs, SHA, reference)
    with pytest.raises(ValueError):
        verify_pytest_groups(jobs, SHA, "")
    for peer in (
        {"result": "success", "outputs": {"coverage1": first}},
        {"result": "success", "outputs": {}},
        {"result": "failure", "outputs": {"coverage1": second}},
        {"result": "skipped"},
    ):
        jobs["backend_peer"] = peer
        with pytest.raises(ValueError):
            verify_pytest_groups(jobs, SHA, reference)
    reference = plan(3)
    first, second, third = json.loads(reference)["groups"]
    jobs["backend"]["outputs"]["coverage"] = first
    jobs["backend_peer"] = {
        "result": "success",
        "outputs": {"coverage1": second, "coverage2": third},
    }
    verify_pytest_groups(jobs, SHA, reference)
    for invalid in ("", second):
        jobs["backend_peer"]["outputs"]["coverage2"] = invalid
        with pytest.raises(ValueError):
            verify_pytest_groups(jobs, SHA, reference)
    verify_pytest_groups({"backend_peer": {"result": "skipped"}}, SHA, "")
    with pytest.raises(ValueError):
        read_plan("x" * 5000, SHA)
