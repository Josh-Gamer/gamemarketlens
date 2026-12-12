"""Replay a sealed review pair and repair only the specified outstanding return."""

from collections.abc import Callable
from datetime import UTC, datetime
from hashlib import sha256
from uuid import UUID

from game_market_intel.research_reports.automatic_model_lookup import (
    OpenAIResponseLookup,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.quality_pair import (
    after_final_manifest as prior,
)
from game_market_intel.research_reports.quality_pair import cohort_trial
from game_market_intel.research_reports.quality_pair import (
    edition_scope_manifest as batch,
)
from game_market_intel.research_reports.quality_pair.content import Row
from game_market_intel.research_reports.quality_review_manifest import OWNER_SHA256
from game_market_intel.storage.postgresql.paired_report_ledger import History, Parent

from . import after_final_study
from .cohort_study import ValleyWork
from .paired_report_study import Flow, PairedReportStudy, ReportData, advance


def verified_pair(
    group: prior.Group, owner: UUID, history: History
) -> tuple[Parent, ...]:
    if (
        history.owner != owner
        or not history.stopped
        or not history.response_bound
        or history.report_id != group.sample.report
        or history.settled_self is None
        or len(history.parents) != 1
    ):
        raise ValueError("Expected a closed language pair on the same original.")
    rows = (*history.parents, history.settled_self)
    previous = batch.PREVIOUS[group.start]
    if (
        rows[0].response == rows[1].response
        or previous.language != group.language
        or previous.parent != group.parent
    ):
        raise ValueError("Different language pair.")
    for row, node in zip(rows, previous.nodes, strict=True):
        if (
            row.ordinal != node.ordinal
            or row.operation != node.operation
            or row.next_ordinal != (previous.start + 1 if row == rows[0] else None)
            or row.verdict != "usable"
            or not batch.matches(row.ordinal, row.request, row.observation, row.parsed)
        ):
            raise ValueError("An earlier language receipt or transition differs.")
    return rows


def remaining(
    group: prior.Group, previous: Row, readings: Row, proposals: Row
) -> tuple[Row, Row]:
    """Preserve accepted readings, merged copies and the actual return."""
    (key,) = group.targets
    audit = previous["repair"]
    checked = audit["decisions"]
    accepted = set(audit["accepted"])
    vote = checked.get(key)
    if (
        audit["invalid"]
        or audit["withdrawn"]
        or set(audit["requested"]) != set(batch.PREVIOUS[group.start].targets)
        or set(proposals) != set(checked)
        or set(checked) != accepted | {key}
        or key in accepted
        or previous["locations"][key]["action"] != "exclude"
        or not vote
        or vote["action"] != "revise"
        or vote["reason"] != "missing_qualification"
        or set(vote["evidence_ids"])
        != set(readings[key]["support"] + readings[key]["contrary"])
        or any(
            checked[k] != previous["decisions"][k] or checked[k]["action"] != "accept"
            for k in accepted
        )
    ):
        raise ValueError(
            "Different outstanding passage or previously accepted decision."
        )
    current = {k: v for k, v in previous.items() if k != "repair"}
    current["decisions"] = {**current["decisions"], key: vote}
    return {**readings, **proposals}, current


def resume(
    study: PairedReportStudy,
    owner: UUID,
    deadline: datetime,
    lookup: OpenAIResponseLookup,
    authorize: Callable[[], None],
    editions: ReportData,
    ordinal: int,
) -> Flow:
    preview = ordinal in batch.PREVIEWS
    group = (batch.PREVIEWS if preview else batch.BY_ORDINAL)[ordinal]
    previous = batch.PREVIOUS[group.start]
    lang = group.language
    work = editions if isinstance(editions, ValleyWork) else ValleyWork()

    def guard() -> None:
        authorize()
        if sha256(str(owner).encode()).hexdigest() != OWNER_SHA256 or datetime.now(
            UTC
        ) >= min(deadline, work.retain_until or deadline):
            raise ValueError("Expired or mismatched edition scope.")

    guard()
    with study.factory(owner) as tx:
        ledger = tx.paired_followup
        if not preview:
            current = ledger.history(study.node_for(ordinal))
            if (
                current.owner != owner
                or current.stopped
                or current.deadline != deadline
                or current.report_id != group.sample.report
            ):
                raise ValueError("Unavailable edition scope.")
        rows = verified_pair(group, owner, ledger.history(previous.nodes[-1]))
    capture: Row = {}
    old_preview = next(i for i, g in prior.PREVIEWS.items() if g == previous)
    flow = after_final_study.resume(
        study, owner, deadline, lookup, guard, work, old_preview, proposals=capture
    )
    try:
        pending = next(flow)
        for row in rows:
            guard()
            if (
                pending.ordinal != row.ordinal
                or pending.packet.fingerprint != row.request
            ):
                raise ValueError("Different language replay.")
            answer = study.receipt_answer(
                study.node_for(row.ordinal), row, deadline, lookup, guard
            )
            verdict, following, result = advance(flow, pending, answer, followup=True)
            if verdict != row.verdict or row.next_ordinal != (
                following.ordinal if following else None
            ):
                raise ValueError("Different language disposition.")
            if following is not None:
                pending = following
    finally:
        flow.close()
    guard()
    proof = result["review"]
    earlier = proof["final"][lang]
    units, readings, evidence = work.material["recover_language_finals"][lang]
    localized, base = remaining(group, earlier, readings, capture)
    # Keep both prior decisions and their first visible text. The new operation
    # has its own budget and cannot trigger any other language or content step.
    candidate = work["candidate"]
    if not isinstance(candidate, dict) or not isinstance(candidate.get(lang), dict):
        raise ValueError("Missing previously accepted language edition.")
    before = candidate[lang]
    stage: Row = {"candidate": {lang: before}}
    current_proof: Row = {"final": {lang: base}}
    yield from cohort_trial.repair_language(
        group.sample.title,
        JointReportExport.model_validate_json(work.canonical),
        lang,
        group.nodes[0],
        units,
        localized,
        evidence,
        stage,
        current_proof,
        only=frozenset(group.targets),
        proposals=work.material.get("recover_edition_proposals"),
    )
    guard()
    now = stage["candidate"][lang]
    updated = current_proof["final"][lang]
    if (
        "repair" not in updated
        or any(now.get(k) != v for k, v in before.items())
        or set(now) - set(before) != set(updated["repair"]["accepted"])
    ):
        raise ValueError("A prior reading changed or a return lacked approval.")
    updated["previous_review"] = earlier
    proof["final"][lang] = updated
    candidate[lang] = now
    return work, proof
