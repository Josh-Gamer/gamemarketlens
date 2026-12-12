"""Rebuild two closed language editions for a single independently billed successor."""

from collections.abc import Callable
from datetime import UTC, datetime
from hashlib import sha256
from uuid import UUID

from game_market_intel.research_reports.automatic_model_lookup import (
    OpenAIResponseLookup,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.model_recovery import canonical_sha256
from game_market_intel.research_reports.quality_pair import (
    hike_reading_repair as repair,
)
from game_market_intel.research_reports.quality_pair import prepublication_manifest
from game_market_intel.research_reports.quality_pair.core import Answer
from game_market_intel.research_reports.quality_pair.workflow import Awaiting
from game_market_intel.research_reports.quality_review_manifest import OWNER_SHA256
from game_market_intel.storage.postgresql.paired_report_ledger import History

from .cohort_study import ValleyWork
from .paired_report_study import Flow, PairedReportStudy, ReportData, advance


def _history(history: History, owner: UUID, terminal: int) -> None:
    if (
        not history.stopped
        or not history.response_bound
        or history.owner != owner
        or history.report_id != repair.HIKE.report
        or not history.settled_self
        or history.settled_self.ordinal != terminal
    ):
        raise ValueError("The accepted edition is not bound to its closed report.")
    rows = (*history.parents, history.settled_self)
    if terminal == 224:
        if [r.ordinal for r in rows] != [223, 224] or any(
            sha256(":".join((r.request, r.observation, r.parsed)).encode()).hexdigest()
            != pin
            for r, pin in zip(rows, repair.DONOR_PINS, strict=True)
        ):
            raise ValueError("Different closed Traditional correction.")
    elif terminal == 237:
        if (
            canonical_sha256(
                [
                    [
                        r.ordinal,
                        str(r.operation),
                        r.request,
                        r.observation,
                        r.parsed,
                        r.verdict,
                        r.next_ordinal,
                    ]
                    for r in rows
                ]
            )
            != prepublication_manifest.REDELIVERY_CHAIN
        ):
            raise ValueError("Different closed trilingual reading.")
    else:
        raise ValueError("Unknown closed edition.")
    if len({r.response for r in rows}) != len(rows):
        raise ValueError("Repeated historical response.")


def _restore_closed(
    study: PairedReportStudy,
    owner: UUID,
    deadline: datetime,
    lookup: OpenAIResponseLookup,
    guard: Callable[[], None],
    work: ValleyWork,
    preview: int,
    history: History,
) -> tuple[ReportData, Answer | None]:
    guard()
    flow = study.initial_flow(owner, deadline, lookup, guard, work, ordinal=preview)
    price = None
    try:
        pending: Awaiting | None = next(flow)
        assert history.settled_self is not None
        for row in (*history.parents, history.settled_self):
            guard()
            node = study.node_for(row.ordinal)
            if (
                pending is None
                or node.operation != row.operation
                or pending.ordinal != row.ordinal
                or pending.packet.fingerprint != row.request
                or row.verdict != "usable"
            ):
                raise ValueError("Different request in the archived review chain.")
            answer = study.receipt_answer(node, row, deadline, lookup, guard)
            if row.ordinal == 234:
                price = answer
            verdict, pending, result = advance(flow, pending, answer, followup=True)
            if verdict != row.verdict or row.next_ordinal != (
                pending.ordinal if pending else None
            ):
                raise ValueError("Different archived decision or transition.")
        if pending is not None or "review" not in result:
            raise ValueError("Incomplete historical reading.")
        return result["review"], price
    finally:
        flow.close()


def resume(
    study: PairedReportStudy,
    owner: UUID,
    deadline: datetime,
    lookup: OpenAIResponseLookup,
    authorize: Callable[[], None],
    editions: ReportData,
    ordinal: int,
) -> Flow:
    work = editions if isinstance(editions, ValleyWork) else ValleyWork()
    donor = ValleyWork()

    def guard() -> None:
        authorize()
        if sha256(str(owner).encode()).hexdigest() != OWNER_SHA256 or datetime.now(
            UTC
        ) >= min(
            deadline, work.retain_until or deadline, donor.retain_until or deadline
        ):
            raise ValueError("Reading amendment owner or permission expired.")

    guard()
    with study.factory(owner) as tx:
        ledger = tx.paired_followup
        preview = ordinal in repair.WINDOWS
        window = repair.WINDOWS.get(ordinal) or repair.BY_CASE.get(ordinal)
        if window is None:
            raise ValueError("Unknown reading amendment stage.")
        nodes, _ = window
        current = ledger.history(nodes[0] if preview else study.node_for(ordinal))
        if (
            current.owner != owner
            or current.stopped
            or current.report_id != repair.HIKE.report
            or current.deadline <= datetime.now(UTC)
            or (not preview and current.deadline != deadline)
        ):
            raise ValueError("No live grant for the reading amendment.")
        deadline = min(deadline, current.deadline)
        base_history = ledger.history(study.node_for(237))
        donor_history = ledger.history(study.node_for(224))
        _history(base_history, owner, 237)
        _history(donor_history, owner, 224)
    work.material["recover_language_finals"] = {}
    proof, price = _restore_closed(
        study, owner, deadline, lookup, guard, work, 247, base_history
    )
    reviewed_proposals: ReportData = {}
    donor.material["recover_edition_proposals"] = reviewed_proposals
    previous, _ = _restore_closed(
        study, owner, deadline, lookup, guard, donor, 227, donor_history
    )
    if (
        price is None
        or work.canonical != donor.canonical
        or sha256(work.canonical).hexdigest() != repair.HIKE.original
    ):
        raise ValueError("Different original or missing settled price correction.")
    guard()
    original = JointReportExport.model_validate_json(work.canonical)
    candidate = work["candidate"]
    prior_candidate = donor["candidate"]
    if not isinstance(candidate, dict) or not isinstance(prior_candidate, dict):
        raise ValueError("Missing candidate reading.")
    observed = work.material["recover_language_finals"]
    units, localized, evidence = observed["zh-TW"]
    candidate["zh-TW"], proof["final"]["zh-TW"] = repair.traditional(
        units,
        localized,
        evidence,
        candidate["zh-TW"],
        proof["final"]["zh-TW"],
        prior_candidate["zh-TW"],
        previous["final"]["zh-TW"],
        donor.material["evidence"],
        reviewed_proposals=reviewed_proposals,
    )
    units, localized, evidence = observed["zh-CN"]
    candidate["zh-CN"], proof["final"]["zh-CN"] = yield from repair.simplified(
        original,
        units,
        localized,
        evidence,
        candidate["zh-CN"],
        proof["final"]["zh-CN"],
        price,
        guard,
        nodes=nodes,
    )
    guard()
    limits = [v for v in (work.retain_until, donor.retain_until) if v is not None]
    work.retain_until = min(limits, default=None)
    return work, proof
