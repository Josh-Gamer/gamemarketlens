"""Synthetic HTTP adapters under a simulated database journal."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import replace
from datetime import datetime, timedelta
from typing import TYPE_CHECKING
from unittest.mock import Mock
from uuid import UUID, uuid4

import httpx
import pytest
from pydantic import SecretStr

from game_market_intel.identity.models import IdentityCandidate, IdentityResolveData
from game_market_intel.identity.service import IdentityCredentials
from game_market_intel.research_reports.joint_contract import (
    JointIdentityManifest,
    JointStop,
    Stream,
)
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_batch import Order
from game_market_intel.research_reports.quality_pair.experiment_journal import Ticket
from game_market_intel.research_reports.quality_pair.experiment_sources import Trace
from game_market_intel.research_reports.quality_pair.experiment_target import (
    Intake,
    Lookup,
    SelectionProof,
    Target,
)
from game_market_intel.services.experiment_acquisition import Acquisition
from game_market_intel.services.experiment_bridge import Bridge, Lease, Worker
from game_market_intel.services.joint_game_evidence import JointCollectorResources
from game_market_intel.services.research_report_execution import (
    InlineResearchReportExecutor,
)
from game_market_intel.sources.itad_projection import ItadSnapshot
from tools.verification.itad_fixtures import KEY
from tools.verification.joint_fixtures import JointFixtures

if TYPE_CHECKING:
    from test_experiment_bridge import service
    from test_experiment_target import declared, order_for, other_target
    from test_joint_game_evidence import NOW, RUN, manifest, scope
else:
    from tests.unit.test_experiment_bridge import service
    from tests.unit.test_experiment_target import declared, order_for, other_target
    from tests.unit.test_joint_game_evidence import NOW, RUN, manifest, scope

STREAMS: tuple[Stream, ...] = ("igdb", "steam_store", "steam_reviews", "itad")


class Sources:
    def __init__(self) -> None:
        self.data = JointFixtures()
        self.search = 0
        self.revoke = 0
        self.at = NOW
        self.revoked = False
        self.ambiguous = False

    def transport(self, stream: Stream) -> httpx.MockTransport:
        provider = self.data.transport(stream)

        async def send(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/oauth2/revoke":
                self.revoke += 1
            if request.url.path == "/v4/games" and request.content.startswith(
                b'search "'
            ):
                self.search += 1
                self.at = NOW + timedelta(seconds=2)
                row = dict(
                    id=1950,
                    name="Clockwork Orchard",
                    slug="synthetic",
                    game_type={"type": "Main Game"},
                    game_status={"status": "Released"},
                    release_dates=[
                        {
                            "date": int((NOW - timedelta(days=50)).timestamp()),
                            "platform": {"name": "PC (Microsoft Windows)"},
                            "status": {"name": "Full Release"},
                        }
                    ],
                    external_games=[
                        dict(uid="123456", external_game_source={"name": "Steam"})
                    ],
                    platforms=[{"name": "PC (Microsoft Windows)"}],
                )
                return httpx.Response(
                    200, json=[row, dict(row, id=1951)] if self.ambiguous else [row]
                )
            return await provider.handle_async_request(request)

        return httpx.MockTransport(send)

    def resources(self) -> JointCollectorResources:
        return JointCollectorResources(
            STREAMS,
            igdb_credentials=lambda: IdentityCredentials(
                "synthetic-client", "synthetic-secret"
            ),
            itad_key=lambda: SecretStr(KEY),
            synthetic=True,
            transport_factory=self.transport,
        )

    def check(self, lookup: Lookup, target: Target, at: datetime) -> None:
        if self.revoked or target.key != lookup.target:
            raise PermissionError

    def select(
        self, lookup: Lookup, target: Target, trace: Trace, found: IdentityResolveData
    ) -> tuple[SelectionProof, str]:
        self.at = NOW + timedelta(seconds=5)
        assert len(trace.receipts) == 4
        choice = SelectionProof(
            lookup=lookup.key,
            observation=digest(found.model_dump(mode="json")),
            issued=trace.key,
            candidate=digest(found.candidates[0].model_dump(mode="json")),
            main_game_basis=digest("separate synthetic review"),
            at=self.at,
            revoked=False,
            prior_use=False,
        )
        return choice, choice.key

    def manifest(
        self,
        lookup: Lookup,
        candidate: IdentityCandidate,
        prices: ItadSnapshot,
        trace: Trace,
        proof: SelectionProof,
    ) -> tuple[JointIdentityManifest, str, dict[Stream, UUID]]:
        assert len(trace.receipts) == 7
        self.at = NOW + timedelta(seconds=12)
        identity = manifest(scope(STREAMS)).model_copy(update={"verified_at": self.at})
        return (
            identity,
            digest(identity.model_dump(mode="json")),
            {s: uuid4() for s in STREAMS},
        )

    def seal(self, intake: Intake) -> str:
        return intake.key


def setup(
    monkeypatch: pytest.MonkeyPatch,
    *,
    unknown: bool = False,
    maximum: int = 5,
    authorize: Callable[[Target, Order], str] | None = None,
) -> tuple[Acquisition, Lookup, Sources, list[int]]:
    provider = Sources()
    target, lookup, identity_trace, _, _ = declared()
    order = order_for(target, identity_trace)
    if maximum != 5:
        rules = order.rules.model_copy(update={"maximum_comparisons": maximum})
        order = order.model_copy(update={"rules": rules}).validate_caps()
    if authorize is not None:
        rights = authorize(target, order)
        sample = order.selections[0].model_copy(update={"evidence_rights": rights})
        order = order.model_copy(update={"selections": (sample, *order.selections[1:])})
    if authorize is not None or maximum != 5:
        lookup = Lookup.start(
            order, target, (), expected=order.key, owner=order.owner, at=lookup.opens
        )
    bridge, _, _ = service()
    budget = bridge.registration.budget.quoted(
        order, daily=bridge.registration.budget.daily
    )
    reg = bridge.registration.model_copy(
        update={
            "order": order,
            "scope": order.key,
            "targets": (target, other_target()),
            "budget": budget,
        }
    )
    pin = replace(
        bridge.approval,
        scope=replace(
            bridge.approval.scope,
            owner=order.owner,
            study=order.rules.study,
            seal=reg.seal,
        ),
    )
    wire = replace(bridge, registration=reg, clock=lambda: provider.at, approval=pin)
    ticket = Ticket(
        ticket=RUN,
        binding=lookup.key,
        lane=1,
        opens=lookup.opens,
        deadline=lookup.closes,
        stopped=None,
    )
    worker = Worker(
        wire,
        ticket,
        uuid4(),
        Lease(
            permit=uuid4(), fence=1, head=lookup.key, until=NOW + timedelta(seconds=60)
        ),
    )
    receipts: dict[int, dict[str, object]] = {}
    issued: list[int] = []
    identities = [worker.agent]
    documents: dict[tuple[object, ...], bytes] = {}

    def commit(self: Bridge, method: str, *args: object) -> object:
        assert args[:2] == worker.target
        if method in ("renew", "turn", "supply", "source_read", "source_save"):
            assert args[2] == identities[-1] and args[3] == len(identities)
        if method == "source_read":
            return documents[args[5:]]
        if method == "source_save":
            from hashlib import sha256

            assert args[5:8] not in documents and isinstance(args[-1], bytes)
            documents[args[5:8]] = args[-1]
            return sha256(args[-1]).digest()
        if method == "renew":
            assert isinstance(args[3], int) and len(args) == 7
            assert (
                isinstance(args[6], UUID) and args[6].int and args[6] not in identities
            )
            identities.append(args[6])
            return dict(
                permit=str(uuid4()),
                fence=args[3] + 1,
                head=args[5],
                until=(provider.at + timedelta(seconds=60)).isoformat(),
            )
        if method == "turn":
            if args[-2] == "enter":
                return dict(outcome="running", remaining_ms=10000)
            return dict(outcome="closed")
        if method == "source_trace":
            return [receipts[i] for i in sorted(receipts)]
        if method == "supply":
            slot = args[7]
            assert type(slot) is int and slot not in receipts
            issued.append(slot)
            receipts[slot] = dict(
                slot=slot,
                permit=str(args[-1]),
                scope=args[8],
                issued=provider.at.isoformat(),
                observed=None,
                received=None,
                status=None,
                complete=False,
                cost_nano=None,
            )
        else:
            assert method == "source_result"
            p, status, n, done = args[2:]
            row = next(x for x in receipts.values() if x["permit"] == str(p))
            if unknown and row["slot"] == 1:
                raise TimeoutError
            row.update(
                observed=provider.at.isoformat(),
                status=status,
                received=n,
                complete=done,
                cost_nano=0,
            )
        return provider.at

    monkeypatch.setattr(Bridge, "apply", commit)
    for module in (
        "igdb_game_profile",
        "steam_store_product_page",
        "steam_user_reviews",
    ):
        clock = Mock(wraps=datetime)
        clock.now.side_effect = lambda *args: provider.at
        monkeypatch.setattr(f"game_market_intel.sources.{module}.datetime", clock)
    return (
        Acquisition(
            worker,
            lookup.key,
            InlineResearchReportExecutor(),
            provider.resources(),
            provider,
        ),
        lookup,
        provider,
        issued,
    )


def test_actual_collectors_share_one_quote(monkeypatch: pytest.MonkeyPatch) -> None:
    run, lookup, provider, issued = setup(monkeypatch)
    root = asyncio.run(run.root(lookup, ()))
    assert root.selected.igdb == 1950
    assert len(root.collection.sources) == 4 and root.collection.eligible
    assert all(x.confirmed for x in root.trace.receipts)
    assert issued == [1, 2, 3, 4, 14, 15, 16, *range(5, 14)]
    assert provider.search == 1 and provider.revoke == 2
    assert len(provider.data.itad.requests) == 3
    order = run.worker.bridge.registration.order
    batch = lookup.bind(
        order,
        root.intake.target,
        (),
        root.selected,
        expected=lookup.key,
        owner=order.owner,
        at=provider.at,
    )
    with pytest.raises(JointStop) as wrong_mode:
        batch.verify_collection(
            root.collection,
            expected=batch.key,
            collection_key=root.collection.key,
            at=provider.at,
        )
    assert wrong_mode.value.reason == "identity_conflict"
    batch.verify_collection(
        root.collection,
        expected=batch.key,
        collection_key=root.collection.key,
        at=provider.at,
        synthetic=True,
    )
    with pytest.raises(JointStop):
        asyncio.run(run.root(lookup, ()))
    assert len(issued) == 16


def test_late_profile_conflict_stops_before_store_or_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run, lookup, provider, issued = setup(monkeypatch)
    payload = provider.data.itad.bound_payload()
    pc = {"name": "PC (Microsoft Windows)"}
    payload[0]["release_dates"] = [{"platform": pc}] * 12 + [
        {"platform": pc, "status": {"name": "Early Access"}}
    ]
    monkeypatch.setattr(provider.data.itad, "bound_payload", lambda: payload)
    with pytest.raises(JointStop, match="identity_conflict"):
        asyncio.run(run.root(lookup, ()))
    assert issued == [1, 2, 3, 4, 14, 15, 16, 5, 6, 7, 8]
    assert provider.search == 1 and provider.revoke == 2
    assert len(provider.data.itad.requests) == 3


def test_revoked_and_ambiguous_use_no_price(monkeypatch: pytest.MonkeyPatch) -> None:
    run, lookup, provider, issued = setup(monkeypatch)
    provider.revoked = True
    with pytest.raises(PermissionError):
        asyncio.run(run.root(lookup, ()))
    assert not issued
    provider.revoked = False
    provider.ambiguous = True
    with pytest.raises(ValueError, match="ambiguous"):
        asyncio.run(run.root(lookup, ()))
    assert issued == [1, 2, 3, 4]
    assert not provider.data.itad.requests and provider.revoke == 1


def test_missing_token_commit_retains_only_cleanup(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run, lookup, provider, issued = setup(monkeypatch, unknown=True)
    with pytest.raises(ValueError):
        asyncio.run(run.root(lookup, ()))
    assert issued == [1, 4]
    assert provider.revoke == 1 and provider.search == 0
    assert not run.worker.trace().receipts[0].confirmed


def test_disallow_transport_substitution(monkeypatch: pytest.MonkeyPatch) -> None:
    run, lookup, provider, issued = setup(monkeypatch)
    for wrong in (
        replace(run.resources, transport_factory=None),
        replace(run.resources, synthetic=False),
    ):
        with pytest.raises(JointStop):
            asyncio.run(replace(run, resources=wrong).root(lookup, ()))
    assert not issued and not provider.search
