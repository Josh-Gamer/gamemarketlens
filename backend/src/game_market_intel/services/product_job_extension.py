"""Queue saved-report work using existing validation, locks and stage policies.

Only validated input and its cost quote are retained. Detached report validation
never holds the write lock; a second exact read guards both acceptance and start.
"""

from __future__ import annotations

from collections.abc import Callable
from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from game_market_intel.daily_product_usage import PRODUCT_LEASE
from game_market_intel.product_job_commands import (
    StoredProductCommand,
    StrategyJobCommand,
    TranslationJobCommand,
)
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.product_jobs import (
    ProductJobAccepted,
    ProductJobRejected,
    ProductJobStarted,
    ProductJobStartRefused,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.services.owned_product_request import ProductStart
from game_market_intel.services.product_extension_admission import (
    PreparedExtensionPlan,
    prepare_extension_plan,
)
from game_market_intel.services.product_job_claim import ProductJobClaim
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

type OwnedUnit = Callable[
    [UUID], AbstractContextManager[PostgresqlAuthenticatedPersistenceUnitOfWork]
]
type ExtensionCommand = StrategyJobCommand | TranslationJobCommand


@dataclass(frozen=True, slots=True, repr=False)
class _Original:
    report_id: str
    sha256: str
    snapshot: StoredAutomaticReportSnapshot


def _command(stored: StoredProductCommand) -> ExtensionCommand:
    if not isinstance(stored.command, (StrategyJobCommand, TranslationJobCommand)):
        raise PersistenceValidationError()
    return stored.command


def _originals(
    owned: OwnedUnit,
    context: ProductExecutionContext,
    stored: StoredProductCommand,
    *,
    replay: bool,
) -> tuple[_Original, ...] | ProductJobAccepted:
    command = _command(stored)
    selected = (
        ((command.report_id, command.original_sha256),)
        if isinstance(command, TranslationJobCommand)
        else tuple(
            (row.report_id, row.original_sha256) for row in command.request.selections
        )
    )
    with owned(context.owner_user_id) as uow:
        if replay and uow.product_jobs.read(context.attempt_id) is not None:
            accepted = uow.product_jobs.replay(context, stored)
            uow.rollback()
            return accepted
        rows = tuple(
            _Original(
                report, digest, uow.automatic_reports.read_active_snapshot(report)
            )
            for report, digest in selected
        )
        uow.rollback()
    for row in rows:
        if type(row.snapshot) is not StoredAutomaticReportSnapshot:
            raise PersistenceValidationError()
        detail = row.snapshot.validate()
        if (
            detail.report.owner_user_id != context.owner_user_id
            or detail.report.report_id != row.report_id
            or detail.report.report_family != "joint_game_evidence"
            or detail.json_sha256 != row.sha256
        ):
            raise PersistenceConflictError()
    return rows


def _unchanged(
    uow: PostgresqlAuthenticatedPersistenceUnitOfWork, rows: tuple[_Original, ...]
) -> None:
    for row in rows:
        if not row.snapshot.unchanged(
            uow.automatic_reports.read_active_snapshot(row.report_id)
        ):
            raise PersistenceConflictError()


def _quote(
    context: ProductExecutionContext,
    command: ExtensionCommand,
    prepared: PreparedExtensionPlan,
    now: datetime,
) -> ProductJobQuote:
    authority = prepared.competition_authority
    return ProductJobQuote(
        owner_user_id=context.owner_user_id,
        request_id=context.attempt_id,
        request_sha256=context.request_sha256,
        quoted_at=now,
        kind=command.kind,
        stages=prepared.stages,
        collection_budget=authority.budget if authority else None,
        execution_seconds=(
            authority.budget.lease_seconds(command.kind)
            if authority
            else int(PRODUCT_LEASE.total_seconds())
        ),
    )


def accept_extension(
    owned: OwnedUnit,
    context: ProductExecutionContext,
    stored: StoredProductCommand,
    *,
    competition_enabled: bool,
) -> ProductJobAccepted | ProductJobRejected:
    command = _command(stored)
    rows = _originals(owned, context, stored, replay=True)
    if isinstance(rows, ProductJobAccepted):
        return rows
    with owned(context.owner_user_id) as uow:
        uow.daily_products.lock_execution()
        if uow.product_jobs.read(context.attempt_id) is not None:
            result = uow.product_jobs.replay(context, stored)
            uow.rollback()
            return result
        _unchanged(uow, rows)
        now = uow.daily_products.saved_verification_time()
        prepared = prepare_extension_plan(
            uow, context, command.kind, now=now, competition_enabled=competition_enabled
        )
        quote = _quote(context, command, prepared, now)
        quote.require_command(stored, now)
        accepted = uow.product_jobs.admit(context, stored, quote)
        if isinstance(accepted, ProductJobAccepted) and not accepted.replayed:
            uow.commit()
        else:
            uow.rollback()
    return accepted


def start_extension(
    owned: OwnedUnit,
    claim: ProductJobClaim,
    *,
    competition_enabled: bool,
) -> ProductStart | ProductJobStartRefused:
    command = _command(claim.stored)
    with owned(claim.context.owner_user_id) as uow:
        prior = uow.daily_products.read(claim.context.attempt_id)
        if prior is not None:
            uow.daily_products.lock_execution()
            if prior.created_at >= claim.lease.claimed_at and all(
                stage.state == "planned" for stage in prior.stages
            ):
                # The same lease may confirm its committed, unused start. This
                # produces no execution authority; a newly claimed worker still
                # needs the separate saved-checkpoint recovery checks below.
                confirmed = uow.product_jobs.start(
                    claim,
                    started_at=uow.daily_products.saved_verification_time(),
                    plan=None,
                )
                if (
                    not isinstance(confirmed, ProductJobStarted)
                    or not confirmed.replayed
                    or confirmed.attempt != prior
                ):
                    raise PersistenceConflictError()
                uow.rollback()
                return ProductStart(prior, True, None)
            resumed = uow.product_jobs.resume(claim)
            attempt = resumed.attempt
            selected = (
                (command.report_id, command.original_sha256)
                if isinstance(command, TranslationJobCommand)
                else (
                    command.request.selections[0].report_id,
                    command.request.selections[0].original_sha256,
                )
            )
            source_resume = (
                isinstance(command, StrategyJobCommand)
                and resumed.collection_run_id is not None
                and tuple(s.stage for s in attempt.stages)
                == ("strategic_synthesis", "strategic_review")
                and all(s.state == "planned" for s in attempt.stages)
            )
            if (
                attempt != prior
                or attempt.kind != command.kind
                or attempt.original is None
                or (attempt.original.report_id, attempt.original.content_sha256)
                != selected
                or attempt.original.bound_at != attempt.created_at
                or attempt.execution_budget != claim.quote.collection_budget
                or tuple(
                    (s.stage, s.reserved_units, s.cost_policy) for s in attempt.stages
                )
                != tuple(
                    (s.stage, s.reserved_units, s.cost_policy)
                    for s in claim.quote.stages
                )
                or (
                    not source_resume
                    and (
                        resumed.collection_run_id is not None
                        or any(
                            s.state != "settled"
                            and not (
                                s.stage == "language" and s.state == "native_language"
                            )
                            for s in attempt.stages
                        )
                    )
                )
            ):
                raise PersistenceConflictError()
            if source_resume:
                now = uow.daily_products.saved_verification_time()
                prepared = prepare_extension_plan(
                    uow,
                    claim.context,
                    command.kind,
                    now=now,
                    competition_enabled=competition_enabled,
                )
                if prepared.competition_authority is None:
                    raise PersistenceConflictError()
                claim.quote.require_same_plan(
                    _quote(claim.context, command, prepared, now)
                )
                uow.commit()
                return ProductStart(
                    attempt,
                    False,
                    prepared.strategy_plan,
                    prepared.competition_authority,
                    resumed=True,
                    collection_run_id=resumed.collection_run_id,
                )
            uow.commit()
            # No new plan or paid-stage authority is produced. Canonical saved
            # artifacts are validated by completion, outside this transaction.
            return ProductStart(attempt, False, None, resumed=True)
        uow.rollback()
    rows = _originals(owned, claim.context, claim.stored, replay=False)
    if isinstance(rows, ProductJobAccepted):
        raise PersistenceValidationError()
    with owned(claim.context.owner_user_id) as uow:
        uow.daily_products.lock_execution()
        _unchanged(uow, rows)
        now = uow.daily_products.saved_verification_time()
        prepared = prepare_extension_plan(
            uow,
            claim.context,
            command.kind,
            now=now,
            competition_enabled=competition_enabled,
        )
        claim.quote.require_same_plan(_quote(claim.context, command, prepared, now))
        receipt = uow.product_jobs.start(claim, started_at=now, plan=None)
        if isinstance(receipt, ProductJobStartRefused):
            uow.rollback()
            return receipt
        if receipt.replayed:
            uow.rollback()
            return ProductStart(receipt.attempt, True, None)
        uow.commit()
    return ProductStart(
        receipt.attempt, False, prepared.strategy_plan, prepared.competition_authority
    )
