"""Replay the parent edition before asking about its single missing player account."""

from collections.abc import Callable
from datetime import datetime
from hashlib import sha256
from uuid import UUID

from game_market_intel.research_reports.automatic_model_lookup import (
    OpenAIResponseLookup,
)
from game_market_intel.research_reports.quality_pair import (
    qualified_feedback,
)
from game_market_intel.research_reports.quality_pair import (
    save_feedback_final as scoped,
)
from game_market_intel.research_reports.quality_pair.scoped_passage_finals import review

from .paired_report_study import Flow, ReportData, advance
from .scoped_edition import corrected_edition
from .scoped_final_study import ScopedFinalStudy


def review_feedback(
    service: ScopedFinalStudy,
    owner: UUID,
    deadline: datetime,
    lookup: OpenAIResponseLookup,
    authorize: Callable[[], None],
    reading_material: ReportData | None,
    *,
    complete: bool = False,
) -> Flow:
    final = qualified_feedback.FINAL if complete else scoped.FINAL
    parent = scoped.FINAL if complete else scoped.PARENT
    wording = service.wording or {}
    inherited = ("rationale", "save", "narrowed") if complete else ("rationale", "save")
    proposal = "complete" if complete else "narrowed"
    if set(wording) != {*inherited, proposal}:
        raise ValueError("Missing parent or proposed reading.")
    authorize()
    with service.factory(owner) as tx:
        history = tx.paired_followup.history(parent.node)
    row = history.settled_self
    if (
        history.owner != owner
        or not history.stopped
        or not history.response_bound
        or not history.report_id
        or sha256(history.report_id.encode()).hexdigest() != final.sample.report_hash
        or row is None
        or row.ordinal != final.previous
        or row.operation != parent.node.operation
        or row.verdict != "usable"
        or row.next_ordinal is not None
        or (row.request, row.observation, row.parsed)
        != (final.request, final.observation, final.parsed)
    ):
        raise ValueError("Different settled attribution final.")
    earlier = ScopedFinalStudy(
        service.previous,
        service.original,
        {k: wording[k] for k in inherited},
    )
    material: ReportData = {}
    flow = earlier.initial_flow(
        owner,
        deadline,
        lookup,
        authorize,
        {},
        ordinal=final.previous,
        reading_material=material,
    )
    try:
        pending = next(flow)
        if (
            pending.ordinal != final.previous
            or pending.packet.fingerprint != row.request
        ):
            raise ValueError("Cannot reproduce the settled attribution final.")
        answer = service.previous.receipt_answer(
            parent.node, row, deadline, lookup, authorize
        )
        verdict, following, result = advance(flow, pending, answer, followup=True)
        if following is not None or verdict != row.verdict:
            raise ValueError("Different attribution final transition.")
        editions, proof = corrected_edition(parent, material, result["review"])
        combined = proof["final"]["zh-TW"]
        published = editions["candidate"]["zh-TW"]
        prepare = qualified_feedback.prepare if complete else scoped.prepare
        selected, evidence, lineage = prepare(
            material["selected"],
            material["evidence"],
            combined,
            published,
            wording[proposal],
        )
        if reading_material is not None:
            reading_material.update(
                material, published=published, first_final=combined, selected=selected
            )
    finally:
        flow.close()
    return review(
        final,
        selected,
        evidence,
        lineage,
        assessment=qualified_feedback.ASSESSMENT
        if complete
        else (
            "Independently assess this exact Traditional Chinese passage as an "
            "abridged account from one Steam player in Player feedback themes. "
            "Check each retained clause against the cited comment, including what "
            "the player could not find, the comparison with Wikipedia and the "
            "uncertainty about storage. Check that omitting the opening preserves "
            "the scope and meaning. Return the specific reason for any omission."
        ),
        require_valid_votes=True,
    )
