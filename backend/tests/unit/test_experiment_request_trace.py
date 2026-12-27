"""Use the actual study POST, host and SQL boundaries with synthetic custody."""

from __future__ import annotations

import json
from contextlib import contextmanager
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from threading import Event
from typing import TYPE_CHECKING, Any, cast, get_args
from unittest.mock import Mock
from uuid import uuid4

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError
from starlette.responses import Response

from game_market_intel.api import bff_http_common as common
from game_market_intel.api import bff_quality_study as study
from game_market_intel.api.bff_research_observation import (
    BffResearchObservation,
    PanelReplyLost,
    StudyReplyLost,
)
from game_market_intel.api.bff_study_host import Continuation
from game_market_intel.api.request_diagnostics import RequestDiagnostics
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.services import experiment_request_trace as trace
from game_market_intel.services.experiment_bridge import Bridge
from game_market_intel.services.experiment_deployment import Study
from game_market_intel.services.experiment_timing import monitor

if TYPE_CHECKING:
    from collections.abc import Callable

    from test_experiment_panel_launch import _Launch, _service
else:
    from tests.unit.test_experiment_panel_launch import _Launch, _service

_PRIVATE = "synthetic-secret-must-not-appear"
_PATH = "/api/v1/quality-study"


@pytest.mark.parametrize(
    ("code", "label"),
    [
        ("B1711", "panel_preview_profile"),
        ("B1712", "panel_preview_pair"),
        ("B1713", "panel_preview_binding"),
        ("B1714", "panel_preview_contract"),
        ("B1715", "panel_preview_order"),
        ("B1716", "panel_preview_size"),
        ("B1717", "database_unclassified"),
    ],
)
def test_preview_database_rules_survive_wrapping(code: str, label: str) -> None:
    cause = Mock(spec=Exception, sqlstate=code)
    try:
        raise OperationalError(_PRIVATE, {"sql": _PRIVATE}, cause)
    except OperationalError as error:
        wrapper = RuntimeError(_PRIVATE)
        wrapper.__cause__ = error
    info = BffResearchObservation._study_fields(wrapper)
    assert info["database"] == label
    assert info.get("sqlstate") == (None if code == "B1717" else code)
    assert _PRIVATE not in repr(info)


def _run(
    mp: pytest.MonkeyPatch, action: str, fault: str, *, sink_lost: bool = False
) -> tuple[int, list[dict[str, Any]]]:
    app, runtime, logs = FastAPI(), Mock(), []
    original = Bridge.apply
    run = _Launch(mp)
    host = _service(run, mp)
    job = run.job
    proof = job.proof
    runtime.strategy.controlled_study = host
    mp.setattr(Bridge, "apply", original)
    hit: list[str] = []

    def emit(line: str) -> None:
        if sink_lost:
            raise RuntimeError(_PRIVATE)
        logs.append(line)

    mp.setattr(study, "_OBSERVATION", BffResearchObservation(emit))
    identity = Mock(
        user_id=proof.owner,
        session_id=proof.session,
        idle_expires_at=proof.admission_deadline,
        absolute_expires_at=proof.deadline,
    )
    authorize = Mock(return_value=identity)
    if fault == "identity":
        authorize.return_value = Response(status_code=401)
    if fault == "final_authorization":
        authorize.side_effect = [identity, Response(status_code=403)]
    mp.setattr(study, "authorize_strategy", authorize)

    def sql(*_: object) -> object:
        hit.append("query")
        if fault == "parse":
            return [("ticket", 0, 0, {}, None)]
        if fault in ("absent", "final_authorization", "interrupted"):
            return []
        if fault == "pending":
            if len(hit) == 1:
                ticket = {"ticket": str(job.queue.ticket), "binding": "a" * 64}
                return [("ticket", 0, 0, {"ticket": ticket}, None)]
            return "recovering"
        cause = Mock(spec=Exception)
        cause.sqlstate = None if fault == "no_code" else "57014"
        cause.diag = Mock(
            message_primary={
                "timeout": "canceling statement due to statement timeout",
                "cancel": "canceling statement due to user request",
            }.get(fault, _PRIVATE)
        )
        try:
            raise OperationalError(_PRIVATE, {"sql": _PRIVATE}, cause)
        except OperationalError as error:
            raise RuntimeError(_PRIVATE) from error

    @contextmanager
    def unit(*_: object) -> Any:
        tx = Mock()
        tx.evaluation.receipts.side_effect = sql
        tx.evaluation.apply.side_effect = sql
        try:
            yield tx
        finally:
            if fault == "cleanup":
                raise PermissionError(_PRIVATE)

    lane = run.lane.study
    if fault == "interrupted":

        async def gone(
            request: Request, cancelled: Event, work: Callable[[], Response]
        ) -> Response:
            cancelled.set()
            return work()

        mp.setattr(common, "await_connected_worker", gone)
    if fault in ("launch_lost", "reply_lost"):
        error = PanelReplyLost if fault == "launch_lost" else StudyReplyLost
        mp.setattr(type(host), "handle", Mock(side_effect=error(_PRIVATE)))

    lane.bridge = replace(lane.bridge, factory=unit)
    lane.register.side_effect = lambda: Study.register(lane)
    lane.bridge.registration.scope = job.packet.scope
    lane.bridge.registration.pack.return_value = b"synthetic"
    if fault == "binding":
        lane.bridge = replace(lane.bridge, registration=Mock())
    if action == "register":
        assert isinstance(host.continuation, Continuation)
        runtime.strategy.controlled_study = replace(
            host, continuation=replace(host.continuation, enrollment=Mock())
        )
        lane.bridge.registration.continuation.sealed = None
    reference = str(uuid4())

    @app.post(_PATH)
    async def endpoint(request: Request) -> Response:
        with authorization_scope(proof):
            return await study.quality_study_request(
                request, runtime, Mock(), int(request.headers["content-length"])
            )

    body = dict(experiment="controlled-pair-v1", action=action)
    if action != "locate":
        body["registration"] = run.runtime.grant.seal
    if action == "advance":
        body.update(ticket=str(job.queue.ticket), expected=run.view.cursor)
    try:
        with TestClient(RequestDiagnostics(app, logs.append)) as browser:
            reply = browser.post(
                _PATH, json=body, headers={"X-GML-Request-ID": reference}
            )
    finally:
        host.close()
    assert len(hit) == (
        0
        if fault in {"identity", "binding", "launch_lost", "reply_lost"}
        else 2
        if fault == "pending"
        else 1
    ), [json.loads(line).get("first_stop") for line in logs]
    assert not run.accepted and not run.claims and not run.methods
    assert _PRIVATE not in "".join(logs) + reply.text
    assert all(
        key not in "".join(logs)
        for key in (str(proof.owner), str(job.queue.ticket), run.view.cursor)
    )
    rows = [json.loads(x) for x in logs]
    assert all(row["request_id"] == reference for row in rows)
    if fault == "absent":
        assert reply.json()["data"] == {"found": False}
    return reply.status_code, rows


@pytest.mark.parametrize("action", ["locate", "read", "register", "advance"])
@pytest.mark.parametrize(
    ("fault", "cause"),
    [
        ("unknown", "query_cancelled"),
        ("timeout", "statement_timeout"),
        ("cancel", "query_cancelled_by_request"),
        ("no_code", "operational_unclassified"),
        ("cleanup", "query_cancelled"),
    ],
)
def test_same_database_error_at_each_entry(
    monkeypatch: pytest.MonkeyPatch, action: str, fault: str, cause: str
) -> None:
    code, rows = _run(monkeypatch, action, fault)
    assert code == (403 if fault == "cleanup" else 503)
    (failure,) = [r for r in rows if r["event"] == "study_failure"]
    (timeline,) = [r for r in rows if r["event"] == "study_request"]
    assert failure["database"] == cause
    assert failure["sqlstate"] == (None if fault == "no_code" else "57014")
    assert failure["connection_invalidated"] is False
    assert timeline["action"] == action and timeline["first_stop"] == "query"
    assert timeline["last_ok"] is not None and timeline["found"] is None
    assert timeline["failed_step_ms"] >= 0
    assert isinstance(timeline["known_remaining_ms"], int)
    assert timeline["first_reason"] == cause
    assert timeline["response_status"] == code
    assert timeline["response_reason"] == (
        "http_error" if fault == "cleanup" else "outcome_unknown"
    )


@pytest.mark.parametrize(
    ("fault", "code", "stage", "found"),
    [
        ("absent", 200, None, False),
        ("pending", 200, None, True),
        ("identity", 401, "identity", None),
        ("binding", 403, "binding", None),
        ("parse", 503, "parse", None),
        ("final_authorization", 403, "final_authorization", None),
    ],
)
def test_locate_outcomes(
    monkeypatch: pytest.MonkeyPatch,
    fault: str,
    code: int,
    stage: str | None,
    found: bool | None,
) -> None:
    status, rows = _run(monkeypatch, "locate", fault)
    assert status == code
    (summary,) = [r for r in rows if r["event"] == "study_request"]
    assert summary["first_stop"] == stage and summary["found"] is found
    if found is not None:
        assert not any(r["event"] == "study_failure" for r in rows)
        assert {"identity", "query", "parse", "final_authorization"} <= set(
            summary["phase_ms"]
        )


@pytest.mark.parametrize(
    ("fault", "status", "reason"),
    [
        ("interrupted", 403, "reply_interrupted"),
        ("launch_lost", 503, "launch_disconnected"),
        ("reply_lost", 503, "response_disconnected"),
    ],
)
def test_reply_interruption_is_distinct_from_authorization(
    monkeypatch: pytest.MonkeyPatch, fault: str, status: int, reason: str
) -> None:
    action = "locate" if fault == "interrupted" else "advance"
    code, rows = _run(monkeypatch, action, fault)
    (entry,) = [r for r in rows if r["event"] == "study_request"]
    assert entry["first_stop"] == "reply" and entry["first_reason"] == reason
    assert entry["response_status"] == code == status
    if action == "locate":
        assert entry["last_ok"] == "final_authorization"


def test_repeated_nested_phases_charge_each_interval_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    now = 0
    monkeypatch.setattr(trace, "monotonic_ns", lambda: now * 1_000_000)
    lines: list[str] = []

    def execute() -> Response:
        nonlocal now
        now = 2
        with trace.step("transaction"):
            now = 3
            with trace.step("query"):
                now = 4
                with trace.step("query"):
                    now = 8
                now = 11
            now = 12
            with trace.step("query"):
                now = 17
            now = 18
            with trace.step("commit"):
                now = 20
            now = 23
        now = 25
        return Response()

    assert BffResearchObservation(lines.append).study_request("read", execute)
    (summary,) = map(json.loads, lines)
    assert summary["phase_calls"]["query"] == 3
    assert summary["phase_ms"] == {
        "operation": 4,
        "transaction": 6,
        "query": 13,
        "commit": 2,
    }
    assert sum(summary["phase_ms"].values()) == summary["elapsed_ms"] == 25
    assert summary["first_reason"] is summary["response_reason"] is None


@pytest.mark.parametrize("phase", get_args(trace.Stage.__value__))
def test_each_phase_reports_its_own_first_stop(phase: trace.Stage) -> None:
    lines: list[str] = []
    observer = BffResearchObservation(lines.append)
    error = TimeoutError(_PRIVATE)

    def execute() -> Response:
        with trace.step(phase):
            pass
        with trace.step(phase):
            raise error

    with pytest.raises(TimeoutError) as raised:
        observer.study_request("read", execute)
    assert raised.value is error and _PRIVATE not in "".join(lines)
    fault, summary = map(json.loads, lines)
    assert summary["first_reason"] == fault["reason"] == "timeout"
    assert summary["first_stop"] == phase and summary["response_status"] is None
    assert summary["phase_calls"][phase] == (3 if phase == "operation" else 2)
    assert summary["phase_ms"][phase] >= summary["failed_step_ms"] >= 0


def test_worker_defers_publication_and_freezes_first_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    now = 0
    lines: list[str] = []
    observer = BffResearchObservation(lines.append)
    monkeypatch.setattr(trace, "monotonic_ns", lambda: now * 1_000_000)
    reference = str(uuid4())
    later = datetime.now(UTC) + timedelta(days=1)

    def work() -> None:
        nonlocal now
        trace.limit(later, later - timedelta(days=2))
        try:
            with trace.step("transaction"):
                with trace.step("query"):
                    now = 10
                with trace.step("query"):
                    now = 17
                    raise TimeoutError(_PRIVATE)
        finally:
            now = 120
            observer.study_failure(PermissionError(_PRIVATE))
            assert not lines
            raise ConnectionError(_PRIVATE)

    with monitor(Mock(), request_id=reference), pytest.raises(ConnectionError):
        observer.study_worker(work)
    assert len(lines) == 2 and _PRIVATE not in "".join(lines)
    fault, summary = map(json.loads, lines)
    assert fault["request_id"] == summary["request_id"] == reference
    assert fault["reason"] == summary["first_reason"] == "timeout"
    assert summary["first_stop"] == summary["last_ok"] == "query"
    assert summary["action"] == "worker" and summary["response_status"] is None
    assert summary["failed_step_ms"] == 7 and summary["phase_ms"]["query"] == 17
    assert summary["elapsed_ms"] == 120 and summary["known_remaining_ms"] < 0
    assert sum(summary["phase_ms"].values()) == 17


def test_missing_clock_does_not_turn_uptime_into_duration(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    enabled = False
    lines: list[str] = []

    def clock() -> int:
        if not enabled:
            raise OSError(_PRIVATE)
        return 9_000_000_000_000

    def work() -> Response:
        nonlocal enabled
        with trace.step("query"):
            enabled = True
            trace.fail("query", TimeoutError(_PRIVATE))
        return Response(status_code=503, headers={"X-GML-Error-Class": _PRIVATE})

    monkeypatch.setattr(trace, "monotonic_ns", clock)
    result = BffResearchObservation(lines.append).study_request("read", work)
    assert result.status_code == 503 and _PRIVATE not in "".join(lines)
    _, summary = map(json.loads, lines)
    assert summary["elapsed_ms"] is summary["failed_step_ms"] is None
    assert summary["phase_ms"]["query"] is summary["known_remaining_ms"] is None
    assert summary["response_reason"] == "http_error"


def test_diagnostic_errors_and_untrusted_labels_do_not_affect_work() -> None:
    outputs: list[dict[str, object]] = []
    marker = Response()
    execute = Mock(return_value=marker)

    def work() -> Response:
        with trace.step(cast(trace.Stage, _PRIVATE)):
            trace.fail(cast(trace.Stage, _PRIVATE))
        trace.fail("readback", ValueError(_PRIVATE))
        trace.fail("commit", RuntimeError(_PRIVATE))
        execute()
        return marker

    report = Mock(side_effect=OSError(_PRIVATE))
    assert trace.observe(_PRIVATE, work, report, outputs.append) is marker
    execute.assert_called_once()
    report.assert_called_once()
    (summary,) = outputs
    assert summary["action"] == "unknown" and summary["first_stop"] == "readback"
    assert _PRIVATE not in json.dumps(outputs)


def test_schema_denials_are_finite_and_local_to_the_failure_record() -> None:
    from game_market_intel.services.experiment_panel_admission import PanelPreviewError
    from game_market_intel.services.experiment_panel_preflight import (
        PanelSchemaError,
        PanelSchemaRule,
    )

    class Untrusted(str):
        pass

    valid = "schema_reference"
    variants: list[object] = [
        *get_args(PanelSchemaRule.__value__),
        _PRIVATE,
        Untrusted(valid),
        [_PRIVATE],
        None,
    ]
    for code in variants:
        failure = PanelSchemaError(cast(PanelSchemaRule, code))
        preview = PanelPreviewError("candidates")
        wrapper = RuntimeError(_PRIVATE)
        wrapper.__cause__ = preview
        preview.__cause__ = failure
        for fault in (failure, wrapper):
            records: list[str] = []
            observer = BffResearchObservation(records.append)
            work = Mock(side_effect=fault)
            with pytest.raises(type(fault)) as raised:
                observer.study_worker(work)
            assert raised.value is fault
            work.assert_called_once()
            assert _PRIVATE not in "".join(records)
            first, summary = map(json.loads, records)
            assert summary["first_reason"] == first["reason"] == "structure"
            assert summary["response_status"] is None
            assert "schema_rule" not in summary
            if type(code) is str and code != _PRIVATE:
                assert first["schema_rule"] == code
            else:
                assert "schema_rule" not in first

    wrong = PanelPreviewError("history")
    wrong.__cause__ = PanelSchemaError("schema_depth")
    implicit = RuntimeError(_PRIVATE)
    implicit.__context__ = PanelSchemaError("schema_depth")
    for error in (wrong, implicit):
        assert "schema_rule" not in BffResearchObservation._study_fields(error)


def test_failed_diagnostics_never_replace_first_fault_or_repeat_work(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from game_market_intel.services.experiment_panel_preflight import PanelSchemaError

    fault = PanelSchemaError("schema_field_order")
    work = Mock(side_effect=fault)
    lines: list[str] = []

    def fail_first(line: str) -> None:
        if json.loads(line)["event"] == "study_failure":
            raise RuntimeError(_PRIVATE)
        lines.append(line)

    observer = BffResearchObservation(fail_first)
    with pytest.raises(PanelSchemaError) as raised:
        observer.study_worker(work)
    work.assert_called_once()
    assert raised.value is fault
    (summary,) = map(json.loads, lines)
    assert summary["first_reason"] == "structure"
    assert "schema_field_order" not in lines[0]
    lines.clear()
    monkeypatch.setattr(observer, "_study_fields", Mock(side_effect=OSError(_PRIVATE)))
    with pytest.raises(PanelSchemaError) as raised:
        observer.study_worker(work)
    assert work.call_count == 2 and raised.value is fault
    (fallback,) = map(json.loads, lines)
    assert fallback["first_reason"] == "unknown"
    assert fallback["first_stop"] == "worker" and _PRIVATE not in lines[0]


@pytest.mark.parametrize(("fault", "code"), [("unknown", 503), ("absent", 200)])
def test_lost_observation_cannot_change_lookup(
    monkeypatch: pytest.MonkeyPatch, fault: str, code: int
) -> None:
    status, rows = _run(monkeypatch, "locate", fault, sink_lost=True)
    assert status == code
    assert not any(r["event"].startswith("study_") for r in rows)
