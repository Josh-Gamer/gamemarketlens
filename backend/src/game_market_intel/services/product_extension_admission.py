"""Admit a saved-report extension without holding locks during validation."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Literal
from uuid import UUID

from game_market_intel.daily_product_usage import ProductAttempt, StageCharge
from game_market_intel.research_reports.competition_product_authority import (
    CompetitionProductAuthority,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.strategy_plan import StrategyPlan
from game_market_intel.services.owned_product_request import (
    ProductStart,
    select_competition_authority,
)
from game_market_intel.storage.persistence_errors import (
    PersistenceConflictError,
    PersistenceValidationError,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from game_market_intel.storage.report_history_snapshot import (
    StoredAutomaticReportSnapshot,
)

type ExtensionKind = Literal["translation", "strategy"]


@dataclass(frozen=True, slots=True, repr=False)
class PreparedExtensionPlan:
    stages: tuple[StageCharge, ...]
    strategy_plan: StrategyPlan | None
    competition_authority: CompetitionProductAuthority | None


def prepare_extension_plan(
    uow: PostgresqlAuthenticatedPersistenceUnitOfWork,
    context: ProductExecutionContext,
    kind: ExtensionKind,
    *,
    now: datetime,
    competition_enabled: bool = False,
) -> PreparedExtensionPlan:
    """Read current extension authority without reserving or dispatching work.

    Call under the existing execution/owner lock after detached original
    validation. Synchronous admission and durable-job start share these rules.
    """
    if (
        type(competition_enabled) is not bool
        or kind not in {"translation", "strategy"}
        or uow.owner_user_id != context.owner_user_id
    ):
        raise PersistenceValidationError()
    plan = None
    stages: tuple[StageCharge, ...]
    if kind == "translation":
        policy = uow.report_translation.policy()
        policy.check_execution()
        stages = (
            StageCharge(
                stage="language",
                state="planned",
                reserved_units=policy.reserve("translation"),
                cost_policy=policy,
            ),
        )
    else:
        plan = uow.strategy.plan()
        if plan is None:
            raise PersistenceConflictError()
        plan.require_current(context.owner_user_id, now)
        stages = (
            StageCharge(
                stage="strategic_synthesis",
                state="planned",
                reserved_units=plan.cost.reserve("extraction"),
                cost_policy=plan.cost,
            ),
            StageCharge(
                stage="strategic_review",
                state="planned",
                reserved_units=plan.cost.reserve("synthesis"),
                cost_policy=plan.cost,
            ),
        )
    authority = (
        select_competition_authority(
            uow, enabled=competition_enabled, now=now, kind="strategy", model_plan=plan
        )
        if kind == "strategy"
        else None
    )
    return PreparedExtensionPlan(stages, plan, authority)


def _replay(
    attempt: ProductAttempt,
    context: ProductExecutionContext,
    report_id: str,
    kind: ExtensionKind,
) -> ProductStart:
    if (
        attempt.request_sha256 != context.request_sha256
        or attempt.kind != kind
        or attempt.original is None
        or attempt.original.report_id != report_id
    ):
        raise PersistenceConflictError()
    return ProductStart(attempt, True, None)


def begin_extension(
    factory: Callable[[UUID], PostgresqlAuthenticatedPersistenceUnitOfWork],
    clock: Callable[[], datetime],
    context: ProductExecutionContext,
    report_id: str,
    kind: ExtensionKind,
    *,
    competition_enabled: bool = False,
) -> ProductStart:
    if type(competition_enabled) is not bool or kind not in {"translation", "strategy"}:
        raise PersistenceValidationError()
    with factory(context.owner_user_id) as uow:
        if uow.owner_user_id != context.owner_user_id:
            raise PersistenceValidationError()
        prior = uow.daily_products.read(context.attempt_id)
        if prior is not None:
            uow.rollback()
            return _replay(prior, context, report_id, kind)
        snapshot = uow.automatic_reports.read_active_snapshot(report_id)
        if type(snapshot) is not StoredAutomaticReportSnapshot:
            raise PersistenceValidationError()
        uow.rollback()
    detail = snapshot.validate()
    if (
        detail.report.owner_user_id != context.owner_user_id
        or detail.report.report_id != report_id
    ):
        raise PersistenceValidationError()
    with factory(context.owner_user_id) as uow:
        if uow.owner_user_id != context.owner_user_id:
            raise PersistenceValidationError()
        uow.daily_products.lock_execution()
        # The same request may have arrived while the snapshot was validating.
        prior = uow.daily_products.read(context.attempt_id)
        if prior is not None:
            uow.rollback()
            return _replay(prior, context, report_id, kind)
        fresh = uow.automatic_reports.read_active_snapshot(report_id)
        if not snapshot.unchanged(fresh):
            raise PersistenceConflictError()
        prepared = prepare_extension_plan(
            uow, context, kind, now=clock(), competition_enabled=competition_enabled
        )
        plan, stages, authority = (
            prepared.strategy_plan,
            prepared.stages,
            prepared.competition_authority,
        )
        reserved = uow.daily_products.reserve(
            context.attempt_id,
            context.request_sha256,
            kind,
            stages,
            execution_budget=authority.budget if authority is not None else None,
        )
        if reserved.replayed:
            raise PersistenceConflictError()
        bound = uow.daily_products.bind_original(context, report_id, detail.json_sha256)
        uow.commit()
    return ProductStart(bound, False, plan, authority)
