"""Replay a settled language ballot, then review only its approved passages."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from typing import cast
from uuid import UUID

from openai import OpenAI

from game_market_intel.research_reports.automatic_model_lookup import (
    OpenAIResponseLookup,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.model_recovery import canonical_sha256
from game_market_intel.research_reports.quality_pair import (
    attribution_finals,
    literal_feedback,
    qualified_feedback,
    remaining_passages,
    save_feedback_final,
    saved_game_credit,
)
from game_market_intel.research_reports.quality_pair import (
    scoped_passage_finals as scope,
)
from game_market_intel.research_reports.quality_pair.scoped_reading_manifest import (
    SETTLED,
)
from game_market_intel.research_reports.quality_review_manifest import (
    OWNER_SHA256,
    POSTREVIEW_POLICY,
)
from game_market_intel.research_reports.strategy_inputs import (
    StrategyRequest,
    StrategySelection,
    build_bundle,
)
from game_market_intel.storage.report_history_snapshot import validated_originals

from . import cohort_study
from .owned_report_translation import TranslationUnitOfWork
from .paired_followup_study import PairedFollowupStudy
from .paired_report_study import Flow, PairedReportStudy, ReportData, advance
from .scoped_edition import corrected_edition


class ScopedFinalStudy(PairedReportStudy):
    nodes = tuple(
        f.node
        for f in (
            *scope.FINALS,
            *remaining_passages.FINALS.values(),
            *attribution_finals.FINALS.values(),
            save_feedback_final.FINAL,
            qualified_feedback.FINAL,
            literal_feedback.FINAL,
        )
    )
    followup = True
    ledger = staticmethod(PairedFollowupStudy.ledger)

    def __init__(
        self,
        previous: PairedFollowupStudy,
        original: JointReportExport,
        wording: dict[str, str] | None = None,
    ) -> None:
        super().__init__(previous.factory, previous.client_factory)
        self.previous = previous
        self.original = original
        self.wording = wording

    def initial_flow(
        self,
        owner: UUID,
        deadline: datetime,
        lookup: OpenAIResponseLookup,
        authorize: Callable[[], None],
        editions: ReportData,
        *,
        ordinal: int = 111,
        reading_material: ReportData | None = None,
        successor: scope.Final | None = None,
        preview_remaining: bool = False,
    ) -> Flow:
        if ordinal in (
            save_feedback_final.FINAL.node.ordinal,
            qualified_feedback.FINAL.node.ordinal,
            literal_feedback.FINAL.node.ordinal,
        ):
            from .save_feedback_study import review_feedback

            return review_feedback(
                self,
                owner,
                deadline,
                lookup,
                authorize,
                reading_material,
                complete=ordinal != save_feedback_final.FINAL.node.ordinal,
                literal=ordinal == literal_feedback.FINAL.node.ordinal,
            )
        if ordinal in remaining_passages.FINALS:
            return self.remaining_flow(
                owner,
                ordinal,
                deadline,
                lookup,
                authorize,
                reading_material,
                preview_remaining,
            )
        attribution = ordinal in attribution_finals.FINALS
        final = (
            attribution_finals.FINALS[ordinal]
            if attribution
            else scope.BY_ORDINAL[ordinal]
        )
        old_node = self.previous.node_for(final.previous)
        authorize()
        with self.factory(owner) as tx:
            old = tx.paired_followup.history(old_node)
        receipt = old.settled_self
        if (
            old.owner != owner
            or not old.stopped
            or not old.response_bound
            or not old.report_id
            or sha256(old.report_id.encode()).hexdigest() != final.sample.report_hash
            or receipt is None
            or receipt.ordinal != final.previous
            or receipt.verdict != "usable"
            or (receipt.request, receipt.observation, receipt.parsed)
            != (final.request, final.observation, final.parsed)
        ):
            raise ValueError("Different closed language final.")
        replayed: ReportData = {}
        earlier: scope.EarlierReview | None = None
        replay = cohort_study.resume(
            self.previous,
            final.sample,
            owner,
            deadline,
            lookup,
            authorize,
            replayed,
            final.previous,
            preview=True,
            scoped_material=reading_material,
        )
        try:
            pending = next(replay)
            for parent in old.parents:
                if (
                    pending is None
                    or pending.ordinal != parent.ordinal
                    or pending.packet.fingerprint != parent.request
                ):
                    raise ValueError(
                        "Original review input differs from its settled predecessor."
                    )
                answer = self.previous.receipt_answer(
                    self.previous.node_for(parent.ordinal),
                    parent,
                    deadline,
                    lookup,
                    authorize,
                )
                verdict, following, _ = advance(replay, pending, answer, followup=True)
                if (
                    following is None
                    or verdict != parent.verdict
                    or following.ordinal != parent.next_ordinal
                ):
                    raise ValueError("Original review transition differs.")
                if parent.ordinal == final.sample.start:
                    earlier = scope.EarlierReview(pending.packet, answer, replayed)
                pending = following

            if (
                pending.ordinal != final.previous
                or pending.packet.fingerprint != receipt.request
            ):
                raise ValueError("Cannot recover the exact previous final ballot.")
            old_answer = self.previous.receipt_answer(
                old_node, receipt, deadline, lookup, authorize
            )
            if attribution:
                units, evidence, lineage = attribution_finals.prepare(
                    final, self.original, pending.packet, old_answer, self.wording or {}
                )
            else:
                units, evidence, lineage = scope.prepare(
                    final, self.original, pending.packet, old_answer, earlier
                )
            if successor is not None and reading_material is not None:
                selected, records, _ = scope.prepare(
                    final,
                    self.original,
                    pending.packet,
                    old_answer,
                    earlier,
                    remaining_targets=remaining_passages.TARGETS[
                        successor.node.ordinal
                    ],
                )
                reading_material["remaining_selected"] = selected
                reading_material["remaining_evidence"] = (
                    saved_game_credit.critic_review_evidence(self.original, records)
                )
            if reading_material is not None:
                # A settled intermediate language ballot yields the next language;
                # the last language returns the completed proof instead.
                proof = replayed["review_progress"]
                verdict, following, _ = advance(
                    replay, pending, old_answer, followup=True
                )
                if (
                    verdict != receipt.verdict
                    or (following.ordinal if following is not None else None)
                    != receipt.next_ordinal
                ):
                    raise ValueError("Different settled language transition.")
                lang = final.node.language
                reading_material.update(
                    baseline=replayed["baseline"][lang],
                    published=replayed["candidate"][lang],
                    first_final=proof["final"][lang],
                    selected=units,
                )
        finally:
            replay.close()
        return scope.review(
            final,
            units,
            evidence,
            lineage,
            assessment=(
                f"Check the actual {final.node.language} reading. Determine who spoke "
                "about the airport and what each player personally describes. Check "
                "the rationale, headline and limitations against both reviews. For "
                "a save-file passage, verify what the player could not find and the "
                "relationship between Steam and the game version."
                if attribution
                else None
            ),
            require_valid_votes=attribution,
        )

    def remaining_flow(
        self,
        owner: UUID,
        ordinal: int,
        deadline: datetime,
        lookup: OpenAIResponseLookup,
        authorize: Callable[[], None],
        reading_material: ReportData | None,
        preview: bool,
    ) -> Flow:
        final = remaining_passages.FINALS[ordinal]
        prior = scope.BY_ORDINAL[remaining_passages.PRECEDING[ordinal]]
        material: ReportData = {}
        flow = self.initial_flow(
            owner,
            deadline,
            lookup,
            authorize,
            {},
            ordinal=prior.node.ordinal,
            reading_material=material,
            successor=final,
        )
        lineage: ReportData = {}
        lang = final.node.language
        try:
            pending = next(flow)
            if (
                pending.ordinal != prior.node.ordinal
                or pending.packet.fingerprint != SETTLED[prior.node.ordinal][0]
            ):
                raise ValueError("Cannot reproduce the previous scoped correction.")
            selected = material.pop("remaining_selected")
            evidence = material.pop("remaining_evidence")
            if not preview:
                authorize()
                with self.factory(owner) as tx:
                    history = tx.paired_followup.history(prior.node)
                row = history.settled_self
                if (
                    history.owner != owner
                    or not history.stopped
                    or not history.response_bound
                    or not history.report_id
                    or sha256(history.report_id.encode()).hexdigest()
                    != final.sample.report_hash
                    or row is None
                    or row.ordinal != prior.node.ordinal
                    or row.verdict != "usable"
                    or (row.request, row.observation, row.parsed)
                    != SETTLED[prior.node.ordinal]
                ):
                    raise ValueError("The previous scoped correction is unavailable.")
                answer = self.previous.receipt_answer(
                    prior.node, row, deadline, lookup, authorize
                )
                verdict, following, result = advance(
                    flow, pending, answer, followup=True
                )
                if following is not None or verdict != row.verdict:
                    raise ValueError("The settled correction has a different result.")
                editions, proof = corrected_edition(prior, material, result["review"])
                combined = proof["final"][lang]
                if any(
                    combined["locations"][key]["action"] != "exclude"
                    for key in selected
                ):
                    raise ValueError("A target already has a published placement.")
                others = {
                    k: v for k, v in combined["decisions"].items() if k not in selected
                }
                lineage = {
                    "old_final": prior.node.ordinal,
                    "old_response_sha256": row.observation,
                    "untouched_count": len(others),
                    "untouched_sha256": canonical_sha256(others),
                }
                if reading_material is not None:
                    reading_material.update(
                        material,
                        published=editions["candidate"][lang],
                        first_final=combined,
                        selected=selected,
                    )
        finally:
            flow.close()
        return scope.review(
            final,
            selected,
            evidence,
            lineage,
            assessment=(
                f"Review the {lang} wording against the supplied review excerpt. "
                "Its language can differ from the recorded locale. Distinguish "
                "the report's interpretation from the outlet's own words."
                if ordinal != 122
                else "Check each attributed Traditional Chinese account independently. "
                "Check its support in its current chapter or in Player feedback themes."
            ),
            feedback_placements=set(selected) if ordinal == 122 else None,
        )


@validated_originals()
def run_scoped(
    study: PairedFollowupStudy,
    owner: UUID,
    ordinal: int,
    ticket: UUID | None,
    authorize: Callable[[], None],
    *,
    preview: bool,
    wording: dict[str, str] | None = None,
) -> ReportData:
    literal = ordinal == literal_feedback.FINAL.node.ordinal
    complete = literal or ordinal == qualified_feedback.FINAL.node.ordinal
    narrowed = ordinal == save_feedback_final.FINAL.node.ordinal or complete
    final = (
        literal_feedback.FINAL
        if literal
        else qualified_feedback.FINAL
        if complete
        else save_feedback_final.FINAL
        if narrowed
        else attribution_finals.FINALS.get(ordinal)
        or remaining_passages.FINALS.get(ordinal)
        or scope.BY_ORDINAL.get(ordinal)
    )
    if (
        final is None
        or sha256(str(owner).encode()).hexdigest() != OWNER_SHA256
        or (preview and ticket is not None)
    ):
        raise ValueError("Unknown scoped review operation.")
    sample = final.sample
    targets = remaining_passages.TARGETS.get(
        ordinal, scope.CRITICS if sample.title == "Factorio" else scope.AIRPORT
    )
    refs = (
        {
            ref.removeprefix("e-0-")
            for bound in attribution_finals.targets(
                150 if narrowed else ordinal
            ).values()
            for ref in bound
        }
        if ordinal in attribution_finals.FINALS or narrowed
        else {ref for ref, _ in targets.values()}
    )
    original: JointReportExport | None = None

    def guard() -> None:
        nonlocal original
        authorize()
        now = datetime.now(UTC)
        with study.factory(owner) as tx:
            parent = (
                qualified_feedback.FINAL.node
                if literal
                else save_feedback_final.FINAL.node
                if complete
                else save_feedback_final.PARENT.node
                if narrowed
                else study.node_for(final.previous)
            )
            history = tx.paired_followup.history(parent)
            rid = history.report_id
            if (
                history.owner != owner
                or not history.stopped
                or not rid
                or sha256(rid.encode()).hexdigest() != sample.report_hash
            ):
                raise ValueError("Different owner or saved report.")
            snap = cast(
                TranslationUnitOfWork, tx
            ).automatic_reports.read_active_snapshot(rid, shared_read=True)
            grants = (
                tx.paired_followup.fixed_research_policy(39, POSTREVIEW_POLICY)
                .model_plan(owner, now)
                .source_grants
            )
        data = snap.validate().report_json_bytes
        if sha256(data).hexdigest() != sample.original:
            raise ValueError("Owned source report changed.")
        if original is None:
            original = JointReportExport.model_validate_json(data)
        req = StrategyRequest(
            purpose="Recheck originally cited study passages",
            platform="Windows",
            region="US",
            as_of=original.report.generated_at,
            selections=(
                StrategySelection(
                    report_id=rid,
                    original_sha256=sample.original,
                    role="target",
                    selection_reason="Review evidence bound to this language final",
                ),
            ),
        )
        allowed = {
            e.evidence_id
            for e in build_bundle(req, {rid: data}, tuple(grants), now=now).evidence
            if e.model_allowed and e.web_allowed and e.pdf_allowed
        }
        if any(f"e-0-{ref}" not in allowed for ref in refs):
            raise ValueError("Current use no longer covers a target source.")

    guard()
    if original is None:
        raise ValueError("Missing source report.")
    service = ScopedFinalStudy(study, original, wording)
    if preview:
        with cast(OpenAI, study.client_factory()) as client:
            flow = service.initial_flow(
                owner,
                datetime.now(UTC) + timedelta(minutes=3),
                OpenAIResponseLookup(client),
                guard,
                {},
                ordinal=ordinal,
                preview_remaining=ordinal in remaining_passages.FINALS,
            )
            try:
                step = next(flow)
                if step.ordinal != ordinal:
                    raise ValueError("Different preview operation.")
                return {
                    "state": "prepared",
                    "ordinal": literal_feedback.PREVIEW
                    if literal
                    else qualified_feedback.PREVIEW
                    if complete
                    else save_feedback_final.PREVIEW
                    if narrowed
                    else ordinal + (3 if ordinal in attribution_finals.FINALS else 4),
                    "operation": str(final.node.operation),
                    "request_sha256": step.packet.fingerprint,
                    "parent_sha256": literal_feedback.ROOT
                    if literal
                    else qualified_feedback.ROOT
                    if complete
                    else save_feedback_final.ROOT
                    if narrowed
                    else attribution_finals.ROOT
                    if ordinal in attribution_finals.FINALS
                    else remaining_passages.ROOT
                    if ordinal in remaining_passages.FINALS
                    else scope.ROOT,
                }
            finally:
                flow.close()
    result = service._run(owner, ordinal, ticket, guard, {})
    if (ordinal in attribution_finals.FINALS or narrowed) and "review" in result:
        review = result["review"]
        if narrowed:
            feedback = save_feedback_final.KEY
            result["feedback_retained"] = feedback in review["retained"]
            result["feedback_reason"] = review["decisions"][feedback]["reason"]
        result["review"] = {
            k: review[k]
            for k in (
                "old_final",
                "old_response_sha256",
                "untouched_count",
                "untouched_sha256",
            )
        }
        result["review"]["decisions_sha256"] = canonical_sha256(review["decisions"])
    return {
        k: v for k, v in result.items() if k not in {"partial_editions", "editions"}
    }
