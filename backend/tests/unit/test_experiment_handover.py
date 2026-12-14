"""Two independently approved windows, with real adapters over synthetic HTTP."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, replace
from datetime import timedelta
from hashlib import sha256
from time import monotonic
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

import pytest

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_capacity import (
    Allocation,
    combine,
    cost,
)
from game_market_intel.research_reports.quality_pair.experiment_preparation import Root
from game_market_intel.research_reports.quality_pair.experiment_recovery import (
    Closure,
    Recovery,
    lineage,
)
from game_market_intel.research_reports.quality_pair.experiment_target import Lookup
from game_market_intel.services.experiment_acquisition import Acquisition
from game_market_intel.services.experiment_bridge import Bridge, Worker
from game_market_intel.services.experiment_collection import Projected, project
from game_market_intel.services.experiment_handover import (
    ROOT,
    Authority,
    Choice,
    Handover,
    resume,
    review,
)
from game_market_intel.services.experiment_steps import Document
from game_market_intel.services.experiment_transfer import Archived, Link, Window
from game_market_intel.services.experiment_transport import StudyTransport
from game_market_intel.storage.postgresql.evaluation_store import Method

if TYPE_CHECKING:
    from test_experiment_acquisition import Sources
    from test_experiment_custody import ready, terms
else:
    from tests.unit.test_experiment_acquisition import Sources
    from tests.unit.test_experiment_custody import ready, terms


@dataclass
class Store:
    live: Authority
    previous: dict[int, Archived]
    claimed: set[tuple[UUID, int]]
    links: dict[tuple[UUID, int], tuple[str, str]]
    run: Acquisition
    original: Root

    def authority(self) -> Authority:
        return self.live

    def archive(self, link: Link) -> Archived:
        return self.previous[link.slot]

    def claim(self, ticket: UUID, slot: int, decision: str) -> bool:
        k = ticket, slot
        if k in self.claimed or decision != self.live.approval:
            return False
        self.claimed.add(k)
        return True

    def record(self, ticket: UUID, slot: int, decision: str, origin: str) -> None:
        k = ticket, slot
        assert k in self.claimed and k not in self.links
        self.links[k] = decision, origin
        raise ConnectionError("lost acknowledgement after commit")

    def recorded(self, ticket: UUID, slot: int) -> tuple[str, str] | None:
        return self.links.get((ticket, slot))


def replacement(old: Window) -> Window:
    reg = old.registration
    start = old.ticket.opens + timedelta(seconds=15)
    study = uuid4()
    approval = digest("new independent authorization")
    rights = old.rights.model_copy(
        update={
            "decision": approval,
            "study": study,
            "references": (uuid4(), uuid4(), uuid4()),
        }
    )
    first = reg.order.selections[0].model_copy(update={"evidence_rights": rights.key})
    order = reg.order.model_copy(
        update={
            "opens": start,
            "approval": approval,
            "rules": reg.order.rules.model_copy(update={"study": study}),
            "selections": (first, *reg.order.selections[1:]),
        }
    )
    fresh = reg.model_copy(
        update={
            "scope": order.key,
            "order": order,
            "budget": reg.budget.quoted(order, daily=reg.budget.daily),
        }
    )
    lookup = Lookup.start(
        order, reg.targets[0], (), expected=order.key, owner=order.owner, at=start
    )
    new_ticket = old.ticket.model_copy(
        update={
            "opens": start,
            "deadline": lookup.closes,
            "binding": lookup.key,
            "ticket": uuid4(),
            "stopped": None,
        }
    )
    return Window(fresh, new_ticket, rights, old.terms, old.batch)


@pytest.fixture
def captured(monkeypatch: pytest.MonkeyPatch) -> tuple[Handover, Store]:
    run, guard, provider, issued = ready(monkeypatch, maximum=3)
    w = run.worker
    rights = guard.scope.permissions.license
    policy = terms(w.bridge.registration.order)
    reg = w.bridge.registration.model_copy(update={"trial": rights.trial})
    run.worker = replace(w, bridge=replace(w.bridge, registration=reg))
    save = Bridge.apply
    raw: dict[int, bytes] = {}

    def intercept(self: Bridge, method: Method, *args: object) -> object:
        result = save(self, method, *args)
        if method == "source_read":
            assert isinstance(result, bytes)
            raw[Document.model_validate_json(result).slot] = result
        return result

    monkeypatch.setattr(Bridge, "apply", intercept)
    root = asyncio.run(run.root(guard.scope.lookup, ()))
    assert len(issued) == 16 and tuple(raw) == ROOT
    at = provider.at
    stopped = w.ticket.model_copy(update={"stopped": at})
    old = Window(reg, stopped, rights, policy, digest("batch"))
    current = replacement(old)
    closure = Closure(
        lineage=lineage(reg),
        study=reg.order.rules.study,
        seal=reg.seal,
        readback=digest("closed"),
        opened=reg.order.opens,
        stopped=at,
        withdrawn=True,
        fault="transient",
        usage=cost(ROOT),
        retained=len(raw),
        dispatches=0,
        posted=0,
        reserved=0,
        assessed=0,
        unknown=0,
        reusable=True,
        completed_inputs=0,
    )
    ledger = Recovery.inventory((closure,))
    full = cost((*ROOT, 17, 21, 25, 29, 41))
    reserve = combine(cost(ROOT), cost(ROOT))
    recovery = Recovery(
        version="paired-recovery-v1",
        seal=current.registration.seal,
        decision=current.registration.order.approval,
        history=(closure,),
        ledger=ledger,
        maximum=combine(full, full, reserve),
        correction=None,
        validation=None,
        verification=0,
        read_seconds=15,
        window_seconds=32400,
        lane_seconds=10800,
    )
    allocation = Allocation(
        version="source-allocation-v1",
        batch=old.batch,
        previous=combine(full, full),
        reserve=reserve,
        recovery=recovery,
        rationale=digest("two interrupted foundation turns"),
    )
    archive: dict[int, Archived] = {}
    choices = []
    for slot, data in raw.items():
        archive[slot] = Archived(old, closure, root.trace, data)
        link = Link(
            version="study-transfer-v1",
            batch=old.batch,
            source=reg.seal,
            closing=closure.readback,
            ticket=w.ticket.ticket,
            slot=slot,
            checksum=sha256(data).hexdigest(),
            proof=Document.model_validate_json(data).binding,
            trace=root.trace.key,
            protocol=digest(["collector-v1", slot]),
            destination=current.registration.seal,
            grant=current.rights.key,
            target=current.ticket.ticket,
            expires=at + timedelta(seconds=60),
        )
        choices.append(
            Choice(
                slot=slot,
                protocol=link.protocol,
                reason="reuse",
                evidence=link.key,
                link=link,
            )
        )
    plan = Handover(
        version="source-handover-v1",
        allocation=allocation,
        ticket=current.ticket.ticket,
        lane=1,
        choices=tuple(choices),
    )
    grant = Authority(
        current,
        plan.key,
        ledger,
        tuple(x.protocol for x in choices),
        current.ticket.opens,
    )
    return plan, Store(grant, archive, set(), {}, run, root)


def test_reopen(captured: tuple[Handover, Store]) -> None:
    plan, store = captured
    with pytest.raises(ValueError):
        plan.allocation.recovery.require(store.live.current.registration)
    result = review(plan, store)
    cap = result.capacity
    assert (cap.consumed.total, cap.normal.total, cap.reused.total) == (16, 66, 16)
    assert cap.remaining.total == 50 and cap.reserve.total == 32
    for slot in ROOT:
        document = result.records[slot]
        assert document.pack() == store.previous[slot].raw
        for worker in (store, replace(store)):
            assert (
                resume(
                    plan,
                    worker,
                    slot,
                    type(document.data),
                    collect=lambda: pytest.fail("repeated provider"),
                    read=lambda: pytest.fail("forged observation"),
                    verify=lambda x: pytest.fail() if x != document else None,
                )
                == document.data
            )
    assert len(store.links) == len(store.claimed) == 5
    final = result.records[10].data
    assert isinstance(final, Projected) and final.row.source.stream == "steam_reviews"


def test_partial_recollection(
    captured: tuple[Handover, Store], monkeypatch: pytest.MonkeyPatch
) -> None:
    plan, store = captured
    value = review(plan, store).records
    change = Choice(
        slot=10,
        protocol=digest("current reviews"),
        reason="expired",
        evidence=digest("expired permission to reuse review excerpts"),
        link=None,
    )
    limits = plan.allocation.recovery
    new = limits.model_copy(update={"maximum": combine(limits.maximum, cost([10]))})
    plan = plan.model_copy(
        update={
            "choices": (*plan.choices[:-1], change),
            "allocation": plan.allocation.model_copy(update={"recovery": new}),
        }
    )
    store.live = replace(
        store.live,
        approval=plan.key,
        protocols=tuple(x.protocol for x in plan.choices),
    )
    del store.previous[10]
    budget = review(plan, store).capacity
    assert (budget.remaining.total, budget.reused.total) == (54, 12)
    window, now = store.live.current, store.live.now
    t = window.ticket
    current = window.registration
    before = store.run.worker
    worker = replace(
        before,
        ticket=t,
        bridge=replace(before.bridge, registration=current, clock=lambda: now),
        lease=before.lease.model_copy(update={"head": t.binding}),
    )
    run = replace(
        store.run, worker=worker, head=t.binding, resources=Sources().resources()
    )
    calls: list[dict[str, object]] = []
    saved: list[bytes] = []
    scope = store.original.intake.manifest.scope

    def commit(self: Bridge, method: Method, *args: object) -> object:
        assert self.registration == current and args[:2] == worker.target
        if method == "source_trace":
            return calls
        if method == "renew":
            return dict(
                permit=str(uuid4()),
                fence=worker.lease.fence + 1,
                head=t.binding,
                until=(now + timedelta(seconds=60)).isoformat(),
            )
        if method == "turn":
            if args[-2] == "enter":
                return dict(outcome="running", remaining_ms=10000)
            return dict(outcome="closed")
        if method == "supply":
            assert args[7] == 10 + len(calls) and args[8] == scope.sha256
            calls.append(
                dict(
                    slot=args[7],
                    permit=str(args[-1]),
                    scope=args[8],
                    issued=now.isoformat(),
                    observed=None,
                    complete=False,
                    status=None,
                    received=None,
                    cost_nano=None,
                )
            )
            return now
        if method == "source_result":
            assert str(args[2]) == calls[-1]["permit"]
            calls[-1].update(
                observed=now.isoformat(),
                status=args[3],
                received=args[4],
                complete=args[5],
                cost_nano=0,
            )
            return now
        if method == "source_save":
            assert not saved and isinstance(args[-1], bytes)
            saved.append(args[-1])
            return sha256(saved[0]).digest()
        assert method == "source_read"
        return saved[0]

    monkeypatch.setattr(Bridge, "apply", commit)

    async def reviews(transport: StudyTransport) -> Projected:
        raw = await run.resources.collect(scope, "steam_reviews", transport)
        return project(store.original.intake, "steam_reviews", raw, synthetic=True)

    async def missing() -> None:
        seconds = await run.start(strategy=False)
        await run.turn(
            "steam_reviews",
            10,
            scope.sha256,
            lambda: window.require(now, closed=False),
            reviews,
            expected=Projected,
            end=monotonic() + seconds,
            scope=scope,
        )

    def read() -> tuple[Worker, bytes]:
        return run.worker, saved[0]

    def verify(doc: Document) -> None:
        assert doc.data == value[doc.slot].data

    for attempt in range(2):
        for slot in ROOT:
            original = value[slot]
            result = resume(
                plan,
                replace(store),
                slot,
                type(original.data),
                collect=lambda: asyncio.run(missing()),
                read=read,
                verify=verify,
            )
            assert result == original.data
        assert len(calls) == 4 and len(saved) == 1 and len(store.links) == 5
        assert all(
            r.confirmed and r.cost_nano == 0 for r in run.worker.trace().receipts
        )
        assert len(store.claimed) == 5, attempt


@pytest.mark.parametrize(
    "fault",
    [
        "revoked",
        "history",
        "expired",
        "corrupt",
        "protocol",
        "owner",
        "batch",
        "sample",
        "unknown",
        "reserve",
        "complete",
        "duplicate",
        "answered",
    ],
)
def test_refusals(captured: tuple[Handover, Store], fault: str) -> None:
    plan, store = captured
    live = store.live
    window = live.current
    archive = store.previous[1]
    limits = plan.allocation.recovery
    if fault == "revoked":
        store.live = replace(live, approval=digest("withdrawn"))
    elif fault == "history":
        store.live = replace(live, ledger=Recovery.inventory(()))
    elif fault == "expired":
        store.live = replace(live, now=live.now + timedelta(seconds=120))
    elif fault == "corrupt":
        store.previous[1] = replace(archive, raw=archive.raw + b" ")
    elif fault == "protocol":
        store.live = replace(live, protocols=live.protocols[::-1])
    elif fault == "batch":
        store.live = replace(live, current=replace(window, batch=digest("other")))
    elif fault == "owner":
        wrong = window.rights.model_copy(update={"owner": uuid4()})
        store.live = replace(live, current=replace(window, rights=wrong))
    elif fault == "sample":
        trace = archive.attempts.model_copy(update={"sample": uuid4()})
        store.previous[1] = replace(archive, attempts=trace)
    elif fault == "duplicate":
        plan = plan.model_copy(update={"choices": (*plan.choices, plan.choices[0])})
        store.live = replace(live, approval=plan.key)
    else:
        if fault in ("reserve", "complete"):
            maximum = limits.maximum
            total = 66 if fault == "reserve" else 65
            maximum = maximum.model_copy(
                update={"total": total, "groups": 12, "business": total - 36}
            )
            limits = limits.model_copy(update={"maximum": maximum})
        else:
            update = {"unknown": 1} if fault == "unknown" else {"dispatches": 2}
            closure = archive.closure.model_copy(update=update)
            ledger = Recovery.inventory((closure,))
            store.previous = {
                k: replace(v, closure=closure) for k, v in store.previous.items()
            }
            limits = limits.model_copy(update={"history": (closure,), "ledger": ledger})
        allocation = plan.allocation.model_copy(update={"recovery": limits})
        plan = plan.model_copy(update={"allocation": allocation})
        store.live = replace(live, approval=plan.key, ledger=limits.ledger)
    with pytest.raises((PermissionError, ValueError)):
        review(plan, store)
    assert not store.links and not store.claimed


def test_interrupted_cycles_keep_usage_and_original_evidence(
    captured: tuple[Handover, Store],
) -> None:
    plan, store = captured
    initial = review(plan, store)
    limits = plan.allocation.recovery
    latest = limits.history[0]
    attempts = tuple(
        latest.model_copy(
            update={
                "study": uuid4(),
                "seal": digest(["failed", n]),
                "readback": digest(["confirmed stop", n]),
                "opened": latest.opened - timedelta(minutes=n),
                "stopped": latest.opened - timedelta(minutes=n, seconds=-5),
                "usage": cost([1]),
                "reusable": False,
                "retained": 0,
                "fault": "missing-projection",
            }
        )
        for n in (2, 1)
    )
    history = (*attempts, latest)
    ledger = Recovery.inventory(history)
    revised = limits.model_copy(
        update={
            "history": history,
            "ledger": ledger,
            "correction": digest("persist"),
            "validation": digest("restarted"),
        }
    )

    def propose(recovery: Recovery) -> Handover:
        allocation = plan.allocation.model_copy(
            update={"recovery": recovery, "previous": limits.maximum}
        )
        fresh = plan.model_copy(update={"allocation": allocation})
        store.live = replace(store.live, approval=fresh.key, ledger=ledger)
        return fresh

    with pytest.raises(ValueError, match="reserve"):
        review(propose(revised), store)
    expanded = combine(limits.maximum, *(row.usage for row in attempts))
    proposal = propose(revised.model_copy(update={"maximum": expanded}))
    after = review(proposal, store)
    assert after.records == initial.records
    assert after.capacity.consumed.total == 24
    assert after.capacity.active.total == 74
    assert after.capacity.reserve.total == 32
    assert expanded.total == 106
    assert initial.capacity.remaining == after.capacity.remaining
    assert not store.links and not store.claimed
    with pytest.raises(PermissionError):
        review(plan, store)


def test_pending_not_reissued(captured: tuple[Handover, Store]) -> None:
    plan, store = captured
    assert store.claim(plan.ticket, 1, plan.key)
    with pytest.raises(ValueError, match="Pending"):
        resume(
            plan,
            replace(store),
            1,
            type(review(plan, store).records[1].data),
            collect=lambda: pytest.fail("reissued"),
            read=lambda: pytest.fail("not registered"),
            verify=lambda _: pytest.fail("unverified"),
        )
