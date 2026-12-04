"""Read six in-memory editions only within the settled study's owner window."""

from collections.abc import Callable
from datetime import UTC, datetime
from hashlib import sha256
from threading import RLock, Timer
from typing import Literal, cast
from uuid import UUID

from openai import OpenAI
from sqlalchemy.exc import DBAPIError

from game_market_intel.research_reports.automatic_model_lookup import (
    OpenAIResponseLookup,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.model_recovery import canonical_sha256
from game_market_intel.research_reports.quality_pair import (
    cohort_trial,
    saved_manifest,
    saved_trial,
)
from game_market_intel.research_reports.quality_pair import (
    valley_review_manifest as manifest,
)
from game_market_intel.research_reports.quality_pair.core import translation
from game_market_intel.research_reports.quality_pair.followup_review import (
    scoped_content_review,
)
from game_market_intel.research_reports.quality_pair.saved_estimate import (
    REFERENCES,
    EstimateReviewGrant,
)
from game_market_intel.research_reports.quality_pair.workflow import required
from game_market_intel.research_reports.quality_review_manifest import (
    OWNER_SHA256,
    POSTREVIEW_POLICY,
)
from game_market_intel.research_reports.strategy_inputs import (
    StrategyRequest,
    StrategySelection,
    build_bundle,
)
from game_market_intel.research_reports.strategy_semantic_artifact import (
    SavedSemanticResearch,
)
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)
from game_market_intel.storage.postgresql.paired_report_ledger import FollowupLedger

from .cohort_study import (
    ValleyReadings,
    ValleyWork,
    reading_retention,
    require_metric_use,
)
from .owned_strategy import OwnedStrategyService, StrategyUnitOfWork
from .paired_report_study import PairedReportStudy, ReportData, advance
from .single_pdf_delivery import PdfDeliveryUnavailable, SinglePdfDelivery

Check = Callable[[], None]


class ValleyReader:
    def __init__(self, study: PairedReportStudy) -> None:
        self.study = study
        self.lock = RLock()
        self.cached: ValleyReadings | None = None
        self.pdf_delivery = SinglePdfDelivery()

    def _forget(self) -> None:
        with self.lock:
            self.cached = None

    def _store(self, result: ValleyReadings, deadline: datetime) -> None:
        # Called with the cache lock. The only window can never be renewed.
        if result.retain_until is not None:
            deadline = min(deadline, result.retain_until)
        delay = (deadline - datetime.now(UTC)).total_seconds()
        if delay <= 0:
            raise ValueError("Study reading has expired.")
        if self.cached is None:
            timer = Timer(delay, self._forget)
            timer.daemon = True
            timer.start()
        self.cached = result

    def store_completed(self, result: ValleyReadings, deadline: datetime) -> None:
        with self.lock:
            self._store(result, deadline)

    def _permit(
        self,
        owner: UUID,
        action: str,
        authorize: Check,
        digest: str | None = None,
    ) -> datetime:
        authorize()
        if sha256(str(owner).encode()).hexdigest() != OWNER_SHA256:
            raise ValueError("Different study owner.")
        with self.study.factory(owner) as tx:
            ledger = cast(FollowupLedger, tx.paired_followup)
            try:
                permit = ledger.valley_read_access(action, digest)
            except DBAPIError as exc:
                if getattr(exc.orig, "sqlstate", None) == "GMV01":
                    self._forget()
                raise
            if not permit.allowed or datetime.now(UTC) >= permit.deadline:
                raise ValueError("Study reading unavailable or already claimed.")
            if action not in ("valley_read", "valley_redelivery_check"):
                tx.commit()
        return permit.deadline

    def authorize_read(self, owner: UUID, report: str, authorize: Check) -> datetime:
        deadline, *_ = self._sources(owner, report, authorize, redelivery=False)
        return deadline

    def pdf_permit(
        self,
        owner: UUID,
        action: Literal["check", "claim", "finalize"],
        request_id: str,
        authorize: Check,
        *,
        file_sha256: str | None = None,
        size: int | None = None,
    ) -> datetime:
        authorize()
        if sha256(str(owner).encode()).hexdigest() != OWNER_SHA256:
            raise ValueError("Different study owner.")
        with self.study.factory(owner) as tx:
            ledger = cast(FollowupLedger, tx.paired_followup)
            try:
                permit = ledger.valley_pdf_delivery(
                    action, request_id, file_sha256=file_sha256, size=size
                )
            except DBAPIError as exc:
                if getattr(exc.orig, "sqlstate", None) == "GMV01":
                    raise PdfDeliveryUnavailable() from exc
                raise
            if not permit.allowed or permit.deadline <= datetime.now(UTC):
                raise PdfDeliveryUnavailable()
            if action != "check":
                tx.commit()
        return permit.deadline

    def _sources(
        self,
        owner: UUID,
        report: str,
        authorize: Check,
        *,
        redelivery: bool,
        pdf_request: str | None = None,
    ) -> tuple[datetime, bytes, ReportData, ReportData]:
        if sha256(report.encode()).hexdigest() != manifest.SAMPLE.report_hash:
            raise ValueError("Different study original.")
        action = "valley_redelivery_check" if redelivery else "valley_read"
        digest = manifest.REDELIVERY_EDITION if redelivery else None

        def window() -> datetime:
            if pdf_request is not None:
                return self.pdf_permit(owner, "check", pdf_request, authorize)
            return self._permit(owner, action, authorize, digest)

        return self.licensed_sources(self.study, owner, report, window)

    @staticmethod
    def licensed_sources(
        study: PairedReportStudy,
        owner: UUID,
        report: str,
        window: Callable[[], datetime],
    ) -> tuple[datetime, bytes, ReportData, ReportData]:
        """Check current use of the two estimates and the original evidence."""
        if sha256(report.encode()).hexdigest() != manifest.SAMPLE.report_hash:
            raise ValueError("Different licensed original.")
        deadline = window()
        now = datetime.now(UTC)
        with study.factory(owner) as tx:
            policy = tx.paired_followup.fixed_research_policy(39, POSTREVIEW_POLICY)
        grants = policy.model_plan(owner, now).source_grants
        deadlines = [deadline]
        commercial_until = require_metric_use(policy, now)
        if commercial_until is not None:
            deadlines.append(commercial_until)
        strategy = OwnedStrategyService(
            cast(Callable[[UUID], StrategyUnitOfWork], study.factory)
        )
        view = strategy.read(owner, report)
        if (
            sha256(view.original).hexdigest() != manifest.SAMPLE.original
            or not isinstance(view.saved, SavedSemanticResearch)
            or view.saved_receipt is None
            or view.saved_receipt.artifact_sha256 != saved_manifest.ANALYSIS
        ):
            raise ValueError("The live report or saved study analysis differs.")
        original = JointReportExport.model_validate_json(view.original)
        full, wording = saved_trial.scoped_input(
            original,
            view.saved.artifact,
            now,
            EstimateReviewGrant(owner, report, deadline),
        )
        if full["edition_sha256"] != saved_manifest.COMMON_EDITION:
            raise ValueError("Reading requires the verified original source set.")
        request = StrategyRequest(
            purpose="Verify the saved readings against current source permissions",
            platform="Windows",
            region="US",
            as_of=original.report.generated_at,
            selections=(
                StrategySelection(
                    report_id=report,
                    original_sha256=manifest.SAMPLE.original,
                    role="target",
                    selection_reason="Inspect the original report sources",
                ),
            ),
        )
        active = {
            r.original_fact_id: r
            for r in build_bundle(
                request, {report: view.original}, tuple(grants), now=now
            ).evidence
        }
        uses = {(u.stream, u.version) for u in original.descriptor.scope.use_versions}
        deadlines.extend(
            g.expires_at for g in grants if (g.stream, g.original_use_version) in uses
        )
        for ref, evidence in full["evidence"].items():
            # Supplemental records carry source-use terms outside the original report.
            if "evidence_id" in evidence:
                flags = ("model_allowed", "web_allowed", "pdf_allowed")
                if evidence["evidence_id"] != ref or not all(
                    evidence[k] for k in flags
                ):
                    raise ValueError("Strategic source use is unavailable.")
                if ref in REFERENCES:
                    # The current grant and both immutable commercial records passed.
                    continue
                if evidence["original_sha256"] != manifest.SAMPLE.original:
                    until = ValleyReader._supplement_use(policy, evidence, now)
                    if until is not None:
                        deadlines.append(until)
                    continue
                ref = evidence["original_fact_id"]
            item = active.get(ref)
            if item is None or not (
                item.model_allowed and item.web_allowed and item.pdf_allowed
            ):
                raise ValueError("Original source use is unavailable.")
        retain_until = reading_retention(original, view.saved, policy)
        if retain_until is not None:
            deadlines.append(retain_until)
        expires = min(*deadlines, window())
        if expires <= datetime.now(UTC):
            raise ValueError("Original source use has expired.")
        return expires, view.original, full, wording

    @staticmethod
    def _supplement_use(
        policy: UniformResearchPolicy, evidence: ReportData, now: datetime
    ) -> datetime | None:
        subject = evidence["subject_id"]
        source = evidence["source_id"]
        price = source == f"s-history-{subject}"
        if price:
            grant = policy.history_permission
        elif source in (
            f"s-profile-{subject}",
            f"s-language-{subject}",
            f"s-play-{subject}",
        ):
            grant = policy.profile_permission
        else:
            raise ValueError("Unbound supplemental source.")
        if (
            grant is None
            or not (grant.model_metrics if price else grant.model_text)
            or not (grant.storage and grant.display and grant.export)
            or (grant.expires_at is not None and now >= grant.expires_at)
            or (grant.retention_until is not None and now >= grant.retention_until)
        ):
            raise ValueError("Current supplemental source use is unavailable.")
        return min(
            (t for t in (grant.expires_at, grant.retention_until) if t), default=None
        )

    def read(self, owner: UUID, report: str, authorize: Check) -> ValleyReadings:
        with self.lock:
            reading = self.cached
            if reading is None:
                source_deadline = self.authorize_read(owner, report, authorize)
                window_deadline = self._permit(owner, "valley_rebuild", authorize)
                reading = self._rebuild(owner, report, window_deadline, authorize)
                self._store(reading, min(source_deadline, window_deadline))
        # The receipt lookup or a concurrent rebuild can outlive a source grant.
        self.authorize_read(owner, report, authorize)
        return reading

    def redelivery_deadline(
        self, owner: UUID, report: str, authorize: Check
    ) -> datetime:
        deadline, *_ = self._sources(owner, report, authorize, redelivery=True)
        return deadline

    def pdf_release_deadline(
        self, owner: UUID, report: str, request_id: str, authorize: Check
    ) -> datetime:
        deadline, *_ = self._sources(
            owner, report, authorize, redelivery=True, pdf_request=request_id
        )
        return deadline

    def redeliver(
        self,
        owner: UUID,
        report: str,
        authorize: Check,
        *,
        pdf: bool,
        pdf_request: str | None = None,
        session_deadline: datetime | None = None,
    ) -> ValleyReadings:
        deadline, canonical, full, words = self._sources(
            owner, report, authorize, redelivery=True, pdf_request=pdf_request
        )
        if session_deadline is not None:
            deadline = min(deadline, session_deadline)
        original = JointReportExport.model_validate_json(canonical)
        with self.study.factory(owner) as tx:
            ledger = cast(FollowupLedger, tx.paired_followup)
            history = ledger.history(
                self.study.node_for(manifest.SAMPLE.previous_review)
            )
        if (
            history.owner != owner
            or history.report_id != report
            or not history.stopped
            or [p.ordinal for p in history.parents] != [11, 12]
            or any(p.verdict != "usable" for p in history.parents)
            or canonical_sha256(
                [
                    [p.ordinal, p.request, p.observation, p.parsed]
                    for p in history.parents
                ]
            )
            != manifest.SAMPLE.receipts_sha256
        ):
            raise ValueError("Different settled baseline receipts.")
        row = history.parents[0]
        packet = required(lambda: translation(original, "zh-CN", []))
        if (
            row.request != packet.fingerprint
            or packet.fingerprint != saved_manifest.FIRST
        ):
            raise ValueError("Different original Simplified Chinese translation.")
        if pdf_request is None:
            action = "valley_redelivery_pdf" if pdf else "valley_redelivery_web"
            self._permit(owner, action, authorize, manifest.REDELIVERY_EDITION)
        else:
            self.pdf_permit(owner, "claim", pdf_request, authorize)
        # This lookup reads the original settled translation by response ID.
        with cast(OpenAI, self.study.client_factory()) as client:
            answer = self.study.receipt_answer(
                self.study.node_for(11),
                row,
                deadline,
                OpenAIResponseLookup(client),
                authorize,
            )
        presentation = translation(original, "zh-CN", [answer])
        baseline = saved_trial.baseline_reading(
            original,
            presentation,
            "zh-CN",
            {u["unit_id"]: u for u in full["units"]},
            words,
            packet,
        )
        _, material = scoped_content_review(full)
        editions = {"zh-CN": baseline}
        units, _, _, evidence = cohort_trial.common_material(
            manifest.SAMPLE, original, material, editions, languages=("zh-CN",)
        )
        return ValleyReadings(
            canonical, {"baseline": editions}, {}, units, evidence, deadline
        )

    def _rebuild(
        self, owner: UUID, report: str, deadline: datetime, authorize: Check
    ) -> ValleyReadings:
        # The ordinary window still requires its own terminal review.
        last = manifest.NODES[-1]
        with self.study.factory(owner) as tx:
            history = tx.paired_followup.history(last)
        row = history.settled_self
        if (
            history.owner != owner
            or history.report_id != report
            or history.deadline != deadline
            or history.stopped
            or row is None
            or row.ordinal != last.ordinal
            or row.verdict != "usable"
            or row.next_ordinal is not None
        ):
            raise ValueError("Missing settled final for this window.")
        scratch = ValleyWork()
        with cast(OpenAI, self.study.client_factory()) as client:
            lookup = OpenAIResponseLookup(client)
            flow, pending = self.study._restore(
                last, history, lookup, authorize, scratch
            )
            try:
                if (
                    pending.ordinal != last.ordinal
                    or row.request != pending.packet.fingerprint
                ):
                    raise ValueError("Different final review.")
                answer = self.study.receipt_answer(
                    last, row, deadline, lookup, authorize
                )
                verdict, following, result = advance(
                    flow, pending, answer, followup=True
                )
                if following is not None or verdict != row.verdict:
                    raise ValueError("Different terminal review result.")
                return scratch.readings(result)
            finally:
                flow.close()

    def claim_pdf(
        self, owner: UUID, arm: str, lang: str, digest: str, authorize: Check
    ) -> None:
        if arm not in ("baseline", "candidate") or lang not in ("en", "zh-CN", "zh-TW"):
            raise ValueError("Unknown study edition.")
        self._permit(owner, f"valley_pdf/{arm}/{lang}", authorize, digest)
