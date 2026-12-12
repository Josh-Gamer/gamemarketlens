"""Project both arms from the same original and the first settled language reviews."""

from collections.abc import Callable
from datetime import UTC, datetime
from hashlib import sha256
from typing import cast
from uuid import UUID

from game_market_intel.publication.study_reading import (
    StudyArm,
    StudyReading,
    project_reading,
)
from game_market_intel.research_reports.automatic_model_lookup import (
    OpenAIResponseLookup,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.model_recovery import canonical_sha256
from game_market_intel.research_reports.quality_pair import (
    after_final_manifest,
    blind_manifest,
    coverage_manifest,
    edition_scope_manifest,
    hike_reading_repair,
    prepublication_manifest,
    remaining_editions,
)
from game_market_intel.research_reports.quality_pair import (
    first_edition_manifest as manifest,
)
from game_market_intel.research_reports.quality_pair.cohort_manifest import Sample
from game_market_intel.research_reports.quality_review_manifest import OWNER_SHA256
from game_market_intel.research_reports.report_language import ReportLanguage
from game_market_intel.storage.postgresql.paired_report_ledger import History

from .cohort_study import ValleyWork
from .paired_followup_study import PairedFollowupStudy
from .paired_report_study import advance
from .scoped_reading_cache import Pair


def _sealed_parents(history: History) -> None:
    terminal = history.settled_self
    if not history.stopped or terminal is None:
        raise ValueError("Missing closed language-review history.")
    rows = (*history.parents, terminal)
    seal = canonical_sha256(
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
    if seal != prepublication_manifest.REDELIVERY_CHAIN or len(
        {r.response for r in rows}
    ) != len(rows):
        raise ValueError("Different closed language-review history.")


def rebuild_pair(
    study: PairedFollowupStudy,
    owner: UUID,
    ordinal: int,
    deadline: datetime,
    lookup: OpenAIResponseLookup,
    authorize: Callable[[], None],
    *,
    check_delivery: Callable[[], datetime] | None = None,
) -> Pair:
    authorize()
    sample: blind_manifest.Original | Sample
    current = edition_scope_manifest.FINALS.get(ordinal)
    repair = current or after_final_manifest.FINALS.get(ordinal)
    amendment = ordinal in hike_reading_repair.READINGS
    if amendment:
        sample = blind_manifest.HIKE
        _, study_root = hike_reading_repair.BY_CASE[ordinal]
    elif repair:
        sample = repair.sample
        study_root = (
            edition_scope_manifest.ROOT if current else after_final_manifest.ROOT
        )
    elif ordinal in prepublication_manifest.FINALS:
        sample = prepublication_manifest.FINALS[ordinal]
        study_root = prepublication_manifest.ROOT
    elif ordinal in coverage_manifest.FINALS:
        sample = coverage_manifest.FINALS[ordinal]
        study_root = coverage_manifest.ROOT
    elif ordinal in blind_manifest.FINALS:
        sample = blind_manifest.FINALS[ordinal]
        study_root = blind_manifest.ROOT
    else:
        batch = remaining_editions if ordinal in remaining_editions.FINALS else manifest
        sample = batch.FINALS[ordinal]
        study_root = batch.ROOT
    language = (
        hike_reading_repair.READINGS[ordinal]
        if amendment
        else study.node_for(ordinal).language
    )
    if (
        language not in ("en", "zh-CN", "zh-TW")
        or sha256(str(owner).encode()).hexdigest() != OWNER_SHA256
    ):
        raise ValueError("Different registered reading.")
    last = repair.nodes[-1] if repair else sample.nodes[-1]
    if amendment:
        last = hike_reading_repair.BY_CASE[ordinal][0][-1]
    checked = coverage_manifest.FINALS.get(ordinal)
    before_delivery = checked or prepublication_manifest.FINALS.get(ordinal)
    if before_delivery is not None:
        first = (
            checked.start + 3
            if checked
            else prepublication_manifest.FIRST_LANGUAGE[before_delivery]
        )
        last = study.node_for(first + 2)
    with study.factory(owner) as tx:
        history = tx.paired_followup.history(last)
        redelivery = (
            history.stopped
            and before_delivery == prepublication_manifest.REDELIVERY_SAMPLE
        )
        if redelivery:
            if check_delivery is None:
                raise ValueError("A new read-only delivery permit is required.")
            last = study.node_for(prepublication_manifest.REDELIVERY_TERMINAL)
            history = tx.paired_followup.history(last)
            _sealed_parents(history)
        elif before_delivery is not None:
            while (
                history.settled_self and history.settled_self.next_ordinal is not None
            ):
                previous = history.settled_self
                next_ordinal = previous.next_ordinal
                if (
                    history.owner != owner
                    or history.report_id != before_delivery.report
                    or history.stopped
                    or not history.response_bound
                    or datetime.now(UTC) >= min(deadline, history.deadline)
                    or previous.ordinal != last.ordinal
                    or previous.operation != last.operation
                    or previous.verdict != "usable"
                    or next_ordinal is None
                    or next_ordinal
                    not in (
                        coverage_manifest.following(last.ordinal)
                        if checked
                        else prepublication_manifest.following(last.ordinal)
                    )
                ):
                    raise ValueError("Invalid path to the completed language reviews.")
                last = study.node_for(next_ordinal)
                successor = tx.paired_followup.history(last)
                if successor.deadline != history.deadline:
                    raise ValueError("Different first-delivery window.")
                history = successor
    row = history.settled_self
    # A separate read-only permit sets the delivery deadline for a closed study.
    expires = deadline if redelivery else min(deadline, history.deadline)
    if (
        history.owner != owner
        or history.stopped != redelivery
        or not history.response_bound
        or not history.report_id
        or sha256(history.report_id.encode()).hexdigest() != sample.report_hash
        or datetime.now(UTC) >= expires
        or row is None
        or row.ordinal != last.ordinal
        or row.operation != last.operation
        or row.next_ordinal is not None
        or row.verdict != "usable"
    ):
        raise ValueError("First edition has no available terminal receipt.")

    def guard() -> None:
        authorize()
        current_end = (
            min(expires, check_delivery()) if redelivery and check_delivery else expires
        )
        if datetime.now(UTC) >= current_end:
            raise ValueError("First edition expired during replay.")

    work = ValleyWork()
    if redelivery:
        guard()
        preview = next(
            i
            for i, sample in prepublication_manifest.PREVIEWS.items()
            if sample == before_delivery
        )
        flow = study.initial_flow(owner, expires, lookup, guard, work, ordinal=preview)
        flow, pending = study.replay_parents(flow, history, expires, lookup, guard)
    else:
        flow, pending = study._restore(last, history, lookup, guard, work)
    try:
        if pending.ordinal != last.ordinal or pending.packet.fingerprint != row.request:
            raise ValueError("Different terminal ballot.")
        answer = study.receipt_answer(last, row, expires, lookup, guard)
        verdict, following, result = advance(flow, pending, answer, followup=True)
        if verdict != row.verdict or following is not None:
            raise ValueError("Different first edition result.")
        material = work.readings(result)
    finally:
        flow.close()
    original = JointReportExport.model_validate_json(material.canonical)
    root = canonical_sha256(
        [
            study_root,
            sample.original,
            [[p.request, p.observation, p.parsed] for p in (*history.parents, row)],
        ]
    )

    def project(arm: StudyArm) -> StudyReading:
        return project_reading(
            original,
            sample.original,
            arm,
            cast(ReportLanguage, language),
            material.editions,
            material.proof,
            material.units,
            material.evidence,
            study_root=root,
        )

    keep_until = min(expires, material.retain_until or expires)
    baseline, candidate = project("baseline"), project("candidate")
    guard()
    if datetime.now(UTC) >= keep_until:
        raise ValueError("Reading source permission expired.")
    return material.canonical, baseline, candidate, keep_until
