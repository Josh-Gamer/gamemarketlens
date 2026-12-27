"""Check balanced assignment, disjoint manifests and the deploy gate for trial jobs."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from unittest.mock import Mock

import pytest

from tools.verification.ci_contract import pytest_schedule
from tools.verification.ci_pytest_partition import (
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
    nodes = [*NODES, "a.py::new", *(f"new{i}.py::case" for i in range(8))]
    outputs: dict[str, str] = {}
    jobs = {"backend_peer": {"result": "success", "outputs": outputs}}
    selected: list[str] = []

    def run_group(group: int, collected: list[str], output: Path) -> str:
        monkeypatch.setenv("GITHUB_OUTPUT", str(output))
        observer = Coverage(SHA, "", group, current=True)
        items = [Mock(nodeid=node) for node in reversed(collected)]
        observer.pytest_collection_modifyitems(Mock(), list(items))
        if collected is nodes:
            selected.extend(observer.selected)
        for node in observer.selected:
            observer.pytest_runtest_logstart(node)
            observer.outcomes[node] = OUTCOMES.get(node, OUTCOMES["a.py::x"]).copy()
        observer.collection_skips = ["platform.py"]
        observer.finish({})
        key, text = output.read_text(encoding="utf-8").strip().split("=", 1)
        assert key == f"receipt{group}"
        return text

    for group in range(PUSH_GROUPS):
        outputs[f"receipt{group}"] = run_group(group, nodes, tmp_path / str(group))
    assert sorted(selected) == sorted(nodes)
    verify_pytest_groups(jobs, SHA, "", current=True)
    with pytest.raises(ValueError):
        verify_pytest_groups(jobs, "b" * 40, "", current=True)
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
            verify_pytest_groups(jobs, SHA, "", current=True)
    with pytest.raises(ValueError):
        Coverage(SHA, plan(), 0, current=True)


def _trial_inputs() -> tuple[list[str], dict[str, float], dict[str, list[str]]]:
    nodes = [*NODES, *(f"extra{i}.py::test" for i in range(7))]
    timing = {name: float(i + 1) for i, name in enumerate(inventory(nodes))}
    outcomes = {node: OUTCOMES.get(node, OUTCOMES["a.py::x"]) for node in nodes}
    return nodes, timing, outcomes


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
        run.finish({})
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
    verify_pytest_groups(jobs, SHA, text)
    for status in ("failure", "cancelled", "skipped", None):
        peer["result"] = status
        with pytest.raises(ValueError):
            verify_pytest_groups(jobs, SHA, text)
    peer["result"] = "success"
    last = f"receipt{parts - 1}"
    original = outputs.pop(last)
    with pytest.raises(ValueError):
        verify_pytest_groups(jobs, SHA, text)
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
            verify_pytest_groups(jobs, SHA, text)
    for invalid in ("", outputs["receipt0"]):
        outputs[last] = invalid
        with pytest.raises(ValueError):
            verify_pytest_groups(jobs, SHA, text)
    outputs[last] = original
    # An extra receipt cannot stand in for a complete matrix.
    outputs[f"receipt{parts}"] = original
    with pytest.raises(ValueError):
        verify_pytest_groups(jobs, SHA, text)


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
    run.finish(timing)
    key, value = output.read_text(encoding="utf-8").strip().split("=", 1)
    jobs = {"backend_peer": {"result": "success", "outputs": {key: value}}}
    verify_pytest_groups(jobs, SHA, "")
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
    serial.finish(timing)
    lines = capsys.readouterr().out.splitlines()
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
    good = {"result": "success", "outputs": {"proof": f"{SHA}:business:all:true"}}
    needs = {
        "preflight": {"result": "success", "outputs": schedule},
        "backend": good,
        "frontend": good,
        "backend_peer": {"result": "success", "outputs": outputs},
    }
    monkeypatch.setattr("sys.argv", ["ci_contract", "verify-jobs"])
    monkeypatch.setenv("GITHUB_SHA", SHA)
    monkeypatch.setenv("GITHUB_EVENT_NAME", "workflow_dispatch")
    monkeypatch.setenv("CI_NEEDS_JSON", json.dumps(needs))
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


def test_schedule_requires_exact_plan_from_separate_serial_record(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    lines = _serial_log(monkeypatch, capsys)
    prefix = "GMI measured 8-group partition "
    (text,) = [s.removeprefix(prefix) for s in lines if s.startswith(prefix)]
    changed = {**json.loads(text), "reference": "f" * 64}
    for wrong in ("", text + " ", json.dumps(changed)):
        monkeypatch.setenv("CI_PYTEST_PARTITION", wrong)
        with pytest.raises(ValueError, match="serial index"):
            pytest_schedule(SHA, "workflow_dispatch", "business")
    monkeypatch.setenv("CI_PYTEST_PARTITION", text)
    monkeypatch.delenv("CI_PYTEST_INDEX")
    with pytest.raises(ValueError, match="serial index"):
        pytest_schedule(SHA, "workflow_dispatch", "business")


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
    assert COMPARISON_GROUPS == (2, 4, 6, 8)
    trials: list[str] = []
    for parts in COMPARISON_GROUPS:
        text = record(f"GMI measured {parts}-group partition ")
        monkeypatch.setenv("GITHUB_RUN_ID", str(100 + parts))
        outputs = _execute_groups(parts, text, tmp_path, monkeypatch)
        jobs = {"backend_peer": {"result": "success", "outputs": outputs}}
        verify_pytest_groups(jobs, SHA, text)
        prefix = "GMI verified pytest trial "
        printed = capsys.readouterr().out.splitlines()
        (trial,) = [s.removeprefix(prefix) for s in printed if s.startswith(prefix)]
        trials.append(trial)
    expected = verify_comparison(SHA, index, trials[::-1])
    runs = {key: _actions_run(key, parts) for key, (_, parts) in expected.items()}
    chunk = json.loads(record("GMI timing rows "))
    data: dict[str, Any] = {
        "sha": SHA,
        "serial": json.loads(index),
        "trials": [json.loads(text) for text in trials],
        "timings": [chunk],
        "runs": runs,
    }
    report = comparison_summary(data)
    metrics = report["metrics"]
    assert isinstance(metrics, dict)
    eight = metrics["8"]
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
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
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
