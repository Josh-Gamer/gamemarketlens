"""Simulated authority snapshots. No model calls and no cost writes."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from pydantic import ValidationError

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.editions import LOCALE
from game_market_intel.research_reports.quality_pair.experiment_protocol import (
    MAXIMUM,
    PLAN,
    SLOTS,
    Closure,
    Decision,
    Grant,
    Lease,
    ReadingEdition,
    Receipt,
    Run,
    Spec,
    skip_input,
)
from game_market_intel.research_reports.quality_review_manifest import POSTREVIEW_POLICY

NOW = datetime(2026, 12, 12, 23, 59, 56, tzinfo=UTC)


def start(sample: UUID) -> tuple[Run, Lease]:
    spec = Spec(
        protocol="fixed-input-v1",
        workflow="claim-editions-v1",
        executor="restricted-replay-v1",
        study=uuid4(),
        sample=sample,
        report_id="report-" + sample.hex[:12],
        original_sha256=digest([sample.hex, "original"]),
        evidence_sha256=digest([sample.hex, "evidence"]),
        graph_sha256=digest([sample.hex, "graph"]),
        upstream=(digest("extract"), digest("report"), digest("strategy")),
        baseline=(digest("en"), digest("cn"), digest("tw")),
    )
    grant = Grant(
        grant_id=uuid4(),
        owner=uuid4(),
        spec_sha256=spec.root,
        plan_sha256=PLAN,
        policy_revision=39,
        pricing_sha256=POSTREVIEW_POLICY,
        budget=MAXIMUM,
        opened=NOW,
        deadline=NOW + timedelta(hours=1),
        revoked=None,
        closed=None,
    )
    return Run(spec=spec, grant=grant, history=()), Lease(
        owner=grant.owner,
        grant_id=grant.grant_id,
        worker=uuid4(),
        fence=1,
        until=NOW + timedelta(seconds=60),
    )


def step(run: Run, lease: Lease, outcome: Decision = "usable") -> Run:
    slot = SLOTS[len(run.history)]
    now = NOW + timedelta(seconds=slot.ordinal)
    required = run.required()
    pin = digest(["fixture", run.head]) if required else skip_input(run.head, slot)
    op = run.next_operation(lease, now, pin)
    row = Receipt(
        operation=op,
        worker=lease.worker,
        fence=lease.fence,
        day=now.date(),
        at=now,
        state="settled",
        held=0,
        actual=1234 if required else 0,
        observation_sha256=digest([pin, "obs"]) if required else None,
        output_sha256=digest([pin, "answer" if required else "no-call"]),
        decision=outcome if required else "skipped",
    )
    return Run(spec=run.spec, grant=run.grant, history=(*run.history, row))


def test_two_independent_declarations_and_full_language_set() -> None:
    first, one = start(uuid4())
    other, two = start(uuid4())
    for slot in SLOTS:
        first = step(first, one)
        branch: Decision = "usable"
        if slot.purpose == "content_review":
            branch = "returned"
        if slot.purpose == "final_review":
            branch = "disputed" if slot.language == "zh-TW" else "returned"
        other = step(other, two, branch)
    assert first.terminal and other.terminal
    assert sum(r.decision == "skipped" for r in first.history) == 9
    assert all(r.actual == 1234 for r in other.history)
    assert len({r.day for r in first.history}) == 2
    assert len({r.operation.operation_id for r in first.history + other.history}) == 32
    assert len({r.operation.slot for r in first.history + other.history}) == 16
    with pytest.raises(ValueError):
        Run(spec=other.spec, grant=first.grant, history=first.history)
    with pytest.raises(ValueError):
        Run(spec=first.spec, grant=first.grant, history=other.history)
    closed = Run(
        spec=first.spec,
        grant=first.grant.model_copy(update={"closed": NOW + timedelta(minutes=2)}),
        history=first.history,
    )
    editions = tuple(
        ReadingEdition(
            language=lang,
            arm="baseline",
            version="first",
            digest=first.spec.baseline[i],
        )
        for i, lang in enumerate(LOCALE)
    ) + tuple(
        ReadingEdition(
            language=lang,
            arm="candidate",
            version="first",
            digest=digest(["candidate", lang]),
        )
        for lang in LOCALE
    )
    proof = Closure(status="completed", head=closed.head, readings=editions)
    proof.verify(closed, editions, disposition="completed")
    with pytest.raises(ValueError):
        proof.verify(first, editions, disposition="completed")
    with pytest.raises(ValueError):
        proof.verify(closed, editions, disposition="partial")
    with pytest.raises(ValueError):
        proof.verify(closed, editions[::-1], disposition="completed")
    duplicate = editions[:-1] + (editions[-2],)
    with pytest.raises(ValueError, match="substituted"):
        proof.model_copy(update={"readings": duplicate}).verify(
            closed, duplicate, disposition="completed"
        )


def test_disputed_language_cannot_be_revised_after_failed_appeal() -> None:
    run, lease = start(uuid4())
    for slot in SLOTS:
        outcome: Decision = "usable"
        if slot.purpose == "final_review":
            outcome = "disputed" if slot.language == "zh-CN" else "returned"
        if slot.purpose == "adjudication":
            outcome = "returned"
        run = step(run, lease, outcome)
    assert [r.decision for r in run.history[10:]] == [
        "usable",
        "usable",
        "skipped",
        "skipped",
        "usable",
        "usable",
    ]


@pytest.mark.parametrize(
    "field", ["sql", "code", "model", "url", "budget", "roles", "owner"]
)
def test_never_admit_instructions_or_overrides(field: str) -> None:
    run, _ = start(uuid4())
    with pytest.raises(ValidationError):
        Spec.model_validate({**run.spec.model_dump(), field: "forbidden"})


def test_reject_substitution_skips_unbound_owner_expiry_and_old_fence() -> None:
    run, lease = start(uuid4())
    for key, value in (("owner", uuid4()), ("grant_id", uuid4()), ("until", NOW)):
        with pytest.raises(ValueError):
            run.next_operation(lease.model_copy(update={key: value}), NOW, digest("op"))
    for state in ("closed", "revoked"):
        inactive = run.grant.model_copy(update={state: NOW})
        with pytest.raises(ValueError):
            Run(spec=run.spec, grant=inactive, history=()).next_operation(
                lease, NOW, digest("op")
            )
    for name, override in (
        ("pricing_sha256", digest("other")),
        ("plan_sha256", digest("plan")),
        ("budget", MAXIMUM - 1),
        ("budget", MAXIMUM + 1),
    ):
        with pytest.raises(ValueError):
            Grant.model_validate({**run.grant.model_dump(), name: override})
    with pytest.raises(ValueError):
        run.next_operation(lease, NOW, skip_input(run.head, SLOTS[0]))
    current = step(run, lease, "returned")
    row = current.history[0]
    for slot in (SLOTS[1], SLOTS[3]):
        wrong = row.operation.model_copy(update={"slot": slot})
        with pytest.raises(ValueError):
            Run(
                spec=run.spec,
                grant=run.grant,
                history=(row.model_copy(update={"operation": wrong}),),
            )
    later = step(current, lease.model_copy(update={"fence": 2, "worker": uuid4()}))
    with pytest.raises(ValueError, match="Stale"):
        step(later, lease)
    with pytest.raises(ValueError):
        step(step(run, lease, "invalid"), lease)


@pytest.mark.parametrize("state", ["reserved", "unknown", "bound"])
def test_cannot_advance_or_close_over_held_cost(state: str) -> None:
    run, lease = start(uuid4())
    op = run.next_operation(lease, NOW, digest("op"))
    fields = dict(
        operation=op,
        worker=lease.worker,
        fence=lease.fence,
        at=NOW,
        day=NOW.date(),
        state=state,
        held=op.slot.node.reserve,
        actual=None,
        observation_sha256=digest("response") if state == "bound" else None,
        output_sha256=None,
        decision=None,
    )
    with pytest.raises(ValueError):
        Receipt.model_validate({**fields, "held": 0})
    held = Receipt.model_validate(fields)
    pending = Run(spec=run.spec, grant=run.grant, history=(held,))
    with pytest.raises(ValueError):
        step(pending, lease)
    stopped = Run(
        spec=run.spec,
        grant=run.grant.model_copy(update={"closed": NOW + timedelta(seconds=1)}),
        history=(held,),
    )
    closure = Closure(status="unresolved", head=pending.head, readings=())
    closure.verify(stopped, (), disposition="unresolved")
    with pytest.raises(ValueError):
        closure.model_copy(update={"status": "cancelled"}).verify(
            stopped, (), disposition="cancelled"
        )
