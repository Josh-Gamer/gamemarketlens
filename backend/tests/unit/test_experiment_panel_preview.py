"""Exercise the sizing-only host with synthetic session and storage boundaries."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import replace
from datetime import timedelta
from hashlib import sha256
from typing import TYPE_CHECKING
from unittest.mock import MagicMock, Mock
from uuid import uuid4

import pytest

from game_market_intel.api import bff_study_host as adapter
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.research_reports.blind_wire import POLICY, BlindWireError
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    CITATION,
)
from game_market_intel.services import experiment_panel_admission as admission
from game_market_intel.services import experiment_panel_preflight as preflight
from game_market_intel.services.experiment_control import Command
from game_market_intel.services.experiment_panel_runtime import (
    PanelRuntime,
    PreviewReceipt,
)
from game_market_intel.services.experiment_reference_gate import REFERENCE_TTL

if TYPE_CHECKING:
    from test_experiment_panel_queue import _Panel
    from test_experiment_panel_runtime import _grant, _registration
else:
    from tests.unit.test_experiment_panel_queue import _Panel
    from tests.unit.test_experiment_panel_runtime import _grant, _registration


def test_replacement_needs_separate_success_attestation() -> None:
    grant = _grant(_Panel(linked=CITATION))
    assert grant.accepts_profile(replacement=False)
    assert not grant.accepts_profile(replacement=True)
    prior = grant.model_copy(
        update={"preview": True, "seal": digest("preview"), "ticket": uuid4()}
    )
    assert prior.accepts_profile(replacement=True)
    assert not prior.accepts_profile(replacement=False)
    event = digest("synthetic verified success")
    scope = prior.preview_scope()
    proof = PreviewReceipt(
        preview_seal=prior.seal,
        event_digest=event,
        scope=scope,
        binding=digest(
            [
                "panel-replacement-v1",
                scope,
                prior.seal,
                event,
                grant.seal,
                str(grant.ticket),
                grant.history,
                grant.projection,
            ]
        ),
    )
    live = grant.model_copy(update={"receipt": proof})
    assert live.accepts_profile(replacement=True)
    assert not live.accepts_profile(replacement=False)
    for change in (
        {"preview": True},
        {"ticket": uuid4()},
        {"release": "f" * 40},
        {"approval": digest("unrelated approval")},
        {"projection": digest("other projection")},
        {"lanes": tuple(reversed(grant.lanes))},
        {"receipt": proof.model_copy(update={"event_digest": digest("stale")})},
    ):
        assert not live.model_copy(update=change).accepts_profile(replacement=True)


class _Preview:
    """An authenticated, non-executable service."""

    def __init__(self, mp: pytest.MonkeyPatch) -> None:
        self.job = job = _Panel(linked=CITATION)
        self.grant = grant = _grant(job).model_copy(update={"preview": True})
        packet = _registration(job)
        packet.scope = job.packet.scope
        self.factory = MagicMock()
        self.tx = self.factory.return_value.__enter__.return_value
        self.read = self.tx.evaluation.panel_research
        body = b"synthetic"
        self.read.side_effect = [
            (("first_entry", 1, 1, {}, value),)
            for value in (body, sha256(body).digest())
        ]
        bridge = replace(job.bridge, registration=packet, factory=self.factory)
        old = job.lane()
        roster = Mock(registration=grant.seal, synthetic=False)
        study = replace(old.study, bridge=bridge, roster=roster, panel=grant)
        review = Mock(order=Mock(lanes=(Mock(retained=Mock()),)))
        self.lane = replace(old, study=study, review=review)
        self.bind = Mock(return_value=study)
        mp.setattr(adapter.Host, "bind", self.bind)
        self.observer = Mock()
        mp.setattr(adapter, "BffResearchObservation", lambda: self.observer)
        prior = Mock(), Mock(prior_ordered=Mock()), Mock(), Mock()
        mp.setattr(admission, "_history", Mock(return_value=prior))
        mp.setattr(admission, "_project", Mock())
        self.size = preflight.Measurement(33, 300_000, POLICY.limit)
        self.measure = Mock(return_value=self.size)
        mp.setattr(preflight, "measure", self.measure)
        self.panel = PanelRuntime(grant, packet, job.queue, job.clock)
        self.client = Mock()
        self.host = adapter.Host(
            Mock(repair=None),
            grant.trial,
            self.factory,
            job.clock,
            Mock(),
            self.client,
            adapter.Continuation(Mock(), lambda _: self.lane),
            self.client,
            self.panel,
        )
        self.auth = Mock()
        self.cancelled = Mock(return_value=False)

    def run(self, action: str = "read", **fields: object) -> dict[str, object]:
        command = Command.model_validate(
            {
                "experiment": "controlled-pair-v1",
                "action": action,
                "registration": self.grant.seal,
                **fields,
            }
        )
        proof = self.job.proof
        return self.host.handle(
            command, proof.owner, proof.session, self.auth, self.cancelled
        )


@pytest.fixture
def check(monkeypatch: pytest.MonkeyPatch) -> Iterator[_Preview]:
    case = _Preview(monkeypatch)
    try:
        yield case
    finally:
        case.host.close()
    case.client.assert_not_called()
    case.tx.commit.assert_not_called()
    assert not case.panel._started


def test_no_pickup_discovery_or_execution(check: _Preview) -> None:
    host, proof = check.host, check.job.proof
    with authorization_scope(proof):
        host.activate(check.job.engine)
        found = host.locate(proof.owner, proof.session, check.auth, check.cancelled)
        assert found == {"found": False}
        check.bind.reset_mock()
        for action in ("stage", "register"):
            with pytest.raises(PermissionError):
                check.run(action)
        fields = dict(ticket=check.grant.ticket, expected="f" * 64)
        with pytest.raises(PermissionError):
            check.run("enter", lane="0", permission=uuid4(), **fields)
        with pytest.raises(PermissionError):
            check.run("advance", **fields)
        with pytest.raises(PermissionError):
            check.run(registration="1" * 64)
        with pytest.raises(PermissionError):
            admission.position(check.lane, check.grant)
        with pytest.raises(PermissionError):
            admission.preview(check.lane, _grant(check.job))
    check.bind.assert_not_called()
    check.factory.assert_not_called()
    check.measure.assert_not_called()


def test_manual_check_requires_session_and_unique_reader(check: _Preview) -> None:
    with pytest.raises(admission.PreviewDenied) as denied:
        check.run()
    assert denied.value.stage == "history"
    assert isinstance(denied.value.__cause__, PermissionError)
    assert str(denied.value.__cause__) == "Inactive panel session."
    check.factory.assert_not_called()
    with authorization_scope(check.job.proof):
        with check.host._preview, pytest.raises(PermissionError):
            check.run()
        assert check.run() == {"status": "previewed"}
    check.auth.assert_called_once_with()
    check.observer.panel_preview.assert_called_once_with(33, 300_000, POLICY.limit)
    assert [call.kwargs for call in check.read.call_args_list] == [
        {"bodies": True, "preview": True},
        {"bodies": False, "preview": True},
    ]
    assert check.factory.call_count == 2
    check.measure.assert_called_once()


@pytest.mark.parametrize("failure", ["revoked", "cancelled", "changed"])
def test_recheck_before_success(check: _Preview, failure: str) -> None:
    if failure == "revoked":
        check.auth.side_effect = PermissionError
    elif failure == "cancelled":
        check.cancelled.return_value = True
    else:
        check.read.side_effect = [(("panel", 0, 1, {"held": x}, None),) for x in (1, 2)]
    with authorization_scope(check.job.proof), pytest.raises(PermissionError):
        check.run()
    assert check.read.call_count == 2
    check.observer.panel_preview.assert_not_called()
    assert not check.host._preview.locked()


@pytest.mark.parametrize("offset", [-1, 0, 1])
def test_time_includes_sizing_and_readback(check: _Preview, offset: int) -> None:
    def elapsed(*_: object) -> preflight.Measurement:
        check.job.now += REFERENCE_TTL + timedelta(microseconds=offset)
        return check.size

    check.measure.side_effect = elapsed
    with authorization_scope(check.job.proof):
        if offset < 0:
            assert check.run() == {"status": "previewed"}
        else:
            with pytest.raises(admission.PanelPreviewError) as error:
                check.run()
            assert error.value.stage == "deadline"
            assert isinstance(error.value.__cause__, TimeoutError)
            check.observer.panel_preview.assert_not_called()
    assert check.read.call_count == 2


def test_oversize_request_never_gets_a_receipt(check: _Preview) -> None:
    check.measure.side_effect = BlindWireError("request_size", POLICY.limit + 1)
    with authorization_scope(check.job.proof):
        with pytest.raises(admission.PanelPreviewError) as error:
            check.run()
    assert error.value.stage == "candidates"
    assert error.value.__cause__ is check.measure.side_effect
    check.read.assert_called_once()
    check.observer.panel_preview.assert_not_called()
    assert not check.host._preview.locked()
