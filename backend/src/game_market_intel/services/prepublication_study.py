"""Resume at the first changed language ballot, reusing closed content receipts."""

from collections.abc import Callable
from datetime import UTC, datetime
from hashlib import sha256
from uuid import UUID

from game_market_intel.research_reports.automatic_model_lookup import (
    OpenAIResponseLookup,
)
from game_market_intel.research_reports.quality_pair import blind_manifest
from game_market_intel.research_reports.quality_pair import (
    prepublication_manifest as batch,
)
from game_market_intel.research_reports.quality_pair.graph import LANGUAGES
from game_market_intel.research_reports.quality_review_manifest import OWNER_SHA256

from . import blind_study
from .after_final_study import verified_parents
from .cohort_study import ValleyWork
from .paired_report_study import Flow, PairedReportStudy, ReportData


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
    spec = (batch.PREVIEWS if preview else batch.BY_ORDINAL)[ordinal]
    first = batch.FIRST_LANGUAGE[spec]
    work = editions if isinstance(editions, ValleyWork) else ValleyWork()

    def guard() -> None:
        authorize()
        if sha256(str(owner).encode()).hexdigest() != OWNER_SHA256 or datetime.now(
            UTC
        ) >= min(deadline, work.retain_until or deadline):
            raise ValueError("Owner or deadline differs for first delivery.")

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
                raise ValueError("Closed or mismatched first-delivery batch.")
        previous = ledger.history(spec.nodes[-1])
    rows = verified_parents(spec, owner, previous)
    original_preview = next(
        i for i, item in blind_manifest.PREVIEWS.items() if item == spec
    )
    flow = blind_study.resume(
        study, owner, deadline, guard, work, original_preview, before_delivery=True
    )
    try:
        pending = next(flow)
        # The three historical language ballots remain separate first-result
        # evidence. They never decide the candidate's new reader wording.
        for row in rows[:-3]:
            guard()
            if (
                pending.ordinal != row.ordinal
                or pending.packet.fingerprint != row.request
            ):
                raise ValueError("The shared or content ballot changed before replay.")
            answer = study.receipt_answer(
                study.node_for(row.ordinal), row, deadline, lookup, guard
            )
            try:
                pending = flow.send(answer)
            except StopIteration as error:
                raise ValueError("Replay ended before the new first final.") from error
        if pending.ordinal != first:
            raise ValueError(
                "Replay did not reach the first registered language final."
            )
        while True:
            guard()
            if batch.BY_ORDINAL.get(pending.ordinal) != spec:
                raise ValueError("Request outside this report's language reviews.")
            answer = yield pending
            guard()
            try:
                pending = flow.send(answer)
            except StopIteration as done:
                if "review_progress" in work:
                    raise ValueError("The candidate has unfinished language reviews.")
                published, proof = done.value
                if published is not work or not isinstance(proof, dict):
                    raise ValueError("Unexpected first-delivery result.")
                for editions_by_language in (work.get("candidate"), proof.get("final")):
                    if not isinstance(editions_by_language, dict) or set(
                        editions_by_language
                    ) != set(LANGUAGES):
                        raise ValueError(
                            "First delivery needs all three final editions."
                        )
                return work, proof
    finally:
        flow.close()
