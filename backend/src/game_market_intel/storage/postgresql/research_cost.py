"""Short owner-bound UoW commands; never hold a transaction across provider IO."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal, Protocol
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    SessionAuthorizationRequired,
    authorization_scope,
    current_authorization,
)
from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.research_reports.automatic_product_budget import (
    AutomaticProductBudget,
)
from game_market_intel.research_reports.controlled_research import (
    ControlledResearchAdmission,
    ControlledResearchExecution,
)
from game_market_intel.research_reports.cost_policy import (
    CostStage,
    ResearchCostPolicy,
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.model_execution import (
    ModelExecutionFactory,
    ModelExecutionRecorder,
    ModelRequestBinding,
)
from game_market_intel.research_reports.model_queue import ModelQueue
from game_market_intel.research_reports.product_execution import (
    ProductExecutionContext,
    current_product_execution,
)
from game_market_intel.research_reports.root_extraction_material import (
    StoredRootExtraction,
    pending_extraction,
)
from game_market_intel.research_reports.root_wait_budget import RootExecutionWindow
from game_market_intel.storage.postgresql.daily_product import (
    PostgresqlDailyProductRepository,
)
from game_market_intel.storage.postgresql.model_execution import (
    PostgresqlModelExecutionRepository,
)
from game_market_intel.storage.postgresql.password_authorization import (
    require_transaction_authorization,
)
from game_market_intel.storage.postgresql.product_request_registration import (
    bind_product_operation,
    confirm_product_registration,
    register_product_request,
)


class CostUnitOfWork(Protocol):
    @property
    def daily_products(self) -> PostgresqlDailyProductRepository: ...
    @property
    def research_cost(self) -> PostgresqlResearchCostRepository: ...
    @property
    def model_executions(self) -> PostgresqlModelExecutionRepository: ...
    def __enter__(self) -> CostUnitOfWork: ...
    def __exit__(self, *args: Any) -> Literal[False]: ...
    def commit(self) -> None: ...


class PostgresqlResearchCostRepository:
    def __init__(
        self, session: Session, owner: UUID, assert_active: Callable[[], None]
    ) -> None:
        self._session, self._owner, self._assert_active = session, owner, assert_active

    def supports_root_inputs(self) -> bool:
        from game_market_intel.storage.postgresql.daily_product_admission import (
            admit_product_transaction,
        )
        from game_market_intel.storage.postgresql.market_version_schema import (
            CONTRACT as MARKET_VERSION_CONTRACT,
        )
        from game_market_intel.storage.postgresql.paired_report_schema import (
            CONTRACT as PAIRED_REPORT_CONTRACT,
        )
        from game_market_intel.storage.postgresql.quality_study_schema import (
            CONTRACT as QUALITY_STUDY_CONTRACT,
        )
        from game_market_intel.storage.postgresql.report_stage_recovery_catalog import (
            CONTRACT,
        )
        from game_market_intel.storage.postgresql.request_site_schema import (
            CONTRACT as REQUEST_SITE_CONTRACT,
        )
        from game_market_intel.storage.postgresql.verified_site_catalog import (
            CONTRACT as VERIFIED_SITE_CONTRACT,
        )

        self._assert_active()
        return admit_product_transaction(self._session) in (
            CONTRACT,
            VERIFIED_SITE_CONTRACT,
            REQUEST_SITE_CONTRACT,
            MARKET_VERSION_CONTRACT,
            QUALITY_STUDY_CONTRACT,
            PAIRED_REPORT_CONTRACT,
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
        )

    def retain_root_input(
        self, window: RootExecutionWindow, binding: ModelRequestBinding, payload: str
    ) -> None:
        product = ProductExecutionContext(
            window.owner_user_id, window.request_id, window.request_sha256
        )
        if (
            binding.operation_id != window.operation_id
            or self._root_input(
                product, window.plan_sha256, binding, window.deadline_at, payload
            )
            is not True
        ):
            raise ResearchCostUnavailable()

    def park_root(self, context: ProductExecutionContext, operation: UUID) -> bool:
        self._assert_active()
        require_transaction_authorization(self._session, self._owner)
        if context.owner_user_id != self._owner:
            raise ResearchCostUnavailable()
        value = self._session.scalar(
            text("SELECT gmi.park_root_reservation(:owner,:request,:operation)"),
            dict(owner=self._owner, request=context.attempt_id, operation=operation),
        )
        if type(value) is not bool:
            raise ResearchCostUnavailable()
        return value

    def read_root_input(
        self,
        product: ProductExecutionContext,
        plan_sha256: str,
        binding: ModelRequestBinding,
    ) -> StoredRootExtraction:
        self._assert_active()
        require_transaction_authorization(self._session, self._owner)
        if not self.supports_root_inputs():
            raise ResearchCostUnavailable()
        value = self._root_input(product, plan_sha256, binding, None, None)
        saved = StoredRootExtraction.model_validate_json(json.dumps(value))
        window = saved.window
        if (
            saved.observation.binding != binding
            or window.operation_id != binding.operation_id
            or window.owner_user_id != product.owner_user_id
            or window.request_id != product.attempt_id
            or window.request_sha256 != product.request_sha256
            or window.plan_sha256 != plan_sha256
        ):
            raise ResearchCostUnavailable()
        return saved

    def _root_input(
        self,
        product: ProductExecutionContext,
        plan_sha256: str,
        binding: ModelRequestBinding,
        deadline: datetime | None,
        payload: str | None,
    ) -> object:
        self._assert_active()
        if product.owner_user_id != self._owner or binding.stage != "extraction":
            raise ResearchCostUnavailable()
        return self._session.scalar(
            text(
                "SELECT gmi.product_root_extraction_input(:owner,:request,:operation,"
                ":product,:plan,:deadline,:hash,CAST(:material AS jsonb))"
            ),
            {
                "owner": self._owner,
                "request": product.attempt_id,
                "operation": binding.operation_id,
                "product": product.request_sha256,
                "plan": plan_sha256,
                "deadline": deadline,
                "hash": binding.request_sha256,
                "material": payload,
            },
        )

    def authorize_source(self) -> None:
        self._assert_active()
        require_transaction_authorization(self._session, self._owner)

    def check_availability(self) -> None:
        self._assert_active()
        value = self._session.execute(
            text("SELECT gmi.research_cost_availability(:owner)"),
            {"owner": self._owner},
        ).scalar_one()
        if value == "authentication_required":
            raise SessionAuthorizationRequired()
        if value in {
            "busy",
            "recovery_required",
            "disabled",
            "owner_risk_pending",
            "risk_capacity",
            "owner_risk_cooldown",
            "owner_risk_rate_limit",
            "risk_cooldown",
            "risk_budget",
        }:
            raise ResearchCostUnavailable(value)
        if value != "available":
            raise ResearchCostUnavailable()

    def policy(self) -> ResearchCostPolicy:
        self._assert_active()
        value = self._session.execute(
            text("SELECT policy FROM gmi.research_cost_control")
        ).scalar_one()
        return ResearchCostPolicy.model_validate(value)

    def command(
        self,
        operation: UUID,
        action: str,
        *,
        policy: ResearchCostPolicy | None = None,
        stage: CostStage | None = None,
        amount: int | None = None,
    ) -> dict[str, Any]:
        self._assert_active()
        value = self._session.execute(
            text(
                "SELECT gmi.research_cost_command(:owner,:operation,:action,"
                ":stage,CAST(:policy AS jsonb),:amount)"
            ),
            {
                "owner": self._owner,
                "operation": operation,
                "action": action,
                "stage": stage,
                "policy": policy.model_dump_json() if policy is not None else None,
                "amount": amount,
            },
        ).scalar_one()
        if type(value) is not dict:
            raise ResearchCostUnavailable()
        if value == {"outcome": "authentication_required"}:
            raise SessionAuthorizationRequired()
        return value


@dataclass(frozen=True, repr=False)
class ResearchCostOperation:
    operation_id: UUID
    owner: UUID
    policy: ResearchCostPolicy
    context: ControlledResearchExecution | None = None
    authorization: BusinessSessionAuthorization | None = None
    execution: ModelExecutionRecorder | None = None
    product: ProductExecutionContext | None = field(default=None, kw_only=True)
    root_window: RootExecutionWindow | None = field(default=None, kw_only=True)
    retain_root_inputs: bool = field(default=False, kw_only=True)

    def __post_init__(self) -> None:
        current = current_product_execution(self.owner)
        product = self.product if self.product is not None else current
        if product is not None and (
            product.owner_user_id != self.owner
            or self.execution is None
            or (current is not None and current != product)
        ):
            raise ResearchCostUnavailable()
        if self.root_window is not None and (
            product is None
            or self.root_window.owner_user_id != self.owner
            or self.root_window.operation_id != self.operation_id
            or self.root_window.request_id != product.attempt_id
            or self.root_window.request_sha256 != product.request_sha256
        ):
            raise ResearchCostUnavailable()
        object.__setattr__(self, "product", product)


class ResearchCostAdmission:
    def __init__(
        self,
        uow_factory: Callable[[UUID], CostUnitOfWork],
        *,
        controlled: ControlledResearchAdmission | None = None,
        context: ControlledResearchExecution | None = None,
        availability: bool = False,
        execution_factory: ModelExecutionFactory | None = None,
        queue: ModelQueue | None = None,
    ) -> None:
        self._queue = queue
        self._execution_factory = execution_factory
        self._uow_factory = uow_factory
        self._controlled, self._context = controlled, context
        self._availability = availability

    @property
    def scheduled(self) -> bool:
        return self._queue is not None

    def for_controlled(
        self, controlled: ControlledResearchAdmission
    ) -> ResearchCostAdmission:
        if self._context is not None:
            raise ResearchCostUnavailable()
        return ResearchCostAdmission(
            self._uow_factory,
            controlled=controlled,
            availability=self._availability,
            execution_factory=self._execution_factory,
            queue=self._queue,
        )

    def for_execution(
        self, context: ControlledResearchExecution
    ) -> ResearchCostAdmission:
        if self._controlled is None:
            raise ResearchCostUnavailable()
        self._controlled.check(context, context.owner)
        return ResearchCostAdmission(
            self._uow_factory,
            controlled=self._controlled,
            context=context,
            availability=self._availability,
            execution_factory=self._execution_factory,
            queue=self._queue,
        )

    def park_root(self, operation: ResearchCostOperation) -> bool:
        product = operation.product
        if (
            not operation.retain_root_inputs
            or product is None
            or current_product_execution(operation.owner) != product
        ):
            return False
        with self._uow_factory(operation.owner) as uow:
            uow.daily_products.lock_execution()
            parked = uow.research_cost.park_root(product, operation.operation_id)
            uow.commit()
        return parked

    def read_registered_root(
        self,
        product: ProductExecutionContext,
        plan_sha256: str,
        binding: ModelRequestBinding,
    ) -> tuple[ProductAttempt, StoredRootExtraction, ResearchCostOperation]:
        owner = product.owner_user_id
        if (
            current_product_execution(owner) != product
            or self._execution_factory is None
            or self._controlled is None
            or self._context is None
        ):
            raise ResearchCostUnavailable()
        with self._uow_factory(owner) as uow:
            uow.daily_products.lock_execution()
            attempt = uow.daily_products.read(product.attempt_id)
            saved = uow.research_cost.read_root_input(product, plan_sha256, binding)
            policy = uow.research_cost.policy()
            self._controlled.check(self._context, owner, policy)
            if attempt is None or binding.model != policy.model:
                raise ResearchCostUnavailable()
        proof = current_authorization()
        recorder = self._execution_factory(binding.operation_id, owner, proof)
        operation = ResearchCostOperation(
            binding.operation_id,
            owner,
            policy,
            self._context,
            proof,
            recorder,
            product=product,
            root_window=saved.window,
        )
        return attempt, saved, operation

    def authorize_source(self, owner: UUID) -> None:
        try:
            with self._uow_factory(owner) as uow:
                uow.research_cost.authorize_source()
        except SessionAuthorizationRequired:
            raise
        except Exception:
            raise ResearchCostUnavailable() from None

    def reserve(
        self,
        owner: UUID,
        model: str,
        *,
        cancelled: Callable[[], bool] = lambda: False,
    ) -> ResearchCostOperation:
        # Authorization is checked again under the cost transaction's locks.
        if type(owner) is not UUID or type(model) is not str or cancelled():
            raise ResearchCostUnavailable()
        if (
            current_product_execution(owner) is not None
            and self._execution_factory is None
        ):
            raise ResearchCostUnavailable()
        operation = uuid4()
        joint = self._controlled.config.joint if self._controlled is not None else None
        if joint is not None and joint.one_root is not None:
            operation = joint.one_root.operation_id
        product = bind_product_operation(
            self._uow_factory, owner, "research", operation
        )
        if self._queue is not None:
            self._queue.acquire(owner, "research", operation, cancelled=cancelled)
        try:
            if cancelled():
                raise ResearchCostUnavailable()
            with self._uow_factory(owner) as uow:
                uow.daily_products.lock_execution(required=product is not None)
                if self._availability:
                    uow.research_cost.check_availability()
                policy = uow.research_cost.policy()
                policy.check_execution()
                if policy.model != model:
                    raise ResearchCostUnavailable()
                if self._controlled is not None:
                    self._controlled.check(self._context, owner, policy)
                    joint = self._controlled.config.joint
                    if joint is not None and joint.one_root is not None:
                        joint.one_root.require_run(
                            joint.scope,
                            joint.manifest_id,
                            joint.one_root.operation_id,
                            joint.one_root.opencritic_grant_id,
                        )
                        # The existing durable operation PK rejects reuse even
                        # after close, process restart, deployment or sign-in.
                        operation = joint.one_root.operation_id
                proof = current_authorization()
                recorder = (
                    self._execution_factory(operation, owner, proof)
                    if self._execution_factory is not None
                    else None
                )
                result = uow.research_cost.command(operation, "reserve", policy=policy)
                budget = (
                    uow.daily_products.operation(product, "research", operation)
                    if product is not None
                    else None
                )
                expected: dict[str, Any] = {
                    "outcome": "reserved",
                    "policy": policy.model_dump(mode="json"),
                }
                root_window = None
                if isinstance(budget, AutomaticProductBudget) and budget.root_wait:
                    raw_window = result.get("root_window")
                    root_window = RootExecutionWindow.model_validate_json(
                        json.dumps(raw_window)
                    )
                    if (
                        root_window.profile != budget.root_wait
                        or root_window.plan_sha256 != budget.plan_sha256
                    ):
                        raise ResearchCostUnavailable()
                    expected["root_window"] = raw_window
                if result != expected:
                    raise ResearchCostUnavailable()
                reserved = ResearchCostOperation(
                    operation,
                    owner,
                    policy,
                    self._context,
                    proof,
                    recorder,
                    product=product,
                    root_window=root_window,
                    retain_root_inputs=root_window is not None
                    and uow.research_cost.supports_root_inputs() is True,
                )
                uow.commit()
        except (SessionAuthorizationRequired, ResearchCostUnavailable):
            if self._queue is not None:
                self._queue.cancel(owner, "research", operation)
            raise
        except Exception as error:
            if self._queue is not None:
                self._queue.cancel(owner, "research", operation)
            from game_market_intel.storage.postgresql.model_risk_errors import (
                model_risk_rejection,
            )

            # A failed reservation never yields an executable provider permit.
            raise model_risk_rejection(error) or ResearchCostUnavailable() from None
        return reserved

    def _command(
        self,
        operation: ResearchCostOperation,
        action: str,
        expected: str,
        *,
        stage: CostStage | None = None,
        amount: int | None = None,
        registration: ModelRequestBinding | None = None,
    ) -> None:
        if registration is not None and (
            action != "dispatch" or stage != registration.stage
        ):
            raise ResearchCostUnavailable()
        if self._controlled is not None and (
            self._context is None
            or operation.context is not self._context
            or operation.owner != self._context.owner
        ):
            raise ResearchCostUnavailable()
        from game_market_intel.authentication.password_revalidation_scope import (
            completion_scope,
        )

        payload = None
        capture = pending_extraction()
        if (
            operation.retain_root_inputs
            and operation.root_window is not None
            and registration is not None
            and registration.stage == "extraction"
            and capture is not None
        ):
            # Reproject and serialize before taking the shared fee lock.
            payload = capture(operation.root_window).model_dump_json()
        commit_attempted = False
        try:
            with (
                authorization_scope(operation.authorization),
                completion_scope(action in {"settle", "close"}),
                self._uow_factory(operation.owner) as uow,
            ):
                uow.daily_products.lock_execution(
                    required=operation.product is not None
                )
                if action == "dispatch" and self._controlled is not None:
                    self._controlled.check(
                        operation.context, operation.owner, operation.policy
                    )
                result = uow.research_cost.command(
                    operation.operation_id,
                    action,
                    policy=operation.policy,
                    stage=stage,
                    amount=amount,
                )
                if result != {"outcome": expected}:
                    raise ResearchCostUnavailable()
                if registration is not None:
                    register_product_request(uow, operation, "research", registration)
                    if payload is not None and operation.root_window is not None:
                        uow.research_cost.retain_root_input(
                            operation.root_window, registration, payload
                        )
                if action == "settle" and operation.product is not None:
                    if stage is None or amount is None:
                        raise ResearchCostUnavailable()
                    uow.daily_products.settle_bound(
                        operation.product,
                        "research",
                        operation.operation_id,
                        stage,
                        amount,
                    )
                commit_attempted = True
                uow.commit()
            if registration is not None:
                confirm_product_registration(operation, registration)
        except Exception:
            if commit_attempted:
                raise ResearchCostUncertain() from None
            raise

    def dispatch(self, operation: ResearchCostOperation, stage: CostStage) -> None:
        try:
            operation.policy.check_execution()
            self._command(operation, "dispatch", "authorized", stage=stage)
        except (ResearchCostUnavailable, ResearchCostUncertain):
            raise
        except Exception:
            raise ResearchCostUnavailable() from None

    def dispatch_product(
        self, operation: ResearchCostOperation, binding: ModelRequestBinding
    ) -> None:
        try:
            operation.policy.check_execution()
            self._command(
                operation,
                "dispatch",
                "authorized",
                stage=binding.stage,
                registration=binding,
            )
        except (ResearchCostUnavailable, ResearchCostUncertain):
            raise
        except Exception:
            raise ResearchCostUnavailable() from None

    def settle(
        self, operation: ResearchCostOperation, stage: CostStage, amount: int
    ) -> None:
        try:
            self._command(operation, "settle", "settled", stage=stage, amount=amount)
        except Exception:
            raise ResearchCostUncertain() from None

    def close(self, operation: ResearchCostOperation) -> None:
        try:
            self._command(operation, "close", "closed")
            if operation.execution is not None:
                operation.execution.finish()
        except Exception:
            raise ResearchCostUncertain() from None


def configure_synthetic_cost(
    session: Session,
    policy: ResearchCostPolicy,
    *,
    limit: int,
    concurrent: int,
    enabled: bool,
    owner: UUID | None = None,
    owner_limit: int = 0,
    owner_concurrent: int = 1,
    eligible: bool = False,
) -> None:
    """Task-PG helper only. Operator role owns configuration, never runtime.

    No URL/env loader, Web endpoint, first-user provisioning or implicit commit.
    Production activation needs a separately approved operator procedure.
    """
    if not policy.synthetic:
        raise ResearchCostUnavailable()
    session.execute(
        text(
            "SELECT gmi.configure_research_cost(CAST(:policy AS jsonb),:limit,"
            ":concurrent,:enabled,:owner,:owner_limit,:owner_concurrent,:eligible)"
        ),
        {
            "policy": json.dumps(policy.model_dump(mode="json")),
            "limit": limit,
            "concurrent": concurrent,
            "enabled": enabled,
            "owner": owner,
            "owner_limit": owner_limit,
            "owner_concurrent": owner_concurrent,
            "eligible": eligible,
        },
    )
