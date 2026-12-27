"""Only code-owned reasons and locations may cross the diagnostic boundary."""

from __future__ import annotations

import asyncio
import json
from typing import TYPE_CHECKING, Any
from uuid import uuid4

import pytest

from game_market_intel.api.bff_research_observation import BffResearchObservation
from game_market_intel.identity.igdb import IgdbProjectionError
from game_market_intel.identity.models import IdentityCandidate
from game_market_intel.identity.service import IdentityServiceError
from game_market_intel.research_reports import blind_wire
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    CHOICE,
)
from game_market_intel.research_reports.quality_pair.experiment_release import (
    ScreenedIdentity,
)
from game_market_intel.services.experiment_panel_admission import PanelPreviewError
from game_market_intel.services.experiment_timing import monitor

if TYPE_CHECKING:
    import test_experiment_panel_preview as preview
    from test_experiment_custody import ready
    from test_experiment_panel_queue import _Panel
    from test_experiment_panel_runtime import _grant
else:
    from tests.unit import test_experiment_panel_preview as preview
    from tests.unit.test_experiment_custody import ready
    from tests.unit.test_experiment_panel_queue import _Panel
    from tests.unit.test_experiment_panel_runtime import _grant


check = preview.check


def observe(error: Exception) -> dict[str, Any]:
    records: list[str] = []
    BffResearchObservation(records.append).study_failure(error)
    (line,) = records
    for private in ("synthetic", "Orchard", "123456", "sentinel", ".py", "https:"):
        assert private not in line
    record: dict[str, Any] = json.loads(line)
    assert record["event"] == "study_failure"
    assert len(record["locations"]) <= 12
    return record


@pytest.mark.parametrize(
    ("fault", "message", "component"),
    [
        ("missing", "Missing store", "experiment_custody"),
        ("ambiguous", "Ambiguous", "experiment_custody"),
        ("platform", "platform", "experiment_target"),
        ("title", "title", "experiment_target"),
        ("release", "Unconfirmed game release", "experiment_release"),
        ("early", "Invalid provider release evidence", "experiment_release"),
        ("projection", "identity_response_invalid", "identity.service"),
    ],
)
def test_identity_failure_boundaries(
    monkeypatch: pytest.MonkeyPatch, fault: str, message: str, component: str
) -> None:
    run, guard, provider, issued = ready(monkeypatch, maximum=3)
    provider.ambiguous = fault == "ambiguous"
    original = ScreenedIdentity.project_candidates
    projections = 0

    def project(*args: Any, **kwargs: Any) -> tuple[IdentityCandidate, ...]:
        nonlocal projections
        projections += 1
        if fault == "projection":
            raise IgdbProjectionError("external_games")
        if fault == "release":
            adapter, rows, request = args
            # Missing overall status alone no longer negates an explicit
            # Windows Full Release. Remove both proofs at the source.
            rows = [
                {
                    k: v
                    for k, v in row.items()
                    if k not in ("game_status", "release_dates")
                }
                for row in rows
            ]
            args = (adapter, rows, request)
        items = original(*args, **kwargs)
        changes: dict[str, dict[str, object]] = {
            "missing": {"external_ids": ()},
            "platform": {"platforms": ()},
            "title": {"canonical_title": "sentinel"},
            "early": {"entity_status": "Early Access"},
        }
        update = changes.get(fault, {})
        return tuple(item.model_copy(update=update) for item in items)

    monkeypatch.setattr(ScreenedIdentity, "project_candidates", project)
    with pytest.raises((ValueError, IdentityServiceError), match=message) as raised:
        asyncio.run(run.root(guard.scope.lookup, ()))
    assert projections == 1
    receipt = observe(raised.value)
    locations = {label for label, line in receipt["locations"] if line > 0}
    assert any(component in label for label in locations)
    if fault in ("release", "early"):
        assert "services.experiment_custody" in locations
    if fault == "projection":
        assert receipt["reason"] == "identity_response_invalid"
        assert receipt["projection"] == "external_games"
    else:
        assert receipt["reason"] == "validation"
        assert receipt["projection"] is None
    assert issued == [1, 2, 3, 4]
    assert provider.revoke == provider.search == 1
    with pytest.raises(JointStop, match="dispatch_unknown"):
        asyncio.run(run.root(guard.scope.lookup, ()))
    assert issued == [1, 2, 3, 4]
    assert projections == 1


def test_missing_overall_with_windows_full_remains_eligible(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run, guard, provider, issued = ready(monkeypatch)
    original = ScreenedIdentity.project_candidates

    def project(*args: Any, **kwargs: Any) -> tuple[IdentityCandidate, ...]:
        adapter, rows, request = args
        without = [{k: v for k, v in row.items() if k != "game_status"} for row in rows]
        return original(adapter, without, request, **kwargs)

    monkeypatch.setattr(ScreenedIdentity, "project_candidates", project)
    root = asyncio.run(run.root(guard.scope.lookup, ()))
    item = root.intake.found.candidates[0]
    # The legacy display infers a release. It cannot invent an overall label.
    assert item.entity_status == "released"
    evidence = item.release_context.assessment
    assert evidence and evidence.overall is None and evidence.windows_full == 1
    assert evidence.verdict == "supported" and evidence.source == "igdb"
    assert provider.search == 1
    assert issued == [1, 2, 3, 4, 14, 15, 16, *range(5, 14)]


def test_untrusted_errors_and_failed_sink() -> None:
    private = "https://sentinel.invalid/token"
    error = IdentityServiceError("identity_response_invalid", private, 502)
    try:
        raise error from IgdbProjectionError(private)
    except IdentityServiceError as caught:
        assert observe(caught)["projection"] == "projection"
    assert observe(JointStop("source_permission"))["reason"] == "source_permission"
    nested = RuntimeError(private)
    nested.__cause__ = nested
    assert observe(nested)["reason"] == "unknown"

    def unavailable(line: str) -> None:
        raise OSError(private)

    recorder = BffResearchObservation(unavailable)
    recorder.study_failure(nested)
    recorder.study_failure(PanelPreviewError("readback"))


def test_panel_preview_reports_only_verified_counts() -> None:
    lines: list[str] = []
    reporter = BffResearchObservation(lines.append)
    limit = blind_wire.POLICY.limit
    reference = str(uuid4())
    with monitor(reporter.study_timing, request_id=reference):
        for largest in (1, limit):
            reporter.panel_preview(33, largest, limit)
    assert len(lines) == 2
    for line, size in zip(lines, (1, limit), strict=True):
        event = json.loads(line)
        assert event.keys() == {
            "receipt",
            "boot",
            "sequence",
            "utc",
            "event",
            "request_id",
            "candidates",
            "largest",
            "limit",
        }
        assert event["event"] == "study_panel_preview"
        assert event["request_id"] == reference
        assert (event["candidates"], event["largest"], event["limit"]) == (
            33,
            size,
            limit,
        )
    invalid: tuple[tuple[Any, Any, Any], ...] = (
        (32, 1, limit),
        (34, 1, limit),
        (33.0, 1, limit),
        (33, True, limit),
        (33, "synthetic", limit),
        (33, 0, limit),
        (33, limit + 1, limit),
        (33, 1, float(limit)),
        (33, 1, limit + 1),
    )
    for args in invalid:
        with pytest.raises(ValueError, match="Invalid panel preview"):
            reporter.panel_preview(*args)
    assert len(lines) == 2


@pytest.mark.parametrize(
    "stage",
    ["authority", "history", "projection", "candidates", "readback", "deadline"],
)
def test_panel_preview_phase_survives_wrapping(stage: str) -> None:
    wrapped = RuntimeError("sentinel")
    wrapped.__cause__ = PanelPreviewError(stage)
    receipt = observe(wrapped)
    assert receipt["phase"] == stage
    assert receipt["reason"] == "unknown"
    assert "request_bytes" not in receipt and "limit" not in receipt


@pytest.mark.parametrize(
    ("fault", "reason"),
    [
        ("schema", "structure"),
        ("scope", "binding"),
        ("cost", "cost_policy"),
        ("type", "internal"),
        ("lookup", "internal"),
        ("expiry", "timeout"),
    ],
)
def test_preview_refusals_preserve_phase_and_reason(
    check: preview._Preview, fault: str, reason: str
) -> None:
    from game_market_intel.authentication.business_session import authorization_scope
    from game_market_intel.services import experiment_panel_preflight as preflight
    from game_market_intel.services.experiment_reference_gate import REFERENCE_TTL

    def reject(*_: object) -> preflight.Measurement:
        if fault == "expiry":
            check.job.now += REFERENCE_TTL
            return check.size
        if fault == "schema":
            preflight._schema({"$ref": "#/$defs/sentinel"})
            pytest.fail("Unknown reference passed preflight.")
        raise {
            "scope": ValueError("sentinel"),
            "cost": ResearchCostUnavailable("risk_budget"),
            "type": TypeError("sentinel"),
            "lookup": KeyError("sentinel"),
        }[fault]

    check.measure.side_effect = reject
    with authorization_scope(check.job.proof), pytest.raises(PanelPreviewError) as err:
        check.run()
    check.observer.panel_preview.assert_not_called()
    outer = RuntimeError("sentinel")
    outer.__cause__ = err.value
    for failure in (err.value, outer):
        record = observe(failure)
        assert record["phase"] == ("readback" if fault == "expiry" else "candidates")
        assert record["reason"] == reason
        assert {"request_bytes", "limit"}.isdisjoint(record)
        assert "risk_budget" not in json.dumps(record)


@pytest.mark.parametrize(
    ("fault", "reason"),
    [
        ("ok", ""),
        ("partial", "receipt_missing"),
        ("missing", "receipt_missing"),
        ("extra", "receipt_duplicate"),
        ("repeated", "receipt_duplicate"),
        ("malformed", "receipt_invalid"),
        ("position", "receipt_binding"),
        ("size", "receipt_binding"),
        ("digest", "receipt_digest"),
        ("permission", "permission"),
        ("late", "timeout"),
        ("final", "receipt_missing"),
        ("changed", "receipt_digest"),
        ("expired", "timeout"),
    ],
)
def test_final_preview_transaction(
    monkeypatch: pytest.MonkeyPatch, fault: str, reason: str
) -> None:
    from unittest.mock import Mock

    from game_market_intel.authentication.business_session import authorization_scope
    from game_market_intel.services.experiment_panel_admission import PreviewDenied
    from game_market_intel.services.experiment_panel_comparison import Comparison, Unit
    from game_market_intel.services.experiment_reference_gate import REFERENCE_TTL

    job = _Panel(linked=CHOICE)
    grant = _grant(job).model_copy(
        update=dict(version="independent-panel-v6d", receipt=None, execution="9" * 64)
    )
    monkeypatch.setattr(preview, "_Panel", Mock(return_value=job))
    monkeypatch.setattr(preview, "_grant", Mock(return_value=grant))
    case = preview._Preview(monkeypatch)
    units = tuple(
        Unit(n, case.size.largest, grant.projection, f"sentinel{n}")
        for n in range(4, 37, 3)
    )
    monkeypatch.setattr(
        Comparison,
        "binding",
        Mock(return_value=units[:-1] if fault == "partial" else units),
    )
    first, final = case.read.side_effect
    responses = [first, *((u.receipt(),) for u in units), final]
    last = units[-1].receipt()
    fields = last[3]
    wrong = {
        "missing": (),
        "extra": (last, last),
        "repeated": (units[-2].receipt(),),
        "malformed": (("sentinel",),),
        "position": ((last[0], 37, *last[2:]),),
        "size": ((*last[:3], dict(fields, size=1), None),),
        "digest": ((*last[:3], dict(fields, binding="sentinel"), None),),
    }
    if fault in wrong:
        responses[-2] = wrong[fault]
    if fault == "final":
        responses[-1] = ()
    if fault == "changed":
        responses[-1] = ((*final[0][:4], b"0" * 32),)

    def read(*args: object, **kwargs: object) -> object:
        count = case.read.call_count
        if fault == "permission" and count == 12:
            raise PermissionError("sentinel")
        if (fault == "late" and count == 12) or (fault == "expired" and count == 13):
            job.now += REFERENCE_TTL
        return responses[count - 1]

    case.read.side_effect = read
    try:
        with authorization_scope(job.proof):
            if not reason:
                assert case.run() == {"status": "previewed"}
                case.observer.panel_preview.assert_called_once()
            else:
                events: list[str] = []
                reporter = BffResearchObservation(events.append)
                with pytest.raises((PreviewDenied, PanelPreviewError)) as failed:
                    reporter.study_request("read", Mock(side_effect=case.run))
                assert "sentinel" not in "".join(events)
                first, timeline = map(json.loads, events)
                assert timeline["first_reason"] == first["reason"] == reason
                receipt = observe(failed.value)
                phase = "deadline" if fault == "expired" else "readback"
                assert (receipt["phase"], receipt["reason"]) == (phase, reason)
                case.observer.panel_preview.assert_not_called()
        expected = 13 if fault in {"ok", "expired", "final", "changed"} else 12
        assert case.read.call_count == (1 if fault == "partial" else expected)
        assert case.factory.call_count == case.read.call_count
        assert not case.panel._started
        case.client.assert_not_called()
        case.tx.commit.assert_not_called()
    finally:
        case.host.close()


@pytest.mark.parametrize(
    "code", ["request_size", "sdk_body", "sdk_version", "sdk_shape"]
)
def test_wire_failure_in_preview_preserves_the_rejection(
    code: blind_wire.WireCode,
) -> None:
    limit = blind_wire.POLICY.limit
    size = {"request_size": limit + 1, "sdk_body": limit}.get(code)
    wire = blind_wire.BlindWireError(code, size)
    cost = ResearchCostUnavailable()
    cost.__cause__ = wire
    phase = PanelPreviewError("candidates")
    phase.__cause__ = cost
    outer = RuntimeError("sentinel")
    outer.__cause__ = phase
    for fault in (wire, cost, phase, outer):
        record = observe(fault)
        assert record["reason"] == code
        assert record["limit"] == limit
        assert record.get("request_bytes") == size
        assert record.get("phase") == (
            "candidates" if fault in (phase, outer) else None
        )


def test_panel_diagnostics_are_finite_and_never_follow_implicit_context() -> None:
    class Label(str):
        pass

    wire = blind_wire.BlindWireError("sdk_body", 1)
    invalid: Any = wire
    invalid.limit = "synthetic"
    for value in (True, 1.0, -1, 2**64, "sentinel"):
        invalid.size = value
        event = observe(wire)
        assert event["reason"] == "sdk_body"
        assert "request_bytes" not in event and "limit" not in event
    phase: Any = PanelPreviewError("history")
    phase.__cause__ = wire
    for label in ("sentinel", Label("sdk_body"), ["synthetic"]):
        invalid.code = label
        phase.stage = Label("history")
        event = observe(phase)
        assert event["reason"] == "validation"
        assert {"phase", "request_bytes", "limit"}.isdisjoint(event)
    fault = PermissionError("sentinel")
    fault.__context__ = PanelPreviewError("deadline")
    assert observe(fault)["reason"] == "permission" and "phase" not in observe(fault)
    fault.__cause__ = fault
    assert "phase" not in observe(fault)
    nested: Exception = blind_wire.BlindWireError("request_size", 524_289)
    for _ in range(8):
        wrapper = RuntimeError("sentinel")
        wrapper.__cause__ = nested
        nested = wrapper
    assert observe(nested)["reason"] == "unknown"
