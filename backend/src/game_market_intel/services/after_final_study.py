"""Rebuild the sealed first edition before starting one restricted language pair."""

from collections.abc import Callable
from datetime import UTC, datetime
from hashlib import sha256
from uuid import UUID

from game_market_intel.research_reports.automatic_model_lookup import (
    OpenAIResponseLookup,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.quality_pair import (
    after_final_manifest as batch,
)
from game_market_intel.research_reports.quality_pair import blind_manifest, cohort_trial
from game_market_intel.research_reports.quality_review_manifest import OWNER_SHA256
from game_market_intel.storage.postgresql.paired_report_ledger import History, Parent

from . import blind_study
from .cohort_study import ValleyWork
from .paired_report_study import Flow, PairedReportStudy, ReportData, advance


def verified_parents(
    group: batch.Group, owner: UUID, history: History
) -> tuple[Parent, ...]:
    if (
        history.owner != owner
        or not history.stopped
        or not history.response_bound
        or history.report_id != group.sample.report
        or history.settled_self is None
    ):
        raise ValueError("A closed and settled first edition is required.")
    rows = (*history.parents, history.settled_self)
    nodes = [
        n
        for n in blind_manifest.NODES
        if blind_manifest.BY_ORDINAL[n.ordinal] == group.sample
    ]
    if len(rows) != len(nodes) or len({row.response for row in rows}) != len(rows):
        raise ValueError("A first edition receipt is missing or repeated.")
    for i, (row, node) in enumerate(zip(rows, nodes, strict=True)):
        if (
            row.ordinal != node.ordinal
            or row.operation != node.operation
            or row.verdict != "usable"
            or row.next_ordinal
            != (nodes[i + 1].ordinal if i + 1 < len(nodes) else None)
            or not batch.matches(row.ordinal, row.request, row.observation, row.parsed)
        ):
            raise ValueError("A first edition receipt or transition differs.")
    return rows


def resume(
    study: PairedReportStudy,
    owner: UUID,
    deadline: datetime,
    lookup: OpenAIResponseLookup,
    authorize: Callable[[], None],
    editions: ReportData,
    ordinal: int,
    *,
    proposals: ReportData | None = None,
) -> Flow:
    preview = ordinal in batch.PREVIEWS
    group = (batch.PREVIEWS if preview else batch.BY_ORDINAL)[ordinal]
    spec = group.sample
    work = editions if isinstance(editions, ValleyWork) else ValleyWork()

    def guard() -> None:
        authorize()
        if sha256(str(owner).encode()).hexdigest() != OWNER_SHA256 or datetime.now(
            UTC
        ) >= min(deadline, work.retain_until or deadline):
            raise ValueError("The repair scope has expired.")

    guard()
    with study.factory(owner) as tx:
        ledger = tx.paired_followup
        if not preview:
            current = ledger.history(study.node_for(ordinal))
            if (
                current.owner != owner
                or current.stopped
                or current.deadline != deadline
                or current.report_id != spec.report
            ):
                raise ValueError("Closed or mismatched repair scope.")
        history = ledger.history(spec.nodes[-1])
    rows = verified_parents(group, owner, history)
    # This is the pre-existing read-only input builder, never its dispatch path.
    captures: ReportData = {}
    work.material["recover_language_finals"] = captures
    original_preview = next(
        key for key, item in blind_manifest.PREVIEWS.items() if item == spec
    )
    flow = blind_study.resume(study, owner, deadline, guard, work, original_preview)
    try:
        pending = next(flow)
        for row in rows:
            guard()
            if (
                pending is None
                or pending.ordinal != row.ordinal
                or pending.packet.fingerprint != row.request
            ):
                raise ValueError("Different first edition request.")
            answer = study.receipt_answer(
                study.node_for(row.ordinal), row, deadline, lookup, guard
            )
            verdict, following, result = advance(flow, pending, answer, followup=True)
            if verdict != row.verdict or row.next_ordinal != (
                following.ordinal if following else None
            ):
                raise ValueError("Different first edition decision.")
            if following is not None:
                pending = following
    finally:
        flow.close()
    guard()
    if "review" not in result or set(captures) != {"en", "zh-CN", "zh-TW"}:
        raise ValueError("Incomplete first edition replay.")
    original = JointReportExport.model_validate_json(work.canonical)
    proof = result["review"]
    units, readings, evidence = captures[group.language]
    yield from cohort_trial.repair_language(
        spec.title,
        original,
        group.language,
        group.nodes[0],
        units,
        readings,
        evidence,
        work,
        proof,
        only=frozenset(group.targets),
        replay_sc116=True,
        proposals=proposals,
    )
    guard()
    if "repair" not in proof["final"][group.language]:
        raise ValueError("No registered return in the first edition.")
    return work, proof
