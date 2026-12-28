"""Synthetic ballots via the pinned SDK request loop and an in-memory transport."""

from __future__ import annotations

import asyncio
import json
import logging
import re
import time
from collections import Counter
from collections.abc import AsyncIterator
from functools import partial
from typing import TYPE_CHECKING
from unittest.mock import Mock, patch
from uuid import UUID, uuid4

import httpx
import openai
import pytest
from openai._base_client import AsyncAPIClient

from game_market_intel.api.bff_research_observation import BffResearchObservation
from game_market_intel.research_reports import blind_wire
from game_market_intel.research_reports.quality_pair import experiment_panel_choice
from game_market_intel.research_reports.quality_pair.content import Row
from game_market_intel.services import experiment_panel_wire as panel
from game_market_intel.services.experiment_timing import SAMPLES_PER_RECEIPT, monitor
from game_market_intel.services.experiment_transmission import _ContactTiming

if TYPE_CHECKING:
    import test_experiment_panel_citation_equivalence as samples
    from test_experiment_panel_bytes import _bind
    from test_experiment_panel_wire import _local_responses
else:
    from tests.unit import test_experiment_panel_citation_equivalence as samples
    from tests.unit.test_experiment_panel_bytes import _bind
    from tests.unit.test_experiment_panel_wire import _local_responses

game = samples.game
_ID = "req_private_synthetic_only"


@pytest.fixture(scope="module", params=[0, 2], ids=["initial", "arbiter"])
def ballot_slot(request: pytest.FixtureRequest) -> int:
    return 24 + int(request.param)


@pytest.fixture(scope="module")
def envelope(game: samples._Game, ballot_slot: int) -> Row:
    packet = samples._packet(
        game, "zh-CN", "first_visible", ballot_slot - 24, empty=False
    )
    return _bind(experiment_panel_choice.payload(packet.body))


def _sdk(http: httpx.AsyncClient) -> Mock:
    """Exercise real exception wrapping without creating a provider client."""
    assert openai.__version__ == "2.54.0"
    sdk = _local_responses(http)
    for method in (
        "request",
        "_send_request",
        "_prepare_options",
        "_prepare_request",
        "_build_request",
        "_maybe_override_cast_to",
        "_idempotency_key",
        "_should_stream_response_body",
        "_process_response",
    ):
        setattr(sdk, method, partial(getattr(AsyncAPIClient, method), sdk))
    sdk._platform = "synthetic"
    sdk.custom_auth = None
    return sdk


def _exchange(
    caplog: pytest.LogCaptureFixture,
    envelope: Row,
    task: UUID,
    *,
    status: int = 500,
    identifiers: tuple[str, ...] = (_ID,),
    processing: tuple[str, ...] = ("103",),
    slot: int | None = None,
    fault: str = "",
) -> dict[str, str]:
    operation = UUID(envelope["metadata"]["gml_operation_id"])
    expected = blind_wire.request_body(envelope)
    contact = uuid4()
    events: Counter[str] = Counter()

    class Stream(httpx.AsyncByteStream):
        async def __aiter__(self) -> AsyncIterator[bytes]:
            events["read"] += 1
            if fault.startswith("body_deadline"):
                await asyncio.sleep(2)
                events["late"] += 1
            if fault == "body_disconnect":
                raise httpx.ReadError("private interrupted body")
            if fault == "body_timeout":
                raise httpx.ReadTimeout("private body timeout")
            yield b"{}" if status == 200 else b"private error payload"

        async def aclose(self) -> None:
            events["closed"] += 1
            if fault in ("close_error", "body_deadline_error"):
                raise httpx.ReadError("private cleanup failure")
            if fault == "body_deadline_timeout":
                raise httpx.ReadTimeout("private cleanup timeout")
            if fault == "close_timeout":
                await asyncio.sleep(2)
                events["late"] += 1

    async def respond(request: httpx.Request) -> httpx.Response:
        events["sent"] += 1
        assert request.method == "POST" and request.url.path == "/v1/responses"
        assert request.content == expected
        assert request.headers["X-Client-Request-Id"] == f"gml-study-{operation}"
        trace = request.extensions["trace"]
        await trace("http11.send_request_headers.started", {})
        await trace("http11.send_request_headers.complete", {})
        if fault in ("write_error", "repeated"):
            await trace("http11.send_request_body.started", {})
            await trace(
                "http11.send_request_body.failed",
                {"exception": httpx.WriteError("private")},
            )
        if fault == "repeated":
            # Repeated transport notifications, still only one SDK send.
            await trace("http11.send_request_body.started", {})
            await trace("http11.send_request_body.complete", {"private": _ID})
        await trace("http11.receive_response_headers.started", {})
        if fault == "headers_disconnect":
            raise httpx.RemoteProtocolError("private connection lost")
        if fault == "headers_timeout":
            raise httpx.ReadTimeout("private header wait")
        if fault in ("headers_trace_timeout", "headers_trace_cancel"):
            try:
                if fault == "headers_trace_cancel":
                    await asyncio.sleep(2)
                    events["late"] += 1
                raise httpx.ReadTimeout("private headers timeout")
            except (httpx.ReadTimeout, asyncio.CancelledError) as error:
                await trace(
                    "http11.receive_response_headers.failed", {"exception": error}
                )
                raise
        await trace("http11.receive_response_headers.complete", {})
        headers = [("x-request-id", value) for value in identifiers]
        headers.extend(("OpenAI-Processing-Ms", value) for value in processing)
        response = httpx.Response(status, headers=headers, stream=Stream())
        if fault == "processing":

            class Broken(httpx.Headers):
                def get_list(self, key: str, split_commas: bool = False) -> list[str]:
                    if key == "openai-processing-ms":
                        raise RuntimeError("private diagnostic failure")
                    return super().get_list(key, split_commas)

            response.headers = Broken(response.headers)
        return response

    logger = logging.getLogger(panel.__name__)
    handle = logger.handle

    def report(record: logging.LogRecord) -> None:
        handle(record)
        if fault == "logging":
            events["sink_error"] += 1
            raise RuntimeError("private diagnostic failure")

    worker = str(uuid4())
    receipts: list[str] = []
    observer = BffResearchObservation(receipts.append)

    async def observe(request: httpx.Request) -> None:
        observer.model_request(request)

    http = httpx.AsyncClient(
        transport=httpx.MockTransport(respond),
        trust_env=False,
        event_hooks={"request": [observe]},
    )
    caplog.clear()
    with (
        monitor(observer.study_timing, request_id=worker),
        asyncio.Runner() as runner,
        caplog.at_level(logging.INFO),
        patch.object(logger, "handle", report),
    ):
        try:
            wire = panel.BlindResponses(_sdk(http), http, runner)
            guard = Mock()
            wire.arm(
                guard,
                until=time.monotonic() + 150,
                task=task,
                contact=contact,
                slot=slot,
            )
            outcome: str | None
            if status != 200:
                limit = 0.5 if fault == "close_timeout" else 120
                with pytest.raises(panel.ResponseStatus):
                    wire.create(operation, envelope, limit)
                outcome = "provider_status"
            elif fault.startswith(("headers_", "body_")):
                with pytest.raises(
                    (openai.APIConnectionError, TimeoutError, ConnectionError)
                ) as raised:
                    late = fault.startswith("body_deadline") or (
                        fault == "headers_trace_cancel"
                    )
                    limit = 0.5 if late else 120
                    wire.create(operation, envelope, limit)
                outcome = panel.reason(raised.value)
            else:
                assert wire.create(operation, envelope, 120) == {}
                outcome = "read"
            with pytest.raises(PermissionError):
                wire.create(operation, envelope, 120)
            with pytest.raises(PermissionError):
                wire.retrieve(operation, "private", 1)
        finally:
            runner.run(http.aclose())

    before_headers = fault.startswith("headers_")
    assert events["sent"] == 1 and guard.call_count == 2
    assert events["closed"] == int(not before_headers) and not events["late"]
    assert events["read"] == int(not before_headers and status == 200)
    assert events["sink_error"] == int(fault == "logging")
    private = (
        str(task),
        str(contact),
        contact.hex,
        str(operation),
        task.hex,
        operation.hex,
        "private",
        *identifiers,
        "gml-study-",
        envelope["metadata"]["gml_request_sha256"],
        "Fixture ",
        "ChoiceResponse",
    )
    assert all(token not in caplog.text + "".join(receipts) for token in private)
    (entry,) = (m for m in caplog.messages if m.startswith("study_blind_wire "))
    fields = dict(pair.split("=", 1) for pair in entry.split()[1:])
    (receipt,) = receipts
    event = json.loads(receipt)
    assert event["event"] == "http_attempt" and event["category"] == "openai.responses"
    assert event["request_id"] == fields["request_id"] == worker
    assert event["request_bytes"] == int(fields["request_bytes"]) == len(expected)
    assert event["stage"] == fields["panel_stage"]
    if slot is None:
        assert event["stage"] == "unclassified" and "panel_metrics" not in event
    elif fault == "blocks_metrics":
        assert event["panel_metrics"]["body_bytes"] == len(expected)
        assert event["panel_metrics"]["format"] == "blocks"
        metrics = event["panel_metrics"]
        assert metrics["pattern_bytes"] >= metrics["longest_pattern_bytes"] > 0
        assert metrics["patterns"] > 0 and metrics["alternations"] > 0
        assert metrics["field_choices"] == metrics["path_bound"] > 0
    elif fault == "metrics":
        assert event["panel_metrics"] == {"bytes": len(expected)}
    elif fault == "metrics_failure":
        assert "panel_metrics" not in event
        assert event["panel_metrics_reason"] == "schema_metrics_unavailable"
    for kind in ("task", "operation", "contact", "attempt", "client"):
        assert event[f"{kind}_tag"] == fields[f"{kind}_tag"]
    assert "slot" not in event and "slot" not in fields
    if before_headers:
        assert fields["processing_state"] == "no_headers"
        assert fields["processing_ms"] == "-"
    elif processing == ("103",) and fault != "processing":
        assert fields["processing_state"] == "valid"
        assert fields["processing_ms"] == "103"
    assert fields["outcome"] == outcome
    if not before_headers:
        assert fields["http"] == str(status)
    if status != 200:
        assert fields["stage"] == "headers" and fields["decoded_bytes"] == "0"
    assert fields["contact_tag"] == panel._tag("contact", contact)
    assert fields["task_tag"] == panel._tag("task", task)
    assert fields["operation_tag"] == panel._tag("operation", operation)
    assert fields["client_tag"] == panel._tag("client", f"gml-study-{operation}")
    assert re.fullmatch("[0-9a-f]{32}", fields["attempt_tag"])
    if fault == "timeline_failure":
        assert fields["events_ms"] == fields["phases_ms"] == "unavailable"
    else:
        assert "model_write_headers=" in fields["phases_ms"]
        assert "headers=" in fields["phases_ms"]
    write_failed = fault in ("write_error", "repeated")
    if before_headers or write_failed:
        assert fields["last_ok"] == "model_write_headers"
    else:
        assert fields["last_ok"] == "headers"
    if write_failed:
        assert fields["first_stage"] == "model_write_body"
        assert fields["first_reason"] == "write_error"
    elif fault.startswith("headers_trace_"):
        assert fields["first_stage"] == "headers"
    elif outcome != "read":
        assert outcome == fields["first_reason"]
        assert fields["first_stage"] == fields["stage"]
    else:
        assert fields["first_reason"] == fields["first_stage"] == "-"
    if fields["provider_id_state"] == "valid":
        assert fields["provider_tag"] == panel._tag(
            "provider", fields["operation_tag"] + "/" + identifiers[0]
        )
    else:
        assert fields["provider_tag"] == "-"
    return fields


@pytest.mark.parametrize("status", [200, 500])
def test_repeated_phase(
    caplog: pytest.LogCaptureFixture, envelope: Row, status: int, ballot_slot: int
) -> None:
    # The public turn uses 24 for both private roles, as in transmission.
    timer = _ContactTiming(24)
    sink = Mock()
    with monitor(sink), timer.turn():
        fields = _exchange(
            caplog, envelope, uuid4(), status=status, slot=ballot_slot, fault="repeated"
        )
    sink.assert_called_once_with(tuple(timer.samples))
    assert {s[0] for s in timer.samples} == {24}
    assert fields["phases_ms"].count("model_write_body=") == 2
    events = [item.split(":") for item in fields["events_ms"].split(",")]
    assert [(p, result) for p, result, _, _ in events] == [
        ("model_write_headers", "started"),
        ("model_write_headers", "complete"),
        ("model_write_body", "started"),
        ("model_write_body", "failed"),
        ("model_write_body", "started"),
        ("model_write_body", "complete"),
        ("headers", "started"),
        ("headers", "complete"),
    ]
    offsets = [int(t) for _, _, t, _ in events]
    margins = [int(r) for _, _, _, r in events]
    assert offsets == sorted(offsets) and margins == sorted(margins, reverse=True)
    for elapsed, remaining in zip(offsets, margins, strict=True):
        assert 0 <= int(fields["limit_ms"]) - (elapsed + remaining) <= 1
    assert [s[3] for s in timer.samples if s[1] == "model_write_body"] == [
        "transport",
        "ok",
    ]


@pytest.mark.parametrize(
    ("fault", "first", "observed", "outcome"),
    [
        ("headers_trace_timeout", "read_timeout", "timeout", "headers_timeout"),
        ("headers_trace_cancel", "cancelled", "cancelled", "request_timeout"),
    ],
)
def test_failed_event_preserves_category(
    caplog: pytest.LogCaptureFixture,
    envelope: Row,
    ballot_slot: int,
    fault: str,
    first: str,
    observed: str,
    outcome: str,
) -> None:
    timer = _ContactTiming(24)
    with timer.turn():
        fields = _exchange(
            caplog, envelope, uuid4(), status=200, slot=ballot_slot, fault=fault
        )
    assert fields["first_reason"] == first and fields["outcome"] == outcome
    assert [s[3] for s in timer.samples if s[1] == "headers"] == [observed]


@pytest.mark.parametrize("status", [200, 500])
def test_timeline_failure_keeps_outcome(
    caplog: pytest.LogCaptureFixture, envelope: Row, status: int, ballot_slot: int
) -> None:
    with patch.object(
        panel._Progress, "_timeline", side_effect=RuntimeError("private")
    ) as render:
        _exchange(
            caplog,
            envelope,
            uuid4(),
            status=status,
            slot=ballot_slot,
            fault="timeline_failure",
        )
    render.assert_called_once()


def test_wire_clock_gap_and_bounded_history() -> None:
    progress = panel._Progress(received=2)
    with patch.object(panel, "time") as clock:
        clock.monotonic_ns.side_effect = [
            1_000_000_000,
            1_000_000_000,
            RuntimeError("private"),
            1_500_000_000,
            1_600_000_000,
        ]
        progress.event("private.started", {})
        progress.event("connection.connect_tcp.started", {})
        progress.event("connection.connect_tcp.complete", {})
        progress.event("connection.connect_tcp.started", {})
        progress.event("connection.connect_tcp.failed", {"exception": ValueError()})
        progress.event("connection.connect_tcp.started", {})
    spans, events = progress._timeline(1, 2)
    assert spans == "connect=0,connect=-,connect=-"
    assert events == (
        "connect:started:0:1000,connect:complete:0:1000,connect:started:-:-,"
        "connect:failed:500:500,connect:started:600:400"
    )
    for _ in range(SAMPLES_PER_RECEIPT):
        progress.event("connection.start_tls.started", {})
    progress.event(
        "connection.start_tls.failed", {"exception": httpx.ReadError("private")}
    )
    lines: list[str] = []
    progress.report(1, 2, panel.ResponseStatus(), lines.append)
    (line,) = lines
    assert "events_omitted=6" in line and "private" not in line
    assert f"events_ms={events}," in line
    assert "first_stage=connect first_reason=unknown" in line


@pytest.mark.parametrize("status", [200, 400, 429, 500, 502, 503])
def test_sdk_response(
    caplog: pytest.LogCaptureFixture, envelope: Row, status: int, ballot_slot: int
) -> None:
    event = _exchange(caplog, envelope, uuid4(), status=status, slot=ballot_slot)
    expected = "panel_initial" if ballot_slot == 24 else "panel_arbitration"
    assert event["panel_stage"] == expected
    assert event["provider_id_state"] == "valid"
    assert event["processing_state"] == "valid" and event["processing_ms"] == "103"


@pytest.mark.parametrize("status", [200, 500])
@pytest.mark.parametrize(
    ("values", "state", "ms"),
    [
        ((), "missing", "-"),
        (("0",), "valid", "0"),
        (("12", "12"), "duplicate", "-"),
        (("12, 34",), "duplicate", "-"),
        (("-12",), "invalid", "-"),
        (("1.25",), "invalid", "-"),
        (("9" * 10,), "invalid", "-"),
        (("private",), "invalid", "-"),
    ],
)
def test_processing_header(
    caplog: pytest.LogCaptureFixture,
    envelope: Row,
    status: int,
    values: tuple[str, ...],
    state: str,
    ms: str,
    ballot_slot: int,
) -> None:
    event = _exchange(
        caplog, envelope, uuid4(), status=status, processing=values, slot=ballot_slot
    )
    assert event["processing_state"] == state and event["processing_ms"] == ms
    assert event["provider_id_state"] == "valid"


@pytest.mark.parametrize("status", [200, 500])
def test_processing_diagnostic_failure_is_inert(
    caplog: pytest.LogCaptureFixture, envelope: Row, status: int, ballot_slot: int
) -> None:
    event = _exchange(
        caplog, envelope, uuid4(), status=status, fault="processing", slot=ballot_slot
    )
    assert event["processing_state"] == "unavailable" and event["processing_ms"] == "-"
    assert event["provider_id_state"] == "valid"


@pytest.mark.parametrize("status", [200, 500])
def test_candidate_metrics_on_the_real_sdk_request(
    caplog: pytest.LogCaptureFixture,
    game: samples._Game,
    status: int,
    ballot_slot: int,
) -> None:
    from game_market_intel.research_reports.quality_pair import experiment_panel_blocks

    packet = samples._packet(
        game, "zh-CN", "first_visible", ballot_slot - 24, empty=False
    )
    candidate = _bind(experiment_panel_blocks.payload(packet.body))
    _exchange(
        caplog,
        candidate,
        uuid4(),
        status=status,
        slot=ballot_slot,
        fault="blocks_metrics",
    )


@pytest.mark.parametrize("status", [200, 500])
@pytest.mark.parametrize("fault", ["metrics", "metrics_failure"])
def test_measurement_receives_actual_sdk_bytes_without_changing_outcome(
    caplog: pytest.LogCaptureFixture,
    envelope: Row,
    status: int,
    fault: str,
    ballot_slot: int,
) -> None:
    from game_market_intel.services import experiment_panel_comparison as comparison

    body = blind_wire.request_body(envelope)
    with patch.object(comparison, "panel_request_metrics") as measure:
        if fault == "metrics_failure":
            measure.side_effect = RuntimeError("private metrics failure")
        else:
            measure.return_value = {"bytes": len(body)}
        event = _exchange(
            caplog, envelope, uuid4(), status=status, fault=fault, slot=ballot_slot
        )
        measure.assert_called_once_with(body)
    assert event["outcome"] == ("read" if status == 200 else "provider_status")


@pytest.mark.parametrize(
    ("identifiers", "state"),
    [
        ((), "missing"),
        ((_ID,), "valid"),
        ((_ID, _ID), "invalid"),
        (("private??",), "invalid"),
        (("req_" + "x" * 161,), "invalid"),
    ],
)
def test_header_evidence(
    caplog: pytest.LogCaptureFixture,
    envelope: Row,
    identifiers: tuple[str, ...],
    state: str,
) -> None:
    event = _exchange(caplog, envelope, uuid4(), identifiers=identifiers)
    assert event["provider_id_state"] == state


@pytest.mark.parametrize(
    ("fault", "outcome"),
    [
        ("headers_disconnect", "connection"),
        ("headers_timeout", "headers_timeout"),
        ("body_disconnect", "response_interrupted"),
        ("body_timeout", "body_timeout"),
        ("body_deadline_error", "request_timeout"),
        ("body_deadline_timeout", "request_timeout"),
    ],
)
def test_interrupted_response(
    caplog: pytest.LogCaptureFixture, envelope: Row, fault: str, outcome: str
) -> None:
    event = _exchange(caplog, envelope, uuid4(), status=200, fault=fault)
    assert event["outcome"] == outcome
    if fault.startswith("body_deadline_"):
        assert event["cleanup"] == fault.replace("body_deadline_", "close_")
    state = "no_headers" if fault.startswith("headers_") else "valid"
    assert event["provider_id_state"] == state


@pytest.mark.parametrize(
    "fault", ["close_error", "close_timeout", "logging", "write_error"]
)
def test_first_error_survives_cleanup(
    caplog: pytest.LogCaptureFixture, envelope: Row, fault: str
) -> None:
    event = _exchange(caplog, envelope, uuid4(), fault=fault)
    assert event["provider_id_state"] == "valid"
    assert event["cleanup"] == (fault if fault.startswith("close_") else "-")


@pytest.mark.parametrize("status", [200, 500])
def test_close_diagnostic_fault(
    caplog: pytest.LogCaptureFixture, envelope: Row, status: int
) -> None:
    fault = "body_deadline_error" if status == 200 else "close_error"
    with patch.object(
        panel._Progress, "note_close", side_effect=RuntimeError("private")
    ) as diagnostic:
        event = _exchange(caplog, envelope, uuid4(), status=status, fault=fault)
    diagnostic.assert_called_once()
    assert event["cleanup"] == "unavailable"
    expected = "request_timeout" if status == 200 else "provider_status"
    assert event["outcome"] == event["first_reason"] == expected


def test_attempt_is_distinct_from_logical_binding(
    caplog: pytest.LogCaptureFixture, envelope: Row
) -> None:
    task = uuid4()
    first = _exchange(caplog, envelope, task)
    second = _exchange(caplog, envelope, task, status=200, fault="logging")
    for key in ("task_tag", "operation_tag", "client_tag", "provider_tag"):
        assert first[key] == second[key]
    assert first["contact_tag"] != second["contact_tag"]
    assert first["attempt_tag"] != second["attempt_tag"]
    other = {**envelope, "metadata": dict(envelope["metadata"])}
    other["metadata"]["gml_operation_id"] = str(uuid4())
    third = _exchange(caplog, other, task)
    assert first["task_tag"] == third["task_tag"]
    for key in ("operation_tag", "client_tag", "provider_tag"):
        assert first[key] != third[key]
    fourth = _exchange(caplog, envelope, task, identifiers=("req_other",))
    assert first["provider_tag"] != fourth["provider_tag"]
    assert first["task_tag"] != _exchange(caplog, other, uuid4())["task_tag"]


@pytest.mark.parametrize("status", [200, 500])
def test_diagnostic_header_failure_is_inert(
    caplog: pytest.LogCaptureFixture, envelope: Row, status: int
) -> None:
    tag = panel._tag

    def failing(kind: str, value: str | UUID | None) -> str:
        if kind == "provider":
            raise ValueError("private observation failed")
        return tag(kind, value)

    with patch.object(panel, "_tag", side_effect=failing):
        event = _exchange(caplog, envelope, uuid4(), status=status)
    assert event["provider_id_state"] == "unavailable"
