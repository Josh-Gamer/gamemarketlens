"""Only confirmed lack of an observation can free a scheduled product read."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
from itertools import chain, repeat
from typing import TYPE_CHECKING
from unittest.mock import Mock
from uuid import UUID, uuid4

import httpx
import pytest
from pydantic import SecretStr
from sqlalchemy.engine import Engine

from game_market_intel import igdb_maintenance
from game_market_intel.api import bff_product_channel as channel
from game_market_intel.api import bff_provider_report as report
from game_market_intel.api import bff_provider_window as provider
from game_market_intel.api.bff_http_common import BffWorkerExecutor
from game_market_intel.api.bff_joint_config import IGDB_KEYS, JointKeySource
from game_market_intel.api.bff_lookup_host import Host
from game_market_intel.api.bff_provider_competition import ReviewedCompetition
from game_market_intel.api.bff_provider_window import Controller, Discovery, Window
from game_market_intel.api.bff_study_config import RELEASE
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.identity.service import IdentityCredentials
from game_market_intel.research_reports.cost_policy import ResearchCostUncertain
from game_market_intel.research_reports.joint_contract import STREAMS, JointStop
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.services.competition_collection import collect_competition
from game_market_intel.services.durable_source_scheduler import DurableSourceScheduler
from game_market_intel.services.experiment_turn import Unconfirmed
from game_market_intel.services.joint_game_evidence import (
    JointCollectorResources,
    JointGameEvidenceService,
)
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.source_scheduling import SourceTurnResult, SourceWork, TurnAction
from game_market_intel.sources.competition_history_source import (
    CompetitiveHistorySource,
)
from game_market_intel.sources.competition_profile_source import (
    CompetitiveProfileSource,
)
from game_market_intel.storage.postgresql.joint_sources import JointRun
from game_market_intel.storage.postgresql.product_observation_catalog import CONTRACT
from tools.verification.itad_fixtures import KEY as ITAD_KEY
from tools.verification.joint_fixtures import JointFixtures
from tools.verification.opencritic_fixtures import KEY as CRITIC_KEY

if TYPE_CHECKING:
    import test_joint_game_evidence as joint
    from test_automatic_collection_flow import CollectionTransactions
    from test_competition_collection import setup
    from test_private_source_failures import Admission
    from test_product_channel import sample
    from test_strategy_core import NOW
else:
    from tests.unit import test_joint_game_evidence as joint
    from tests.unit.test_automatic_collection_flow import CollectionTransactions
    from tests.unit.test_competition_collection import setup
    from tests.unit.test_private_source_failures import Admission
    from tests.unit.test_product_channel import sample
    from tests.unit.test_strategy_core import NOW


class Turns:
    """Use the production scheduler with synthetic enter and close receipts."""

    def __init__(self) -> None:
        self.live: set[UUID] = set()
        self.lose_close = False
        self.gate = SourceAcquisitionGate(
            scheduler=DurableSourceScheduler(self.command, BffWorkerExecutor())
        )

    def command(self, work: SourceWork, action: TurnAction) -> SourceTurnResult:
        if action == "enter":
            assert work.request not in self.live
            self.live.add(work.request)
            return SourceTurnResult("running", int(work.service_seconds * 1000))
        assert action in ("finish", "cancel")
        self.live.remove(work.request)
        if self.lose_close:
            raise ResearchCostUncertain()
        return SourceTurnResult("closed")


def installed(monkeypatch: pytest.MonkeyPatch, at: datetime) -> tuple[Discovery, Mock]:
    """Install the hold before the opening time."""
    window = Window(
        pin="1" * 64,
        authorization="2" * 64,
        starts=at,
        ends=at + timedelta(seconds=2),
        purpose="product",
        uses=("ordinary", "discovery", "reference"),
        identities=(),
        turns=10,
        period_seconds=600,
    )
    hold = igdb_maintenance.IssuanceHold()
    hold.bind(window.pin)
    monkeypatch.setattr(igdb_maintenance, "issuance", hold)
    clock = Mock()
    clock.now.return_value = at - timedelta(seconds=1)
    monkeypatch.setattr(provider, "datetime", clock)
    monkeypatch.setattr(report, "datetime", clock)
    monkeypatch.setattr(provider, "check_admission", Mock())
    keys = JointKeySource(
        {RELEASE: "a" * 40, IGDB_KEYS[0]: "synthetic", IGDB_KEYS[1]: "synthetic"}
    )
    controller = Controller.from_product_hold(window.model_dump_json())
    owner = controller.connect(
        {CONTRACT},
        uuid4(),
        keys,
        Mock(spec=Engine, echo=False, hide_parameters=True),
        SecretStr("synthetic"),
    )
    assert owner is not None and not owner.active()
    clock.now.return_value = at
    assert owner.active()
    monkeypatch.setattr(Host, "run", Mock(side_effect=AssertionError("no issuance")))
    return owner, clock


def test_channel_local_expiry_precedes_sql_only_with_valid_session(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    item, host, proof, query = sample(monkeypatch)
    window = item.window.model_copy(
        update={"ends": proof.deadline - timedelta(minutes=2)}
    )
    session = Mock(side_effect=AssertionError("no claim transaction"))
    monkeypatch.setattr(channel, "Session", session)
    with authorization_scope(proof):
        with pytest.raises(channel.Unavailable):
            channel.take(host, window, query, proof.session)
        with pytest.raises(Unconfirmed) as mismatch:
            channel.take(host, window, query, uuid4())
        assert not isinstance(mismatch.value, channel.Unavailable)
    session.assert_not_called()


@pytest.mark.parametrize(
    "state", ["early", "expired", "worker", "absent", "lost", "claimed"]
)
def test_joint_only_skips_before_claim(
    monkeypatch: pytest.MonkeyPatch, state: str
) -> None:
    owner, clock = installed(monkeypatch, joint.NOW)
    if state == "early":
        clock.now.return_value = owner.window.starts - timedelta(seconds=1)
    if state == "expired":
        clock.now.return_value = owner.window.ends
    if state == "worker":
        clock.now.side_effect = chain([joint.NOW] * 2, repeat(owner.window.ends))
    claim = Mock(side_effect=channel.Unavailable())
    if state == "lost":
        claim.side_effect = Unconfirmed()
    if state == "claimed":
        claim.side_effect = None
        # Even the same exception after a committed draw cannot become a skip.
        monkeypatch.setattr(Window, "bind", Mock(side_effect=channel.Unavailable()))
    monkeypatch.setattr(channel, "take", claim)
    fixtures, admission, model = JointFixtures(), Admission(), joint.Model()
    service = JointGameEvidenceService(
        admission,
        JointCollectorResources(
            STREAMS,
            critic_key=lambda: SecretStr(CRITIC_KEY),
            itad_key=lambda: SecretStr(ITAD_KEY),
            synthetic=True,
            transport_factory=fixtures.transport,
            reviewed_igdb=report.ReviewedJoint(owner),
        ),
        clock=lambda: joint.NOW,
        source_gate=Turns().gate,
        auxiliary_conflicts=True,
    )
    with authorization_scope(joint.proof()):
        task = service.generate(
            JointRun(joint.OWNER, joint.RUN, joint.MANIFEST, admission.scope.sha256),
            joint.manifest(admission.scope),
            dict.fromkeys(
                ("igdb", "wikidata", "steam", "itad", "opencritic"), joint.GRANT
            ),
            model,
            "synthetic-model",
        )
        if state in {"lost", "claimed"}:
            with pytest.raises(JointStop, match="dispatch_unknown"):
                asyncio.run(task)
            claim.assert_called_once()
            assert not model.calls
            return
        result = asyncio.run(task)
    assert isinstance(result, JointReportExport)
    assert claim.call_count == int(state == "absent")
    assert {s.stream for s in result.report.source_records} == set(STREAMS) - {"igdb"}
    assert all(row[0] != "igdb" for row in fixtures.requests)
    outcome = next(row for row in result.outcomes if row.stream == "igdb")
    assert outcome.reason == (
        "provider_permission" if state in {"absent", "worker"} else "not_configured"
    )
    assert outcome.attempt_count == outcome.authorized_dispatch_count == 0
    assert outcome.observed_response_count == 0 and len(model.calls) == 2


@pytest.mark.parametrize(
    "state", ["absent", "queued", "worker", "lost", "close", "release"]
)
def test_competition_release_before_empty_append_and_history(
    monkeypatch: pytest.MonkeyPatch, state: str
) -> None:
    owner, clock = installed(monkeypatch, NOW)
    if state == "queued":
        # Active for initial discovery, expired when the scheduled turn starts.
        clock.now.side_effect = chain([NOW], repeat(owner.window.ends))
    if state == "worker":
        # Both availability checks pass, only the thread-pool wait crosses expiry.
        clock.now.side_effect = chain([NOW] * 2, repeat(owner.window.ends))
    error = Unconfirmed() if state == "lost" else channel.Unavailable()
    claim = Mock(side_effect=error)
    monkeypatch.setattr(channel, "take", claim)
    db = CollectionTransactions(lost_append=False)
    initial = db.current.receipt
    adapter = db.adapter()
    base, request, _ = setup(maximum=db.execution.policy.maximum_comparisons)
    turns = Turns()
    turns.lose_close = state == "close"
    history = Mock(return_value=httpx.Response(200, json=[]))
    legacy = Mock(side_effect=AssertionError("no legacy transport"))

    def lose_release_ack() -> None:
        if db.events[-2][0] == "source_release":
            db.fail_commit = "after"

    if state == "release":
        db.before_commit = lose_release_ack

    async def run() -> None:
        task = collect_competition(
            request,
            base,
            initial.plan,
            adapter,
            profiles=CompetitiveProfileSource(
                IdentityCredentials("synthetic", "synthetic"),
                reviewed=ReviewedCompetition(lambda: owner),
                transport=httpx.MockTransport(legacy),
                utc_clock=lambda: NOW,
            ),
            history=CompetitiveHistorySource(
                SecretStr("synthetic-history"),
                transport=httpx.MockTransport(history),
                utc_clock=lambda: NOW,
            ),
            history_subjects={initial.plan.histories[0].request.sha256: "subject-0"},
            source_gate=turns.gate,
            operation=initial.run_id,
            source_deadline=asyncio.get_running_loop().time() + 600,
            clock=lambda: NOW,
            check=db.check,
            candidate_expansion=adapter,
        )
        if state not in {"absent", "queued", "worker"}:
            with pytest.raises(ResearchCostUncertain):
                await task
            history.assert_not_called()
            db.strategy.append_automatic_phase.assert_not_called()
            assert [r[0] for r in db.events].count("source_release") == int(
                state == "release"
            )
            return
        result = await task
        assert result.discovery is None and result.histories
        assert any("no observation" in row for row in result.limitations)
        history.assert_called_once()
        db.strategy.append_automatic_phase.assert_called_once()
        rows = db.current.receipt.collection_receipts
        unused = [r for r in rows if r.call.stage != "history"]
        assert len(unused) == 4
        assert all(r.state == "released" and r.observation is None for r in unused)
        assert all(r.state == "settled" for r in rows if r.call.stage == "history")

    with authorization_scope(db.proof):
        asyncio.run(run())
    assert claim.call_count == int(state not in {"queued", "worker"})
    legacy.assert_not_called()
    assert not turns.live
