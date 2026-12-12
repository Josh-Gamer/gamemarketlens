"""Resume only C's closed Clockwork Orchard trial from its eight bound receipts."""

from collections.abc import Callable
from contextlib import AbstractContextManager
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from typing import cast
from uuid import UUID

from openai import OpenAI

from game_market_intel.research_reports.automatic_model_lookup import (
    OpenAIResponseLookup,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.research_reports.quality_pair import (
    after_final_manifest,
    blind_manifest,
    cohort_manifest,
    corrected_game_manifest,
    corrected_game_trial,
    coverage_manifest,
    edition_scope_manifest,
    factorio_manifest,
    first_edition_manifest,
    hike_reading_repair,
    hollow_final_manifest,
    hollow_knight_manifest,
    hollow_repair_manifest,
    hollow_simplified_manifest,
    hollow_traditional_manifest,
    openttd_manifest,
    openttd_trial,
    postreview,
    prepublication_manifest,
    reader_manifest,
    reader_row_manifest,
    reader_row_review,
    remaining_editions,
    saved_manifest,
    saved_reader_flow,
    saved_trial,
    traditional_repair_manifest,
    valley_review_manifest,
)
from game_market_intel.research_reports.quality_pair.followup import (
    FOLLOWUP,
    continuation,
)
from game_market_intel.research_reports.quality_pair.graph import NODES, Node
from game_market_intel.research_reports.quality_pair.saved_estimate import (
    EstimateReviewGrant,
)
from game_market_intel.research_reports.quality_pair.workflow import Awaiting
from game_market_intel.research_reports.quality_review_manifest import POSTREVIEW_POLICY
from game_market_intel.research_reports.strategy_inputs import (
    StrategyRequest,
    StrategySelection,
    build_bundle,
)
from game_market_intel.research_reports.strategy_semantic_artifact import (
    SavedSemanticResearch,
)
from game_market_intel.services import cohort_study, valley_reading
from game_market_intel.services.owned_report_translation import TranslationUnitOfWork
from game_market_intel.services.owned_strategy import (
    OwnedStrategyService,
    StrategyUnitOfWork,
)
from game_market_intel.services.paired_report_study import (
    Flow,
    PairedReportStudy,
    ReportData,
    TrialTransaction,
)
from game_market_intel.storage.postgresql.paired_report_ledger import (
    History,
    PairedReportLedger,
)

PARENT_LINEAGE = "18bb245b4c6078c0835526350e689067f8a7811262d70c222d5c2644ca8ae387"


class PairedFollowupStudy(PairedReportStudy):
    nodes = (
        *FOLLOWUP,
        *postreview.NODES,
        *saved_manifest.NODES,
        *reader_manifest.NODES,
        *reader_row_manifest.NODES,
        *openttd_manifest.NODES,
        *corrected_game_manifest.NODES,
        *factorio_manifest.NODES,
        *hollow_knight_manifest.NODES,
        *hollow_final_manifest.NODES,
        *hollow_repair_manifest.NODES,
        hollow_traditional_manifest.NODE,
        hollow_simplified_manifest.NODE,
        traditional_repair_manifest.NODE,
        *cohort_manifest.NODES,
        *valley_review_manifest.NODES,
        *first_edition_manifest.NODES,
        *remaining_editions.NODES,
        *blind_manifest.NODES,
        *after_final_manifest.NODES,
        *edition_scope_manifest.NODES,
        *prepublication_manifest.NODES,
        *hike_reading_repair.ALL_NODES,
        *coverage_manifest.NODES,
    )
    followup = True

    def __init__(
        self,
        factory: Callable[[UUID], AbstractContextManager[TrialTransaction]],
        client_factory: Callable[[], OpenAIClient],
    ) -> None:
        super().__init__(factory, client_factory)
        from .scoped_reading_cache import ComparisonCache

        self.valley_reader = valley_reading.ValleyReader(self)
        self.comparison_cache = ComparisonCache()

    def read_valley_editions(
        self, owner: UUID, report_id: str, authorize: Callable[[], None]
    ) -> cohort_study.ValleyReadings:
        return self.valley_reader.read(owner, report_id, authorize)

    def authorize_valley_reading(
        self, owner: UUID, report_id: str, authorize: Callable[[], None]
    ) -> datetime:
        return self.valley_reader.authorize_read(owner, report_id, authorize)

    @staticmethod
    def _valley_status(result: ReportData) -> ReportData:
        # Content is available only in the independently authorized reader.
        fields = (
            "state",
            "ordinal",
            "operation",
            "request_sha256",
            "response_sha256",
            "parsed_sha256",
            "provider_status",
            "verdict",
            "next_ordinal",
            "actual_nano_usd",
        )
        return {key: result[key] for key in fields if key in result}

    def claim_valley_pdf(
        self,
        owner: UUID,
        arm: str,
        language: str,
        edition_sha256: str,
        authorize: Callable[[], None],
    ) -> None:
        self.valley_reader.claim_pdf(owner, arm, language, edition_sha256, authorize)

    @staticmethod
    def ledger(tx: TrialTransaction) -> PairedReportLedger:
        return tx.paired_followup

    def initial_flow(
        self,
        owner: UUID,
        deadline: datetime,
        lookup: OpenAIResponseLookup,
        authorize: Callable[[], None],
        editions: ReportData,
        *,
        ordinal: int = 1,
    ) -> Flow:
        authorize()
        if (
            ordinal in hike_reading_repair.BY_CASE
            or ordinal in hike_reading_repair.WINDOWS
        ):
            from . import hike_reading_study

            return hike_reading_study.resume(
                self, owner, deadline, lookup, authorize, editions, ordinal
            )
        if (
            ordinal in prepublication_manifest.BY_ORDINAL
            or ordinal in prepublication_manifest.PREVIEWS
        ):
            from . import prepublication_study

            return prepublication_study.resume(
                self, owner, deadline, lookup, authorize, editions, ordinal
            )
        if (
            ordinal in edition_scope_manifest.BY_ORDINAL
            or ordinal in edition_scope_manifest.PREVIEWS
        ):
            from . import edition_scope_study

            return edition_scope_study.resume(
                self, owner, deadline, lookup, authorize, editions, ordinal
            )
        if (
            ordinal in after_final_manifest.BY_ORDINAL
            or ordinal in after_final_manifest.PREVIEWS
        ):
            from . import after_final_study

            return after_final_study.resume(
                self, owner, deadline, lookup, authorize, editions, ordinal
            )
        if (
            ordinal in blind_manifest.BY_ORDINAL
            or ordinal in blind_manifest.PREVIEWS
            or ordinal in coverage_manifest.BY_ORDINAL
            or ordinal in coverage_manifest.PREVIEWS
        ):
            from . import blind_study

            return blind_study.resume(
                self, owner, deadline, authorize, editions, ordinal
            )
        sample = (
            cohort_manifest.BY_ORDINAL.get(ordinal)
            or first_edition_manifest.BY_ORDINAL.get(ordinal)
            or remaining_editions.BY_ORDINAL.get(ordinal)
        )
        if ordinal in remaining_editions.PREVIEWS:
            sample = remaining_editions.PREVIEWS[ordinal]
        elif ordinal in first_edition_manifest.PREVIEWS:
            sample = first_edition_manifest.PREVIEWS[ordinal]
        elif 91 <= ordinal <= 93:
            sample = cohort_manifest.SAMPLES[ordinal - 91]
        elif valley_review_manifest.SAMPLE.start <= ordinal <= 100:
            sample = valley_review_manifest.SAMPLE
        if sample is not None:
            return cohort_study.resume(
                self,
                sample,
                owner,
                deadline,
                lookup,
                authorize,
                editions,
                ordinal,
                preview=91 <= ordinal <= 93
                or ordinal == 100
                or ordinal in first_edition_manifest.PREVIEWS
                or ordinal in remaining_editions.PREVIEWS,
            )
        if ordinal >= 24:
            if ordinal >= 49:
                original_hash, expected_report = (
                    hollow_knight_manifest.ORIGINAL,
                    "report-3288a4cebab2",
                )
            elif ordinal >= 38:
                original_hash, expected_report = (
                    factorio_manifest.ORIGINAL,
                    "report-463fab0a2339",
                )
            else:
                original_hash, expected_report = (
                    openttd_manifest.ORIGINAL,
                    "report-cb609f31f15f",
                )
            translated = ordinal >= 38
            now = datetime.now(UTC)
            with self.factory(owner) as tx:
                ledger = tx.paired_followup
                preview = ordinal in (63, 67, 69, 71)
                auth_ordinal = {63: 59, 67: 62, 69: 66, 71: 68}.get(ordinal, ordinal)
                authorization = ledger.history(self.node_for(auth_ordinal))
                report = authorization.report_id
                if (
                    report != expected_report
                    or authorization.owner != owner
                    or authorization.stopped != preview
                    or (not preview and authorization.deadline != deadline)
                    or now >= deadline
                ):
                    raise ValueError("Saved game study unavailable.")
                sources = (
                    ledger.fixed_research_policy(39, POSTREVIEW_POLICY)
                    .model_plan(owner, now)
                    .source_grants
                )
                data = cast(TranslationUnitOfWork, tx)
                snapshot = data.automatic_reports.read_active_snapshot(
                    report, shared_read=True
                )
                english = (
                    None
                    if translated
                    else data.report_translation.read_snapshot(
                        report, language="en", shared_read=True
                    )
                )
            raw = snapshot.validate().report_json_bytes
            if sha256(raw).hexdigest() != original_hash:
                raise ValueError("Saved comparison input differs.")
            presentation = None
            if not translated:
                if (
                    english is None
                    or sha256(english.payload).hexdigest() != openttd_manifest.ENGLISH
                ):
                    raise ValueError("Saved English edition differs.")
                presentation = english.validate(raw).presentation
            original = JointReportExport.model_validate_json(raw)
            request = StrategyRequest(
                purpose=(
                    "Evaluate supported content and repetition in "
                    f"{original.report.research_object.title} reader editions"
                ),
                platform="Windows",
                region="US",
                as_of=original.report.generated_at,
                selections=(
                    StrategySelection(
                        report_id=report,
                        original_sha256=original_hash,
                        role="target",
                        selection_reason=(
                            "Same saved game and source evidence for both workflows"
                        ),
                    ),
                ),
            )
            bundle = build_bundle(request, {report: raw}, tuple(sources), now=now)
            allowed = {
                e.evidence_id
                for e in bundle.evidence
                if e.model_allowed and e.web_allowed and e.pdf_allowed
            }
            if len(allowed) != (38 if translated else 26) or any(
                f"e-0-{fact.fact_id}" not in allowed
                for fact in original.report.structured_facts
                if fact.model_eligible
            ):
                raise ValueError(
                    "Study source grants no longer cover its approved inputs."
                )
            authorize()
            if translated:
                prior_english = None
                prior_simplified = None
                prior_traditional = None
                traditional = ordinal in (68, 69, 72)
                simplified = ordinal in (70, 71)
                if traditional or simplified:
                    with self.factory(owner) as tx:
                        closed_reviews = tx.paired_followup.history(
                            hollow_repair_manifest.NODES[-1]
                        )
                    self._require_traditional_parent(closed_reviews, owner, report)
                    if ordinal == 72:
                        reviewed_receipt = authorization.reviewed_parent
                        if (
                            reviewed_receipt is None
                            or reviewed_receipt.operation
                            != hollow_traditional_manifest.NODE.operation
                            or reviewed_receipt.request
                            != traditional_repair_manifest.ORIGINAL_REQUEST
                            or reviewed_receipt.observation
                            != traditional_repair_manifest.OBSERVATION
                            or reviewed_receipt.parsed
                            != hollow_simplified_manifest.TRADITIONAL_PARSED
                            or reviewed_receipt.verdict != "invalid"
                            or reviewed_receipt.next_ordinal is not None
                        ):
                            raise ValueError(
                                "The settled Traditional Chinese final differs."
                            )
                        prior_traditional = self.receipt_answer(
                            hollow_traditional_manifest.NODE,
                            reviewed_receipt,
                            deadline,
                            lookup,
                            authorize,
                        )
                    if simplified:
                        row = closed_reviews.parents[1]
                        if (
                            row.request != hollow_simplified_manifest.REQUEST
                            or row.observation != hollow_simplified_manifest.OBSERVATION
                        ):
                            raise ValueError(
                                "The settled Simplified Chinese receipt differs."
                            )
                        prior_simplified = self.receipt_answer(
                            hollow_repair_manifest.NODES[1],
                            row,
                            deadline,
                            lookup,
                            authorize,
                        )
                elif ordinal >= 64:
                    with self.factory(owner) as tx:
                        closed = tx.paired_followup.history(
                            hollow_final_manifest.NODES[-1]
                        )
                    if (
                        closed.owner != owner
                        or closed.report_id != report
                        or not closed.stopped
                        or closed.lineage != hollow_repair_manifest.PARENT
                        or len(closed.parents) != 1
                    ):
                        raise ValueError("The closed English review differs.")
                    row = closed.parents[0]
                    if (
                        row.ordinal != 60
                        or row.verdict != "invalid"
                        or row.observation
                        != hollow_repair_manifest.LEDGER_RESPONSE_SHA256
                        or row.request != hollow_repair_manifest.REQUEST
                    ):
                        raise ValueError("The bound English receipt differs.")
                    prior_english = self.receipt_answer(
                        hollow_final_manifest.NODES[0], row, deadline, lookup, authorize
                    )
                flow = openttd_trial.run(
                    original,
                    bundle,
                    None,
                    now,
                    editions,
                    factorio=38 <= ordinal < 49,
                    hollow_knight=ordinal >= 49,
                    resumed_language_finals=ordinal >= 60,
                    prior_english=prior_english,
                    traditional_only=traditional,
                    prior_simplified=prior_simplified,
                    prior_traditional=prior_traditional,
                )
                if ordinal >= 60:
                    return self._resume_hollow_finals(
                        owner,
                        deadline,
                        lookup,
                        authorize,
                        flow,
                        report,
                        72
                        if prior_traditional
                        else 70
                        if simplified
                        else 68
                        if traditional
                        else 64
                        if prior_english
                        else 60,
                    )
                return flow
            old_flow = openttd_trial.run(original, bundle, presentation, now, editions)
            if ordinal >= 34:
                # The closed baseline supplies four immutable inputs. Its old
                # content and language verdicts do not enter the corrected reviews.
                with self.factory(owner) as tx:
                    baseline = tx.paired_followup.history(openttd_manifest.NODES[4])
                if (
                    baseline.owner != owner
                    or not baseline.stopped
                    or baseline.report_id != report
                    or tuple(p.ordinal for p in baseline.parents) != (24, 25, 26, 27)
                    or any(p.verdict != "usable" for p in baseline.parents)
                ):
                    raise ValueError("The settled OpenTTD baseline is unavailable.")
                answers = [
                    self.receipt_answer(n, row, deadline, lookup, authorize)
                    for n, row in zip(
                        openttd_manifest.NODES[:4], baseline.parents, strict=True
                    )
                ]
                authorize()
                return corrected_game_trial.run(old_flow, answers, editions)
            return old_flow
        if ordinal >= 11:
            with self.factory(owner) as tx:
                authorization = tx.paired_followup.history(
                    self.nodes[ordinal - 1]
                    if ordinal >= 19
                    else saved_manifest.NODES[0]
                )
            report = authorization.report_id
            if (
                not report
                or authorization.owner != owner
                or authorization.stopped
                or deadline != authorization.deadline
            ):
                raise ValueError("Saved report study unavailable.")
            service = OwnedStrategyService(
                cast(Callable[[UUID], StrategyUnitOfWork], self.factory)
            )
            view = service.read(owner, report)
            if (
                sha256(view.original).hexdigest() != saved_manifest.ORIGINAL
                or not isinstance(view.saved, SavedSemanticResearch)
                or view.saved_receipt is None
                or view.saved_receipt.artifact_sha256 != saved_manifest.ANALYSIS
            ):
                raise ValueError("Saved study source no longer matches.")
            with self.factory(owner) as tx:
                english = cast(
                    TranslationUnitOfWork, tx
                ).report_translation.read_snapshot(
                    report, language="en", shared_read=True
                )
            if (
                english is None
                or sha256(english.payload).hexdigest() != saved_manifest.ENGLISH
            ):
                raise ValueError("Different English edition.")
            version = english.validate(view.original)
            authorize()
            if ordinal >= 19:
                with self.factory(owner) as tx:
                    old = tx.paired_followup.history(saved_manifest.NODES[-1])
                if (
                    old.owner != owner
                    or old.report_id != report
                    or not old.stopped
                    or old.lineage != reader_manifest.PARENT
                    or tuple(r.ordinal for r in old.parents) != tuple(range(11, 18))
                    or tuple(r.verdict for r in old.parents)
                    != ("usable",) * 6 + ("invalid",)
                ):
                    raise ValueError("Different closed reader pilot.")
                answers = [
                    self.receipt_answer(node, row, deadline, lookup, authorize)
                    for node, row in zip(
                        saved_manifest.NODES[:7], old.parents, strict=True
                    )
                ]
                authorize()
                reviews = saved_reader_flow.plans(
                    JointReportExport.model_validate_json(view.original),
                    view.saved.artifact,
                    version.presentation,
                    datetime.now(UTC),
                    EstimateReviewGrant(owner, report, deadline),
                    answers,
                )
                if ordinal >= 22:
                    original_final = reader_manifest.NODES[ordinal - 21]
                    record = next(
                        r
                        for r in authorization.parents
                        if r.ordinal == original_final.ordinal
                    )
                    if (
                        record.operation != original_final.operation
                        or record.verdict != "invalid"
                    ):
                        raise ValueError("Different predecessor reader decision.")
                    prior_final = self.receipt_answer(
                        original_final, record, deadline, lookup, authorize
                    )
                    authorize()
                    return reader_row_review.run(
                        reviews[ordinal - 21], prior_final, ordinal
                    )
                return saved_reader_flow.run(reviews[ordinal - 19], ordinal)
            return saved_trial.run(
                JointReportExport.model_validate_json(view.original),
                view.saved.artifact,
                version.presentation,
                datetime.now(UTC),
                editions,
                EstimateReviewGrant(owner, report, deadline),
            )
        if ordinal in (9, 10):
            return postreview.run()
        with self.factory(owner) as tx:
            # The ninth original study row exposes its eight settled predecessors.
            prior = tx.paired_report.history(NODES[8])
        if (
            prior.owner != owner
            or not prior.stopped
            or prior.lineage != PARENT_LINEAGE
            or tuple(p.ordinal for p in prior.parents) != tuple(range(1, 9))
            or tuple(p.verdict for p in prior.parents) != ("usable",) * 7 + ("invalid",)
        ):
            raise ValueError("Expected the verified closed report-trial receipts.")
        history = [
            self.receipt_answer(n, p, deadline, lookup, authorize)
            for n, p in zip(NODES[:8], prior.parents, strict=True)
        ]
        return continuation(history, editions=editions)

    @staticmethod
    def _require_traditional_parent(history: History, owner: UUID, report: str) -> None:
        if (
            history.owner != owner
            or history.report_id != report
            or not history.stopped
            or history.response_bound
            or history.lineage != hollow_traditional_manifest.PARENT
            or tuple(
                (r.ordinal, r.operation, r.verdict, r.parsed, r.next_ordinal)
                for r in history.parents
            )
            != (
                (
                    64,
                    hollow_repair_manifest.NODES[0].operation,
                    "usable",
                    hollow_traditional_manifest.ENGLISH_PARSED,
                    65,
                ),
                (
                    65,
                    hollow_repair_manifest.NODES[1].operation,
                    "invalid",
                    hollow_traditional_manifest.SIMPLIFIED_PARSED,
                    None,
                ),
            )
        ):
            raise ValueError(
                "The closed reviews or unused Traditional Chinese stage differ."
            )

    def _resume_hollow_finals(
        self,
        owner: UUID,
        deadline: datetime,
        lookup: OpenAIResponseLookup,
        authorize: Callable[[], None],
        flow: Flow,
        report: str,
        first_final: int,
    ) -> Flow:
        with self.factory(owner) as tx:
            parent = tx.paired_followup.history(hollow_knight_manifest.NODES[-1])
        if (
            parent.owner != owner
            or parent.report_id != report
            or not parent.stopped
            or parent.lineage != hollow_final_manifest.PARENT
            or tuple(row.ordinal for row in parent.parents)
            != (49, 50, 51, 52, 53, 54, 57)
            or tuple(row.verdict for row in parent.parents)
            != ("usable",) * 6 + ("invalid",)
            or parent.parents[-1].request
            != hollow_final_manifest.ORIGINAL_ENGLISH_REQUEST
        ):
            raise ValueError("The settled Hollow Knight predecessor differs.")
        try:
            step = next(flow)
            for node, row in zip(
                hollow_knight_manifest.NODES[:6], parent.parents[:6], strict=True
            ):
                if (
                    step.ordinal != row.ordinal
                    or step.packet.fingerprint != row.request
                ):
                    raise ValueError("The saved upstream request differs.")
                answer = self.receipt_answer(node, row, deadline, lookup, authorize)
                step = flow.send(answer)
                if row.next_ordinal != (
                    57 if step.ordinal == first_final else step.ordinal
                ):
                    raise ValueError("The saved upstream transition differs.")
            if step.ordinal != first_final:
                raise ValueError("Wrong saved language final for this operation.")
            while True:
                answer = yield step
                try:
                    step = flow.send(answer)
                except StopIteration as done:
                    return cast(tuple[ReportData, ReportData], done.value)
        finally:
            flow.close()

    def _restore(
        self,
        node: Node,
        history: History,
        lookup: OpenAIResponseLookup,
        authorize: Callable[[], None],
        editions: ReportData,
    ) -> tuple[Flow, Awaiting]:
        if 19 <= node.ordinal <= 23:
            # Previous languages have separate final verdicts. A settled rejection
            # still permits the next language. The ledger checks the cumulative
            # lineage, fees and original session on each reservation and dispatch.
            reader_nodes = (*reader_manifest.NODES, *reader_row_manifest.NODES)
            requests = (*reader_manifest.REQUESTS, *reader_row_manifest.REQUESTS)
            earlier = reader_nodes[: node.ordinal - 19]
            if len(history.parents) != len(earlier) or any(
                r.operation != n.operation
                or r.ordinal != n.ordinal
                or r.request != request
                or r.next_ordinal is not None
                or r.verdict not in {"usable", "invalid"}
                for n, r, request in zip(
                    earlier,
                    history.parents,
                    requests[: len(earlier)],
                    strict=True,
                )
            ):
                raise ValueError("Independent language predecessors differ.")
            flow = self.initial_flow(
                history.owner,
                history.deadline,
                lookup,
                authorize,
                editions,
                ordinal=node.ordinal,
            )
            return flow, next(flow)
        return super()._restore(node, history, lookup, authorize, editions)

    def run(
        self,
        owner: UUID,
        ordinal: int,
        ticket: UUID | None,
        authorize: Callable[[], None],
    ) -> ReportData:
        if 111 <= ordinal <= 126:
            from .scoped_final_study import run_scoped

            preview = 115 <= ordinal <= 118 or ordinal >= 123
            return run_scoped(
                self,
                owner,
                ordinal - 4 if preview else ordinal,
                ticket,
                authorize,
                preview=preview,
            )
        previews = {
            **{
                number: (original.nodes[0], coverage_manifest.ROOT)
                for number, original in coverage_manifest.PREVIEWS.items()
            },
            **{
                number: (nodes[0], root)
                for number, (nodes, root) in hike_reading_repair.WINDOWS.items()
            },
            **{
                i: (
                    self.node_for(prepublication_manifest.FIRST_LANGUAGE[s]),
                    prepublication_manifest.ROOT,
                )
                for i, s in prepublication_manifest.PREVIEWS.items()
            },
            **{
                i: (g.nodes[0], edition_scope_manifest.ROOT)
                for i, g in edition_scope_manifest.PREVIEWS.items()
            },
            **{
                i: (g.nodes[0], after_final_manifest.ROOT)
                for i, g in after_final_manifest.PREVIEWS.items()
            },
            209: (blind_manifest.HIKE.nodes[0], blind_manifest.ROOT),
            210: (blind_manifest.DRAFT, blind_manifest.ROOT),
            **{
                i: (s.nodes[0], remaining_editions.ROOT)
                for i, s in remaining_editions.PREVIEWS.items()
            },
            **{
                i: (s.nodes[0], first_edition_manifest.ROOT)
                for i, s in first_edition_manifest.PREVIEWS.items()
            },
            **{
                i: (s.nodes[0], cohort_manifest.ROOT)
                for i, s in enumerate(cohort_manifest.SAMPLES, 91)
            },
            100: (valley_review_manifest.NODES[0], valley_review_manifest.ROOT),
            63: (hollow_final_manifest.NODES[0], hollow_final_manifest.PARENT),
            67: (hollow_repair_manifest.NODES[0], hollow_repair_manifest.PARENT),
            69: (hollow_traditional_manifest.NODE, hollow_traditional_manifest.PARENT),
            71: (hollow_simplified_manifest.NODE, hollow_simplified_manifest.PARENT),
        }
        if ordinal in previews:
            first_node, parent = previews[ordinal]
            if ticket is not None:
                raise ValueError("A fee preview cannot dispatch.")
            authorize()
            with cast(OpenAI, self.client_factory()) as client:
                flow = self.initial_flow(
                    owner,
                    datetime.now(UTC) + timedelta(seconds=90),
                    OpenAIResponseLookup(client),
                    authorize,
                    {},
                    ordinal=ordinal,
                )
                try:
                    step = next(flow)
                    if step.ordinal != first_node.ordinal:
                        raise ValueError("Unexpected first final.")
                    authorize()
                    return {
                        "state": "prepared",
                        "ordinal": ordinal,
                        "operation": str(first_node.operation),
                        "request_sha256": step.packet.fingerprint,
                        "parent_sha256": parent,
                    }
                finally:
                    flow.close()
        if (
            ordinal in prepublication_manifest.BY_ORDINAL
            or ordinal in hike_reading_repair.BY_CASE
            or ordinal in coverage_manifest.BY_ORDINAL
        ):
            result = self._run(
                owner, ordinal, ticket, authorize, cohort_study.ValleyWork()
            )
            return self._valley_status(result)
        if (
            ordinal in first_edition_manifest.BY_ORDINAL
            or ordinal in remaining_editions.BY_ORDINAL
            or ordinal in blind_manifest.BY_ORDINAL
            or ordinal in after_final_manifest.BY_ORDINAL
            or ordinal in edition_scope_manifest.BY_ORDINAL
            or valley_review_manifest.SAMPLE.start <= ordinal < 99
        ):
            result = super().run(owner, ordinal, ticket, authorize)
            return self._valley_status(result)
        if ordinal == valley_review_manifest.NODES[-1].ordinal:
            authorize()
            last = valley_review_manifest.NODES[-1]
            with self.factory(owner) as tx:
                history = tx.paired_followup.history(last)
            if history.owner != owner:
                raise ValueError("Different study owner.")
            if history.stopped or history.deadline <= datetime.now(UTC):
                return {
                    "state": "closed",
                    "ordinal": ordinal,
                    "operation": str(last.operation),
                }
            settled = history.settled_self
            if settled is not None:
                if (
                    settled.ordinal != last.ordinal
                    or settled.operation != last.operation
                    or settled.next_ordinal is not None
                ):
                    raise ValueError("Different settled final.")
                # Reading the finished report uses its own bounded, read-only path.
                return {
                    "state": "settled",
                    "ordinal": ordinal,
                    "operation": str(last.operation),
                    "request_sha256": settled.request,
                    "verdict": settled.verdict,
                    "response_sha256": settled.observation,
                    "parsed_sha256": settled.parsed,
                    "next_ordinal": None,
                }
            work = cohort_study.ValleyWork()
            result = self._run(owner, ordinal, ticket, authorize, work)
            if result.get("state") == "settled" and result.get("verdict") == "usable":
                self.valley_reader.store_completed(
                    work.readings(result), history.deadline
                )
            return self._valley_status(result)
        if ordinal:
            return super().run(owner, ordinal, ticket, authorize)
        if ticket is not None:
            raise ValueError("Preview does not accept a dispatch confirmation.")
        authorize()
        client = cast(OpenAI, self.client_factory())
        try:
            flow = self.initial_flow(
                owner,
                datetime.now(UTC) + timedelta(seconds=90),
                OpenAIResponseLookup(client),
                authorize,
                {},
            )
            try:
                step = next(flow)
                if step.ordinal != 1:
                    raise ValueError("Unexpected first continuation node.")
                authorize()
                return dict(
                    state="prepared",
                    ordinal=0,
                    operation=str(FOLLOWUP[0].operation),
                    request_sha256=step.packet.fingerprint,
                    parent_sha256=PARENT_LINEAGE,
                )
            finally:
                flow.close()
        finally:
            client.close()
