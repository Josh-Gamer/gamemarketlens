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
from game_market_intel.research_reports.quality_pair import (
    scoped_passage_finals as scope,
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


class ScopedFinalStudy(PairedReportStudy):
    nodes = tuple(f.node for f in scope.FINALS)
    followup = True
    ledger = staticmethod(PairedFollowupStudy.ledger)

    def __init__(
        self, previous: PairedFollowupStudy, original: JointReportExport
    ) -> None:
        super().__init__(previous.factory, previous.client_factory)
        self.previous = previous
        self.original = original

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
    ) -> Flow:
        final = scope.BY_ORDINAL[ordinal]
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
            units, evidence, lineage = scope.prepare(
                final, self.original, pending.packet, old_answer, earlier
            )
            if reading_material is not None:
                # A closed intermediate language ballot yields the next language;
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
        return scope.review(final, units, evidence, lineage)


@validated_originals()
def run_scoped(
    study: PairedFollowupStudy,
    owner: UUID,
    ordinal: int,
    ticket: UUID | None,
    authorize: Callable[[], None],
    *,
    preview: bool,
) -> ReportData:
    final = scope.BY_ORDINAL.get(ordinal)
    if (
        final is None
        or sha256(str(owner).encode()).hexdigest() != OWNER_SHA256
        or (preview and ticket is not None)
    ):
        raise ValueError("Unknown scoped review operation.")
    sample = final.sample
    refs = {
        v[0]
        for v in (
            scope.CRITICS if sample.title == "Factorio" else scope.AIRPORT
        ).values()
    }
    original: JointReportExport | None = None

    def guard() -> None:
        nonlocal original
        authorize()
        now = datetime.now(UTC)
        with study.factory(owner) as tx:
            history = tx.paired_followup.history(study.node_for(final.previous))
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
    service = ScopedFinalStudy(study, original)
    if preview:
        with cast(OpenAI, study.client_factory()) as client:
            flow = service.initial_flow(
                owner,
                datetime.now(UTC) + timedelta(minutes=3),
                OpenAIResponseLookup(client),
                guard,
                {},
                ordinal=ordinal,
            )
            try:
                step = next(flow)
                if step.ordinal != ordinal:
                    raise ValueError("Different preview operation.")
                return {
                    "state": "prepared",
                    "ordinal": ordinal + 4,
                    "operation": str(final.node.operation),
                    "request_sha256": step.packet.fingerprint,
                    "parent_sha256": scope.ROOT,
                }
            finally:
                flow.close()
    result = service._run(owner, ordinal, ticket, guard, {})
    return {
        k: v for k, v in result.items() if k not in {"partial_editions", "editions"}
    }
