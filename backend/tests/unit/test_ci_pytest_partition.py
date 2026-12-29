"""Check balanced assignment, disjoint manifests and the deploy gate for trial jobs."""

from __future__ import annotations

import hashlib
import json
import os
from copy import deepcopy
from pathlib import Path
from typing import Any
from unittest.mock import Mock

import pytest

from tools.verification.ci_contract import pytest_schedule
from tools.verification.ci_pytest_cases import (
    MAX_QUOTED_BYTES,
    MAX_RECEIPT_BYTES,
    fingerprint,
    phase_digest,
    require_transport,
)
from tools.verification.ci_pytest_partition import (
    CompleteCollection,
    Coverage,
    Manifest,
    group_nodes,
    inventory,
    measured_plan,
    module_weights,
)
from tools.verification.ci_pytest_plan import (
    COMPARISON_GROUPS,
    MAX_PLAN_BYTES,
    PUSH_GROUPS,
    TRIAL_GROUPS,
    comparison_summary,
    read_plan,
    reference_id,
    timing_snapshot,
    verify_comparison,
    verify_pytest_groups,
)

SHA = "a" * 40
NODES = ["a.py::x", "a.py::y[0]", "b.py::x", "c.py::z", "d.py::skip"]
WEIGHTS = {"a.py": 8.0, "b.py": 5.0, "c.py": 3.0, "d.py": 1.0}
OUTCOMES = {
    node: ["setup:passed:False", "call:passed:False", "teardown:passed:False"]
    for node in NODES
}
OUTCOMES["d.py::skip"] = ["setup:skipped:False", "teardown:passed:False"]


def _calls(run: Coverage, seconds: dict[str, float]) -> dict[str, float]:
    """Supply CallInfo events for the small whole-module receipt fixtures."""
    for name, nodes in inventory(run.started).items():
        for node in nodes:
            for row in run.outcomes[node]:
                phase = row.partition(":")[0]
                duration = seconds[name] / len(nodes) if phase == "setup" else 0.0
                run.pytest_runtest_makereport(
                    Mock(nodeid=node), Mock(when=phase, duration=duration)
                )
    return seconds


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
            cover.finish(_calls(cover, dict.fromkeys(inventory(cover.started), 0.1)))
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


@pytest.mark.parametrize("parts", (8, 2))
def test_current_push_covers_added_tests_and_rejects_stale_receipts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, parts: int
) -> None:
    import sys

    from tools.verification import ci_pytest_plan
    from tools.verification.ci_contract import main

    monkeypatch.setattr(ci_pytest_plan, "PUSH_GROUPS", parts)
    # This tiny CI1383 fixture has no panel modules. Test their required
    # inventory separately on the actual eight-group entry points below.
    monkeypatch.setattr("tools.verification.ci_pytest_partition._SPLITS", {})
    nodes = [*NODES, "a.py::new", *(f"new{i}.py::case" for i in range(8))]
    outputs: dict[str, str] = {}
    jobs = {"backend_peer": {"result": "success", "outputs": outputs}}
    selected: list[str] = []

    def run_group(group: int, collected: list[str], output: Path) -> str:
        monkeypatch.setenv("GITHUB_OUTPUT", str(output))
        observer = Coverage(SHA, "", group, current=True, push=True)
        items = [Mock(nodeid=node) for node in reversed(collected)]
        observer.pytest_collection_modifyitems(Mock(), list(items))
        if collected is nodes:
            selected.extend(observer.selected)
        for node in observer.selected:
            observer.pytest_runtest_logstart(node)
            observer.outcomes[node] = OUTCOMES.get(node, OUTCOMES["a.py::x"]).copy()
        observer.collection_skips = ["platform.py"]
        observer.finish(
            _calls(observer, dict.fromkeys(inventory(observer.started), 0.1))
        )
        key, text = output.read_text(encoding="utf-8").strip().split("=", 1)
        assert key == f"receipt{group}"
        return text

    for group in range(parts):
        outputs[f"receipt{group}"] = run_group(group, nodes, tmp_path / str(group))
    assert sorted(selected) == sorted(nodes)
    with pytest.raises(ValueError, match="independent collection"):
        verify_pytest_groups(jobs, SHA, "", current=True, push=True)
    full = _inventory(nodes, ["platform.py"], push=True)

    def verify(sha: str = SHA, collection: str = full) -> None:
        verify_pytest_groups(
            jobs, sha, "", current=True, push=True, collection=collection
        )

    verify()
    with pytest.raises(ValueError):
        verify("b" * 40)
    if parts != 2:
        with pytest.raises(ValueError):
            verify_pytest_groups(jobs, SHA, "", current=True, collection=full)
        with pytest.raises(ValueError):
            verify(collection=_inventory(nodes, ["platform.py"]))
    last = f"receipt{parts - 1}"
    original = outputs.pop(last)
    with pytest.raises(ValueError):
        verify()
    outputs[last] = outputs["receipt0"]
    with pytest.raises(ValueError):
        verify()
    outputs[last] = original
    for name in ("CI_PYTEST_INDEX", "CI_PYTEST_PARTITION", "CI_PYTEST_EXPECTED_GROUPS"):
        monkeypatch.delenv(name, raising=False)
    matrix = pytest_schedule(SHA, "push", "business")
    proof = {"proof": f"{SHA}:business:all:true"}
    schedule = dict(head=SHA, verified="true", mode="business", groups=matrix)
    needs = {
        **jobs,
        "preflight": {"result": "success", "outputs": schedule},
        "frontend": {"result": "success", "outputs": proof},
        "backend": {"result": "success", "outputs": {**proof, "collection": full}},
    }
    monkeypatch.setattr(sys, "argv", ["ci_contract", "verify-jobs"])
    monkeypatch.setenv("GITHUB_SHA", SHA)
    monkeypatch.setenv("GITHUB_EVENT_NAME", "push")
    monkeypatch.setenv("CI_NEEDS_JSON", json.dumps(needs))
    main()
    assert json.loads(matrix) == list(range(parts))
    schedule["groups"] = json.dumps(list(range(2 if parts == 8 else 8)))
    monkeypatch.setenv("CI_NEEDS_JSON", json.dumps(needs))
    with pytest.raises(ValueError, match="pytest matrix"):
        main()
    # CI 1383: group 1 ran exactly its assigned tests but saw a different
    # parameter ID in group 0. Counts and skipped collectors still matched.
    changed = [n + "[other]" if n == selected[0] else n for n in nodes]
    drift = run_group(1, changed, tmp_path / "drift")
    other = json.loads(drift)
    stale = json.loads(outputs["receipt1"])
    left, right = stale["inventory"], other["inventory"]
    assert left["collection_skips"] == right["collection_skips"]
    assert left["suite"].split(":")[0] == right["suite"].split(":")[0]
    assert left["groups"][0] != right["groups"][0]
    assert left["groups"][1:] == right["groups"][1:]
    assert stale["outcome"] == other["outcome"]
    stale["inventory"]["collection_skips"] = Manifest.measure([]).pack()
    for value in ("", outputs["receipt0"], json.dumps(stale), drift):
        outputs["receipt1"] = value
        with pytest.raises(ValueError):
            verify()
    with pytest.raises(ValueError):
        Coverage(SHA, plan(), 0, current=True)


def _trial_inputs() -> tuple[list[str], dict[str, float], dict[str, list[str]]]:
    nodes = [*NODES, *(f"extra{i}.py::test" for i in range(7))]
    timing = {name: float(i + 1) for i, name in enumerate(inventory(nodes))}
    outcomes = {node: OUTCOMES.get(node, OUTCOMES["a.py::x"]) for node in nodes}
    return nodes, timing, outcomes


def _inventory(
    nodes: list[str],
    skips: list[str],
    *,
    push: bool = False,
    setup: tuple[str, ...] = ("d.py::skip",),
) -> str:
    from tools.verification.ci_pytest_cases import results

    complete = CompleteCollection()
    complete.items = list(reversed(nodes))
    complete.retained = nodes.copy()
    complete.skips = skips
    run = os.environ.get("GITHUB_RUN_ID", "local")
    row = complete.record(SHA, run, push=push)
    row["expected_outcomes"] = results(
        {
            i: OUTCOMES["d.py::skip" if node in setup else "a.py::x"]
            for i, node in enumerate(sorted(nodes))
        }
    )
    return json.dumps(row)


def _independent(run: str) -> str:
    assert run == os.environ["GITHUB_RUN_ID"]
    return _inventory(_trial_inputs()[0], ["skip.py"])


def _execute_groups(
    parts: int, text: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> dict[str, str]:
    nodes, _, outcomes = _trial_inputs()
    monkeypatch.setenv("CI_PYTEST_PARTITION", text)
    monkeypatch.setenv("CI_PYTEST_EXPECTED_GROUPS", str(parts))
    matrix = pytest_schedule(SHA, "workflow_dispatch", "business")
    assert json.loads(matrix) == list(range(parts))
    with pytest.raises(ValueError):
        pytest_schedule(SHA, "push", "business")
    outputs: dict[str, str] = {}
    executed: list[str] = []
    for index in json.loads(matrix):
        output = tmp_path / f"{parts}-{index}"
        monkeypatch.setenv("GITHUB_OUTPUT", str(output))
        run = Coverage(SHA, text, index)
        items: list[Any] = [Mock(nodeid=n) for n in reversed(nodes)]
        run.pytest_collection_modifyitems(Mock(), items)
        run.collection_skips.append("skip.py")
        for item in items:
            run.pytest_runtest_logstart(item.nodeid)
            run.outcomes[item.nodeid] = outcomes[item.nodeid].copy()
            executed.append(item.nodeid)
        run.finish(_calls(run, dict.fromkeys(inventory(run.started), 0.1)))
        key, value = output.read_text(encoding="utf-8").strip().split("=", 1)
        assert key == f"receipt{index}" and len(value.encode()) <= MAX_PLAN_BYTES
        outputs[key] = value
    assert sorted(executed) == sorted(nodes)
    return outputs


@pytest.mark.parametrize("parts", [2, 3, 4, 6, 8])
def test_final_requires_exact_serial_outcomes_for_every_group(
    parts: int,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    lines = _serial_log(monkeypatch, capsys)
    prefix = f"GMI measured {parts}-group partition "
    (text,) = [s.removeprefix(prefix) for s in lines if s.startswith(prefix)]
    outputs = _execute_groups(parts, text, tmp_path, monkeypatch)
    peer: dict[str, Any] = {"result": "success", "outputs": outputs}
    jobs = {"backend_peer": peer}
    full = _independent("101")
    verify_pytest_groups(jobs, SHA, text, collection=full)
    for status in ("failure", "cancelled", "skipped", None):
        peer["result"] = status
        with pytest.raises(ValueError):
            verify_pytest_groups(jobs, SHA, text, collection=full)
    peer["result"] = "success"
    last = f"receipt{parts - 1}"
    original = outputs.pop(last)
    with pytest.raises(ValueError):
        verify_pytest_groups(jobs, SHA, text, collection=full)
    receipt = json.loads(original)
    bad = Manifest.measure(["wrong"]).pack()
    for update in (
        {"coverage": bad},
        {"outcome": bad},
        {"mode": "push"},
        {"group": 0},
        {"plan": "f" * 64},
        {"inventory": {**receipt["inventory"], "environment": "f" * 64}},
    ):
        outputs[last] = json.dumps({**receipt, **update})
        with pytest.raises(ValueError):
            verify_pytest_groups(jobs, SHA, text, collection=full)
    for invalid in ("", outputs["receipt0"]):
        outputs[last] = invalid
        with pytest.raises(ValueError):
            verify_pytest_groups(jobs, SHA, text, collection=full)
    outputs[last] = original
    # An extra receipt cannot stand in for a complete matrix.
    outputs[f"receipt{parts}"] = original
    with pytest.raises(ValueError):
        verify_pytest_groups(jobs, SHA, text, collection=full)


def test_serial_and_documentation_are_distinct(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert TRIAL_GROUPS == (2, 3, 4, 6, 8)
    monkeypatch.delenv("CI_PYTEST_PARTITION", raising=False)
    monkeypatch.delenv("CI_PYTEST_INDEX", raising=False)
    monkeypatch.setenv("CI_PYTEST_EXPECTED_GROUPS", "8")
    with pytest.raises(ValueError, match="Expected pytest groups"):
        pytest_schedule(SHA, "workflow_dispatch", "business")
    monkeypatch.setenv("CI_PYTEST_EXPECTED_GROUPS", "serial")
    assert pytest_schedule(SHA, "workflow_dispatch", "business") == "[0]"
    monkeypatch.delenv("CI_PYTEST_EXPECTED_GROUPS")
    assert pytest_schedule(SHA, "push", "docs") == "[]"
    matrix = json.loads(pytest_schedule(SHA, "push", "business"))
    assert matrix == list(range(PUSH_GROUPS))
    docs = {"backend_peer": {"result": "skipped"}}
    verify_pytest_groups(docs, SHA, "", docs=True)
    with pytest.raises(ValueError):
        verify_pytest_groups(docs, SHA, "")
    output = tmp_path / "serial"
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    run = Coverage(SHA, "", 0)
    nodes = [f"module{i}.py::test" for i in range(8)]
    run.pytest_collection_modifyitems(Mock(), [Mock(nodeid=n) for n in nodes])
    for node in nodes:
        run.pytest_runtest_logstart(node)
        run.outcomes[node] = OUTCOMES["a.py::x"].copy()
    timing = dict.fromkeys(inventory(nodes), 0.25)
    run.finish(_calls(run, timing))
    key, value = output.read_text(encoding="utf-8").strip().split("=", 1)
    jobs = {"backend_peer": {"result": "success", "outputs": {key: value}}}
    verify_pytest_groups(jobs, SHA, "", collection=_inventory(nodes, []))
    with pytest.raises(ValueError):
        verify_pytest_groups(jobs, SHA, "", docs=True)
    lines = capsys.readouterr().out.splitlines()
    for count in TRIAL_GROUPS:
        prefix = f"GMI measured {count}-group partition "
        (line,) = [line for line in lines if line.startswith(prefix)]
        text = line.removeprefix(prefix)
        assert read_plan(text, SHA)["parts"] == count
    assert sum(line.startswith("GMI timing rows ") for line in lines) == 1


def _actions_run(run: str, parts: int) -> dict[str, Any]:
    def job(name: str, start: int, end: int) -> dict[str, object]:
        return {
            "name": name,
            "labels": ["ubuntu-24.04"],
            "run": run,
            "attempt": "1",
            "sha": SHA,
            "start_s": start,
            "end_s": end,
            "conclusion": "success",
        }

    jobs = {
        "preflight": {**job("Verify predecessor CI", 101, 103), "queue_s": 1},
        "backend": job("Backend offline checks", 104, 109),
        "frontend": job("Frontend and extension checks", 104, 109),
        **{
            f"group{i}": job(f"Backend pytest group {i + 1}", 104, 110 + i)
            for i in range(parts)
        },
        "verify": job("Required offline checks", 118, 120),
    }
    for i, row in enumerate(jobs.values()):
        row["id"] = 100 * int(run) + i
    return {
        "sha": SHA,
        "attempt": "1",
        "conclusion": "success",
        "branch": "main",
        "repository": "Josh-Gamer/gamemarketlens",
        "workflow": ".github/workflows/ci.yml",
        "event": "workflow_dispatch",
        "runner": "ubuntu-24.04",
        "created_s": 100,
        "jobs": jobs,
    }


def _serial_log(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> list[str]:
    monkeypatch.delenv("GITHUB_OUTPUT", raising=False)
    monkeypatch.setenv("GITHUB_RUN_ID", "100")
    monkeypatch.setenv("GITHUB_RUN_ATTEMPT", "1")
    nodes, timing, outcomes = _trial_inputs()
    serial = Coverage(SHA, "", 0)
    serial.pytest_collection_modifyitems(Mock(), [Mock(nodeid=n) for n in nodes])
    serial.collection_skips.append("skip.py")
    for node in nodes:
        serial.pytest_runtest_logstart(node)
        serial.outcomes[node] = outcomes[node].copy()
    serial.finish(_calls(serial, timing))
    lines = capsys.readouterr().out.splitlines()
    prefix = "GMI pytest receipt "
    (receipt,) = [s.removeprefix(prefix) for s in lines if s.startswith(prefix)]
    peer = {"result": "success", "outputs": {"receipt0": receipt}}
    independent = _independent("100")
    lines.append("GMI independent collection " + independent)
    verify_pytest_groups({"backend_peer": peer}, SHA, "", collection=independent)
    lines.extend(capsys.readouterr().out.splitlines())
    monkeypatch.setenv("GITHUB_RUN_ID", "101")
    prefix = "GMI serial comparison index "
    (index,) = [s.removeprefix(prefix) for s in lines if s.startswith(prefix)]
    monkeypatch.setenv("CI_PYTEST_INDEX", index)
    return lines


def test_requested_groups_bind_plan_matrix_and_final_receipts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from tools.verification import ci_contract

    lines = _serial_log(monkeypatch, capsys)
    prefix = "GMI measured 2-group partition "
    (text,) = [s.removeprefix(prefix) for s in lines if s.startswith(prefix)]
    outputs = _execute_groups(2, text, tmp_path, monkeypatch)
    schedule = {
        "head": SHA,
        "verified": "false",
        "mode": "business",
        "groups": "[0, 1]",
    }
    proof = {"proof": f"{SHA}:business:all:true"}
    good = {"result": "success", "outputs": proof}
    needs = {
        "preflight": {"result": "success", "outputs": schedule},
        "backend": {
            "result": "success",
            "outputs": {
                **proof,
                "collection": _independent("101"),
            },
        },
        "frontend": good,
        "backend_peer": {"result": "success", "outputs": outputs},
    }
    monkeypatch.setattr("sys.argv", ["ci_contract", "verify-jobs"])
    monkeypatch.setenv("GITHUB_SHA", SHA)
    monkeypatch.setenv("GITHUB_EVENT_NAME", "workflow_dispatch")
    monkeypatch.setenv("CI_NEEDS_JSON", json.dumps(needs))
    ci_contract.main()
    with monkeypatch.context() as patch:
        patch.setenv("GITHUB_RUN_ID", "100")
        with pytest.raises(ValueError, match="reference index"):
            pytest_schedule(SHA, "workflow_dispatch", "business")
        with pytest.raises(ValueError, match="reference index"):
            ci_contract.main()
    for wrong in ("8", "serial", "", "02"):
        monkeypatch.setenv("CI_PYTEST_EXPECTED_GROUPS", wrong)
        with pytest.raises(ValueError, match="Expected pytest groups"):
            pytest_schedule(SHA, "workflow_dispatch", "business")
        with pytest.raises(ValueError, match="Expected pytest groups"):
            ci_contract.main()
    monkeypatch.setenv("CI_PYTEST_EXPECTED_GROUPS", "2")
    with monkeypatch.context() as patch:
        patch.setattr(ci_contract, "indices", Mock(return_value=[0]))
        with pytest.raises(ValueError, match="pytest matrix"):
            pytest_schedule(SHA, "workflow_dispatch", "business")
    schedule["groups"] = "[0]"
    monkeypatch.setenv("CI_NEEDS_JSON", json.dumps(needs))
    with pytest.raises(ValueError, match="pytest matrix"):
        ci_contract.main()
    schedule["groups"] = "[0, 1]"
    outputs.pop("receipt1")
    monkeypatch.setenv("CI_NEEDS_JSON", json.dumps(needs))
    with pytest.raises(ValueError, match="pytest receipt"):
        ci_contract.main()


def _reject_invalid_index(monkeypatch: pytest.MonkeyPatch, text: str) -> None:
    """Change one reference fact with all manual input digests consistent."""
    original_index = os.environ["CI_PYTEST_INDEX"]
    monkeypatch.setenv("CI_PYTEST_EXPECTED_GROUPS", "8")
    monkeypatch.setenv("CI_PYTEST_PARTITION", text)
    assert json.loads(pytest_schedule(SHA, "workflow_dispatch", "business")) == list(
        range(8)
    )
    for key, value, reason in (
        ("modules", Manifest.measure(inventory(NODES)).pack(), "reference index"),
        ("scope", "business:none:true", "reference scope"),
    ):
        index = json.loads(original_index)
        index["facts"][key] = value
        candidate = {**json.loads(text), "reference": reference_id(index["facts"])}
        raw = json.dumps(candidate, separators=(",", ":"))
        index["plans"]["8"] = hashlib.sha256(raw.encode()).hexdigest()
        with monkeypatch.context() as patch:
            patch.setenv("CI_PYTEST_INDEX", json.dumps(index))
            patch.setenv("CI_PYTEST_PARTITION", raw)
            with pytest.raises(ValueError, match=reason):
                pytest_schedule(SHA, "workflow_dispatch", "business")


def test_schedule_requires_exact_plan_from_separate_serial_record(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    lines = _serial_log(monkeypatch, capsys)
    prefix = "GMI measured 8-group partition "
    (text,) = [s.removeprefix(prefix) for s in lines if s.startswith(prefix)]
    changed = {**json.loads(text), "reference": "f" * 64}
    _reject_invalid_index(monkeypatch, text)
    for wrong in ("", text + " ", json.dumps(changed)):
        monkeypatch.setenv("CI_PYTEST_PARTITION", wrong)
        with pytest.raises(ValueError, match="reference index"):
            pytest_schedule(SHA, "workflow_dispatch", "business")
    monkeypatch.setenv("CI_PYTEST_PARTITION", text)
    monkeypatch.delenv("CI_PYTEST_INDEX")
    with pytest.raises(ValueError, match="reference index"):
        pytest_schedule(SHA, "workflow_dispatch", "business")


def _reject_rebound_evidence(data: dict[str, Any], trial_run: str) -> None:
    """Even internally consistent trial logs cannot redefine the baseline."""
    from tools.verification.ci_pytest_cases import PASS, assign, positions, results

    reference = data["baseline"] if "baseline" in data else data["serial"]
    base = reference["facts"]["run"]
    for key in (base, trial_run):
        damaged = deepcopy(data)
        del damaged["runs"][key]["pytest"]
        with pytest.raises(ValueError, match="hosted pytest evidence"):
            comparison_summary(damaged)
        damaged = deepcopy(data)
        damaged["runs"][key]["pytest"]["receipts"].pop()
        with pytest.raises(ValueError, match="archived"):
            comparison_summary(damaged)

    def rebound(field: str, changed: object) -> None:
        damaged = deepcopy(data)
        log = damaged["runs"][trial_run]["pytest"]
        binding = next(t for t in damaged["trials"] if t["run"] == trial_run)
        log["collection"][field] = changed
        for receipt in log["receipts"]:
            if field in receipt["inventory"]:
                receipt["inventory"][field] = changed
        binding["collection"] = fingerprint(log["collection"])
        binding["receipts"] = fingerprint(log["receipts"])
        with pytest.raises(ValueError, match="independent baseline"):
            comparison_summary(damaged)

    for field, value in (
        ("environment", "f" * 64),
        ("suite", Manifest.measure(NODES).pack()),
        ("collection_skips", Manifest.measure(["different"]).pack()),
        ("modules", Manifest.measure(inventory(NODES)).pack()),
        ("timing_order", "d" * 64),
        ("default_bits", "0"),
        ("default_groups", []),
    ):
        rebound(field, value)

    damaged = deepcopy(data)
    log = damaged["runs"][trial_run]["pytest"]
    binding = next(t for t in damaged["trials"] if t["run"] == trial_run)
    peer = next(r for r in log["receipts"] if r["cases"]["exceptions"])
    cases = peer["cases"]
    sizes = log["collection"]["sizes"]
    groups = assign(sizes, int(cases["assigned"], 16), binding["parts"])
    spans = positions(sizes)
    indices = [i for m in groups[peer["group"]] for i in spans[m]]
    (skipped,) = cases["exceptions"]
    other = next(i for i in indices if str(i) != skipped)
    cases["exceptions"][str(other)] = cases["exceptions"].pop(skipped)
    reports = {i: cases["exceptions"].get(str(i), PASS) for i in indices}
    cases["results"] = peer["outcome"] = results(reports)
    binding["receipts"] = fingerprint(log["receipts"])
    with pytest.raises(ValueError, match="selection or results"):
        comparison_summary(damaged)

    for field, value in (("mode", "serial"), ("plan", "a" * 64), ("assigned", "0")):
        damaged = deepcopy(data)
        log = damaged["runs"][trial_run]["pytest"]
        binding = next(t for t in damaged["trials"] if t["run"] == trial_run)
        first = log["receipts"][0]
        row = first["cases"] if field == "assigned" else first
        assert row[field] != value
        row[field] = value
        binding["receipts"] = fingerprint(log["receipts"])
        with pytest.raises(ValueError, match="selection or results|case evidence"):
            comparison_summary(damaged)

    damaged = deepcopy(data)
    altered = damaged["baseline"] if "baseline" in damaged else damaged["serial"]
    binding = next(t for t in damaged["trials"] if t["run"] == trial_run)
    altered["plans"][str(binding["parts"])] = binding["plan"] = "a" * 64
    with pytest.raises(ValueError, match="baseline timings"):
        comparison_summary(damaged)


def test_comparison_requires_one_serial_run_for_all_schedules(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from tools.verification import ci_pytest_partition as partition

    lines = _serial_log(monkeypatch, capsys)
    nodes, timing, outcomes = _trial_inputs()

    def record(prefix: str) -> str:
        (value,) = [s.removeprefix(prefix) for s in lines if s.startswith(prefix)]
        return value

    index = record("GMI serial comparison index ")
    archive = {
        "100": {
            "collection": json.loads(record("GMI independent collection ")),
            "receipts": [json.loads(record("GMI pytest receipt "))],
        }
    }
    assert COMPARISON_GROUPS == (2, 4, 6, 8)
    trials: list[str] = []
    for parts in COMPARISON_GROUPS:
        text = record(f"GMI measured {parts}-group partition ")
        monkeypatch.setenv("GITHUB_RUN_ID", str(100 + parts))
        outputs = _execute_groups(parts, text, tmp_path, monkeypatch)
        jobs = {"backend_peer": {"result": "success", "outputs": outputs}}
        independent = _independent(str(100 + parts))
        archive[str(100 + parts)] = {
            "collection": json.loads(independent),
            "receipts": [json.loads(v) for v in outputs.values()],
        }
        verify_pytest_groups(jobs, SHA, text, collection=independent)
        prefix = "GMI verified pytest trial "
        printed = capsys.readouterr().out.splitlines()
        (trial,) = [s.removeprefix(prefix) for s in printed if s.startswith(prefix)]
        trials.append(trial)
    expected = verify_comparison(SHA, index, trials[::-1])
    runs = {key: _actions_run(key, parts) for key, (_, parts) in expected.items()}
    for key, entry in archive.items():
        runs[key]["pytest"] = entry
    chunk = json.loads(record("GMI timing rows "))
    data: dict[str, Any] = {
        "sha": SHA,
        "serial": json.loads(index),
        "trials": [json.loads(text) for text in trials],
        "timings": [chunk],
        "runs": runs,
    }
    report = comparison_summary(data)
    _reject_rebound_evidence(data, "102")
    metrics = report["metrics"]
    assert isinstance(metrics, dict)
    eight = metrics["8"]
    assert len(eight["module_phases"]) == 8
    assert sum(g["observed_ms"] for g in eight["module_phases"]) == 1100
    assert sum(g["reassigned_baseline_ms"] for g in eight["module_phases"]) == 66000
    assert eight["trigger_to_green_s"] == 20
    assert eight["first_start_to_green_s"] == 19
    assert eight["job_total_s"] == 90
    assert eight["runner_usage_s"] is None
    assert eight["slowest_group_s"] == 13 and eight["spread_s"] == 7
    assert eight["ready_to_start_s"]["verify"] == 1
    assert eight["reported_queue_s"]["preflight"] == 1
    assert eight["reported_queue_s"]["verify"] is None
    monkeypatch.setattr(partition, "__file__", str(tmp_path / "partition.py"))
    target = tmp_path / "ci_pytest_timings.json"
    target.write_text(json.dumps(report["snapshot"]), encoding="utf-8")
    for parts in COMPARISON_GROUPS:
        saved = json.loads(record(f"GMI measured {parts}-group partition "))
        assert partition.current_bits(inventory(nodes), parts) == int(saved["bits"], 16)
    variants: tuple[dict[str, object], ...] = (
        {"attempt": "2"},
        {"sha": "b" * 40},
        {"conclusion": "failure"},
        {"runner": "other"},
        {"repository": "different/project"},
        {"workflow": ".github/workflows/other.yml"},
        {"jobs": {}},
        {"created_s": 105},
    )
    for patch in variants:
        wrong = {**runs, "108": {**runs["108"], **patch}}
        with pytest.raises(ValueError):
            comparison_summary({**data, "runs": wrong})
    # Do not mix retained successful legs of an earlier attempt with rerun jobs.
    measured = runs["108"]["jobs"]
    current, sibling = measured["group0"], measured["group1"]
    for first, second in ((sibling, sibling), (sibling, current)):
        measured["group0"], measured["group1"] = first, second
        with pytest.raises(ValueError, match="job binding"):
            comparison_summary(data)
    measured["group0"], measured["group1"] = current, sibling
    for field, value in (
        ("attempt", "2"),
        ("run", "104"),
        ("sha", "b" * 40),
        ("name", sibling["name"]),
        ("id", sibling["id"]),
        ("id", True),
        ("labels", ["self-hosted"]),
    ):
        original = current[field]
        current[field] = value
        with pytest.raises(ValueError, match="job binding"):
            comparison_summary(data)
        current[field] = original
    retry = [{**row, "attempt": "2"} for row in data["trials"]]
    reruns = {k: {**v, "attempt": "2"} if k != "100" else v for k, v in runs.items()}
    with pytest.raises(ValueError, match="attempt"):
        comparison_summary({**data, "trials": retry, "runs": reruns})
    for chunks in ([], [chunk, chunk], [{**chunk, "milliseconds": {}}]):
        with pytest.raises(ValueError):
            comparison_summary({**data, "timings": chunks})
    for bad in (trials[:-1], trials + trials[:1], trials[:-1] + trials[:1]):
        with pytest.raises(ValueError):
            verify_comparison(SHA, index, bad)
    with pytest.raises(ValueError):
        verify_comparison("b" * 40, index, trials)
    other = measured_plan(SHA, nodes, timing, outcomes, ["skip.py"])
    changed = json.loads(trials[0])
    changed["reference"] = json.loads(other)["reference"]
    with pytest.raises(ValueError, match="mismatched"):
        verify_comparison(SHA, index, [json.dumps(changed), *trials[1:]])
    for field in ("attempt", "timings", "outcomes", "environment", "collection_skips"):
        altered = json.loads(index)
        altered["facts"][field] = "2"
        with pytest.raises(ValueError):
            verify_comparison(SHA, json.dumps(altered), trials)
    altered = json.loads(index)
    # Wrong plan for the same reference is still ineligible.
    altered["plans"]["2"] = altered["plans"]["4"]
    with pytest.raises(ValueError, match="mismatched"):
        verify_comparison(SHA, json.dumps(altered), trials)


def test_invalid_bitmap_timing_environment_and_transport_limits() -> None:
    nodes = [f"module{i}.py::test" for i in range(1600)]
    timing = dict.fromkeys(inventory(nodes), 0.125)
    outcomes = dict.fromkeys(nodes, OUTCOMES["a.py::x"])
    text = measured_plan(SHA, nodes, timing, outcomes, [], 8)
    assert len(text.encode()) <= MAX_PLAN_BYTES
    with pytest.raises(ValueError):
        read_plan("x" * (MAX_PLAN_BYTES + 1), SHA)
    six = json.loads(measured_plan(SHA, nodes, timing, outcomes, [], 6))
    for update in ({"bits": "7"}, {"parts": 5}, {"parts": 6.0}):
        with pytest.raises(ValueError):
            read_plan(json.dumps({**six, **update}), SHA)
    wrong = json.dumps({**json.loads(plan()), "environment": "0" * 64})
    with pytest.raises(ValueError, match="Environment"):
        observer = Coverage(SHA, wrong, 0)
        observer.pytest_collection_modifyitems(Mock(), [Mock(nodeid=n) for n in NODES])
    for bad in (-1.0, float("nan"), float("inf")):
        with pytest.raises(ValueError):
            measured_plan(SHA, NODES, {**WEIGHTS, "a.py": bad}, OUTCOMES, [])


def test_historical_module_rates_scale_and_unknown_names_have_stable_weights() -> None:
    history = {"a.py": (4, 100), "renamed.py": (2, 10)}
    modules = inventory(NODES)
    weights = module_weights(modules, history)
    assert weights == {"a.py": 50.0, "b.py": 15.0, "c.py": 15.0, "d.py": 15.0}
    assert module_weights(modules, dict(reversed(history.items()))) == weights
    assert module_weights(modules, {})["a.py"] == 2.0


def test_damaged_execution_cannot_issue_any_receipt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = tmp_path / "forbidden"
    monkeypatch.setenv("GITHUB_OUTPUT", str(target))
    nodes = [f"a{i}.py::test" for i in range(8)]
    original = OUTCOMES["a.py::x"]
    for bad in ([], original[:1], original * 2, list(reversed(original))):
        run = Coverage(SHA, "", 0, current=True)
        run.pytest_collection_modifyitems(Mock(), [Mock(nodeid=n) for n in nodes])
        for node in run.selected:
            run.pytest_runtest_logstart(node)
            run.outcomes[node] = original.copy()
        run.outcomes[run.selected[0]] = bad
        # All of these invalid reports must stop before writing the output.
        with pytest.raises(ValueError, match="pytest phases"):
            run.finish({})
        assert not target.exists()


def test_reviewed_history_adapts_to_new_and_renamed_modules(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from tools.verification import ci_pytest_partition as partition

    monkeypatch.setattr(partition, "__file__", str(tmp_path / "partition.py"))
    target = tmp_path / "ci_pytest_timings.json"
    modules = inventory(NODES)
    cold = partition.current_bits(modules, 2)
    history = {"a.py": [2, 2], "b.py": [1, 1000], "old.py": [2, 2]}
    record: dict[str, object] = {"sha": SHA, "milliseconds": history}
    record["timings"] = reference_id(record)
    target.write_text(json.dumps(record), encoding="utf-8")
    warm = partition.current_bits(modules, 2)
    assert warm != cold
    assert warm == partition.current_bits(inventory(NODES[::-1]), 2)
    assert group_nodes(modules, warm, 0) == ["b.py::x"]
    extended = inventory([*NODES, "a.py::added"])
    partition.current_bits(extended, 2, describe=True)
    line = capsys.readouterr().out.strip()
    assert json.loads(line.removeprefix("GMI automatic pytest weights ")) == {
        "parts": 2,
        "exact": 1,
        "scaled": 1,
        "fallback": 2,
        "estimated_ms": [1000, 5],
    }
    for bad in ([0, 2], [True, 50], [-10, 40], [1, 0], [1]):
        history["b.py"] = bad
        target.write_text(json.dumps(record), encoding="utf-8")
        with pytest.raises(ValueError, match="historical module"):
            partition.current_bits(modules, 2)


def test_equal_skip_count_at_different_nodes_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("GITHUB_OUTPUT", raising=False)
    reference = plan()
    bits = int(json.loads(reference)["bits"], 16)
    group = next(
        i for i in range(2) if "d.py::skip" in group_nodes(inventory(NODES), bits, i)
    )
    run = Coverage(SHA, reference, group)
    run.pytest_collection_modifyitems(Mock(), [Mock(nodeid=n) for n in NODES])
    run.collection_skips.append("platform.py")
    for node in run.selected:
        run.pytest_runtest_logstart(node)
        run.outcomes[node] = OUTCOMES[node].copy()
    other = next(n for n in run.selected if n != "d.py::skip")
    run.outcomes[other], run.outcomes["d.py::skip"] = (
        run.outcomes["d.py::skip"],
        run.outcomes[other],
    )
    with pytest.raises(ValueError, match="Per-test"):
        run.finish({})


def _parallel_log(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> tuple[dict[str, str], str, list[str]]:
    nodes, timings, reports = _trial_inputs()
    monkeypatch.setenv("GITHUB_RUN_ID", "200")
    monkeypatch.setenv("GITHUB_RUN_ATTEMPT", "1")
    monkeypatch.setenv("CI_PYTEST_EXPECTED_GROUPS", "2")
    monkeypatch.setenv("CI_PYTEST_PARTITION", "")
    monkeypatch.setenv("CI_PYTEST_INDEX", "")
    assert pytest_schedule(SHA, "workflow_dispatch", "business") == "[0, 1]"
    outputs: dict[str, str] = {}
    for index in range(2):
        output = tmp_path / f"reference-{index}"
        monkeypatch.setenv("GITHUB_OUTPUT", str(output))
        run = Coverage(SHA, "", index, current=True)
        run.pytest_collection_modifyitems(Mock(), [Mock(nodeid=n) for n in nodes])
        run.collection_skips.append("skip.py")
        for node in run.selected:
            run.pytest_runtest_logstart(node)
            run.outcomes[node] = reports[node].copy()
        run.finish(_calls(run, {key: timings[key] for key in inventory(run.started)}))
        name, payload = output.read_text(encoding="utf-8").strip().split("=", 1)
        outputs[name] = payload
    jobs = {"backend_peer": {"result": "success", "outputs": outputs}}
    independent = _independent("200")
    verify_pytest_groups(jobs, SHA, "", current=True, collection=independent)
    return outputs, independent, capsys.readouterr().out.splitlines()


def test_timings_rebuilt_before_writing_either_copy(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "report"
    monkeypatch.setenv("GITHUB_OUTPUT", str(path))
    observer = Coverage(SHA, "", 0)
    nodes = ["b.py::b", "a.py::a"]
    observer.pytest_collection_modifyitems(Mock(), [Mock(nodeid=n) for n in nodes])
    for node in nodes:
        observer.pytest_runtest_logstart(node)
        observer.outcomes[node] = OUTCOMES["a.py::x"].copy()
    real = _calls(observer, {"a.py": 0.239, "b.py": 0.109})
    original = observer.calls.copy()
    with pytest.raises(ValueError, match="Reported timings differ"):
        observer.finish({"a.py": 0.109, "b.py": 0.239})
    for broken in (original[1:], original + original[:1]):
        observer.calls = broken
        with pytest.raises(ValueError, match="differ from reported phases"):
            observer.finish(real)
    for bad in (-0.01, float("nan"), float("inf")):
        observer.calls = [(nodes[0], "setup", bad), *original[1:]]
        with pytest.raises(ValueError, match="Invalid pytest phase duration"):
            observer.finish(real)
    assert not path.exists() and "GMI timing rows" not in capsys.readouterr().out
    observer.calls = original
    observer.finish(real)
    stored = json.loads(path.read_text(encoding="utf-8").split("=", 1)[1])
    assert stored["cases"]["ms"] == [239, 109]
    assert len(stored["phase_digest"]) == 64


def test_group_phase_digest_rejects_shifted_times_and_bindings(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    from tools.verification.ci_pytest_cases import assign

    outputs, independent, _ = _parallel_log(monkeypatch, capsys, tmp_path)
    full = json.loads(independent)
    key = "receipt0"
    group = json.loads(outputs[key])
    slots = assign(full["sizes"], int(group["cases"]["assigned"], 16), 2)[0]
    rows = [
        (i, full["sizes"][i], ms)
        for i, ms in zip(slots, group["cases"]["ms"], strict=True)
    ]
    left, right = [j for j, (_, size, _) in enumerate(rows) if size == 1][:2]
    assert rows[left][2] != rows[right][2]

    def reject(change: dict[str, Any]) -> None:
        replacement = {**outputs, key: json.dumps(change)}
        jobs = {"backend_peer": {"result": "success", "outputs": replacement}}
        with pytest.raises(ValueError, match="inconsistent pytest phase timing"):
            verify_pytest_groups(jobs, SHA, "", current=True, collection=independent)

    missing = deepcopy(group)
    del missing["phase_digest"]
    reject(missing)
    shifted = deepcopy(group)
    ms = shifted["cases"]["ms"]
    ms[left], ms[right] = ms[right], ms[left]
    reject(shifted)
    binding: dict[str, Any] = {
        "inventory": group["inventory"],
        "order": full["timing_order"],
        "run": "200",
        "group": 0,
        "plan": group["plan"],
        "rows": rows,
    }
    assert phase_digest(**binding) == group["phase_digest"]
    for patch in (
        {"inventory": {**group["inventory"], "sha": "b" * 40}},
        {"inventory": {**group["inventory"], "environment": "e" * 64}},
        {"order": "f" * 64},
        {"run": "201"},
        {"group": 1},
        {"plan": "b" * 64},
        {"rows": rows[::-1]},
    ):
        reject({**group, "phase_digest": phase_digest(**{**binding, **patch})})


def test_push_baseline_binds_all_comparisons_without_a_serial_run(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    outputs, independent, lines = _parallel_log(monkeypatch, capsys, tmp_path)

    def records(prefix: str) -> list[str]:
        return [s.removeprefix(prefix) for s in lines if s.startswith(prefix)]

    assert all("d.py::skip" not in line and "extra0.py" not in line for line in lines)
    (index,) = records("GMI paired comparison index ")
    monkeypatch.setenv("CI_PYTEST_INDEX", index)
    archive = {
        "200": {
            "collection": json.loads(independent),
            "receipts": [json.loads(v) for v in outputs.values()],
        }
    }
    trials = []
    for parts in (4, 6, 8):
        (plan,) = records(f"GMI measured {parts}-group partition ")
        run = str(200 + parts)
        monkeypatch.setenv("GITHUB_RUN_ID", run)
        actual = _execute_groups(parts, plan, tmp_path, monkeypatch)
        jobs = {"backend_peer": {"result": "success", "outputs": actual}}
        with pytest.raises(ValueError):
            verify_pytest_groups(jobs, SHA, plan, collection=independent)
        verified = _independent(run)
        verify_pytest_groups(jobs, SHA, plan, collection=verified)
        archive[run] = {
            "collection": json.loads(verified),
            "receipts": [json.loads(v) for v in actual.values()],
        }
        lines.extend(capsys.readouterr().out.splitlines())
        trials.append(records("GMI verified pytest trial ")[-1])
    expected = verify_comparison(SHA, index, trials)
    assert expected["200"] == ("1", 2)
    runs = {k: _actions_run(k, p) for k, (_, p) in expected.items()}
    runs["200"]["event"] = "push"
    for key, record in archive.items():
        runs[key]["pytest"] = record
    data = {
        "sha": SHA,
        "baseline": json.loads(index),
        "trials": [json.loads(x) for x in trials],
        "timings": [json.loads(x) for x in records("GMI parallel timing rows ")],
        "runs": runs,
    }
    result = comparison_summary(data)
    _reject_rebound_evidence(data, "204")
    metrics = result["metrics"]
    assert isinstance(metrics, dict)
    base = metrics["2"]["module_phases"]
    assert all(g["median_ratio"] == 1 and g["slower"] == 0 for g in base)
    assert sum(g["observed_ms"] for g in base) == 66000
    for parts in (4, 6, 8):
        groups = metrics[str(parts)]["module_phases"]
        assert len(groups) == parts
        assert sum(g["reassigned_baseline_ms"] for g in groups) == 66000
        assert sum(g["observed_ms"] for g in groups) == 1100
        assert sum(g["modules"] for g in groups) == 11
        assert all(g["faster"] == g["modules"] for g in groups)
        assert all(g["largest_increase_ms"] == 0 for g in groups)
        assert max(g["largest_decrease_ms"] for g in groups) == 10900
        assert ".py" not in json.dumps(groups)
    assert sorted(str(key) for key in expected) == ["200", "204", "206", "208"]
    snapshot = result["snapshot"]
    assert isinstance(snapshot, dict)
    nodes, timing, _ = _trial_inputs()
    expected_rows = {
        fingerprint(module): [len(rows), int(timing[module] * 1000)]
        for module, rows in inventory(nodes).items()
    }
    expected_snapshot: dict[str, object] = {"sha": SHA, "milliseconds": expected_rows}
    assert snapshot == {
        **expected_snapshot,
        "timings": reference_id(expected_snapshot),
    }
    for field in ("scope", "outcomes", "collection", "receipts"):
        wrong = json.loads(trials[-1])
        wrong[field] = "invalid"
        with pytest.raises(ValueError):
            verify_comparison(SHA, index, [*trials[:-1], json.dumps(wrong)])
    with pytest.raises(ValueError):
        comparison_summary({**data, "trials": []})
    with pytest.raises(ValueError):
        comparison_summary({**data, "timings": []})
    for key in runs:
        current = runs[key].pop("pytest")
        with pytest.raises(ValueError, match="hosted pytest evidence"):
            comparison_summary(data)
        runs[key]["pytest"] = archive["204" if key != "204" else "206"]
        with pytest.raises(ValueError, match="archived"):
            comparison_summary(data)
        runs[key]["pytest"] = current
    (eight,) = records("GMI measured 8-group partition ")
    _reject_invalid_index(monkeypatch, eight)
    # A valid two-group plan sent with an eight-group intent must still fail.
    (wrong,) = records("GMI measured 2-group partition ")
    monkeypatch.setenv("CI_PYTEST_PARTITION", wrong)
    with pytest.raises(ValueError, match="Expected pytest groups"):
        pytest_schedule(SHA, "workflow_dispatch", "business")
    assert len(outputs) == 2


def test_matching_current_receipts_cannot_redefine_both_groups(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    outputs, independent, _ = _parallel_log(monkeypatch, capsys, tmp_path)
    full = json.loads(independent)
    modules = inventory(_trial_inputs()[0])
    bits = int(full["default_bits"], 16)
    left, right = (group_nodes(modules, bits, i) for i in (0, 1))
    expected = [Manifest.measure(group).pack() for group in (left, right)]
    assert full["default_groups"] == expected
    # Keep both group sizes and the union of actual IDs. Both peers report
    # the same swapped layout, while the ordinal reports remain untouched.
    left[0], right[0] = right[0], left[0]
    changed = [Manifest.measure(group).pack() for group in (left, right)]
    altered: dict[str, str] = {}
    for index, group in enumerate(changed):
        key = f"receipt{index}"
        receipt = json.loads(outputs[key])
        assert receipt["inventory"]["groups"] == expected
        assert group != receipt["coverage"] == expected[index]
        receipt["inventory"]["groups"] = changed
        receipt["coverage"] = group
        altered[key] = json.dumps(receipt)
    jobs = {"backend_peer": {"result": "success", "outputs": altered}}
    with pytest.raises(ValueError, match="Current groups differ"):
        verify_pytest_groups(jobs, SHA, "", current=True, collection=independent)


def test_independent_collection_and_actual_reports_reject_silent_drift(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    outputs, independent, _ = _parallel_log(monkeypatch, capsys, tmp_path)
    complete = CompleteCollection()
    complete.items = NODES.copy()
    complete.retained = NODES[:-1]
    with pytest.raises(ValueError, match="lost tests"):
        complete.record(SHA, "200")
    edits: tuple[dict[str, object], ...] = (
        {"suite": Manifest.measure(NODES).pack()},
        {"run": "201"},
        {"collection_skips": Manifest.measure(["other"]).pack()},
        {"skipped_collectors": ["0" * 64]},
        {"environment": "f" * 64},
        {"sizes": []},
        {"default_bits": "0"},
        {"default_groups": []},
    )
    for patch in edits:
        wrong = json.dumps({**json.loads(independent), **patch})
        jobs = {"backend_peer": {"result": "success", "outputs": outputs}}
        with pytest.raises(ValueError):
            verify_pytest_groups(jobs, SHA, "", current=True, collection=wrong)
    (key,) = [k for k, v in outputs.items() if json.loads(v)["cases"]["exceptions"]]
    receipt = json.loads(outputs[key])
    damages: tuple[dict[str, object], ...] = (
        {"assigned": "0"},
        {"started": Manifest.measure([]).pack()},
        {"exceptions": {}},
        {"exceptions": {"-1": ["setup:skipped:False", "teardown:passed:False"]}},
        {"ms": [False]},
        {"results": Manifest.measure([]).pack()},
    )
    for damage in damages:
        corrupt = {**receipt, "cases": {**receipt["cases"], **damage}}
        changed = {**outputs, key: json.dumps(corrupt)}
        jobs = {"backend_peer": {"result": "success", "outputs": changed}}
        with pytest.raises(ValueError):
            verify_pytest_groups(jobs, SHA, "", current=True, collection=independent)


def _panel_nodes() -> tuple[list[str], list[str]]:
    cell = "tests/unit/test_experiment_panel_cell.py"
    case = "test_complete_cell_is_referenced_once_without_replaying_old_ballots"
    cited = "tests/unit/test_experiment_cited_panel.py"
    review = "test_mixed_review_requires_distinct_closed_targets"
    return (
        [
            f"{cell}::{case}[{label}]"
            for label in ("R5", "R6", "independent R6", "independent inline R6")
        ],
        [
            f"{cited}::{review}[{label}]"
            for label in ("False", "True", "combined", "ordered")
        ],
    )


@pytest.mark.parametrize("parts", [2, 8])
def test_verified_panel_pairs_preserve_ordinals_and_timing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, parts: int
) -> None:
    from tools.verification import ci_pytest_plan
    from tools.verification.ci_pytest_cases import audit

    monkeypatch.setattr(ci_pytest_plan, "PUSH_GROUPS", parts)
    cells, citations = _panel_nodes()
    nodes = cells + citations + [f"other{i}.py::test" for i in range(12)]
    skipped = {cells[1], citations[3]}
    full = _inventory(nodes, ["platform.py"], push=True, setup=tuple(skipped))
    independent = json.loads(full)
    expected = {
        i: OUTCOMES["d.py::skip" if node in skipped else "a.py::x"]
        for i, node in enumerate(sorted(nodes))
    }
    outputs: dict[str, str] = {}
    owners: dict[str, int] = {}
    for group in range(parts):
        path = tmp_path / str(group)
        monkeypatch.setenv("GITHUB_OUTPUT", str(path))
        run = Coverage(SHA, "", group, current=True, push=True)
        items: list[pytest.Item] = [Mock(nodeid=node) for node in reversed(nodes)]
        run.pytest_collection_modifyitems(Mock(), items)
        actual = [item.nodeid for item in items]
        assert Manifest.measure(actual).pack() == independent["default_groups"][group]
        assert not owners.keys() & set(actual)
        owners.update(dict.fromkeys(actual, group))
        assert run.ordinal == {node: i for i, node in enumerate(sorted(nodes))}
        run.collection_skips = ["platform.py"]
        for node in actual:
            run.pytest_runtest_logstart(node)
            phases = (
                (("setup", "skipped", 0.22), ("teardown", "passed", 0.03))
                if node in skipped
                else (
                    ("setup", "passed", 0.02),
                    ("call", "passed", 0.2),
                    ("teardown", "passed", 0.03),
                )
            )
            for phase, outcome, seconds in phases:
                if parts == 8 and phase == "setup" and node in cells + citations:
                    # Each split pair still totals 500 ms, including setup skips.
                    seconds += 0.01 if node in cells[:2] + citations[:2] else -0.01
                run.pytest_runtest_makereport(
                    Mock(nodeid=node), Mock(when=phase, duration=seconds)
                )
                run.pytest_runtest_logreport(
                    Mock(
                        spec=["nodeid", "when", "outcome", "duration"],
                        nodeid=node,
                        when=phase,
                        outcome=outcome,
                        duration=seconds,
                    )
                )
        elapsed = {k: len(v) * 0.25 for k, v in inventory(actual).items()}
        rows = run._timings(elapsed)
        for ids in (cells, citations):
            picked = [node for node in ids if node in actual]
            if not picked:
                continue
            module = ids[0].partition("::")[0]
            if parts == 2:
                assert picked == ids and rows[module] == (4, 1000)
                continue
            assert picked in ([ids[0], ids[3]], [ids[1], ids[2]])
            left, right = picked
            assert module not in rows
            assert (rows[left], rows[right]) == ((1, 260), (1, 240))
            times = run.case_seconds
            times[left], times[right] = times[right], times[left]
            with pytest.raises(ValueError, match="Reported timings differ"):
                run.finish(elapsed)
            assert not path.exists()
            times[left], times[right] = times[right], times[left]
            for invalid in ({}, {module: 0.25}, {module: 0.5, picked[0]: 0.25}):
                with pytest.raises(ValueError):
                    run._timings(invalid)
            missing = run.case_seconds.pop(picked[1])
            with pytest.raises(ValueError):
                run._timings({**elapsed, module: 0.25, picked[1]: missing})
            run.case_seconds[picked[1]] = missing
        run.finish(elapsed)
        key, text = path.read_text(encoding="utf-8").strip().split("=", 1)
        outputs[key] = text
    assert set(owners) == set(nodes)
    jobs = {"backend_peer": {"result": "success", "outputs": outputs}}
    verify_pytest_groups(jobs, SHA, "", current=True, push=True, collection=full)
    receipts = [json.loads(outputs[f"receipt{i}"]) for i in range(parts)]
    joined, _ = audit(
        independent, receipts, independent["run"], int(independent["default_bits"], 16)
    )
    assert joined == expected
    exceptions = {
        key: value
        for receipt in receipts
        for key, value in receipt["cases"]["exceptions"].items()
    }
    assert exceptions == {
        str(sorted(nodes).index(n)): OUTCOMES["d.py::skip"] for n in skipped
    }
    # Recompute the receipt too. Its internal consistency cannot establish
    # that the intended test ran, even if the total skip count is unchanged.
    from tools.verification.ci_pytest_cases import case_record

    slot = owners[citations[3]]
    key = f"receipt{slot}"
    original = outputs[key]
    phases_by_id = {
        i: expected[i] for i, node in enumerate(sorted(nodes)) if owners[node] == slot
    }
    source = sorted(nodes).index(citations[3])
    target = next(
        i for i, phases in phases_by_id.items() if phases == OUTCOMES["a.py::x"]
    )
    call_skip = ["setup:passed:False", "call:skipped:False", "teardown:passed:False"]
    for delta in (
        {source: phases_by_id[target], target: phases_by_id[source]},
        {target: phases_by_id[source]},
        {source: phases_by_id[target]},
        {source: call_skip},
        {target: [*phases_by_id[target][:2], "teardown:skipped:False"]},
        {source: ["setup:skipped:True", "teardown:passed:False"]},
    ):
        changed = deepcopy(receipts[slot])
        changed["cases"] = case_record(
            phases_by_id | delta,
            changed["cases"]["ms"],
            int(independent["default_bits"], 16),
        )
        changed["outcome"] = changed["cases"]["results"]
        outputs[key] = json.dumps(changed)
        with pytest.raises(ValueError, match="Unexpected hosted pytest outcomes"):
            verify_pytest_groups(
                jobs, SHA, "", current=True, push=True, collection=full
            )
    outputs[key] = original
    del independent["expected_outcomes"]
    with pytest.raises(ValueError, match="Unexpected hosted pytest outcomes"):
        verify_pytest_groups(
            jobs, SHA, "", current=True, push=True, collection=json.dumps(independent)
        )
    # An incomplete receipt must still be caught by the earlier audit.
    damaged = deepcopy(receipts[slot])
    del damaged["cases"]["exceptions"][str(sorted(nodes).index(citations[3]))]
    key = f"receipt{slot}"
    outputs[key] = json.dumps(damaged)
    with pytest.raises(ValueError, match="changed case evidence"):
        verify_pytest_groups(jobs, SHA, "", current=True, push=True, collection=full)
    outputs[key] = json.dumps(receipts[slot])
    for ids in (cells, citations):
        assert len({owners[n] for n in ids}) == (2 if parts == 8 else 1)
        if parts == 8:
            for bad in (ids[1:], [*ids, ids[0]], [*ids[1:], ids[0] + "x"], []):
                with pytest.raises(ValueError):
                    _inventory([n for n in nodes if n not in ids] + bad, [], push=True)
    if parts == 8:
        # Even when both modules vanish, the remaining inventory fits eight jobs.
        unrelated = [n for n in nodes if n not in cells and n not in citations]
        with pytest.raises(ValueError, match="Missing panel parameter inventory"):
            _inventory(unrelated, [], push=True)
        run = Coverage(SHA, "", 0, current=True, push=True)
        with pytest.raises(ValueError, match="Missing panel parameter inventory"):
            items = [Mock(nodeid=n) for n in unrelated]
            run.pytest_collection_modifyitems(Mock(), items)
        left, right = (f"receipt{owners[node]}" for node in citations[:2])
        outputs[left], outputs[right] = outputs[right], outputs[left]
        with pytest.raises(ValueError):
            verify_pytest_groups(
                jobs, SHA, "", current=True, push=True, collection=full
            )


def test_split_rejects_wrong_pairs_and_cross_module_timing() -> None:
    from tools.verification import ci_pytest_partition as partition

    cells, citations = _panel_nodes()
    for ids in (cells, citations):
        for invalid in (ids[:1], ids[:2], ids[1:], ids, [ids[1], ids[1]]):
            with pytest.raises(ValueError, match="parameter inventory"):
                partition._schedule(invalid, split=True, selected=True)
    observer = Coverage(SHA, "", 0, current=True, push=True)
    observer.split = True
    observer.started = [cells[0], cells[3], citations[1], citations[2]]
    observer.case_seconds.update(dict.fromkeys(observer.started, 1.0))
    observer.case_seconds[citations[2]] = 2.0
    cell, cited = (ids[0].partition("::")[0] for ids in (cells, citations))
    assert len(observer._timings({cell: 2.0, cited: 3.0})) == 4
    with pytest.raises(ValueError, match="Inconsistent per-case"):
        observer._timings({cell: 3.0, cited: 2.0})


def test_split_profiles_follow_reviewed_case_and_pair_order(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from tools.verification import ci_pytest_partition as partition

    cells, citations = _panel_nodes()
    nodes = cells + citations + [f"other{i}.py::test" for i in range(12)]
    modules = partition._schedule(nodes, split=True)
    cell, cited = (ids[0].partition("::")[0] for ids in (cells, citations))
    history = {cell: (4, 400), cited: (4, 800)}
    first, second = citations[::3], citations[1:3]
    case_key, pair_key = fingerprint(cells), fingerprint([first, second])
    samples = {
        case_key: {SHA: [10, 20, 30, 40], "b" * 40: [300, 100, 200, 400]},
        pair_key: {"b" * 40: [2, 6], SHA: [1, 3]},
    }
    with monkeypatch.context() as synthetic:
        synthetic.setattr(partition, "_REVIEWED_SPLIT", fingerprint(samples))
        _, costs, physical = partition._placement(modules, history, 8, samples)
    assert physical == inventory(nodes)
    assert [costs[n] for n in cells] == pytest.approx([80, 60, 100, 160])
    assert [sum(costs[n] for n in pair) for pair in (first, second)] == [200, 600]
    for row in ([0, 1], [True, 2], [2], [1, 2, 3, 4]):
        with pytest.raises(ValueError, match="profile"):
            partition._placement(modules, history, 8, {**samples, pair_key: {SHA: row}})
    wrong = {
        case_key: samples[case_key],
        fingerprint([second, first]): samples[pair_key],
    }
    with pytest.raises(ValueError, match="bindings"):
        partition._placement(modules, history, 8, wrong)
    with pytest.raises(ValueError, match="bindings"):
        partition._placement(modules, history, 2, samples)

    original = partition.current_bits(modules, 8)
    assert original > 0
    source = Path(partition.__file__).with_name("ci_pytest_timings.json")
    snapshot = json.loads(source.read_text(encoding="utf-8"))
    samples = snapshot["split_ms"]
    runs = sorted(samples[case_key])
    assert len(runs) == 2 and runs == sorted(samples[pair_key])
    samples[pair_key] = dict(reversed(list(samples[pair_key].items())))
    monkeypatch.setattr(partition, "__file__", str(tmp_path / "partition.py"))
    target = tmp_path / "ci_pytest_timings.json"
    target.write_text(json.dumps(snapshot), encoding="utf-8")
    assert partition.current_bits(modules, 8) == original

    def refresh(size: int, prior: dict[str, Any]) -> dict[str, object]:
        names = [cited, cell]
        rows = [[size, 790], [4, 450]]
        labels = [fingerprint(name) for name in names]
        facts = {
            "basis": "paired",
            "sha": "c" * 40,
            "run": "42",
            "suite": Manifest.measure(cells + citations[:size]).pack(),
            "modules": Manifest.measure(names).pack(),
            "timing_order": fingerprint(labels),
            "timings": fingerprint({"sizes": [size, 4], "ms": [790, 450]}),
        }
        chunk = {
            "sha": facts["sha"],
            "run": facts["run"],
            "milliseconds": {f"{i:08d}-{k}": rows[i] for i, k in enumerate(labels)},
        }
        return partition.refresh_split_timings(
            json.dumps({"facts": facts}), [json.dumps(chunk)], prior
        )

    refreshed = refresh(4, snapshot)
    assert refreshed["sha"] != snapshot["sha"] and refreshed["split_ms"] == samples
    assert refreshed["split_digest"] != snapshot["split_digest"]
    target.write_text(json.dumps(refreshed), encoding="utf-8")
    assert partition.current_bits(modules, 8) > 0
    with pytest.raises(ValueError, match="physical panel inventory"):
        refresh(3, snapshot)

    whole = partition._schedule(nodes, split=False)
    fallback = partition.current_bits(whole, 2)
    for change in ("missing", "substituted", "disjoint", "both", "duration"):
        altered: dict[str, Any] = deepcopy(refreshed)
        profiles = altered["split_ms"]
        pair = profiles[pair_key]
        if change == "duration":
            pair[runs[0]][0] += 1
        elif change == "missing":
            del pair[runs[0]]
        else:
            pair[SHA] = pair.pop(runs[0])
            if change == "disjoint":
                pair["b" * 40] = pair.pop(runs[1])
            if change == "both":
                profiles[case_key][SHA] = profiles[case_key].pop(runs[0])
        altered["split_digest"] = reference_id(
            {"timings": altered["timings"], "split_ms": profiles}
        )
        target.write_text(json.dumps(altered), encoding="utf-8")
        with pytest.raises(ValueError, match="Unreviewed split timing sources"):
            partition.current_bits(modules, 8)
        with pytest.raises(ValueError, match="Unreviewed split timing sources"):
            refresh(4, altered)
        assert partition.current_bits(whole, 2) == fallback

    samples[pair_key][runs[0]].reverse()
    with pytest.raises(ValueError, match="prior split timings"):
        refresh(4, snapshot)
    target.write_text(json.dumps(snapshot), encoding="utf-8")
    with pytest.raises(ValueError, match="split timings"):
        partition.current_bits(modules, 8)


@pytest.mark.parametrize(
    "change", ["missing", "size", "split", "alias", "source", "float", "zero"]
)
def test_push_rechecks_panel_history_before_selecting_tests(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, change: str
) -> None:
    from tools.verification import ci_pytest_partition as partition
    from tools.verification import ci_pytest_plan

    cells, citations = _panel_nodes()
    nodes = cells + citations + [f"other{i}.py::test" for i in range(12)]
    monkeypatch.setattr(ci_pytest_plan, "PUSH_GROUPS", 8)
    assert len(json.loads(_inventory(nodes, [], push=True))["default_groups"]) == 8
    source = Path(partition.__file__).with_name("ci_pytest_timings.json")
    snapshot = json.loads(source.read_text(encoding="utf-8"))
    rows = snapshot["milliseconds"]
    module = citations[0].partition("::")[0]
    key = fingerprint(module)
    reason = "Changed physical panel inventory"
    if change in ("float", "zero"):
        rows[key] = [4.0, 100] if change == "float" else [4, 0]
        reason = "Invalid historical module size or duration"
    elif change == "missing":
        del rows[key]
    elif change == "size":
        rows[key][0] = 3
    elif change == "split":
        del rows[key]
        rows.update({fingerprint(node): [1, 100] for node in citations})
    elif change == "alias":
        rows[module] = [4, 100]
    else:
        reason = "Unreviewed split timing sources"
        samples = snapshot["split_ms"][fingerprint(cells)]
        samples[SHA] = samples.pop(min(samples))
    stamp = reference_id({"sha": snapshot["sha"], "milliseconds": rows})
    snapshot["timings"] = stamp
    snapshot["split_digest"] = reference_id(
        {"timings": stamp, "split_ms": snapshot["split_ms"]}
    )
    monkeypatch.setattr(partition, "__file__", str(tmp_path / "partition.py"))
    target = tmp_path / "ci_pytest_timings.json"
    target.write_text(json.dumps(snapshot), encoding="utf-8")
    if change in ("float", "zero"):
        with pytest.raises(ValueError, match=reason):
            partition.current_bits(inventory(nodes), 2)
    items: list[pytest.Item] = [Mock(nodeid=node) for node in nodes]
    run = Coverage(SHA, "", 0, current=True, push=True)
    with pytest.raises(ValueError, match=reason):
        run.pytest_collection_modifyitems(Mock(), items)
    assert [item.nodeid for item in items] == nodes
    assert not run.selected and not run.layout
    with pytest.raises(ValueError, match=reason):
        _inventory(nodes, [], push=True)
    with pytest.raises(ValueError, match=reason):
        partition.refresh_split_timings("", [], snapshot)


def test_historical_timings_remain_weights_only() -> None:
    rows = {"a.py": [2, 100]}
    snapshot = {"sha": SHA, "milliseconds": rows}
    facts = {
        "sha": SHA,
        "timings": reference_id(snapshot),
        "suite": Manifest.measure(NODES[:2]).pack(),
    }
    old = json.dumps({"facts": facts, "plans": {}})
    chunk = {"reference": reference_id(facts), "milliseconds": rows}
    prepared = {"sha": SHA, "milliseconds": {fingerprint("a.py"): [2, 100]}}
    weights = timing_snapshot(old, [json.dumps(chunk)])
    assert weights == {**prepared, "timings": reference_id(prepared)}
    assert "a.py" not in json.dumps(weights)
    with pytest.raises(ValueError):
        verify_comparison(SHA, old, [])
    with pytest.raises(ValueError):
        timing_snapshot(old, [json.dumps({**chunk, "milliseconds": {}})])


def test_historical_placement_and_measured_trials_share_balancing(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    from tools.verification import ci_pytest_partition as partition

    # Give the old weights the same values as our live synthetic measurement.
    # Only the actual paired run may supply the new comparison index.
    nodes, durations, _ = _trial_inputs()
    modules = inventory(nodes)
    rows = {
        fingerprint(name): [len(items), int(durations[name] * 1000)]
        for name, items in modules.items()
    }
    old = "b" * 40
    facts = {
        "sha": old,
        "timings": reference_id({"sha": old, "milliseconds": rows}),
        "suite": Manifest.measure(nodes).pack(),
    }
    index = json.dumps({"facts": facts, "plans": {}})
    chunk = json.dumps({"reference": reference_id(facts), "milliseconds": rows})
    snapshot = timing_snapshot(index, [chunk])
    monkeypatch.setattr(partition, "__file__", str(tmp_path / "partition.py"))
    target = tmp_path / "ci_pytest_timings.json"
    target.write_text(json.dumps(snapshot), encoding="utf-8")
    _, independent, lines = _parallel_log(monkeypatch, capsys, tmp_path)
    actual = json.loads(independent)
    assert actual["sha"] == SHA != snapshot["sha"]
    for parts in COMPARISON_GROUPS:
        prefix = f"GMI measured {parts}-group partition "
        (text,) = [s.removeprefix(prefix) for s in lines if s.startswith(prefix)]
        measured = read_plan(text, SHA)
        assert measured["basis"] == "paired"
        assert measured["bits"] == format(partition.current_bits(modules, parts), "x")
        if parts == 2:
            assert measured["bits"] == actual["default_bits"]


def test_module_drift_compares_each_slot_in_the_new_layout() -> None:
    from tools.verification.ci_pytest_plan import _module_drift

    # The two groups have equal total elapsed time. Per-module drift survives.
    a, b = _module_drift([[1, 3], [0, 2]], [8, 4, 2, 6], [8, 8, 2, 2])
    assert a["observed_ms"] == b["observed_ms"] == 10
    assert a["reassigned_baseline_ms"] == b["reassigned_baseline_ms"] == 10
    assert a["faster"] == a["slower"] == 1
    assert a["largest_increase_ms"] == a["largest_decrease_ms"] == 4
    assert b["faster"] == b["slower"] == 0


def test_large_suite_rejoins_by_position_with_bounded_transport() -> None:
    from tools.verification.ci_pytest_cases import (
        PASS,
        assign,
        audit,
        balanced_bits,
        case_record,
        coverage,
        positions,
        results,
    )

    # Static synthetic dimensions. Never create, run or publish 28,500 tests.
    names = [f"synthetic/{i:04d}.py" for i in range(1500)]
    sizes = [19] * len(names)
    inventory_row = {
        "sha": SHA,
        "suite": f"{sum(sizes)}:" + "0" * 64,
        "environment": "1" * 64,
        "modules": Manifest.measure(names).pack(),
        "collection_skips": Manifest.measure([]).pack(),
    }
    complete = {
        **inventory_row,
        "run": "7",
        "sizes": sizes,
        "skipped_collectors": [],
        "timing_order": fingerprint([fingerprint(name) for name in names]),
    }
    weights = {name: float(1 + (i % 20)) for i, name in enumerate(names)}
    default_bits = balanced_bits(names, weights, PUSH_GROUPS)
    complete["default_bits"] = format(default_bits, "x")
    complete["default_groups"] = [
        Manifest.measure(
            f"{names[m]}::{i}" for m in slot for i in range(sizes[m])
        ).pack()
        for slot in assign(sizes, default_bits, PUSH_GROUPS)
    ]
    spans = positions(sizes)
    target = dict.fromkeys(range(sum(sizes)), PASS)
    for i in (1, 111, 369, 5800, 19999, 28499):
        target[i] = ["setup:skipped:False", "teardown:passed:False"]
    complete["expected_outcomes"] = results(target)
    require_transport(json.dumps(complete, separators=(",", ":")))
    for parts in COMPARISON_GROUPS:
        bits = balanced_bits(names, weights, parts)
        slots = assign(sizes, bits, parts)
        groups = [[i for m in slot for i in spans[m]] for slot in slots]
        covered = [coverage(group) for group in groups]
        declared = [results({i: target[i] for i in group}) for group in groups]
        plan = {
            **inventory_row,
            "basis": "paired",
            "reference": "2" * 64,
            "parts": parts,
            "bits": format(bits, "x"),
            "groups": covered,
            "outcomes": declared,
        }
        text = json.dumps(plan, separators=(",", ":"))
        assert read_plan(text, SHA) == plan
        assert len(text.encode()) <= MAX_PLAN_BYTES
        receipts: list[dict[str, Any]] = []
        for j, group in enumerate(groups):
            actual = {i: target[i] for i in group}
            layout = {**inventory_row, "parts": parts, "groups": covered}
            row = {
                "run": "7",
                "group": j,
                "inventory": layout,
                "phase_digest": phase_digest(
                    layout,
                    str(complete["timing_order"]),
                    "7",
                    j,
                    "3" * 64,
                    [(m, sizes[m], 1234) for m in slots[j]],
                ),
                "mode": "trial",
                "plan": "3" * 64,
                "coverage": covered[j],
                "outcome": declared[j],
                "skipped_collectors": [],
                "cases": case_record(actual, [1234] * len(slots[j]), bits),
            }
            require_transport(json.dumps(row, separators=(",", ":")))
            receipts.append(row)
        merged, elapsed = audit(complete, receipts, "7", bits)
        assert merged == target and elapsed == [1234] * len(sizes)
    require_transport("x" * MAX_RECEIPT_BYTES)
    with pytest.raises(ValueError, match="Oversized"):
        require_transport("x" * (MAX_RECEIPT_BYTES + 1))
    with pytest.raises(ValueError, match="Oversized"):
        require_transport('"' * (MAX_QUOTED_BYTES // 2))


def test_linux_skip_contract_is_independent_of_pytest_reports() -> None:
    from tools.verification.ci_pytest_cases import results
    from tools.verification.ci_pytest_partition import linux_outcomes

    unit = "tests/unit/test_"
    strategy = (
        unit + "strategy_source_snapshot.py::"
        "test_owned_capture_matches_independent_snapshot_or_refuses"
    )
    complete = CompleteCollection()
    complete.items = [
        strategy + f"[{pair}-False]"
        for pair in (
            "True-missing_phase-True",
            "False-missing_phase-False",
            "True-missing_phase-False",
            "False-missing_phase-True",
        )
    ] + [
        unit + "local_json_storage.py::"
        "test_windows_containment_reresolves_root_and_preserves_resolved_io_path",
        unit + "account_export_files.py::test_cli_real_publication_outcomes[collision]",
        "a.py::ordinary",
    ]
    expected = {
        i: ["setup:passed:False", "call:skipped:False", "teardown:passed:False"]
        for i in (1, 3, 4, 5, 6)
    }
    expected[0] = OUTCOMES["a.py::x"]
    expected[2] = OUTCOMES["d.py::skip"]
    assert linux_outcomes(complete) == results(expected)
    complete.skips = ["module.py"]
    with pytest.raises(ValueError, match="Unexpected hosted pytest inventory"):
        linux_outcomes(complete)
    complete.skips.clear()
    complete.items.append(complete.items[0])
    with pytest.raises(ValueError, match="Unexpected hosted pytest inventory"):
        linux_outcomes(complete)
    complete.items.pop()
    complete.items[0] = strategy + "[True-missing_phase-True-True]"
    with pytest.raises(ValueError, match="Unexpected hosted pytest inventory"):
        linux_outcomes(complete)


def test_timing_labels_do_not_print_node_ids_or_raw_modules() -> None:
    """Timing output contains only opaque identifiers."""
    from tools.verification.ci_pytest_profile import SuiteTiming

    timer = SuiteTiming()
    node = "secret-module.py::test_path[private-value]"
    timer.pytest_runtest_logreport(Mock(nodeid=node, when="call", duration=1.2))
    serialized = json.dumps(timer.summary())
    assert fingerprint(node) in serialized
    assert fingerprint("secret-module.py") in serialized
    assert "secret-module" not in serialized and "private-value" not in serialized
