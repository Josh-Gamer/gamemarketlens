"""Owner-serialized daily product journal inside the authenticated unit of work.

No method commits, calls a provider, changes a global fee receipt or grants an
execution slot. The enclosing cost/publication transaction owns commit. A
savepoint keeps the attempt, daily totals and append-only receipt together even
if a caller catches an error. Wire dispatch and verified publication must use
their respective methods; reservation alone never counts as a paid attempt.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
    current_authorization,
)
from game_market_intel.daily_product_usage import (
    DailyProductLimits,
    DailyUsage,
    DailyWindow,
    ProductAttempt,
    ProductExecutionBinding,
    ProductLedgerKind,
    ProductRefusal,
    ProductStage,
    StageCharge,
    VerifiedOriginalLanguage,
    VerifiedProductResult,
)
from game_market_intel.product_evidence_refusal import ProductEvidenceRefusal
from game_market_intel.product_job_checkpoint import ProductJobCheckpoint
from game_market_intel.product_job_execution import current_product_job_execution
from game_market_intel.product_jobs import ProductJobPhase
from game_market_intel.product_policy import AccountProductPolicy
from game_market_intel.public_product_configuration import require_approved_public_plan
from game_market_intel.research_reports.automatic_product_budget import (
    AutomaticProductBudget,
)
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
    compile_research_plan,
)
from game_market_intel.research_reports.competition_product_budget import (
    CompetitionProductBudget,
)
from game_market_intel.research_reports.cost_policy import (
    CostStage,
    ResearchCostPolicy,
)
from game_market_intel.research_reports.execution_wait_budget import (
    require_product_execution_budget,
)
from game_market_intel.research_reports.joint_contract import SourceOutcome
from game_market_intel.research_reports.model_abandonment import ModelRequestAbandonment
from game_market_intel.research_reports.model_execution import (
    ExecutionKind,
    ModelRequestBinding,
)
from game_market_intel.research_reports.models import ResearchObject
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.root_wait_budget import RootExecutionWindow
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)
from game_market_intel.storage.persistence_errors import (
    PersistenceConflictError,
    PersistenceNotFoundError,
    PersistenceUnavailableError,
    PersistenceValidationError,
)
from game_market_intel.storage.postgresql.automatic_collection import canonical
from game_market_intel.storage.postgresql.daily_product_admission import (
    admit_product_transaction,
)
from game_market_intel.storage.postgresql.error_translation import (
    translate_postgresql_error,
)
from game_market_intel.storage.postgresql.owned_allowance import effective_daily_limits
from game_market_intel.storage.postgresql.password_authorization import (
    require_transaction_authorization,
)
from game_market_intel.storage.postgresql.product_job_repository import (
    PostgresqlProductJobRepository,
)
from game_market_intel.storage.postgresql.product_policy import validated_product_policy
from game_market_intel.storage.postgresql.saved_read_authorization import (
    require_saved_read_authorization,
)

_COUNTERS = (
    "successful_reports",
    "reserved_reports",
    "paid_attempts",
    "reserved_attempts",
    "spent_units",
    "held_units",
)
_READ = text(
    "SELECT day, revision, state FROM gmi.daily_product_attempts "
    "WHERE owner_user_id=:owner AND attempt_id=:attempt"
)
_READ_DAY = text(
    "SELECT usage FROM gmi.daily_product_days WHERE owner_user_id=:owner AND day=:day"
)
_READ_POLICY = text(
    "SELECT p.limits FROM gmi.daily_product_control c "
    "LEFT JOIN gmi.daily_product_policies p ON p.version=c.active_version "
    "WHERE c.singleton=1"
)
_EXEMPT_VERSION = "designated-personal-exemption-v1"


class DailyProductNotConfigured(PersistenceUnavailableError):
    message = "Daily product policy is not configured."


class DailyProductRefused(RuntimeError):
    def __init__(self, reason: ProductRefusal, resets_at: datetime) -> None:
        self.reason = reason
        self.resets_at = resets_at
        super().__init__("Daily product allowance is unavailable.")


@dataclass(frozen=True, slots=True)
class DailyProductSnapshot:
    usage: DailyUsage
    limits: DailyProductLimits | None
    exempt: bool


@dataclass(frozen=True, slots=True)
class DailyProductReservation:
    attempt: ProductAttempt
    replayed: bool
    automatic_plan: AutomaticResearchPlan | None = None


type JournalAction = Literal[
    "reserve",
    "claim",
    "dispatch",
    "settle",
    "fence",
    "complete",
    "reconcile",
    "late",
    "abandon",
    "publish",
    "native_language",
    "evidence_refusal",
]


class PostgresqlDailyProductRepository:
    def __init__(
        self, session: Session, owner_user_id: UUID, assert_active: Callable[[], None]
    ) -> None:
        if type(owner_user_id) is not UUID or not owner_user_id.int:
            raise PersistenceValidationError()
        self._session = session
        self._owner = owner_user_id
        self._assert_active = assert_active

    def __repr__(self) -> str:
        return "PostgresqlDailyProductRepository()"

    @contextmanager
    def _locked(
        self,
        *,
        maintenance: bool = False,
        fence_attempt: UUID | None = None,
        cost_lock: bool = False,
    ) -> Iterator[str]:
        self._assert_active()
        try:
            with self._session.begin_nested():
                profile = admit_product_transaction(self._session)
                if cost_lock or maintenance or fence_attempt is not None:
                    self._lock_execution()
                require_transaction_authorization(self._session, self._owner)
                if fence_attempt is not None:
                    self._session.scalar(
                        text(
                            "SELECT gmi.synchronize_closed_daily_product("
                            ":owner,:attempt)"
                        ),
                        {"owner": self._owner, "attempt": fence_attempt},
                    )
                if maintenance is True:
                    self._session.scalar(
                        text("SELECT gmi.maintain_owned_daily_products(:owner)"),
                        {"owner": self._owner},
                    )
                if (
                    self._session.scalar(
                        text("SELECT gmi.lock_automatic_report_owner(:owner)"),
                        {"owner": self._owner},
                    )
                    is not True
                ):
                    raise PersistenceUnavailableError()
                yield profile
        except SQLAlchemyError as error:
            raise translate_postgresql_error(error) from None

    def _now(self) -> datetime:
        value = self._session.scalar(text("SELECT clock_timestamp()"))
        if type(value) is not datetime or value.utcoffset() is None:
            raise PersistenceValidationError()
        return value.astimezone(UTC)

    def saved_verification_time(self) -> datetime:
        """Date validated saved evidence with the same clock as its journal."""
        with self._locked():
            return self._now()

    def _policy(
        self, window: DailyWindow, profile: str
    ) -> tuple[AccountProductPolicy, DailyProductLimits | None]:
        account = validated_product_policy(
            self._session.scalar(
                text("SELECT gmi.read_public_product_policy(:owner)"),
                {"owner": self._owner},
            ),
            self._owner,
        )
        row = self._session.execute(_READ_POLICY).one_or_none()
        if row is None:
            raise PersistenceValidationError()
        raw = row[0]
        if raw is None:
            return account, None
        try:
            limits = DailyProductLimits.model_validate(raw)
        except ValueError:
            raise PersistenceValidationError() from None
        return account, effective_daily_limits(
            self._session, self._owner, window, limits, profile
        )

    def _read(self, attempt_id: UUID) -> tuple[ProductAttempt, int] | None:
        if type(attempt_id) is not UUID or not attempt_id.int:
            raise PersistenceValidationError()
        row = self._session.execute(
            _READ, {"owner": self._owner, "attempt": attempt_id}
        ).one_or_none()
        if row is None:
            return None
        day, revision, raw = row
        try:
            value = ProductAttempt.model_validate_json(json.dumps(raw))
        except (TypeError, ValueError):
            raise PersistenceValidationError() from None
        if (
            value.owner_user_id != self._owner
            or value.attempt_id != attempt_id
            or value.window.day != day
            or type(revision) is not int
            or revision < 1
        ):
            raise PersistenceValidationError()
        return value, revision

    def _day(self, window: DailyWindow, *, required: bool = False) -> DailyUsage:
        raw = self._session.scalar(_READ_DAY, {"owner": self._owner, "day": window.day})
        if raw is None:
            if required:
                raise PersistenceValidationError()
            return DailyUsage.from_attempts(self._owner, window, ())
        try:
            usage = DailyUsage.model_validate_json(json.dumps(raw))
        except (TypeError, ValueError):
            raise PersistenceValidationError() from None
        if usage.owner_user_id != self._owner or usage.window != window:
            raise PersistenceValidationError()
        return usage

    def snapshot(self) -> DailyProductSnapshot:
        """Read only; a new UTC day needs neither a reset job nor a write."""
        with self._locked() as profile:
            window = DailyWindow.containing(self._now())
            account, limits = self._policy(window, profile)
            return DailyProductSnapshot(
                self._day(window),
                limits,
                account.designated_test_account,
            )

    def read(self, attempt_id: UUID) -> ProductAttempt | None:
        """Existing mutation callers retain exclusive consistency locks."""
        with self._locked():
            existing = self._read(attempt_id)
            return existing[0] if existing is not None else None

    def read_saved(self, attempt_id: UUID) -> ProductAttempt | None:
        """Capture one journal under shared authorization; no maintenance/write."""
        self._assert_active()
        try:
            admit_product_transaction(self._session)
            require_saved_read_authorization(self._session, self._owner)
            existing = self._read(attempt_id)
            return existing[0] if existing is not None else None
        except SQLAlchemyError as error:
            raise translate_postgresql_error(error) from None

    def reserve(
        self,
        attempt_id: UUID,
        request_sha256: str,
        kind: ProductLedgerKind,
        stages: tuple[StageCharge, ...],
        *,
        execution_budget: CompetitionProductBudget | None = None,
    ) -> DailyProductReservation:
        """Freeze the complete server plan; replay never grants another dispatch.

        The B catalog revision is immutable and is checked again by SQL when the
        attempt is inserted. A budget cannot lengthen an existing attempt.
        """
        with self._locked(maintenance=True) as profile:
            if execution_budget is not None and (
                type(execution_budget) is not CompetitionProductBudget
                or profile
                not in {
                    "gml-security-v32-competition-product",
                    "gml-security-v33-automatic-research",
                    "gml-security-v34-report-custody",
                    "gml-security-v35-ordinary-research",
                    "gml-security-v36-product-expiry",
                    "gml-security-v37-strategy-timing",
                    "gml-security-v38-semantic-validation",
                    "gml-security-v39-product-queue",
                    "gml-security-v40-model-capacity",
                    "gml-security-v41-historical-risk",
                    "gml-security-v42-durable-artwork",
                    "gml-security-v43-news-product",
                    "gml-security-v44-administration-freshness",
                    "gml-security-v45-product-outcomes",
                    "gml-security-v46-commercial-product",
                    "gml-security-v47-official-events",
                    "gml-security-v48-continuing-web",
                    "gml-security-v49-web-wait",
                    "gml-security-v50-wait-verification",
                    "gml-security-v51-news-recovery",
                    "gml-security-v52-strategic-wait",
                    "gml-security-v53-event-semantics",
                    "gml-security-v54-commercial-regeneration",
                    "gml-security-v55-root-wait",
                    "gml-security-v56-password-probe",
                    "gml-security-v57-saved-read-locks",
                    "gml-security-v58-model-followup",
                    "gml-security-v60-selected-sites",
                    "gml-security-v61-site-accounting",
                    "gml-security-v62-event-funding",
                    "gml-security-v63-event-review-output",
                    "gml-security-v64-saved-event-review",
                    "gml-security-v65-saved-review-budget",
                    "gml-security-v66-event-source-isolation",
                    "gml-security-v67-device-sessions",
                    "gml-security-v68-historical-search",
                    "gml-security-v69-report-stage-recovery",
                    "gml-security-v70-verified-official-sites",
                    "gml-security-v71-request-site-refresh",
                    "gml-security-v72-market-differences",
                    "gml-security-v73-quality-study",
                    "gml-security-v74-paired-report-trial",
                    "gml-security-v75-price-refresh",
                    "gml-security-v76-paired-followup",
                    "gml-security-v77-eligible-price-refresh",
                    "gml-security-v78-site-claim-binding",
                    "gml-security-v79-late-usage-wait",
                    "gml-security-v80-closed-source-fees",
                    "gml-security-v81-event-reservation",
                    "gml-security-v82-post-review-study",
                    "gml-security-v83-saved-quality-study",
                    "gml-security-v84-reader-final-study",
                    "gml-security-v85-reader-item-study",
                    "gml-security-v86-second-game-study",
                    "gml-security-v87-corrected-game-study",
                    "gml-security-v88-factorio-study",
                    "gml-security-v89-hollow-knight-study",
                    "gml-security-v90-language-finals",
                    "gml-security-v91-final-repair",
                    "gml-security-v92-receipt-binding",
                    "gml-security-v93-traditional-final",
                    "gml-security-v94-simplified-repair",
                    "gml-security-v95-traditional-repair",
                    "gml-security-v96-reviewed-reading",
                    "gml-security-v97-cohort-study",
                    "gml-security-v98-valley-review",
                    "gml-security-v99-valley-redelivery",
                    "gml-security-v100-valley-pdf-delivery",
                    "gml-security-v101-valley-quote-review",
                    "gml-security-v102-returned-steam-readings",
                    "gml-security-v103-scoped-language-finals",
                    "gml-security-v104-scoped-reading",
                    "gml-security-v105-remaining-language-finals",
                    "gml-security-v106-first-editions",
                    "gml-security-v107-attribution-finals",
                    "gml-security-v108-save-feedback-final",
                    "gml-security-v109-remaining-editions",
                    "gml-security-v110-valley-passage-repair",
                    "gml-security-v111-factorio-synthesis",
                    "gml-security-v112-factorio-comparison",
                    "gml-security-v113-qualified-feedback",
                    "gml-security-v114-literal-feedback",
                    "gml-security-v115-blind-editions",
                    "gml-security-v116-after-final",
                    "gml-security-v117-edition-scope",
                    "gml-security-v118-first-delivery",
                    "gml-security-v119-reading-history",
                    "gml-security-v120-closed-edition-reading",
                    "gml-security-v121-saved-reading-amendment",
                    "gml-security-v122-reading-continuation",
                    "gml-security-v123-verified-reading",
                    "gml-security-v124-reading-recovery",
                    "gml-security-v125-coverage-editions",
                    "gml-security-v126-controlled-pairs",
                    "gml-security-v127-source-checkpoints",
                    "gml-security-v128-application-lookup",
                    "gml-security-v129-provider-turns",
                    "gml-security-v130-search-observation",
                    "gml-security-v131-product-observation",
                    "gml-security-v132-provider-intervals",
                    "gml-security-v133-provider-disposition",
                    "gml-security-v134-provider-intake",
                    "gml-security-v135-study-continuation",
                    "gml-security-v136-cited-custody",
                    "gml-security-v137-source-review",
                    "gml-security-v138-study-transfer",
                    "gml-security-v139-acquisition-lease",
                    "gml-security-v140-retained-draft",
                    "gml-security-v141-draft-recheck",
                    "gml-security-v142-review-resume",
                    "gml-security-v143-review-revisit",
                    "gml-security-v144-inventory-transfer",
                    "gml-security-v145-review-transfer",
                    "gml-security-v146-key-order",
                    "gml-security-v147-scoped-review",
                    "gml-security-v148-client-delivery",
                    "gml-security-v149-sealed-pair",
                    "gml-security-v150-lookup-retry",
                    "gml-security-v151-source-lease",
                    "gml-security-v152-observer-retry",
                    "gml-security-v153-comparison-resume",
                    "gml-security-v154-citation-recovery",
                    "gml-security-v155-dispatch-recovery",
                    "gml-security-v156-registered-recovery",
                    "gml-security-v157-standing-extension",
                    "gml-security-v158-operator-recovery",
                    "gml-security-v159-seal-recovery",
                    "gml-security-v160-third-recovery",
                    "gml-security-v161-frozen-segments",
                    "gml-security-v162-independent-panel",
                    "gml-security-v163-combined-panel",
                    "gml-security-v164-ordered-panel",
                    "gml-security-v165-citation-panel",
                    "gml-security-v166-replacement-panel",
                    "gml-security-v167-choice-panel",
                    "gml-security-v168-panel-execution",
                    "gml-security-v169-panel-recovery",
                    "gml-security-v170-panel-inline",
                    "gml-security-v171-panel-blocks",
                    "gml-security-v172-panel-renewal",
                    "gml-security-v173-panel-assessment",
                    "gml-security-v174-standing-followon",
                    "gml-security-v175-review-preparation",
                    "gml-security-v176-observation-validity",
                    "gml-security-v177-standing-final",
                    "gml-security-v178-standing-continuation",
                    "gml-security-v179-standing-successor",
                    "gml-security-v180-standing-resume",
                    "gml-security-v181-standing-reentry",
                    "gml-security-v182-standing-return",
                    "gml-security-v183-position-zero",
                    "gml-security-v184-standing-tenth",
                    "gml-security-v185-standing-eleventh",
                    "gml-security-v186-standing-twelfth",
                    "gml-security-v187-standing-successions",
                    "gml-security-v188-standing-expired",
                    "gml-security-v189-standing-replacement",
                }
            ):
                raise PersistenceValidationError()
            prior = self._read(attempt_id)
            if prior is not None:
                existing = prior[0]
                if (
                    existing.request_sha256 != request_sha256
                    or existing.kind != kind
                    or existing.execution_budget != execution_budget
                    or tuple(
                        (s.stage, s.reserved_units, s.cost_policy)
                        for s in existing.stages
                    )
                    != tuple((s.stage, s.reserved_units, s.cost_policy) for s in stages)
                    or any(s.state != "planned" for s in stages)
                ):
                    raise PersistenceConflictError()
                return DailyProductReservation(existing, True)
            now = self._now()
            value = self._reserve_new(
                attempt_id, request_sha256, kind, stages, execution_budget, now, profile
            )
            return DailyProductReservation(value, False)

    def _reserve_new(
        self,
        attempt_id: UUID,
        request_sha256: str,
        kind: ProductLedgerKind,
        stages: tuple[StageCharge, ...],
        execution_budget: CompetitionProductBudget | AutomaticProductBudget | None,
        now: datetime,
        profile: str,
    ) -> ProductAttempt:
        """Shared quota and exemption rules; caller holds the owner/savepoint."""
        window = DailyWindow.containing(now)
        account, limits = self._policy(window, profile)
        if limits is None and not account.designated_test_account:
            raise DailyProductNotConfigured()
        value = ProductAttempt(
            owner_user_id=self._owner,
            attempt_id=attempt_id,
            request_sha256=request_sha256,
            policy_version=limits.version if limits else _EXEMPT_VERSION,
            kind=kind,
            window=window,
            created_at=now,
            stages=stages,
            execution_budget=execution_budget,
        )
        if any(s.state != "planned" for s in stages):
            raise PersistenceValidationError()
        if not account.designated_test_account:
            try:
                require_approved_public_plan(value.policy_version, stages)
            except ValueError:
                raise PersistenceValidationError() from None
        usage = self._day(value.window)
        if limits is not None:
            refusal = usage.refusal(account, limits, value)
            if refusal is not None:
                raise DailyProductRefused(refusal, value.window.resets_at)
        self._save(None, value, 0, usage, "reserve", now)
        return value

    def prepare_automatic(
        self,
        context: ProductExecutionContext,
        selected: ResearchObject,
        root: ResearchCostPolicy,
        translation: ResearchCostPolicy | None,
    ) -> AutomaticResearchPlan:
        """Compile a candidate only, using the same authority as ordinary start.

        Queue acceptance uses its quote, never persists this candidate as issued.
        It revalidates authority/fees atomically in SQL before reserving the task.
        This read-only preparation must not hold the global execution mutex while
        compiling; start_report already holds that lock before execution planning.
        There is no maintenance, reservation, plan binding or clock extension here.
        """
        if context.owner_user_id != self._owner:
            raise PersistenceValidationError()
        self._assert_active()
        try:
            with self._session.begin_nested():
                profile = admit_product_transaction(self._session)
                require_transaction_authorization(self._session, self._owner)
                return self._prepare_automatic(
                    profile, context, selected, root, translation
                )
        except SQLAlchemyError as error:
            raise translate_postgresql_error(error) from None

    def _prepare_automatic(
        self,
        profile: str,
        context: ProductExecutionContext,
        selected: ResearchObject,
        root: ResearchCostPolicy,
        translation: ResearchCostPolicy | None,
    ) -> AutomaticResearchPlan:
        if profile not in {
            "gml-security-v33-automatic-research",
            "gml-security-v34-report-custody",
            "gml-security-v35-ordinary-research",
            "gml-security-v36-product-expiry",
            "gml-security-v37-strategy-timing",
            "gml-security-v38-semantic-validation",
            "gml-security-v39-product-queue",
            "gml-security-v40-model-capacity",
            "gml-security-v41-historical-risk",
            "gml-security-v42-durable-artwork",
            "gml-security-v43-news-product",
            "gml-security-v44-administration-freshness",
            "gml-security-v45-product-outcomes",
            "gml-security-v46-commercial-product",
            "gml-security-v47-official-events",
            "gml-security-v48-continuing-web",
            "gml-security-v49-web-wait",
            "gml-security-v50-wait-verification",
            "gml-security-v51-news-recovery",
            "gml-security-v52-strategic-wait",
            "gml-security-v53-event-semantics",
            "gml-security-v54-commercial-regeneration",
            "gml-security-v55-root-wait",
            "gml-security-v56-password-probe",
            "gml-security-v57-saved-read-locks",
            "gml-security-v58-model-followup",
            "gml-security-v60-selected-sites",
            "gml-security-v61-site-accounting",
            "gml-security-v62-event-funding",
            "gml-security-v63-event-review-output",
            "gml-security-v64-saved-event-review",
            "gml-security-v65-saved-review-budget",
            "gml-security-v66-event-source-isolation",
            "gml-security-v67-device-sessions",
            "gml-security-v68-historical-search",
            "gml-security-v69-report-stage-recovery",
            "gml-security-v70-verified-official-sites",
            "gml-security-v71-request-site-refresh",
            "gml-security-v72-market-differences",
            "gml-security-v73-quality-study",
            "gml-security-v74-paired-report-trial",
            "gml-security-v75-price-refresh",
            "gml-security-v76-paired-followup",
            "gml-security-v77-eligible-price-refresh",
            "gml-security-v78-site-claim-binding",
            "gml-security-v79-late-usage-wait",
            "gml-security-v80-closed-source-fees",
            "gml-security-v81-event-reservation",
            "gml-security-v82-post-review-study",
            "gml-security-v83-saved-quality-study",
            "gml-security-v84-reader-final-study",
            "gml-security-v85-reader-item-study",
            "gml-security-v86-second-game-study",
            "gml-security-v87-corrected-game-study",
            "gml-security-v88-factorio-study",
            "gml-security-v89-hollow-knight-study",
            "gml-security-v90-language-finals",
            "gml-security-v91-final-repair",
            "gml-security-v92-receipt-binding",
            "gml-security-v93-traditional-final",
            "gml-security-v94-simplified-repair",
            "gml-security-v95-traditional-repair",
            "gml-security-v96-reviewed-reading",
            "gml-security-v97-cohort-study",
            "gml-security-v98-valley-review",
            "gml-security-v99-valley-redelivery",
            "gml-security-v100-valley-pdf-delivery",
            "gml-security-v101-valley-quote-review",
            "gml-security-v102-returned-steam-readings",
            "gml-security-v103-scoped-language-finals",
            "gml-security-v104-scoped-reading",
            "gml-security-v105-remaining-language-finals",
            "gml-security-v106-first-editions",
            "gml-security-v107-attribution-finals",
            "gml-security-v108-save-feedback-final",
            "gml-security-v109-remaining-editions",
            "gml-security-v110-valley-passage-repair",
            "gml-security-v111-factorio-synthesis",
            "gml-security-v112-factorio-comparison",
            "gml-security-v113-qualified-feedback",
            "gml-security-v114-literal-feedback",
            "gml-security-v115-blind-editions",
            "gml-security-v116-after-final",
            "gml-security-v117-edition-scope",
            "gml-security-v118-first-delivery",
            "gml-security-v119-reading-history",
            "gml-security-v120-closed-edition-reading",
            "gml-security-v121-saved-reading-amendment",
            "gml-security-v122-reading-continuation",
            "gml-security-v123-verified-reading",
            "gml-security-v124-reading-recovery",
            "gml-security-v125-coverage-editions",
            "gml-security-v126-controlled-pairs",
            "gml-security-v127-source-checkpoints",
            "gml-security-v128-application-lookup",
            "gml-security-v129-provider-turns",
            "gml-security-v130-search-observation",
            "gml-security-v131-product-observation",
            "gml-security-v132-provider-intervals",
            "gml-security-v133-provider-disposition",
            "gml-security-v134-provider-intake",
            "gml-security-v135-study-continuation",
            "gml-security-v136-cited-custody",
            "gml-security-v137-source-review",
            "gml-security-v138-study-transfer",
            "gml-security-v139-acquisition-lease",
            "gml-security-v140-retained-draft",
            "gml-security-v141-draft-recheck",
            "gml-security-v142-review-resume",
            "gml-security-v143-review-revisit",
            "gml-security-v144-inventory-transfer",
            "gml-security-v145-review-transfer",
            "gml-security-v146-key-order",
            "gml-security-v147-scoped-review",
            "gml-security-v148-client-delivery",
            "gml-security-v149-sealed-pair",
            "gml-security-v150-lookup-retry",
            "gml-security-v151-source-lease",
            "gml-security-v152-observer-retry",
            "gml-security-v153-comparison-resume",
            "gml-security-v154-citation-recovery",
            "gml-security-v155-dispatch-recovery",
            "gml-security-v156-registered-recovery",
            "gml-security-v157-standing-extension",
            "gml-security-v158-operator-recovery",
            "gml-security-v159-seal-recovery",
            "gml-security-v160-third-recovery",
            "gml-security-v161-frozen-segments",
            "gml-security-v162-independent-panel",
            "gml-security-v163-combined-panel",
            "gml-security-v164-ordered-panel",
            "gml-security-v165-citation-panel",
            "gml-security-v166-replacement-panel",
            "gml-security-v167-choice-panel",
            "gml-security-v168-panel-execution",
            "gml-security-v169-panel-recovery",
            "gml-security-v170-panel-inline",
            "gml-security-v171-panel-blocks",
            "gml-security-v172-panel-renewal",
            "gml-security-v173-panel-assessment",
            "gml-security-v174-standing-followon",
            "gml-security-v175-review-preparation",
            "gml-security-v176-observation-validity",
            "gml-security-v177-standing-final",
            "gml-security-v178-standing-continuation",
            "gml-security-v179-standing-successor",
            "gml-security-v180-standing-resume",
            "gml-security-v181-standing-reentry",
            "gml-security-v182-standing-return",
            "gml-security-v183-position-zero",
            "gml-security-v184-standing-tenth",
            "gml-security-v185-standing-eleventh",
            "gml-security-v186-standing-twelfth",
            "gml-security-v187-standing-successions",
            "gml-security-v188-standing-expired",
            "gml-security-v189-standing-replacement",
        }:
            raise PersistenceValidationError()
        raw = self._session.scalar(
            text("SELECT gmi.read_uniform_research_policy(:owner)"),
            {"owner": self._owner},
        )
        if type(raw) is not bytes or not 1 <= len(raw) <= 65536:
            raise PersistenceValidationError()
        return compile_research_plan(
            UniformResearchPolicy.model_validate_json(raw),
            context,
            selected,
            root,
            translation_cost=translation,
            authorization=current_authorization(),
            now=self._now(),
        )

    def reserve_automatic(
        self,
        context: ProductExecutionContext,
        selected: ResearchObject,
        root: ResearchCostPolicy,
        translation: ResearchCostPolicy | None,
    ) -> DailyProductReservation:
        """Bind the server policy and reserve its exact stages atomically.

        The exact SC33 profile must be admitted first; predecessor databases
        refuse this entry. No caller timestamp, account catalog or independently
        chosen budget is accepted; failures roll back the nested transaction.
        """
        if context.owner_user_id != self._owner:
            raise PersistenceValidationError()
        with self._locked(maintenance=True) as profile:
            if self._read(context.attempt_id) is not None:
                raise PersistenceConflictError()
            execution = self._prepare_automatic(
                profile, context, selected, root, translation
            )
            now = execution.created_at
            bound = self._session.scalar(
                text("SELECT gmi.bind_automatic_research_plan(:owner,:plan)"),
                {"owner": self._owner, "plan": canonical(execution)},
            )
            if bound != execution.sha256:
                raise PersistenceConflictError()
            value = self._reserve_new(
                context.attempt_id,
                context.request_sha256,
                "report",
                execution.stages,
                execution.budget,
                now,
                profile,
            )
            return DailyProductReservation(value, False, execution)

    def _change(
        self,
        attempt_id: UUID,
        action: JournalAction,
        transition: Callable[[ProductAttempt, datetime], ProductAttempt],
    ) -> ProductAttempt:
        with self._locked(
            cost_lock=True, fence_attempt=attempt_id if action == "fence" else None
        ):
            existing = self._read(attempt_id)
            if existing is None:
                raise PersistenceNotFoundError()
            before, revision = existing
            now = self._now()
            after = transition(before, now)
            if after != before:
                usage = self._day(before.window, required=True)
                recorded_action: JournalAction = (
                    "late"
                    if action == "dispatch" and before.closed_at is not None
                    else action
                )
                self._save(before, after, revision, usage, recorded_action, now)
            if action == "fence":
                self._session.scalar(
                    text(
                        "SELECT gmi.synchronize_closed_daily_product(:owner,:attempt)"
                    ),
                    {"owner": self._owner, "attempt": attempt_id},
                )
                synchronized = self._read(attempt_id)
                if synchronized is None:
                    raise PersistenceNotFoundError()
                after = synchronized[0]
            return after

    def _product_change(
        self,
        context: ProductExecutionContext,
        action: JournalAction,
        transition: Callable[[ProductAttempt, datetime], ProductAttempt],
    ) -> ProductAttempt:
        if context.owner_user_id != self._owner:
            raise PersistenceValidationError()

        def bound(value: ProductAttempt, now: datetime) -> ProductAttempt:
            if value.request_sha256 != context.request_sha256:
                raise PersistenceConflictError()
            return transition(value, now)

        return self._change(context.attempt_id, action, bound)

    def _lock_execution(self) -> None:
        self._session.execute(text("SET LOCAL statement_timeout='5s'"))
        self._session.execute(text("SET LOCAL lock_timeout='1s'"))
        if (
            self._session.scalar(
                text("SELECT gmi.lock_daily_product_execution(:owner)"),
                {"owner": self._owner},
            )
            is not True
        ):
            raise SessionAuthorizationRequired()

    def lock_execution(self, *, required: bool = True) -> None:
        """Order SC21 model transactions, including older non-product callers.

        An already admitted predecessor schema keeps its original behavior;
        product-aware callers always require the complete SC21 contract.
        Pure saved reads never call this method.
        """
        self._assert_active()
        try:
            with self._session.begin_nested():
                if not required:
                    from game_market_intel.storage.postgresql.security_contract import (
                        latest_security_profile,
                    )

                    if latest_security_profile(self._session.connection()) not in {
                        "gml-security-v21-daily-product",
                        "gml-security-v22-queue-budget",
                        "gml-security-v23-source-schedule",
                        "gml-security-v24-session-intent",
                        "gml-security-v25-session-idle60",
                        "gml-security-v26-administration",
                        "gml-security-v27-controlled-policy",
                        "gml-security-v28-account-restoration",
                        "gml-security-v29-administration-notifications",
                        "gml-security-v30-bound-completion",
                        "gml-security-v31-competition",
                        "gml-security-v32-competition-product",
                        "gml-security-v33-automatic-research",
                        "gml-security-v34-report-custody",
                        "gml-security-v35-ordinary-research",
                        "gml-security-v36-product-expiry",
                        "gml-security-v37-strategy-timing",
                        "gml-security-v38-semantic-validation",
                        "gml-security-v39-product-queue",
                        "gml-security-v40-model-capacity",
                        "gml-security-v41-historical-risk",
                        "gml-security-v42-durable-artwork",
                        "gml-security-v43-news-product",
                        "gml-security-v44-administration-freshness",
                        "gml-security-v45-product-outcomes",
                        "gml-security-v46-commercial-product",
                        "gml-security-v47-official-events",
                        "gml-security-v48-continuing-web",
                        "gml-security-v49-web-wait",
                        "gml-security-v50-wait-verification",
                        "gml-security-v51-news-recovery",
                        "gml-security-v52-strategic-wait",
                        "gml-security-v53-event-semantics",
                        "gml-security-v54-commercial-regeneration",
                        "gml-security-v55-root-wait",
                        "gml-security-v56-password-probe",
                        "gml-security-v57-saved-read-locks",
                        "gml-security-v58-model-followup",
                        "gml-security-v60-selected-sites",
                        "gml-security-v61-site-accounting",
                        "gml-security-v62-event-funding",
                        "gml-security-v63-event-review-output",
                        "gml-security-v64-saved-event-review",
                        "gml-security-v65-saved-review-budget",
                        "gml-security-v66-event-source-isolation",
                        "gml-security-v67-device-sessions",
                        "gml-security-v68-historical-search",
                        "gml-security-v69-report-stage-recovery",
                        "gml-security-v70-verified-official-sites",
                        "gml-security-v71-request-site-refresh",
                        "gml-security-v72-market-differences",
                        "gml-security-v73-quality-study",
                        "gml-security-v74-paired-report-trial",
                        "gml-security-v75-price-refresh",
                        "gml-security-v76-paired-followup",
                        "gml-security-v77-eligible-price-refresh",
                        "gml-security-v78-site-claim-binding",
                        "gml-security-v79-late-usage-wait",
                        "gml-security-v80-closed-source-fees",
                        "gml-security-v81-event-reservation",
                        "gml-security-v82-post-review-study",
                        "gml-security-v83-saved-quality-study",
                        "gml-security-v84-reader-final-study",
                        "gml-security-v85-reader-item-study",
                        "gml-security-v86-second-game-study",
                        "gml-security-v87-corrected-game-study",
                        "gml-security-v88-factorio-study",
                        "gml-security-v89-hollow-knight-study",
                        "gml-security-v90-language-finals",
                        "gml-security-v91-final-repair",
                        "gml-security-v92-receipt-binding",
                        "gml-security-v93-traditional-final",
                        "gml-security-v94-simplified-repair",
                        "gml-security-v95-traditional-repair",
                        "gml-security-v96-reviewed-reading",
                        "gml-security-v97-cohort-study",
                        "gml-security-v98-valley-review",
                        "gml-security-v99-valley-redelivery",
                        "gml-security-v100-valley-pdf-delivery",
                        "gml-security-v101-valley-quote-review",
                        "gml-security-v102-returned-steam-readings",
                        "gml-security-v103-scoped-language-finals",
                        "gml-security-v104-scoped-reading",
                        "gml-security-v105-remaining-language-finals",
                        "gml-security-v106-first-editions",
                        "gml-security-v107-attribution-finals",
                        "gml-security-v108-save-feedback-final",
                        "gml-security-v109-remaining-editions",
                        "gml-security-v110-valley-passage-repair",
                        "gml-security-v111-factorio-synthesis",
                        "gml-security-v112-factorio-comparison",
                        "gml-security-v113-qualified-feedback",
                        "gml-security-v114-literal-feedback",
                        "gml-security-v115-blind-editions",
                        "gml-security-v116-after-final",
                        "gml-security-v117-edition-scope",
                        "gml-security-v118-first-delivery",
                        "gml-security-v119-reading-history",
                        "gml-security-v120-closed-edition-reading",
                        "gml-security-v121-saved-reading-amendment",
                        "gml-security-v122-reading-continuation",
                        "gml-security-v123-verified-reading",
                        "gml-security-v124-reading-recovery",
                        "gml-security-v125-coverage-editions",
                        "gml-security-v126-controlled-pairs",
                        "gml-security-v127-source-checkpoints",
                        "gml-security-v128-application-lookup",
                        "gml-security-v129-provider-turns",
                        "gml-security-v130-search-observation",
                        "gml-security-v131-product-observation",
                        "gml-security-v132-provider-intervals",
                        "gml-security-v133-provider-disposition",
                        "gml-security-v134-provider-intake",
                        "gml-security-v135-study-continuation",
                        "gml-security-v136-cited-custody",
                        "gml-security-v137-source-review",
                        "gml-security-v138-study-transfer",
                        "gml-security-v139-acquisition-lease",
                        "gml-security-v140-retained-draft",
                        "gml-security-v141-draft-recheck",
                        "gml-security-v142-review-resume",
                        "gml-security-v143-review-revisit",
                        "gml-security-v144-inventory-transfer",
                        "gml-security-v145-review-transfer",
                        "gml-security-v146-key-order",
                        "gml-security-v147-scoped-review",
                        "gml-security-v148-client-delivery",
                        "gml-security-v149-sealed-pair",
                        "gml-security-v150-lookup-retry",
                        "gml-security-v151-source-lease",
                        "gml-security-v152-observer-retry",
                        "gml-security-v153-comparison-resume",
                        "gml-security-v154-citation-recovery",
                        "gml-security-v155-dispatch-recovery",
                        "gml-security-v156-registered-recovery",
                        "gml-security-v157-standing-extension",
                        "gml-security-v158-operator-recovery",
                        "gml-security-v159-seal-recovery",
                        "gml-security-v160-third-recovery",
                        "gml-security-v161-frozen-segments",
                        "gml-security-v162-independent-panel",
                        "gml-security-v163-combined-panel",
                        "gml-security-v164-ordered-panel",
                        "gml-security-v165-citation-panel",
                        "gml-security-v166-replacement-panel",
                        "gml-security-v167-choice-panel",
                        "gml-security-v168-panel-execution",
                        "gml-security-v169-panel-recovery",
                        "gml-security-v170-panel-inline",
                        "gml-security-v171-panel-blocks",
                        "gml-security-v172-panel-renewal",
                        "gml-security-v173-panel-assessment",
                        "gml-security-v174-standing-followon",
                        "gml-security-v175-review-preparation",
                        "gml-security-v176-observation-validity",
                        "gml-security-v177-standing-final",
                        "gml-security-v178-standing-continuation",
                        "gml-security-v179-standing-successor",
                        "gml-security-v180-standing-resume",
                        "gml-security-v181-standing-reentry",
                        "gml-security-v182-standing-return",
                        "gml-security-v183-position-zero",
                        "gml-security-v184-standing-tenth",
                        "gml-security-v185-standing-eleventh",
                        "gml-security-v186-standing-twelfth",
                        "gml-security-v187-standing-successions",
                        "gml-security-v188-standing-expired",
                        "gml-security-v189-standing-replacement",
                    }:
                        return
                admit_product_transaction(self._session)
                self._lock_execution()
        except SQLAlchemyError as error:
            raise translate_postgresql_error(error) from None

    def operation(
        self,
        context: ProductExecutionContext,
        kind: ExecutionKind,
        operation_id: UUID,
        *,
        bind: bool = False,
        synthesis_window: RootExecutionWindow | None = None,
    ) -> AutomaticProductBudget | None:
        """Validate the bound phase and return its immutable automatic budget."""
        self._assert_active()
        if (
            context.owner_user_id != self._owner
            or type(operation_id) is not UUID
            or (
                synthesis_window is not None
                and (
                    bind
                    or kind != "research"
                    or synthesis_window.operation_id != operation_id
                )
            )
        ):
            raise PersistenceValidationError()
        try:
            with self._session.begin_nested():
                admit_product_transaction(self._session)
                self._lock_execution()
                accepted = self._session.scalar(
                    text(
                        "SELECT gmi.daily_product_operation("
                        ":owner,:attempt,:request,:kind,:operation,:bind)"
                    ),
                    {
                        "owner": self._owner,
                        "attempt": context.attempt_id,
                        "request": context.request_sha256,
                        "kind": kind,
                        "operation": operation_id,
                        "bind": bind,
                    },
                )
                if accepted is not True:
                    raise PersistenceConflictError()
                return self._operation_budget(context, kind, synthesis_window)
        except SQLAlchemyError as error:
            raise translate_postgresql_error(error) from None

    def validate_news_execution_budget(self, context: ProductExecutionContext) -> None:
        """Check the remaining schedule after SQL authorizes a news operation."""
        self._assert_active()
        worker = current_product_job_execution(self._owner)
        if (
            context.owner_user_id != self._owner
            or worker is None
            or worker.product != context
        ):
            raise PersistenceConflictError()
        try:
            self._operation_budget(context, "news", None)
        except SQLAlchemyError as error:
            raise translate_postgresql_error(error) from None

    def _operation_budget(
        self,
        context: ProductExecutionContext,
        kind: ExecutionKind,
        synthesis_window: RootExecutionWindow | None,
    ) -> AutomaticProductBudget | None:
        retained = self._read(context.attempt_id)
        if retained is None or retained[0].request_sha256 != context.request_sha256:
            raise PersistenceConflictError()
        checkpoint = None
        budget = retained[0].execution_budget
        if isinstance(budget, AutomaticProductBudget) and budget.version in {
            "automatic-product-v4",
            "automatic-product-v5",
            "automatic-product-v6",
        }:
            # Validate the saved plan, quote and custody under the same
            # transaction that authorized the operation or fresh reservation.
            raw = self._session.scalar(
                text("SELECT gmi.read_product_job_checkpoint(:owner,:request)"),
                {"owner": self._owner, "request": context.attempt_id},
            )
            if not isinstance(raw, (bytes, memoryview)):
                raise PersistenceValidationError()
            try:
                checkpoint = ProductJobCheckpoint.model_validate_json(bytes(raw))
            except ValueError:
                raise PersistenceValidationError() from None
        require_product_execution_budget(
            retained[0],
            kind,
            self._now(),
            current_authorization(),
            checkpoint=checkpoint,
            synthesis_window=synthesis_window,
        )
        return budget if isinstance(budget, AutomaticProductBudget) else None

    def collection_operation(
        self,
        context: ProductExecutionContext,
        operation_id: UUID,
        *,
        bind: bool = False,
    ) -> None:
        """Bind C's source run without admitting its later strategic model stage.

        SQL requires the exact persisted source phase, settled root and untouched
        later journal. The shared operation identity never grants a model permit.
        """
        self._assert_active()
        if (
            context.owner_user_id != self._owner
            or type(operation_id) is not UUID
            or not operation_id.int
            or type(bind) is not bool
        ):
            raise PersistenceValidationError()
        try:
            with self._session.begin_nested():
                admit_product_transaction(self._session)
                self._lock_execution()
                accepted = self._session.scalar(
                    text(
                        "SELECT gmi.bind_product_job_collection("
                        ":owner,:request,:hash,:operation,:bind)"
                    ),
                    {
                        "owner": self._owner,
                        "request": context.attempt_id,
                        "hash": context.request_sha256,
                        "operation": operation_id,
                        "bind": bind,
                    },
                )
                if accepted is not True:
                    raise PersistenceConflictError()
        except SQLAlchemyError as error:
            raise translate_postgresql_error(error) from None

    def _language_predecessor(
        self, context: ProductExecutionContext, attempt: ProductAttempt
    ) -> ProductAttempt:
        if (
            attempt.review_output_limit_sha256 is not None
            or not isinstance(attempt.execution_budget, AutomaticProductBudget)
            or attempt.execution_budget.version != "automatic-product-v6"
            or not any(
                stage.stage == "strategic_review" and stage.state == "planned"
                for stage in attempt.stages
            )
        ):
            return attempt
        jobs = PostgresqlProductJobRepository(
            self._session, self._owner, self._assert_active
        )
        checkpoint = ProductJobCheckpoint.model_validate_json(
            jobs.execution_phase(context, "read")
        )
        if (
            checkpoint.current is None
            or checkpoint.current.phase != "translation"
            or not checkpoint.completed
            or checkpoint.completed[-1].reference.kind != "strategy_omitted"
        ):
            raise PersistenceConflictError()
        return ProductAttempt.model_validate(
            {
                **attempt.model_dump(),
                "review_output_limit_sha256": checkpoint.completed[
                    -1
                ].reference.content_sha256,
            }
        )

    def claim_bound(
        self,
        context: ProductExecutionContext,
        kind: ExecutionKind,
        binding: ModelRequestBinding,
        policy: ResearchCostPolicy,
    ) -> ProductAttempt:
        """Require the exact frozen stage budget before a fresh model claim."""
        policy.check_execution()
        if binding.model != policy.model:
            raise PersistenceValidationError()
        execution = ProductExecutionBinding(kind=kind, request=binding)

        def claim(value: ProductAttempt, now: datetime) -> ProductAttempt:
            stage = next(s for s in value.stages if s.stage == execution.stage)
            if stage.cost_policy != policy:
                raise PersistenceConflictError()
            if kind == "translation":
                value = self._language_predecessor(context, value)
            claimed = value.claim_bound(execution, now)

            if current_product_job_execution(self._owner) is not None:
                phase: ProductJobPhase = (
                    "strategy"
                    if kind == "strategy"
                    else "translation"
                    if kind == "translation"
                    else "extraction"
                    if binding.stage == "extraction"
                    else "synthesis"
                )
                PostgresqlProductJobRepository(
                    self._session, self._owner, self._assert_active
                ).checkpoint(context, phase)
            return claimed

        return self._product_change(context, "claim", claim)

    def _complete_bound(
        self,
        context: ProductExecutionContext,
        kind: ExecutionKind,
        operation_id: UUID,
        stage: CostStage,
        *,
        binding: ModelRequestBinding | None = None,
        units: int | None = None,
    ) -> ProductAttempt | None:
        """SC30 completion uses the frozen execution proof, not fresh admission."""
        self._assert_active()
        if context.owner_user_id != self._owner:
            raise PersistenceValidationError()
        try:
            with self._session.begin_nested():
                if admit_product_transaction(self._session) not in {
                    "gml-security-v30-bound-completion",
                    "gml-security-v31-competition",
                    "gml-security-v32-competition-product",
                    "gml-security-v33-automatic-research",
                    "gml-security-v34-report-custody",
                    "gml-security-v35-ordinary-research",
                    "gml-security-v36-product-expiry",
                    "gml-security-v37-strategy-timing",
                    "gml-security-v38-semantic-validation",
                    "gml-security-v39-product-queue",
                    "gml-security-v40-model-capacity",
                    "gml-security-v41-historical-risk",
                    "gml-security-v42-durable-artwork",
                    "gml-security-v43-news-product",
                    "gml-security-v44-administration-freshness",
                    "gml-security-v45-product-outcomes",
                    "gml-security-v46-commercial-product",
                    "gml-security-v47-official-events",
                    "gml-security-v48-continuing-web",
                    "gml-security-v49-web-wait",
                    "gml-security-v50-wait-verification",
                    "gml-security-v51-news-recovery",
                    "gml-security-v52-strategic-wait",
                    "gml-security-v53-event-semantics",
                    "gml-security-v54-commercial-regeneration",
                    "gml-security-v55-root-wait",
                    "gml-security-v56-password-probe",
                    "gml-security-v57-saved-read-locks",
                    "gml-security-v58-model-followup",
                    "gml-security-v60-selected-sites",
                    "gml-security-v61-site-accounting",
                    "gml-security-v62-event-funding",
                    "gml-security-v63-event-review-output",
                    "gml-security-v64-saved-event-review",
                    "gml-security-v65-saved-review-budget",
                    "gml-security-v66-event-source-isolation",
                    "gml-security-v67-device-sessions",
                    "gml-security-v68-historical-search",
                    "gml-security-v69-report-stage-recovery",
                    "gml-security-v70-verified-official-sites",
                    "gml-security-v71-request-site-refresh",
                    "gml-security-v72-market-differences",
                    "gml-security-v73-quality-study",
                    "gml-security-v74-paired-report-trial",
                    "gml-security-v75-price-refresh",
                    "gml-security-v76-paired-followup",
                    "gml-security-v77-eligible-price-refresh",
                    "gml-security-v78-site-claim-binding",
                    "gml-security-v79-late-usage-wait",
                    "gml-security-v80-closed-source-fees",
                    "gml-security-v81-event-reservation",
                    "gml-security-v82-post-review-study",
                    "gml-security-v83-saved-quality-study",
                    "gml-security-v84-reader-final-study",
                    "gml-security-v85-reader-item-study",
                    "gml-security-v86-second-game-study",
                    "gml-security-v87-corrected-game-study",
                    "gml-security-v88-factorio-study",
                    "gml-security-v89-hollow-knight-study",
                    "gml-security-v90-language-finals",
                    "gml-security-v91-final-repair",
                    "gml-security-v92-receipt-binding",
                    "gml-security-v93-traditional-final",
                    "gml-security-v94-simplified-repair",
                    "gml-security-v95-traditional-repair",
                    "gml-security-v96-reviewed-reading",
                    "gml-security-v97-cohort-study",
                    "gml-security-v98-valley-review",
                    "gml-security-v99-valley-redelivery",
                    "gml-security-v100-valley-pdf-delivery",
                    "gml-security-v101-valley-quote-review",
                    "gml-security-v102-returned-steam-readings",
                    "gml-security-v103-scoped-language-finals",
                    "gml-security-v104-scoped-reading",
                    "gml-security-v105-remaining-language-finals",
                    "gml-security-v106-first-editions",
                    "gml-security-v107-attribution-finals",
                    "gml-security-v108-save-feedback-final",
                    "gml-security-v109-remaining-editions",
                    "gml-security-v110-valley-passage-repair",
                    "gml-security-v111-factorio-synthesis",
                    "gml-security-v112-factorio-comparison",
                    "gml-security-v113-qualified-feedback",
                    "gml-security-v114-literal-feedback",
                    "gml-security-v115-blind-editions",
                    "gml-security-v116-after-final",
                    "gml-security-v117-edition-scope",
                    "gml-security-v118-first-delivery",
                    "gml-security-v119-reading-history",
                    "gml-security-v120-closed-edition-reading",
                    "gml-security-v121-saved-reading-amendment",
                    "gml-security-v122-reading-continuation",
                    "gml-security-v123-verified-reading",
                    "gml-security-v124-reading-recovery",
                    "gml-security-v125-coverage-editions",
                    "gml-security-v126-controlled-pairs",
                    "gml-security-v127-source-checkpoints",
                    "gml-security-v128-application-lookup",
                    "gml-security-v129-provider-turns",
                    "gml-security-v130-search-observation",
                    "gml-security-v131-product-observation",
                    "gml-security-v132-provider-intervals",
                    "gml-security-v133-provider-disposition",
                    "gml-security-v134-provider-intake",
                    "gml-security-v135-study-continuation",
                    "gml-security-v136-cited-custody",
                    "gml-security-v137-source-review",
                    "gml-security-v138-study-transfer",
                    "gml-security-v139-acquisition-lease",
                    "gml-security-v140-retained-draft",
                    "gml-security-v141-draft-recheck",
                    "gml-security-v142-review-resume",
                    "gml-security-v143-review-revisit",
                    "gml-security-v144-inventory-transfer",
                    "gml-security-v145-review-transfer",
                    "gml-security-v146-key-order",
                    "gml-security-v147-scoped-review",
                    "gml-security-v148-client-delivery",
                    "gml-security-v149-sealed-pair",
                    "gml-security-v150-lookup-retry",
                    "gml-security-v151-source-lease",
                    "gml-security-v152-observer-retry",
                    "gml-security-v153-comparison-resume",
                    "gml-security-v154-citation-recovery",
                    "gml-security-v155-dispatch-recovery",
                    "gml-security-v156-registered-recovery",
                    "gml-security-v157-standing-extension",
                    "gml-security-v158-operator-recovery",
                    "gml-security-v159-seal-recovery",
                    "gml-security-v160-third-recovery",
                    "gml-security-v161-frozen-segments",
                    "gml-security-v162-independent-panel",
                    "gml-security-v163-combined-panel",
                    "gml-security-v164-ordered-panel",
                    "gml-security-v165-citation-panel",
                    "gml-security-v166-replacement-panel",
                    "gml-security-v167-choice-panel",
                    "gml-security-v168-panel-execution",
                    "gml-security-v169-panel-recovery",
                    "gml-security-v170-panel-inline",
                    "gml-security-v171-panel-blocks",
                    "gml-security-v172-panel-renewal",
                    "gml-security-v173-panel-assessment",
                    "gml-security-v174-standing-followon",
                    "gml-security-v175-review-preparation",
                    "gml-security-v176-observation-validity",
                    "gml-security-v177-standing-final",
                    "gml-security-v178-standing-continuation",
                    "gml-security-v179-standing-successor",
                    "gml-security-v180-standing-resume",
                    "gml-security-v181-standing-reentry",
                    "gml-security-v182-standing-return",
                    "gml-security-v183-position-zero",
                    "gml-security-v184-standing-tenth",
                    "gml-security-v185-standing-eleventh",
                    "gml-security-v186-standing-twelfth",
                    "gml-security-v187-standing-successions",
                    "gml-security-v188-standing-expired",
                    "gml-security-v189-standing-replacement",
                }:
                    return None  # Independently admitted historical implementation.
                raw = self._session.scalar(
                    text(
                        "SELECT gmi.record_bound_daily_product("
                        ":owner,:attempt,:request,:kind,:operation,:stage,"
                        "CAST(:binding AS jsonb),:amount)"
                    ),
                    {
                        "owner": self._owner,
                        "attempt": context.attempt_id,
                        "request": context.request_sha256,
                        "kind": kind,
                        "operation": operation_id,
                        "stage": stage,
                        "binding": binding.model_dump_json() if binding else None,
                        "amount": units,
                    },
                )
                value = ProductAttempt.model_validate_json(json.dumps(raw))
                if (
                    value.owner_user_id != self._owner
                    or value.attempt_id != context.attempt_id
                    or value.request_sha256 != context.request_sha256
                ):
                    raise PersistenceConflictError()
                selected = [
                    charge
                    for charge in value.stages
                    if charge.execution is not None
                    and charge.execution.kind == kind
                    and charge.execution.request.operation_id == operation_id
                    and charge.execution.request.stage == stage
                ]
                if (
                    len(selected) != 1
                    or (
                        binding is not None
                        and selected[0].execution
                        != ProductExecutionBinding(kind=kind, request=binding)
                    )
                    or (units is not None and selected[0].actual_units != units)
                ):
                    raise PersistenceConflictError()
                return value
        except SQLAlchemyError as error:
            raise translate_postgresql_error(error) from None
        except (TypeError, ValueError):
            raise PersistenceValidationError() from None

    def confirm_invocation(
        self,
        context: ProductExecutionContext,
        kind: ExecutionKind,
        binding: ModelRequestBinding,
    ) -> ProductAttempt:
        """Observation only, never a dispatch permit or model call."""
        completed = self._complete_bound(
            context, kind, binding.operation_id, binding.stage, binding=binding
        )
        if completed is not None:
            return completed
        execution = ProductExecutionBinding(kind=kind, request=binding)
        return self._product_change(
            context, "dispatch", lambda a, now: a.confirm_invocation(execution, now)
        )

    def abandon_before_invocation(
        self,
        context: ProductExecutionContext,
        receipt: ModelRequestAbandonment,
    ) -> ProductAttempt:
        """Same transaction as the exact fee release and worker fence."""
        return self._product_change(
            context,
            "abandon",
            lambda a, now: a.abandon_before_invocation(receipt, now),
        )

    def settle_bound(
        self,
        context: ProductExecutionContext,
        kind: ExecutionKind,
        operation_id: UUID,
        stage: CostStage,
        units: int,
    ) -> ProductAttempt:
        """Commit with the corresponding verified global cost settlement."""
        completed = self._complete_bound(
            context, kind, operation_id, stage, units=units
        )
        if completed is not None:
            return completed
        return self._product_change(
            context,
            "settle",
            lambda a, now: a.settle_bound(kind, operation_id, stage, units, now),
        )

    def dispatch(self, attempt_id: UUID, stage: ProductStage) -> ProductAttempt:
        """Pure-journal fixture; runtime separately claims and confirms invocation."""
        return self._change(
            attempt_id, "dispatch", lambda a, now: a.dispatch(stage, now)
        )

    def settle(
        self, attempt_id: UUID, stage: ProductStage, units: int
    ) -> ProductAttempt:
        return self._change(
            attempt_id, "settle", lambda a, now: a.settle(stage, units, now)
        )

    def record_evidence_refusal(
        self,
        context: ProductExecutionContext,
        run_id: UUID,
        outcomes: tuple[SourceOutcome, ...],
    ) -> ProductAttempt | None:
        from game_market_intel.storage.postgresql import (
            product_evidence_refusal_schema as refusal_schema,
        )

        # Old databases keep their existing failure projection until adoption.
        # Do not write a new receipt before its exact guard/catalog is admitted.
        self._assert_active()
        if admit_product_transaction(self._session) not in {
            refusal_schema.CONTRACT,
            "gml-security-v46-commercial-product",
            "gml-security-v47-official-events",
            "gml-security-v48-continuing-web",
            "gml-security-v49-web-wait",
            "gml-security-v50-wait-verification",
            "gml-security-v51-news-recovery",
            "gml-security-v52-strategic-wait",
            "gml-security-v53-event-semantics",
            "gml-security-v54-commercial-regeneration",
            "gml-security-v55-root-wait",
            "gml-security-v56-password-probe",
            "gml-security-v57-saved-read-locks",
            "gml-security-v58-model-followup",
            "gml-security-v60-selected-sites",
            "gml-security-v61-site-accounting",
            "gml-security-v62-event-funding",
            "gml-security-v63-event-review-output",
            "gml-security-v64-saved-event-review",
            "gml-security-v65-saved-review-budget",
            "gml-security-v66-event-source-isolation",
            "gml-security-v67-device-sessions",
            "gml-security-v68-historical-search",
            "gml-security-v69-report-stage-recovery",
            "gml-security-v70-verified-official-sites",
            "gml-security-v71-request-site-refresh",
            "gml-security-v72-market-differences",
            "gml-security-v73-quality-study",
            "gml-security-v74-paired-report-trial",
            "gml-security-v75-price-refresh",
            "gml-security-v76-paired-followup",
            "gml-security-v77-eligible-price-refresh",
            "gml-security-v78-site-claim-binding",
            "gml-security-v79-late-usage-wait",
            "gml-security-v80-closed-source-fees",
            "gml-security-v81-event-reservation",
            "gml-security-v82-post-review-study",
            "gml-security-v83-saved-quality-study",
            "gml-security-v84-reader-final-study",
            "gml-security-v85-reader-item-study",
            "gml-security-v86-second-game-study",
            "gml-security-v87-corrected-game-study",
            "gml-security-v88-factorio-study",
            "gml-security-v89-hollow-knight-study",
            "gml-security-v90-language-finals",
            "gml-security-v91-final-repair",
            "gml-security-v92-receipt-binding",
            "gml-security-v93-traditional-final",
            "gml-security-v94-simplified-repair",
            "gml-security-v95-traditional-repair",
            "gml-security-v96-reviewed-reading",
            "gml-security-v97-cohort-study",
            "gml-security-v98-valley-review",
            "gml-security-v99-valley-redelivery",
            "gml-security-v100-valley-pdf-delivery",
            "gml-security-v101-valley-quote-review",
            "gml-security-v102-returned-steam-readings",
            "gml-security-v103-scoped-language-finals",
            "gml-security-v104-scoped-reading",
            "gml-security-v105-remaining-language-finals",
            "gml-security-v106-first-editions",
            "gml-security-v107-attribution-finals",
            "gml-security-v108-save-feedback-final",
            "gml-security-v109-remaining-editions",
            "gml-security-v110-valley-passage-repair",
            "gml-security-v111-factorio-synthesis",
            "gml-security-v112-factorio-comparison",
            "gml-security-v113-qualified-feedback",
            "gml-security-v114-literal-feedback",
            "gml-security-v115-blind-editions",
            "gml-security-v116-after-final",
            "gml-security-v117-edition-scope",
            "gml-security-v118-first-delivery",
            "gml-security-v119-reading-history",
            "gml-security-v120-closed-edition-reading",
            "gml-security-v121-saved-reading-amendment",
            "gml-security-v122-reading-continuation",
            "gml-security-v123-verified-reading",
            "gml-security-v124-reading-recovery",
            "gml-security-v125-coverage-editions",
            "gml-security-v126-controlled-pairs",
            "gml-security-v127-source-checkpoints",
            "gml-security-v128-application-lookup",
            "gml-security-v129-provider-turns",
            "gml-security-v130-search-observation",
            "gml-security-v131-product-observation",
            "gml-security-v132-provider-intervals",
            "gml-security-v133-provider-disposition",
            "gml-security-v134-provider-intake",
            "gml-security-v135-study-continuation",
            "gml-security-v136-cited-custody",
            "gml-security-v137-source-review",
            "gml-security-v138-study-transfer",
            "gml-security-v139-acquisition-lease",
            "gml-security-v140-retained-draft",
            "gml-security-v141-draft-recheck",
            "gml-security-v142-review-resume",
            "gml-security-v143-review-revisit",
            "gml-security-v144-inventory-transfer",
            "gml-security-v145-review-transfer",
            "gml-security-v146-key-order",
            "gml-security-v147-scoped-review",
            "gml-security-v148-client-delivery",
            "gml-security-v149-sealed-pair",
            "gml-security-v150-lookup-retry",
            "gml-security-v151-source-lease",
            "gml-security-v152-observer-retry",
            "gml-security-v153-comparison-resume",
            "gml-security-v154-citation-recovery",
            "gml-security-v155-dispatch-recovery",
            "gml-security-v156-registered-recovery",
            "gml-security-v157-standing-extension",
            "gml-security-v158-operator-recovery",
            "gml-security-v159-seal-recovery",
            "gml-security-v160-third-recovery",
            "gml-security-v161-frozen-segments",
            "gml-security-v162-independent-panel",
            "gml-security-v163-combined-panel",
            "gml-security-v164-ordered-panel",
            "gml-security-v165-citation-panel",
            "gml-security-v166-replacement-panel",
            "gml-security-v167-choice-panel",
            "gml-security-v168-panel-execution",
            "gml-security-v169-panel-recovery",
            "gml-security-v170-panel-inline",
            "gml-security-v171-panel-blocks",
            "gml-security-v172-panel-renewal",
            "gml-security-v173-panel-assessment",
            "gml-security-v174-standing-followon",
            "gml-security-v175-review-preparation",
            "gml-security-v176-observation-validity",
            "gml-security-v177-standing-final",
            "gml-security-v178-standing-continuation",
            "gml-security-v179-standing-successor",
            "gml-security-v180-standing-resume",
            "gml-security-v181-standing-reentry",
            "gml-security-v182-standing-return",
            "gml-security-v183-position-zero",
            "gml-security-v184-standing-tenth",
            "gml-security-v185-standing-eleventh",
            "gml-security-v186-standing-twelfth",
            "gml-security-v187-standing-successions",
            "gml-security-v188-standing-expired",
            "gml-security-v189-standing-replacement",
        }:
            return None
        return self._product_change(
            context,
            "evidence_refusal",
            lambda value, now: value.record_evidence_refusal(
                ProductEvidenceRefusal.from_outcomes(run_id, now, outcomes), now
            ),
        )

    def record_saved_event_review(
        self,
        context: ProductExecutionContext,
        binding: ModelRequestBinding,
        *,
        amount: int | None = None,
    ) -> ProductAttempt:
        """Record an invocation or settlement in the supplement's own journal."""
        execution = ProductExecutionBinding(kind="news", request=binding)

        def transition(value: ProductAttempt, now: datetime) -> ProductAttempt:
            if value.kind != "event_review" or binding.stage != "synthesis":
                raise PersistenceConflictError()
            if amount is None:
                return value.confirm_invocation(execution, now)
            invoked = value.confirm_invocation(execution, now)
            if invoked.closed_at is not None:
                return invoked.reconcile("news_review", amount, now)
            settled = invoked.settle_bound(
                "news", binding.operation_id, "synthesis", amount, now
            )
            return settled.fail_after_fencing(now)

        return self._product_change(
            context, "dispatch" if amount is None else "settle", transition
        )

    def fail_after_fencing(self, attempt_id: UUID) -> ProductAttempt:
        """Caller fences its model worker in this same enclosing transaction."""
        return self._change(
            attempt_id, "fence", lambda a, now: a.fail_after_fencing(now)
        )

    def bind_original(
        self, context: ProductExecutionContext, report_id: str, content_sha256: str
    ) -> ProductAttempt:
        """Enclosing publication transaction must save the exact same original."""
        return self._product_change(
            context,
            "publish",
            lambda value, now: value.bind_original(report_id, content_sha256, now),
        )

    def accept_original_language(
        self, context: ProductExecutionContext, evidence: VerifiedOriginalLanguage
    ) -> ProductAttempt:
        """Only after validating a captured saved original, never from the wire."""

        def accept(value: ProductAttempt, now: datetime) -> ProductAttempt:
            value.require_live(now)
            if evidence.verified_at > now:
                raise PersistenceValidationError()
            predecessor = self._language_predecessor(context, value)
            return predecessor.accept_original_language(evidence)

        return self._product_change(context, "native_language", accept)

    def complete(self, result: VerifiedProductResult) -> ProductAttempt:
        """Only the saved-content adapter may construct this internal receipt."""
        if result.owner_user_id != self._owner:
            raise PersistenceValidationError()
        return self._change(
            result.attempt_id, "complete", lambda a, now: a.complete(result, now)
        )

    def reconcile(
        self, attempt_id: UUID, stage: ProductStage, units: int
    ) -> ProductAttempt:
        return self._change(
            attempt_id, "reconcile", lambda a, now: a.reconcile(stage, units, now)
        )

    def _save(
        self,
        before: ProductAttempt | None,
        after: ProductAttempt,
        revision: int,
        usage: DailyUsage,
        action: JournalAction,
        now: datetime,
    ) -> None:
        old = DailyUsage.from_attempts(
            self._owner, after.window, (before,) if before else ()
        )
        new = DailyUsage.from_attempts(self._owner, after.window, (after,))
        updated = DailyUsage.model_validate(
            {
                **usage.model_dump(),
                **{
                    key: getattr(usage, key) - getattr(old, key) + getattr(new, key)
                    for key in _COUNTERS
                },
            }
        )
        params = {
            "owner": self._owner,
            "attempt": after.attempt_id,
            "day": after.window.day,
            "prior": revision,
            "revision": revision + 1,
            "state": after.model_dump_json(),
            "usage": updated.model_dump_json(),
            "now": now,
            "action": action,
        }
        self._session.execute(
            text(
                "INSERT INTO gmi.daily_product_days(owner_user_id,day,usage) "
                "VALUES(:owner,:day,CAST(:usage AS jsonb)) "
                "ON CONFLICT(owner_user_id,day) DO UPDATE SET usage=EXCLUDED.usage"
            ),
            params,
        )
        if before is None:
            statement = (
                "INSERT INTO gmi.daily_product_attempts("
                "owner_user_id,attempt_id,day,revision,state,created_at,updated_at) "
                "VALUES(:owner,:attempt,:day,:revision,"
                "CAST(:state AS jsonb),:now,:now) "
                "RETURNING revision"
            )
        else:
            statement = (
                "UPDATE gmi.daily_product_attempts SET revision=:revision,"
                "state=CAST(:state AS jsonb),updated_at=:now "
                "WHERE owner_user_id=:owner AND attempt_id=:attempt "
                "AND revision=:prior RETURNING revision"
            )
        if self._session.scalar(text(statement), params) != revision + 1:
            raise PersistenceConflictError()
        self._session.execute(
            text(
                "INSERT INTO gmi.daily_product_events("
                "owner_user_id,attempt_id,revision,action,state,occurred_at) "
                "VALUES(:owner,:attempt,:revision,:action,"
                "CAST(:state AS jsonb),:now)"
            ),
            params,
        )
