"""Synthetic closed journals. Position zero sees metadata, never vote bodies."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from hashlib import sha256
from typing import Literal
from uuid import NAMESPACE_OID, UUID, uuid5

import pytest
from pydantic import ValidationError

from game_market_intel.research_reports.quality_pair import experiment_journal as log
from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    CHOICE,
    CITATION,
    ORDERED,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_risk import (
    CITATION_FEE,
    ORDERED_FEES,
    OrderedEntry,
    OrderedHistory,
)
from game_market_intel.services import experiment_preview_lineage as preview
from game_market_intel.storage.postgresql.evaluation_panel_recovery import closure_pin

type Batch = tuple[tuple[preview.Panel, ...], tuple[preview.Anchor, ...]]
_START = datetime(2026, 1, 1, tzinfo=UTC)
_UNRESOLVED = (6, 8, 9, 10, 11)


def _id(key: str) -> UUID:
    return uuid5(NAMESPACE_OID, f"preview-example/{key}")


def _pin(key: str) -> str:
    return sha256(key.encode("ascii")).hexdigest()


def _ordered() -> OrderedHistory:
    """Use the old issuer to make synthetic references before projecting rows."""
    ticket = _id("ticket-3")
    return OrderedHistory(
        ticket=ticket,
        study=_id("study-3"),
        binding=_pin("binding-3"),
        seal=_pin("seal-3"),
        decision=_pin("decision-3"),
        opened=_START,
        closed=_START + timedelta(minutes=1),
        entries=tuple(
            OrderedEntry(
                operation=uuid5(ticket, f"blind-v1/{i}"),
                pin=_pin(f"pin-3-{i}"),
                request=_pin(f"request-3-{i}"),
                response=_pin(f"answer-3-{i}"),
                evidence=_pin(f"result-3-{i}"),
                paid=fee,
                review_seal=_pin(f"review-{i}") if i <= 3 else None,
            )
            for i, fee in enumerate(ORDERED_FEES, 1)
        ),
    )


def _archived(n: int, old: OrderedHistory) -> tuple[preview.Panel, preview.Anchor]:
    binding, seal = _pin(f"binding-{n}"), _pin(f"seal-{n}")
    ticket, sample = _id(f"ticket-{n}"), _id(f"sample-{n}")
    opened = _START + timedelta(hours=n - 3)
    decision = old.decision if n in (3, 4) else _pin(f"decision-{n}")
    if n == 7:
        decision = closure_pin(seal, binding, _pin("decision-6"))

    native: list[log.Entry] = []
    rows: list[preview.Position] = []

    def append(kind: log.Kind, pos: int, proof: str, data: bytes) -> None:
        generation = 1 if pos < 4 else 2
        prior = native[-1].head if native else binding
        event = log.Entry(
            ticket=ticket,
            seq=len(native) + 1,
            kind=kind,
            position=pos,
            prior=prior,
            evidence=proof,
            checksum=sha256(data).hexdigest(),
            head=prior,
            recorded=opened + timedelta(seconds=len(native)),
            worker=None if kind == "response" else _id(f"worker-{n}-{generation}"),
            generation=None if kind == "response" else generation,
            content=data,
        )
        native.append(event.model_copy(update={"head": event.computed_head()}))
        native[-1].check()

    if n not in (4, 7):
        append("panel", 0, binding, binding.encode("ascii"))
        for i in range(1, 6 if n == 3 else 5):
            op = uuid5(ticket, f"blind-v1/{i}")
            skipped = n != 3 and i <= 3
            pin = old.reference(binding, i) if skipped else _pin(f"pin-{n}-{i}")
            paid = not skipped and n in (3, 5)
            fee = ORDERED_FEES[i - 1] if n == 3 else CITATION_FEE
            proof = pin if skipped else None
            request = None
            if skipped:
                append("skip", i, pin, pin.encode("ascii"))
            else:
                append("request", i, pin, f"request-{n}-{i}".encode("ascii"))
                request = native[-1].checksum
                append("dispatch", i, pin, op.bytes + bytes.fromhex(request))
                if paid:
                    token = f"result-{n}-{i}"
                    proof = _pin(token)
                    append("response", i, proof, token.encode("ascii"))
            rows.append(
                preview.Position(
                    position=i,
                    slot=i + 23,
                    operation=op,
                    sample=sample,
                    pin=pin,
                    request=request,
                    state="skipped" if skipped else _state(n, i),
                    consumed=0 if skipped else fee if paid else None,
                    evidence=proof,
                    holds=0 if skipped else 1,
                    contacts=0 if skipped else 1,
                    postings=0 if skipped else 2 if paid else 1,
                    risk_checks=0 if skipped else 3,
                )
            )

    # Seal from the native record before the candidate projection or any fault.
    anchor = preview.Anchor(
        singleton=n,
        owner=_id("owner"),
        old_study=_id("original"),
        old_task=_id("task"),
        ledger_pin=_pin("ledger"),
        study=_id(f"study-{n}"),
        ticket=ticket,
        seal=seal,
        binding=binding,
        sample=sample,
        withdrawn=opened + timedelta(minutes=1),
        decision=decision,
        tip=native[-1].head if native else None,
    )
    panel = preview.Panel(
        **anchor.model_dump(exclude={"tip"}),
        protocol_hash=ORDERED if n == 3 else CITATION if n < 6 else CHOICE,
        opened=opened,
        checkpoint=native[0].head if native else None,
        lease_fence=None if n == 4 else 1 if n == 7 else 2,
        positions=tuple(rows),
        entries=tuple(
            preview.Entry.model_validate(e.model_dump(exclude={"recorded", "content"}))
            for e in native
        ),
    )
    return panel, anchor


def _state(n: int, i: int) -> Literal["answered", "invalid"] | None:
    if n in _UNRESOLVED:
        return None
    return "answered" if n == 3 and i < 5 else "invalid"


@pytest.fixture(scope="module")
def batch() -> Batch:
    history = _ordered()
    rows = [_archived(n, history) for n in range(3, 12)]
    return tuple(p for p, _ in rows), tuple(a for _, a in rows)


def test_exclusion_uses_each_original_binding_once(batch: Batch) -> None:
    panels, anchors = batch
    old = _ordered()
    refs: set[str] = set()
    for panel in panels:
        for row in panel.positions:
            if row.state == "skipped":
                assert row.pin == old.reference(panel.binding, row.position)
                refs.add(row.pin)
    assert len(refs) == 18
    assert len({p.binding for p in panels}) == 9
    for _ in range(2):
        outcome = preview.verify_lineage(panels, anchors)
        assert outcome.excluded == (1, 2, 3)
        assert not outcome.original_seals_reverified
        assert outcome.new_cost == 0
        assert not outcome.authorized
    reply = panels[0].entries[3]
    assert reply.kind == "response"
    assert "content" not in reply.model_dump()
    with pytest.raises(ValidationError) as caught:
        preview.Entry.model_validate(dict(reply.model_dump(), content=b"synthetic"))
    assert [(e["loc"], e["type"]) for e in caught.value.errors()] == [
        (("content",), "extra_forbidden")
    ]


def _reject(batch: Batch, changed: preview.Panel, reason: str) -> None:
    panels, receipts = batch
    rows = tuple(changed if p.singleton == changed.singleton else p for p in panels)
    with pytest.raises(ValueError, match=f"^{reason}[.]$"):
        preview.verify_lineage(rows, receipts)


@pytest.mark.parametrize("index", [1, 2, 4, 8])
def test_repeated_slot_requires_two_started_plans(batch: Batch, index: int) -> None:
    panels, anchors = list(batch[0]), list(batch[1])
    sample = panels[0].sample
    panel = panels[index]
    positions = tuple(r.model_copy(update={"sample": sample}) for r in panel.positions)
    panels[index] = panel.model_copy(update={"sample": sample, "positions": positions})
    anchors[index] = anchors[index].model_copy(update={"sample": sample})
    if panel.singleton in (4, 7):
        assert preview.verify_lineage(tuple(panels), tuple(anchors)).new_cost == 0
    else:
        with pytest.raises(ValueError, match="^Repeated started preview sample[.]$"):
            preview.verify_lineage(tuple(panels), tuple(anchors))


def test_plan_and_custody_are_ordered(batch: Batch) -> None:
    panels, anchors = batch
    with pytest.raises(ValueError, match="^Incomplete preview lineage[.]$"):
        preview.verify_lineage(panels[:-1], anchors[:-1])
    for swapped in (
        (panels[1], panels[0], *panels[2:]),
        (*panels[:-1], panels[-2]),
    ):
        with pytest.raises(ValueError, match="^Foreign or unordered preview plan[.]$"):
            preview.verify_lineage(swapped, anchors)
    p = panels[-1]
    for key in ("owner", "old_task", "old_study", "ledger_pin", "binding", "sample"):
        value = _id("foreign") if isinstance(getattr(p, key), UUID) else _pin("foreign")
        changed = p.model_copy(update={key: value})
        _reject(batch, changed, "Foreign or unordered preview plan")
    with pytest.raises(ValueError, match="^Unbound preview journal[.]$"):
        wrong = anchors[-1].model_copy(update={"tip": anchors[-2].tip})
        preview.verify_lineage(panels, (*anchors[:-1], wrong))
    checkpoint = p.model_copy(update={"checkpoint": p.entries[1].head})
    _reject(batch, checkpoint, "Unbound preview journal")
    reversed_log = p.model_copy(update={"entries": p.entries[::-1]})
    _reject(batch, reversed_log, "Broken preview journal")


@pytest.mark.parametrize("n", [4, 7])
def test_never_started_has_its_own_closure(batch: Batch, n: int) -> None:
    panels, pins = batch
    index = n - 3
    row = panels[index]
    changed = row.model_copy(update={"lease_fence": 1 if n == 4 else None})
    _reject(batch, changed, "Changed unstarted plan")
    # Matching copies of a foreign decision do not link it to the predecessor.
    fault = {"decision": _pin("different")}
    with pytest.raises(ValueError, match="^Changed unstarted plan link[.]$"):
        preview.verify_lineage(
            tuple(p.model_copy(update=fault) if p == row else p for p in panels),
            tuple(a.model_copy(update=fault) if a.singleton == n else a for a in pins),
        )


@pytest.mark.parametrize("n", [5, *_UNRESOLVED])
@pytest.mark.parametrize("index", range(3))
def test_each_skipped_position_is_unique_and_free(
    batch: Batch, n: int, index: int
) -> None:
    panel = batch[0][n - 3]
    row = panel.positions[index]
    pin = _ordered().reference(batch[0][0].binding, row.position)
    for fault in (
        {"holds": 1},
        {"contacts": 1},
        {"postings": 1},
        {"risk_checks": 1},
        {"consumed": 1},
        {"request": _pin("request")},
        {"pin": pin, "evidence": pin},
    ):
        rows = list(panel.positions)
        rows[index] = row.model_copy(update=fault)
        changed = panel.model_copy(update={"positions": tuple(rows)})
        _reject(batch, changed, "Missing or charged inherited reference")
    repeated = (panel.positions[0], *panel.positions[:-1])
    changed = panel.model_copy(update={"positions": repeated})
    _reject(batch, changed, "Foreign preview position")


def test_consistent_foreign_skips_still_need_the_independent_tip(batch: Batch) -> None:
    old = _ordered()
    changed = old.entries[0].model_copy(update={"review_seal": _pin("other")})
    history = old.model_copy(update={"entries": (changed, *old.entries[1:])})
    for n in (5, *_UNRESOLVED):
        foreign, _ = _archived(n, history)
        original = batch[0][n - 3]
        assert foreign.positions[0].pin != original.positions[0].pin
        assert foreign.entries[-1].head != original.entries[-1].head
        _reject(batch, foreign, "Unbound preview journal")


@pytest.mark.parametrize("n", _UNRESOLVED)
def test_unresolved_dispatch_has_exact_fence_and_no_new_settlement(
    batch: Batch, n: int
) -> None:
    panel = batch[0][n - 3]
    assert panel.entries[-1].generation == 2
    for other in (1, 3):
        changed = panel.model_copy(update={"lease_fence": other})
        _reject(batch, changed, "Unbound preview journal")
    paid = panel.positions[-1].model_copy(update={"consumed": 0})
    changed = panel.model_copy(update={"positions": (*panel.positions[:3], paid)})
    _reject(batch, changed, "Different unresolved operation")


@pytest.mark.parametrize("n", [3, 5])
def test_original_settlement_must_match_exactly(batch: Batch, n: int) -> None:
    panel = batch[0][n - 3]
    last = panel.positions[-1]
    assert last.consumed is not None
    changed = last.model_copy(update={"consumed": last.consumed + 1})
    rows = (*panel.positions[:-1], changed)
    wrong = panel.model_copy(update={"positions": rows})
    _reject(batch, wrong, "Changed original result")


@pytest.mark.parametrize(
    ("worker", "generation", "reason"),
    [
        ("other", 2, "Invalid preview journal fence"),
        ("worker-11-1", 1, "Invalid preview journal fence"),
        ("worker-11-2", 3, "Invalid preview journal fence"),
        ("other", 3, "Unbound preview journal"),
    ],
)
def test_recomputed_dispatch_cannot_change_executor(
    batch: Batch, worker: str, generation: int, reason: str
) -> None:
    panel = batch[0][-1]
    dispatch = panel.entries[-1]
    operation = panel.positions[-1]
    assert operation.request is not None
    event = log.Entry(
        **dispatch.model_dump(exclude={"worker", "generation"}),
        recorded=panel.opened + timedelta(seconds=5),
        worker=_id(worker),
        generation=generation,
        content=operation.operation.bytes + bytes.fromhex(operation.request),
    )
    event = event.model_copy(update={"head": event.computed_head()})
    event.check()
    edited = preview.Entry.model_validate(
        event.model_dump(exclude={"content", "recorded"})
    )
    changed = panel.model_copy(
        update={
            "entries": (*panel.entries[:-1], edited),
            "lease_fence": generation,
        }
    )
    _reject(batch, changed, reason)
