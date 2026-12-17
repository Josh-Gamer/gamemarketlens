"""Synthetic report turns only. Exercise the normal queue and both consumers."""

from __future__ import annotations

import asyncio
import json
from dataclasses import replace
from datetime import timedelta
from hashlib import sha256
from time import monotonic
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any
from unittest.mock import MagicMock, Mock
from uuid import UUID, uuid4, uuid5

import httpx
import pytest
from pydantic import SecretStr

from game_market_intel.api import bff_product_channel as channel
from game_market_intel.api import bff_provider_report as report
from game_market_intel.api.bff_lookup_host import Host
from game_market_intel.api.bff_provider_competition import ReviewedCompetition
from game_market_intel.api.bff_provider_query import GameRead, Projection, Purpose
from game_market_intel.api.bff_provider_window import (
    Discovery,
    NoProductObservation,
    Window,
)
from game_market_intel.api.bff_report_audit import ReportTarget
from game_market_intel.api.bff_report_channel import Channel, Notice, Received, Task
from game_market_intel.api.bff_standing_audit import AuditUnconfirmed
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.identity.service import IdentityCredentials
from game_market_intel.identity.transport import IdentityHttpResponse
from game_market_intel.research_reports.collection_receipt import CollectionObservation
from game_market_intel.research_reports.cost_policy import ResearchCostUncertain
from game_market_intel.research_reports.joint_contract import STREAMS, JointStop
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.services.competition_collection import collect_competition
from game_market_intel.services.experiment_turn import Unconfirmed
from game_market_intel.services.joint_game_evidence import (
    JointCollectorResources,
    JointGameEvidenceService,
)
from game_market_intel.source_scheduling import SOURCE_TURN, SourceDispatch, SourceWork
from game_market_intel.sources.competition_history_source import (
    CompetitiveHistorySource,
)
from game_market_intel.sources.competition_profile_source import (
    CompetitiveProfileSource,
)
from game_market_intel.storage.postgresql.joint_sources import JointRun
from tools.verification.itad_fixtures import KEY as ITAD_KEY
from tools.verification.joint_fixtures import JointFixtures
from tools.verification.opencritic_fixtures import KEY as CRITIC_KEY

if TYPE_CHECKING:
    import test_experiment_quiescence as cuts
    import test_joint_game_evidence as joint
    from test_automatic_collection_flow import CollectionTransactions
    from test_competition_collection import setup
    from test_private_source_failures import Admission
    from test_product_channel import database, sample
    from test_provider_isolation import Turns, installed
    from test_standing_audit import Snapshot
    from test_strategy_core import NOW
else:
    from tests.unit import test_experiment_quiescence as cuts
    from tests.unit import test_joint_game_evidence as joint
    from tests.unit.test_automatic_collection_flow import CollectionTransactions
    from tests.unit.test_competition_collection import setup
    from tests.unit.test_private_source_failures import Admission
    from tests.unit.test_product_channel import database, sample
    from tests.unit.test_provider_isolation import Turns, installed
    from tests.unit.test_standing_audit import Snapshot
    from tests.unit.test_strategy_core import NOW


class Queue:
    def __init__(self, state: str) -> None:
        self.state = state
        self.notes: list[Notice] = []
        self.receipts: list[Received] = []
        self.dispatched: list[int] = []
        self.claimed: set[UUID] = set()

    def announce(self, task: Task) -> Notice:
        if self.state == "pre":
            raise NoProductObservation()
        assert all(n.task != task for n in self.notes)
        note = Notice(task=task, observation=digest(["independent", task.key]))
        self.notes.append(note)
        if self.state == "swap":
            return note.model_copy(update={"task": Task(key="b" * 64)})
        return note

    def record(self, event: Received) -> str:
        assert event.notice == self.notes[-1]
        self.receipts.append(event)
        if self.state == "lost":
            raise NoProductObservation()
        return "b" * 64 if self.state == "ack" else event.key

    def install(
        self,
        monkeypatch: pytest.MonkeyPatch,
        *,
        db: CollectionTransactions | None = None,
    ) -> Discovery:
        at = joint.NOW if db is None else NOW
        owner, clock = installed(monkeypatch, at)

        def take(
            host: Host,
            window: Window,
            item: GameRead,
            session: UUID,
            *,
            report_observation: str,
        ) -> GameRead:
            assert host.trial == item.trial and window == owner.window
            assert report_observation == self.notes[-1].observation
            assert Task.bind(owner, item, session, at) == self.notes[-1].task
            if self.state == "missing":
                raise channel.Unavailable()
            if item.request in self.claimed:
                raise Unconfirmed()
            self.claimed.add(item.request)
            if self.state == "withdrawn":
                clock.now.return_value = window.ends
            return item

        def run(
            packet: SimpleNamespace,
            account: UUID,
            session: UUID,
            active: Any,
            *,
            output: list[Projection],
            consume: None,
        ) -> None:
            if not active():
                raise Unconfirmed()
            item: GameRead = packet.product
            assert item.owner == account and item.report_turn()
            self.dispatched.append(item.game)
            if self.state == "unknown":
                raise Unconfirmed()
            if db is None:
                payload: object = JointFixtures().itad.bound_payload()
            else:
                payload = [profile(item.game)]
            body = json.dumps(payload).encode()
            value = item.project(
                IdentityHttpResponse(200, "application/json", str(len(body)), body),
                at,
            )
            if db is not None:
                mirror(db, item.game)
            output.append(value)

        deadline = at + timedelta(seconds=1)

        def packet(window: Window, worker: Host, proof: GameRead, *args: Any) -> Any:
            order = SimpleNamespace(deadline=deadline)
            return SimpleNamespace(product=proof, manifest=SimpleNamespace(order=order))

        revoked = False

        def accept(event: Received) -> str:
            nonlocal revoked
            ack = self.record(event)
            if self.state == "late":
                clock.now.return_value = deadline
            if self.state == "expired":
                clock.now.return_value = owner.window.ends
            if self.state == "revoked":
                assert clock.now.return_value == at < deadline
                revoked = True
            return ack

        monkeypatch.setattr(channel, "take", take)
        monkeypatch.setattr(Window, "bind", packet)
        monkeypatch.setattr(Host, "run", Mock(side_effect=run))
        return replace(
            owner,
            active=lambda: not revoked and owner.active(),
            report_channel=Channel(self.announce, accept),
        )


def profile(game: int) -> dict[str, Any]:
    def identity(number: int) -> dict[str, Any]:
        return {
            "id": number,
            "name": f"Original invented profile {number}",
            "url": f"https://www.igdb.com/games/original-competitive-fixture-{number}",
        }

    return identity(game) | {
        "summary": "Invented cooperative workshop with bounded sessions.",
        "genres": [{"name": "Simulator"}],
        "platforms": [{"name": "PC (Microsoft Windows)"}],
        "game_type": {"type": "Main Game"},
        "similar_games": [identity(n) for n in (101, 102, 103)] if game == 100 else [],
    }


def mirror(db: CollectionTransactions, number: int) -> None:
    """Emulate only provider_accounting's database side effect, never another send."""
    prior = db.current.receipt
    rows = tuple(
        row.advance("dispatched")
        .advance(
            "returned",
            observation=CollectionObservation(
                status_code=200, received_bytes=8, body_complete=True, elapsed_ms=1
            ),
        )
        .advance("settled")
        if row.call.call_id.startswith(f"igdb-{number}-")
        else row
        for row in prior.collection_receipts
    )
    db.current = replace(
        db.current,
        receipt=prior.model_copy(update={"collection_receipts": rows}),
    )


@pytest.mark.parametrize(
    "state",
    "ok pre swap withdrawn missing unknown lost ack late expired revoked".split(),
)
def test_joint_report_uses_original_scheduler(
    monkeypatch: pytest.MonkeyPatch, state: str
) -> None:
    queue = Queue(state)
    discovery = queue.install(monkeypatch)
    fixtures, admission, model = JointFixtures(), Admission(), joint.Model()
    turns = Turns()
    service = JointGameEvidenceService(
        admission,
        JointCollectorResources(
            STREAMS,
            critic_key=lambda: SecretStr(CRITIC_KEY),
            itad_key=lambda: SecretStr(ITAD_KEY),
            synthetic=True,
            transport_factory=fixtures.transport,
            reviewed_igdb=report.ReviewedJoint(discovery),
        ),
        clock=lambda: joint.NOW,
        source_gate=turns.gate,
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
        if state not in {"ok", "missing"}:
            with pytest.raises(JointStop, match="dispatch_unknown"):
                asyncio.run(task)
            assert not model.calls
        else:
            result = asyncio.run(task)
            assert isinstance(result, JointReportExport)
            expected = set(STREAMS) - ({"igdb"} if state == "missing" else set())
            assert {r.stream for r in result.report.source_records} == expected
            row = next(x for x in result.outcomes if x.stream == "igdb")
            assert (
                row.attempt_count
                == row.authorized_dispatch_count
                == (4 if state == "ok" else 0)
            )
            assert len(model.calls) == 2
    assert not turns.live and all(r[0] != "igdb" for r in fixtures.requests)
    returned = {"ok", "lost", "ack", "late", "expired", "revoked"}
    assert len(queue.receipts) == int(state in returned)
    assert len(queue.dispatched) == int(state in returned | {"unknown"})


@pytest.mark.parametrize("state", ["ok", "missing", "lost", "withdrawn", "unknown"])
def test_competition_and_references_use_the_current_plan(
    monkeypatch: pytest.MonkeyPatch, state: str
) -> None:
    db = CollectionTransactions(lost_append=False)
    queue = Queue(state)
    discovery = queue.install(monkeypatch, db=db)
    initial = db.current.receipt
    adapter = db.adapter()
    base, request, _ = setup(maximum=db.execution.policy.maximum_comparisons)
    turns = Turns()
    history = Mock(return_value=httpx.Response(200, json=[]))
    legacy = Mock(side_effect=AssertionError("unexpected direct issuance"))

    async def run() -> None:
        task = collect_competition(
            request,
            base,
            initial.plan,
            adapter,
            profiles=CompetitiveProfileSource(
                IdentityCredentials("synthetic", "synthetic"),
                reviewed=ReviewedCompetition(lambda: discovery),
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
        if state not in {"ok", "missing"}:
            with pytest.raises(ResearchCostUncertain):
                await task
            history.assert_not_called()
            db.strategy.append_automatic_phase.assert_not_called()
            return
        result = await task
        assert result.histories and (result.discovery is None) == (state == "missing")
        history.assert_called_once()
        db.strategy.append_automatic_phase.assert_called_once()

    with authorization_scope(db.proof):
        asyncio.run(run())
    expected = (
        [100, 101, 102, 103]
        if state == "ok"
        else [100]
        if state in {"unknown", "lost"}
        else []
    )
    assert queue.dispatched == expected
    assert len(queue.receipts) == (4 if state == "ok" else int(state == "lost"))
    legacy.assert_not_called()
    assert not turns.live


@pytest.mark.parametrize("purpose", ["discovery", "reference"])
@pytest.mark.parametrize(
    "bad", ["", "partial", "cross", "cleanup", "binding", "mirror", "session", "wire"]
)
def test_report_witness_and_independent_receipt(
    monkeypatch: pytest.MonkeyPatch, purpose: Purpose, bad: str
) -> None:
    population = cuts.fleet()
    web, background = population.members
    web = web.model_copy(update={"features": (*web.features, "discovery", "reference")})
    fleet = population.model_copy(update={"members": (web, background)})
    monkeypatch.setattr(cuts, "fleet", lambda: fleet)
    original, host, auth, read = sample(monkeypatch)
    item = original.model_copy(update={"purpose": purpose})
    query = GameRead.model_validate(
        read.model_dump()
        | {
            "purpose": purpose,
            "slot": read.game,
            "target": 714 if purpose == "reference" else read.game,
        }
    )
    source = Discovery(item.window, host, Mock(), lambda: True)
    db = database(monkeypatch, item)
    session = auth.session
    request = uuid5(query.parent, f"competition:igdb-{query.game}")
    work = SourceWork(
        query.owner,
        request,
        "igdb",
        "report",
        monotonic() + 90,
        24,
        query.parent,
        f"competition-igdb-{query.game}",
    )
    marker = SOURCE_TURN.set(SourceDispatch(work, Mock(), monotonic() + 24))
    try:
        with authorization_scope(auth):
            task = Task.bind(source, query, session, cuts.AFTER)
            note = Notice(
                task=task,
                observation=sha256(channel.witness(item).encode()).hexdigest(),
            )
            if bad == "wire":
                with pytest.raises(Unconfirmed):
                    channel.take(
                        host, item.window, query, session, report_observation="a" * 64
                    )
                db.scalar.assert_called_once()
                assert db.begin.return_value.__exit__.call_args.args[0] is Unconfirmed
            channel.take(
                host, item.window, query, session, report_observation=note.observation
            )
            assert db.scalar.call_count == 1 + int(bad == "wire")
            assert db.begin.return_value.__exit__.call_args.args[0] is None
    finally:
        SOURCE_TURN.reset(marker)
    snap = Snapshot(True)
    body = json.dumps([profile(query.game)]).encode()
    result = query.project(
        IdentityHttpResponse(200, "application/json", str(len(body)), body),
        cuts.AFTER,
    )
    op = digest(["provider-draw-v1", item.window.pin, str(query.request)])
    event = Received(notice=note, proof=query.receipt(op, result))
    snap.facts[8].proof = event.proof
    assert str(session) not in event.model_dump_json()
    assert str(query.owner) not in event.model_dump_json()
    target = ReportTarget(item, host.trial, query.parent, query.game, query.target)
    snap.draw.request = query.request
    snap.draw.operation = digest(
        ["provider-draw-v1", item.window.pin, str(query.request)]
    )
    snap.draw.session_pin = sha256(str(auth.session).encode()).hexdigest()
    snap.draw.binding = query.key
    for entry in snap.calls:
        entry.complete = entry.mirrored = True
    if bad == "partial":
        snap.calls.pop()
    if bad == "cross":
        target = replace(target, parent=uuid4())
    if bad == "cleanup":
        snap.facts[13].stage = "uncertain"
    if bad == "binding":
        snap.draw.binding = "9" * 64
    if bad == "session":
        snap.draw.session_pin = "a" * 64
    if bad == "mirror":
        snap.calls[0].mirrored = False
    one, facts, calls = (MagicMock() for _ in range(3))
    one.one.return_value = snap.draw
    facts.all.return_value = snap.facts
    calls.all.return_value = snap.calls
    snap.c.execute.side_effect = [one, facts, calls]
    if bad and bad != "wire":
        with pytest.raises(AuditUnconfirmed):
            target.check(snap.c, event)
        return
    checked = target.check(snap.c, event)
    assert (checked.calls, checked.reserved, checked.received) == (4, 541696, 400)
    assert checked.receipt == event.key and not checked.stopped
