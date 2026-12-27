"""Exercise the production preview wrapper and redaction on synthetic custody."""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, get_args
from unittest.mock import Mock
from uuid import UUID, uuid4, uuid5

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from starlette.responses import Response

from game_market_intel.api import bff_quality_study as study
from game_market_intel.api.bff_research_observation import BffResearchObservation
from game_market_intel.api.request_diagnostics import RequestDiagnostics
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.research_reports.controlled_research import (
    calibrated_cost_policy,
)
from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.quality_pair.content import Row
from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    CHOICE,
)
from game_market_intel.research_reports.quality_pair.experiment_rounds import CitedPanel
from game_market_intel.services import experiment_panel_admission as admission
from game_market_intel.services import experiment_panel_preflight as preflight
from game_market_intel.services.experiment_panel_runtime import PanelGrant
from game_market_intel.services.experiment_review import ReviewCall
from game_market_intel.services.experiment_successor import Successor
from tools.verification import citation_panel_fixture as probe

if TYPE_CHECKING:
    import test_experiment_panel_preview as preview
    from test_experiment_panel_inline import _PRIVATE, _fault
    from test_experiment_panel_queue import _Panel
    from test_experiment_panel_runtime import _grant
else:
    from tests.unit import test_experiment_panel_preview as preview
    from tests.unit.test_experiment_panel_inline import _PRIVATE, _fault
    from tests.unit.test_experiment_panel_queue import _Panel
    from tests.unit.test_experiment_panel_runtime import _grant


@pytest.fixture(scope="module")
def projection() -> CitedPanel:
    # Reuse only frozen synthetic materials. Each case gets its own grant,
    # preview host, transactions, diagnostics and candidate generation.
    source = probe._original(uuid4(), uuid4())
    return probe._projection(
        source, uuid4(), source.batch.closes + timedelta(hours=1), CHOICE
    ).build()


def _candidate(call: ReviewCall, ticket: UUID, orientations: list[str]) -> int:
    """Check the actual operation and both assignments, including final arbitration."""
    orientations.append(call.ask.packet.assignment.candidate)
    n = len(orientations)
    position = 4 + (n - 1) // 2
    assert call.binding.operation_id == uuid5(ticket, f"blind-v1/{position}")
    if n % 2 == 0:
        assert set(orientations[-2:]) == {"left", "right"}
    if n in (65, 66):
        assert position == 36 and call.ask.ordinal == 18
    return n


def _break_packet(envelope: Row, fault: str) -> None:
    fields = envelope["text"]["format"]["schema"]["properties"]
    assert "packet" in fields
    if fault == "schema_expansion":
        changed = {"type": "string", "enum": [_PRIVATE]}
        assert fields["packet"] != changed
        fields["packet"] = changed
    else:
        assert fault in ("schema_reference", "many", "sink")
        fields["packet"] = {"$ref": "#/$defs/" + _PRIVATE}
        # Later prompt errors must not mask the structural failure.
        envelope["instructions"] = _PRIVATE
        if fault == "many":
            envelope["input"] = _PRIVATE


@pytest.mark.parametrize(
    ("fault", "stop"),
    [(rule, 1) for rule in get_args(preflight.PanelSchemaRule.__value__)]
    + [
        ("many", 1),
        ("sink", 1),
        ("schema_reference", 2),
        ("schema_expansion", 65),
        ("many", 66),
        ("sink", 66),
        ("ok", 66),
    ],
)
def test_preview_rule_end_to_end(
    monkeypatch: pytest.MonkeyPatch, projection: CitedPanel, fault: str, stop: int
) -> None:
    # Only the historical version permits unreachable menu definitions.
    inline = fault != "schema_unused"
    version = "independent-panel-v6c" if inline else "independent-panel-v6b"
    job = _Panel(linked=CHOICE)
    grant = _grant(job).model_copy(
        update=dict(version=version, receipt=None, execution="9" * 64)
    )
    monkeypatch.setattr(preview, "_Panel", Mock(return_value=job))
    monkeypatch.setattr(preview, "_grant", Mock(return_value=grant))
    project, measure = admission._project, preflight.measure
    case = preview._Preview(monkeypatch)
    monkeypatch.setattr(admission, "_project", project)
    monkeypatch.setattr(admission, "project_panel", Mock(return_value=projection))

    def synthetic(
        panel: CitedPanel, ticket: UUID, policy: ResearchCostPolicy
    ) -> preflight.Measurement:
        # The synthetic case requires the synthetic calibration. The host
        # checks the normal account/session policy at both storage reads.
        assert ticket == grant.ticket and policy is job.bridge.policy
        assert panel.inline is inline and panel.execution == grant.execution
        return measure(panel, ticket, calibrated_cost_policy(synthetic=True))

    case.measure.side_effect = synthetic
    proof = job.proof
    logs: list[str] = []
    refused: list[str] = []
    secrets = {_PRIVATE, str(proof.owner), str(grant.ticket), grant.seal}
    original = ReviewCall.envelope
    orientations: list[str] = []
    rule = "schema_reference" if fault in ("many", "sink") else fault

    def inject(call: ReviewCall) -> Row:
        envelope = original(call)
        n = _candidate(call, grant.ticket, orientations)
        assert call.ask.inline is inline
        secrets.update({call.ask.packet.code, call.binding.request_sha256})
        if fault == "ok" or n < stop:
            return envelope
        assert n == stop
        if stop > 1:
            _break_packet(envelope, fault)
            return envelope
        if fault == "many":
            _fault(envelope, "schema_inputs")
            _fault(envelope, "schema_expansion")
        if inline:
            _fault(envelope, rule)
        else:
            form = envelope["text"]["format"]
            form["schema"]["$defs"][_PRIVATE] = {"type": "string"}
        return envelope

    real_preview = admission.preview

    def observe(
        lane: Successor, token: PanelGrant, *, started: datetime
    ) -> tuple[preflight.Measurement, datetime]:
        # Observe the actual wrapped exception before the HTTP handler
        # translates it. Never manufacture a cause or call the sink here.
        try:
            return real_preview(lane, token, started=started)
        except admission.PanelPreviewError as error:
            assert error.stage == "candidates"
            cause = error.__cause__
            assert isinstance(cause, preflight.PanelSchemaError)
            refused.append(cause.code)
            raise

    lost: list[str] = []

    def sink(line: str) -> None:
        if fault == "sink" and json.loads(line)["event"] == "study_failure":
            lost.append(line)
            raise OSError(_PRIVATE)
        logs.append(line)

    monkeypatch.setattr(ReviewCall, "envelope", inject)
    monkeypatch.setattr(admission, "preview", observe)
    monkeypatch.setattr(study, "_OBSERVATION", BffResearchObservation(sink))
    identity = Mock(
        user_id=proof.owner,
        session_id=proof.session,
        idle_expires_at=proof.admission_deadline,
        absolute_expires_at=proof.deadline,
    )
    monkeypatch.setattr(study, "authorize_strategy", Mock(return_value=identity))
    app = FastAPI()
    runtime = Mock()
    runtime.strategy.controlled_study = case.host
    path = "/api/v1/quality-study"

    @app.post(path)
    async def endpoint(request: Request) -> Response:
        with authorization_scope(proof):
            return await study.quality_study_request(
                request, runtime, Mock(), int(request.headers["content-length"])
            )

    reference = str(uuid4())
    try:
        with TestClient(RequestDiagnostics(app, logs.append)) as browser:
            reply = browser.post(
                path,
                json=dict(
                    experiment="controlled-pair-v1",
                    action="read",
                    registration=grant.seal,
                ),
                headers={"X-GML-Request-ID": reference},
            )
    finally:
        case.host.close()

    # Only read-only panel projections may reach the storage boundary.
    reads = 2 if fault == "ok" else 1
    assert [c[0] for c in case.tx.method_calls] == ["evaluation.panel_research"] * reads
    assert case.factory.call_count == reads
    assert all(c.kwargs["preview"] is True for c in case.read.call_args_list)
    assert not case.client.mock_calls and not case.panel._started
    case.tx.commit.assert_not_called()
    job.committed.assert_not_called()
    case.measure.assert_called_once()
    public = reply.text + str(reply.headers)
    assert all(s not in public + "".join(logs + lost) for s in secrets)
    assert "schema_" not in public
    rows = [json.loads(line) for line in logs]
    assert all(r["request_id"] == reference for r in rows)
    (summary,) = [r for r in rows if r["event"] == "study_request"]
    failures = [r for r in rows if r["event"] == "study_failure"]
    assert "schema_rule" not in summary
    assert summary["response_status"] == reply.status_code
    if fault == "ok":
        assert not failures and not refused and not lost
        assert reply.status_code == 200 and len(orientations) == 66
        assert reply.json()["data"] == {"status": "previewed"}
        assert summary["first_stop"] is None
        case.observer.panel_preview.assert_called_once()
        return
    assert refused == [rule] and len(orientations) == stop
    assert reply.status_code == 503
    case.observer.panel_preview.assert_not_called()
    assert summary["first_stop"] == "candidates"
    assert summary["first_reason"] == "structure"
    assert bool(lost) is (fault == "sink")
    (failure,) = failures + [json.loads(line) for line in lost]
    assert failure["schema_rule"] == rule and failure["reason"] == "structure"
    assert failure["request_id"] == reference
