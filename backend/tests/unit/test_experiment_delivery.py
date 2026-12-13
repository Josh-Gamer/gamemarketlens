"""Restricted reading adapter, with synthetic custody and deterministic receipts."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from threading import Event
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

import pytest

from game_market_intel.api.bff_experiment_reading import SavedPair, deliver
from game_market_intel.api.bff_study_reading import ReadingCommand
from game_market_intel.publication.engine import PdfEngine
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.claim_editions import Final
from game_market_intel.research_reports.quality_pair.claim_revision import (
    inspect_content,
)
from game_market_intel.research_reports.quality_pair.editions import LOCALE
from game_market_intel.research_reports.quality_pair.experiment_protocol import (
    MAXIMUM,
    PLAN,
    SLOTS,
    Closure,
    Grant,
    Lease,
    Receipt,
    Run,
    skip_input,
)
from game_market_intel.research_reports.quality_pair.experiment_replay import replay
from game_market_intel.research_reports.quality_review_manifest import POSTREVIEW_POLICY

if TYPE_CHECKING:
    from test_claim_editions import RAW, change, paired, sample
else:
    from tests.unit.test_claim_editions import RAW, change, paired, sample


def fixture(*, partial: bool = False) -> SavedPair:
    packet, links, graph, shared, finals = sample()
    first = inspect_content(RAW, packet, links, shared)
    spec, base = paired(packet, graph, finals)
    corrections: tuple[Final, ...] = ()
    if partial:
        tw = finals[-1]
        returned = change(tw.review, "progress", action="revise")
        finals = (*finals[:2], replace(tw, review=returned))
        failed = change(returned, "progress", action="omit")
        corrections = (replace(tw, review=failed),)
    trial = replay(
        RAW, spec, first, base, spec.upstream, finals, corrections=corrections
    )
    now = datetime(2026, 12, 12, 23, 59, 56, tzinfo=UTC)
    grant = Grant(
        grant_id=uuid4(),
        owner=uuid4(),
        spec_sha256=spec.root,
        plan_sha256=PLAN,
        policy_revision=39,
        pricing_sha256=POSTREVIEW_POLICY,
        budget=MAXIMUM,
        opened=now,
        deadline=now + timedelta(minutes=5),
        revoked=None,
        closed=None,
    )
    lease = Lease(
        owner=grant.owner,
        grant_id=grant.grant_id,
        worker=uuid4(),
        fence=1,
        until=grant.deadline,
    )
    run = Run(spec=spec, grant=grant, history=())
    for slot, result in zip(SLOTS, trial.steps, strict=True):
        stamp = now + timedelta(seconds=slot.ordinal)
        pin = result.input_sha256 if result else skip_input(run.head, slot)
        op = run.next_operation(lease, stamp, pin)
        row = Receipt(
            operation=op,
            worker=lease.worker,
            fence=lease.fence,
            at=stamp,
            day=stamp.date(),
            state="settled",
            held=0,
            actual=1234 if result else 0,
            observation_sha256=digest([op.key, "observation"]) if result else None,
            output_sha256=result.output_sha256 if result else digest([pin, "no-call"]),
            decision=result.decision if result else "skipped",
        )
        run = Run(spec=spec, grant=grant, history=(*run.history, row))
        trial.verify(run, complete=False)
    closed = grant.model_copy(update={"closed": now + timedelta(minutes=1)})
    run = Run(spec=spec, grant=closed, history=run.history)
    closure = Closure(
        status="partial" if partial else "completed",
        head=run.head,
        readings=trial.editions,
    )
    return SavedPair(RAW, base, trial, run, closure)


@pytest.mark.parametrize("partial", [True, False])
def test_closed_pairs_match_their_release_and_retention_window(partial: bool) -> None:
    pair = fixture(partial=partial)
    grant = pair.run.grant
    engine = PdfEngine()
    calls = []
    end = datetime.now(UTC) + timedelta(minutes=4)

    def check(owner: UUID, grant_id: UUID, head: str) -> datetime:
        assert (owner, grant_id, head) == (grant.owner, grant.grant_id, pair.run.head)
        calls.append(head)
        return end

    def reject(*args: object) -> None:
        raise AssertionError("Unexpected PDF claim.")

    try:
        for row in pair.closure.readings:
            cmd = ReadingCommand(view="reading", arm=row.arm, language=row.language)
            response = deliver(
                pair,
                grant.owner,
                cmd,
                authorize=check,
                claim_pdf=reject,
                cancelled=Event(),
                pdf=engine,
            )
            data = json.loads(bytes(response.body))["data"]
            assert response.headers["Cache-Control"] == "no-store"
            assert response.headers["X-GML-Reviewed-Edition"] == data["edition_sha256"]
            assert digest(data) == row.digest
            if row.arm == "candidate":
                keys = {p["unit_id"] for s in data["sections"] for p in s["paragraphs"]}
                assert ("progress" not in keys) == partial
        assert len(calls) == 12
        wrong = ReadingCommand(
            view="pdf",
            arm="candidate",
            language=next(iter(LOCALE)),
            edition_sha256=digest("wrong"),
        )
        with pytest.raises(ValueError, match="Different PDF"):
            deliver(
                pair,
                grant.owner,
                wrong,
                authorize=check,
                claim_pdf=reject,
                cancelled=Event(),
                pdf=engine,
            )
        cmd = ReadingCommand(view="reading", arm="candidate", language="en")
        with pytest.raises(ValueError):
            pair.reading(uuid4(), cmd)
        with pytest.raises(ValueError):
            replace(pair, baseline=pair.baseline[::-1]).reading(grant.owner, cmd)
        tampered = pair.run.history[-1].model_copy(
            update={"output_sha256": digest("changed")}
        )
        invalid = pair.run.model_copy(
            update={"history": (*pair.run.history[:-1], tampered)}
        )
        with pytest.raises(ValueError, match="substituted"):
            replace(pair, run=invalid).reading(grant.owner, cmd)
        end = datetime.now(UTC) - timedelta(seconds=2)
        with pytest.raises(ValueError, match="closed"):
            deliver(
                pair,
                grant.owner,
                cmd,
                authorize=check,
                claim_pdf=reject,
                cancelled=Event(),
                pdf=engine,
            )
    finally:
        engine.close()
