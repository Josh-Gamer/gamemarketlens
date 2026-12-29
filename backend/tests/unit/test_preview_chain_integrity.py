"""Synthetic history rewrites checked against the original, separate receipts."""

from datetime import timedelta
from uuid import UUID

import pytest
import test_experiment_preview_lineage as cases
from pydantic import ValidationError

from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    CITATION,
)
from game_market_intel.services import experiment_preview_lineage as preview
from game_market_intel.storage.postgresql.evaluation_panel_recovery import closure_pin

batch = cases.batch


def _enrollment(n: int) -> preview.Enrollment:
    return preview.Enrollment(
        singleton=n,
        owner_id=cases._id("owner"),
        old_study=cases._id("original"),
        old_task=cases._id("task"),
        ledger_pin=cases._pin("ledger"),
        study=cases._id(f"study-{n}"),
        ticket=cases._id(f"ticket-{n}"),
        seal=cases._pin(f"seal-{n}"),
        protocol_hash=CITATION,
        release=cases._pin(f"release-{n}")[:40],
        history_pin=cases._pin(f"history-{n}"),
        projection_pin=cases._pin(f"projection-{n}"),
        approval=cases._pin(f"approval-{n}"),
        deadline=cases._START + timedelta(hours=n - 3, minutes=30),
        research_paid=137_718_320,
    )


@pytest.fixture(scope="module")
def fourth() -> preview.FourthEvidence:
    """Reproduce the original synthetic table rows without reading a Panel."""
    old, new = _enrollment(4), _enrollment(5)
    trial = cases._id("trial")
    opened = cases._START + timedelta(hours=1)
    started = opened - timedelta(minutes=2)
    closed = opened + timedelta(minutes=1)
    domain = f"sealed-panel-r5:{old.seal}:"
    first = cases._id("first-pointer")
    second = UUID(hex=cases._pin(domain + "ticket")[:32])

    def pointer(lane: int, ticket: UUID, label: str) -> preview.ClosedTicket:
        return preview.ClosedTicket(
            study=old.study,
            ticket=ticket,
            lane=lane,
            binding=cases._pin(domain + label),
            opens=started,
            deadline=old.deadline,
            stopped=started,
        )

    return preview.FourthEvidence(
        enrollment=old,
        plan=preview.FourthPlan(
            study=old.study,
            owner_id=old.owner_id,
            trial_id=trial,
            seal=old.seal,
            deadline=old.deadline,
            withdrawn=closed,
        ),
        roster=preview.FourthRoster(
            study=old.study,
            owner_id=old.owner_id,
            trial_id=trial,
            approval=old.approval,
            samples=(cases._id("sample-4"), cases._id("second-sample")),
            opens=started,
            deadline=old.deadline,
            stopped=closed,
            review=9_182_736_000,
        ),
        markers=preview.FourthMarkers(
            study=old.study,
            first_ticket=first,
            second_ticket=second,
            installed=started + timedelta(seconds=1),
        ),
        pointers=(pointer(1, first, "first"), pointer(2, second, "second")),
        registration=preview.ClosedTicket(
            study=old.study,
            ticket=old.ticket,
            lane=0,
            binding=cases._pin("binding-4"),
            opens=opened,
            deadline=old.deadline,
            stopped=closed,
        ),
        permit=preview.FourthDecision(
            study=old.study,
            request_id=cases._id("permit"),
            lane=0,
            decided=opened - timedelta(seconds=5),
        ),
        stop=preview.FourthDecision(
            study=old.study,
            request_id=cases._id("withdrawal"),
            lane=-2,
            decided=closed,
        ),
        queue=preview.FourthQueue(
            operation_id=old.ticket,
            owner_user_id=old.owner_id,
            kind="experiment",
            state="cancelled",
            created_at=opened + timedelta(microseconds=2),
            deadline=old.deadline,
            finished_at=closed,
        ),
        admit=preview.FourthAdmission(
            ticket=old.ticket,
            operation=None,
            reason="admit",
            exposure=9_182_736_000,
            checked=opened + timedelta(microseconds=1),
        ),
        counts=preview.FourthCounts(
            study=old.study,
            binding_uses=1,
            tickets=3,
            risk_checks=1,
            starts=0,
            leases=0,
            entries=0,
            positions=0,
            holds=0,
            contacts=0,
            results=0,
            postings=0,
        ),
        preview=preview.FirstPreview(
            singleton=1,
            owner_id=old.owner_id,
            study=cases._id("preview-study"),
            ticket=cases._id("preview-ticket"),
            seal=cases._pin("preview-seal"),
            release=new.release,
            history_pin=cases._pin("preview-history"),
            projection_pin=cases._pin("preview-projection"),
            ledger_pin=old.ledger_pin,
            old_seal=old.seal,
            decision=cases._pin("decision-3"),
            born=closed + timedelta(minutes=1),
            cutoff=closed + timedelta(minutes=75),
        ),
        successor=new,
        successor_roster=preview.FourthRoster(
            study=new.study,
            owner_id=new.owner_id,
            trial_id=trial,
            approval=new.approval,
            samples=(cases._id("sample-5"), cases._id("fifth-second-sample")),
            opens=cases._START + timedelta(hours=1, minutes=55),
            deadline=new.deadline,
            stopped=cases._START + timedelta(hours=2, minutes=1),
            review=9_182_736_000,
        ),
    )


def _verify(batch: cases.Batch, rows: preview.FourthEvidence) -> preview.Exclusion:
    panels, anchors = batch
    return preview.verify_lineage(panels, (anchors[0], rows, *anchors[2:]))


def test_fourth_receipts_only_exclude_the_original_three(
    batch: cases.Batch, fourth: preview.FourthEvidence
) -> None:
    restored = preview.FourthEvidence.model_validate(fourth.model_dump())
    assert restored == fourth
    result = _verify(batch, restored)
    assert result == preview.verify_lineage(*batch)
    assert result.excluded == (1, 2, 3) and result.new_cost == 0
    assert not result.fourth_binding_reverified
    assert not result.original_seals_reverified and not result.authorized


def test_first_preview_must_exist_by_the_fifth_roster_opening(
    batch: cases.Batch, fourth: preview.FourthEvidence
) -> None:
    tick = timedelta(microseconds=1)
    roster = fourth.successor_roster
    ticket_opens = batch[0][2].opened
    assert fourth.plan.withdrawn < roster.opens < roster.opens + tick < ticket_opens
    for born in (fourth.plan.withdrawn, roster.opens):
        pin = fourth.preview.model_copy(update={"born": born})
        assert _verify(batch, fourth.model_copy(update={"preview": pin})).new_cost == 0
    late = fourth.preview.model_copy(update={"born": roster.opens + tick})
    assert late.born < ticket_opens < late.cutoff
    with pytest.raises(ValueError, match="^Different fourth successor preview[.]$"):
        _verify(batch, fourth.model_copy(update={"preview": late}))
    for change in (
        {"study": fourth.plan.study},
        {"trial_id": cases._id("other-trial")},
        {"opens": ticket_opens + tick},
    ):
        changed = roster.model_copy(update=change)
        with pytest.raises(ValueError, match="^Different fourth successor roster[.]$"):
            _verify(batch, fourth.model_copy(update={"successor_roster": changed}))


def test_only_the_fourth_slot_accepts_registration_evidence(
    batch: cases.Batch, fourth: preview.FourthEvidence
) -> None:
    panels, anchors = batch
    for i in range(9):
        if i == 1:
            continue
        misplaced: tuple[preview.Anchor | preview.FourthEvidence, ...] = (
            *anchors[:i],
            fourth,
            *anchors[i + 1 :],
        )
        with pytest.raises(ValueError, match="^Misplaced fourth evidence[.]$"):
            preview.verify_lineage(panels, misplaced)
    for name in preview.FourthEvidence.model_fields:
        with pytest.raises(ValidationError) as error:
            preview.FourthEvidence.model_validate(fourth.model_dump(exclude={name}))
        assert [(e["loc"], e["type"]) for e in error.value.errors()] == [
            ((name,), "missing")
        ]


def test_fourth_panel_cannot_supply_its_own_registration(
    batch: cases.Batch, fourth: preview.FourthEvidence
) -> None:
    panels, anchors = batch
    changed = panels[1].model_copy(update={"binding": cases._pin("changed")})
    with pytest.raises(ValueError, match="^Different fourth registration[.]$"):
        _verify(((panels[0], changed, *panels[2:]), anchors), fourth)
    for value in ("", "0" * 64, "f" * 63):
        row = fourth.registration.model_copy(update={"binding": value})
        with pytest.raises(ValidationError) as error:
            _verify(batch, fourth.model_copy(update={"registration": row}))
        assert error.value.errors()[0]["loc"] == ("registration", "binding")
    for count in (0, 2):
        counts = fourth.counts.model_copy(update={"binding_uses": count})
        with pytest.raises(ValueError, match="^Different fourth registration[.]$"):
            _verify(batch, fourth.model_copy(update={"counts": counts}))
    duplicate = panels[0].binding
    changed = panels[1].model_copy(update={"binding": duplicate})
    row = fourth.registration.model_copy(update={"binding": duplicate})
    with pytest.raises(ValueError, match="^Repeated preview binding or reference[.]$"):
        _verify(
            ((panels[0], changed, *panels[2:]), anchors),
            fourth.model_copy(update={"registration": row}),
        )


def test_fourth_counts_cover_every_lane_and_business_effect(
    batch: cases.Batch, fourth: preview.FourthEvidence
) -> None:
    for name in (
        "tickets",
        "risk_checks",
        "starts",
        "leases",
        "entries",
        "positions",
        "holds",
        "contacts",
        "results",
        "postings",
    ):
        counts = fourth.counts
        extra = counts.model_copy(update={name: getattr(counts, name) + 1})
        with pytest.raises(ValueError, match="^Unexpected fourth activity[.]$"):
            _verify(batch, fourth.model_copy(update={"counts": extra}))
    first, second = fourth.pointers
    changed = first.model_copy(update={"binding": second.binding})
    with pytest.raises(ValueError, match="^Different fourth pointer[.]$"):
        _verify(batch, fourth.model_copy(update={"pointers": (changed, second)}))


def test_fourth_history_requires_corresponding_independent_records(
    batch: cases.Batch, fourth: preview.FourthEvidence
) -> None:
    foreign = cases._id("foreign")
    pin = cases._pin("foreign")
    tick = timedelta(microseconds=1)
    plan = "Different fourth plan or roster"
    markers = "Different fourth markers"
    paid = fourth.enrollment.research_paid
    admission = "Different fourth admission or withdrawal"
    queue = "Different fourth queue cancellation"
    enrollment = "Different fourth or successor enrollment"
    successor = "Different fourth successor preview"
    faults: tuple[tuple[str, str, object, str], ...] = (
        ("plan", "trial_id", foreign, plan),
        ("plan", "withdrawn", fourth.stop.decided + tick, plan),
        ("roster", "samples", fourth.roster.samples[::-1], plan),
        ("roster", "approval", pin, plan),
        ("registration", "lane", 1, "Different fourth registration"),
        ("registration", "binding", pin, "Different fourth registration"),
        ("markers", "second_ticket", foreign, markers),
        ("markers", "installed", fourth.roster.opens - tick, markers),
        ("permit", "decided", fourth.registration.opens + tick, admission),
        ("permit", "lane", -1, admission),
        ("stop", "lane", 0, admission),
        ("stop", "decided", fourth.plan.withdrawn - tick, admission),
        ("admit", "ticket", foreign, admission),
        ("admit", "operation", foreign, admission),
        ("admit", "reason", "reserve", admission),
        ("admit", "exposure", fourth.roster.review - 1, admission),
        ("admit", "checked", fourth.registration.deadline, admission),
        ("queue", "operation_id", foreign, queue),
        ("queue", "state", "finished", queue),
        ("queue", "finished_at", fourth.stop.decided - tick, queue),
        ("queue", "created_at", fourth.admit.checked - tick, queue),
        ("counts", "study", foreign, "Unexpected fourth activity"),
        ("enrollment", "research_paid", paid + 1, enrollment),
        ("successor", "ticket", foreign, enrollment),
        ("successor", "protocol_hash", pin, enrollment),
        ("preview", "singleton", 2, successor),
        ("preview", "decision", pin, successor),
        ("preview", "old_seal", pin, successor),
        ("preview", "ledger_pin", pin, successor),
        ("preview", "release", fourth.enrollment.release, successor),
        ("preview", "projection_pin", fourth.successor.projection_pin, successor),
        ("preview", "history_pin", fourth.enrollment.history_pin, successor),
        ("preview", "born", fourth.plan.withdrawn - tick, successor),
        ("preview", "born", batch[0][2].opened + tick, successor),
        ("preview", "cutoff", fourth.preview.born, successor),
    )
    for section, key, value, message in faults:
        row = getattr(fourth, section).model_copy(update={key: value})
        with pytest.raises(ValueError, match=f"^{message}[.]$"):
            _verify(batch, fourth.model_copy(update={section: row}))


def _rewrite_first_worker(panel: preview.Panel) -> preview.Panel:
    """Keep the fence and all internal links valid, including the checkpoint."""
    worker = cases._id("replacement-worker")
    prior = panel.binding
    entries: list[preview.Entry] = []
    for original in panel.entries:
        event = original.model_copy(update={"prior": prior})
        if event.generation == 1:
            event = event.model_copy(update={"worker": worker})
        prior = event.computed_head()
        assert prior != original.head
        entries.append(event.model_copy(update={"head": prior}))
    return panel.model_copy(
        update={"entries": tuple(entries), "checkpoint": entries[0].head}
    )


@pytest.mark.parametrize("n", [3, 5, 6, 8, 9, 10, 11])
def test_each_started_history_requires_its_original_tip(
    batch: cases.Batch, n: int
) -> None:
    original = batch[0][n - 3]
    anchor = batch[1][n - 3]
    assert original.entries[-1].head == anchor.tip
    changed = _rewrite_first_worker(original)
    assert changed.checkpoint != original.checkpoint
    assert changed.entries[-1].head != anchor.tip
    cases._reject(batch, changed, "Unbound preview journal")


def test_rewritten_checkpoint_and_skip_cannot_replace_the_receipt(
    batch: cases.Batch,
) -> None:
    original = batch[0][-1]
    row = original.positions[1]
    skip = original.entries[2]
    assert skip.kind == "skip" and skip.position == row.position == 2
    pin = cases._pin("replacement-reference")
    assert pin != row.pin
    positions = list(original.positions)
    positions[1] = row.model_copy(update={"pin": pin, "evidence": pin})
    entries = list(original.entries)
    entries[2] = skip.model_copy(update={"evidence": pin, "checksum": cases._pin(pin)})
    changed = _rewrite_first_worker(
        original.model_copy(
            update={"positions": tuple(positions), "entries": tuple(entries)}
        )
    )
    assert changed.checkpoint != original.checkpoint
    assert changed.entries[-1].head != batch[1][-1].tip
    cases._reject(batch, changed, "Unbound preview journal")


def test_fourth_plan_requires_a_separately_preserved_registration(
    batch: cases.Batch,
) -> None:
    panels, anchors = batch
    fourth = panels[1]
    assert fourth.singleton == 4 and fourth.decision == panels[0].decision
    assert not fourth.entries and anchors[1].tip is None
    # The predecessor decision alone cannot attest this unstarted binding.
    assert fourth.binding == anchors[1].binding
    changed = fourth.model_copy(update={"binding": cases._pin("replacement-4")})
    cases._reject(batch, changed, "Foreign or unordered preview plan")
    with pytest.raises(ValueError, match="^Incomplete preview lineage[.]$"):
        preview.verify_lineage(panels, (anchors[0], *anchors[2:]))


def test_seventh_plan_recomputed_closure_still_requires_original_registration(
    batch: cases.Batch,
) -> None:
    panels, anchors = batch
    seventh = panels[4]
    assert seventh.singleton == 7 and anchors[4].tip is None
    binding = cases._pin("replacement-7")
    decision = closure_pin(seventh.seal, binding, panels[3].decision)
    assert decision != anchors[4].decision
    changed = seventh.model_copy(update={"binding": binding, "decision": decision})
    cases._reject(batch, changed, "Foreign or unordered preview plan")
