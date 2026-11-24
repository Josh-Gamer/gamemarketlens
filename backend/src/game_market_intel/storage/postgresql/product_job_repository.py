"""Owner-scoped durable task commands in the existing authenticated transaction.

No method commits or dispatches work. The service must commit acceptance before
returning 202. Polling reads do not renew authentication or repair task state.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import Field, TypeAdapter
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import TextClause

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.product_job_claim import ProductJobClaim
from game_market_intel.product_job_commands import (
    StoredProductCommand,
    StrategyJobCommand,
    TranslationJobCommand,
    canonical_json,
)
from game_market_intel.product_job_execution import current_product_job_execution
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.product_jobs import (
    ProductJobAccepted,
    ProductJobPhase,
    ProductJobRejected,
    ProductJobStarted,
    ProductJobStartRefused,
    PublicProductJob,
)
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.root_response_replay import (
    recoverable_root_stages,
)
from game_market_intel.storage.persistence_errors import (
    PersistenceConflictError,
    PersistenceValidationError,
)
from game_market_intel.storage.postgresql.daily_product_admission import (
    admit_product_transaction,
)
from game_market_intel.storage.postgresql.error_translation import (
    translate_postgresql_error,
)
from game_market_intel.storage.postgresql.model_capacity_catalog import (
    PRODUCT_JOB_CONTRACTS,
)
from game_market_intel.storage.postgresql.password_authorization import (
    require_transaction_authorization,
)
from game_market_intel.storage.postgresql.product_phase_snapshot import (
    ProductPhaseSnapshot,
    capture_phase,
)

_READ = text("SELECT gmi.read_product_job(:owner,:request)")
_REPLAY_REQUEST = text("SELECT gmi.replay_product_job(:owner,:request,:hash)")
_PREFLIGHT = text("SELECT gmi.preflight_product_job(:owner,:request,:hash)")
_CHECKPOINT = text("SELECT gmi.checkpoint_product_job(:owner,:request,:phase,:report)")
_CANCEL = text("SELECT gmi.cancel_product_job(:owner,:request)")
_REAUTHORIZE = text("SELECT gmi.reauthorize_product_job(:owner,:request)")
_LIST = text("SELECT gmi.list_product_jobs(:owner,:limit,:before,:request)")
_ADMIT = text("SELECT gmi.admit_product_job(:owner,:request,:hash,:command,:quote)")
_ADMISSION: TypeAdapter[ProductJobAccepted | ProductJobRejected] = TypeAdapter(
    Annotated[ProductJobAccepted | ProductJobRejected, Field(discriminator="accepted")]
)
_START = text(
    "SELECT gmi.start_product_job(:owner,:request,:worker,:fence,:started,:plan)"
)
_RESUME = text("SELECT gmi.resume_product_job(:owner,:request,:worker,:fence)")
_START_RECEIPT: TypeAdapter[ProductJobStarted | ProductJobStartRefused] = TypeAdapter(
    Annotated[
        ProductJobStarted | ProductJobStartRefused, Field(discriminator="started")
    ]
)


def _request(value: UUID) -> None:
    if type(value) is not UUID or not value.int:
        raise PersistenceValidationError()


def _public(value: object) -> PublicProductJob:
    try:
        return PublicProductJob.model_validate_json(canonical_json(value))
    except (TypeError, ValueError, RecursionError):
        raise PersistenceValidationError() from None


def _admission(value: object) -> ProductJobAccepted | ProductJobRejected:
    if type(value) is not dict or type(value.get("accepted")) is not bool:
        raise PersistenceValidationError()
    try:
        return _ADMISSION.validate_json(canonical_json(value))
    except (TypeError, ValueError, RecursionError):
        raise PersistenceValidationError() from None


class PostgresqlProductJobRepository:
    def __init__(
        self, session: Session, owner_user_id: UUID, assert_active: Callable[[], None]
    ) -> None:
        _request(owner_user_id)
        self._session = session
        self._owner = owner_user_id
        self._assert_active = assert_active

    def __repr__(self) -> str:
        return "PostgresqlProductJobRepository()"

    def start(
        self,
        claim: ProductJobClaim,
        *,
        started_at: datetime,
        plan: AutomaticResearchPlan | None,
    ) -> ProductJobStarted | ProductJobStartRefused:
        """Convert a pending hold exactly once, without dispatching any stage."""
        context = claim.context
        execution = current_product_job_execution(self._owner)
        if (
            context.owner_user_id != self._owner
            or execution is None
            or execution.product != context
            or execution.worker_id != claim.lease.worker_id
            or execution.fence != claim.lease.fence
            or execution.authorization != claim.authorization
            or (plan is None) != (claim.quote.kind != "report")
        ):
            raise PersistenceValidationError()
        claim.lease.require_current(context, claim.lease.worker_id, started_at)
        claim.quote.require_command(claim.stored, started_at)
        if plan is not None:
            if plan.created_at != started_at:
                raise PersistenceValidationError()
            claim.quote.require_same_plan(ProductJobQuote.automatic(plan))
        with self._transaction():
            raw = self._session.scalar(
                _START,
                {
                    "owner": self._owner,
                    "request": context.attempt_id,
                    "worker": claim.lease.worker_id,
                    "fence": claim.lease.fence,
                    "started": started_at,
                    "plan": canonical_json(plan.model_dump(mode="json"))
                    if plan is not None
                    else None,
                },
            )
            try:
                if type(raw) is not dict or type(raw.get("started")) is not bool:
                    raise ValueError
                result = _START_RECEIPT.validate_json(canonical_json(raw))
            except (TypeError, ValueError, RecursionError):
                raise PersistenceValidationError() from None
            if (
                result.job.request_id != context.attempt_id
                or result.job.kind != claim.quote.kind
            ):
                raise PersistenceConflictError()
            if isinstance(result, ProductJobStarted):
                attempt = result.attempt
                command = claim.stored.command
                expected_original = (
                    (command.report_id, command.original_sha256)
                    if isinstance(command, TranslationJobCommand)
                    else (
                        command.request.selections[0].report_id,
                        command.request.selections[0].original_sha256,
                    )
                    if isinstance(command, StrategyJobCommand)
                    else None
                )
                if expected_original is not None and (
                    attempt.original is None
                    or (attempt.original.report_id, attempt.original.content_sha256)
                    != expected_original
                    or attempt.original.bound_at != attempt.created_at
                ):
                    raise PersistenceConflictError()
                if (
                    attempt.owner_user_id != self._owner
                    or attempt.request_sha256 != context.request_sha256
                    or (
                        not result.replayed
                        and (
                            attempt.created_at != started_at
                            or (
                                expected_original is None
                                and attempt.original is not None
                            )
                            or attempt.stages != claim.quote.stages
                            or attempt.execution_budget
                            != (plan.budget if plan else claim.quote.collection_budget)
                        )
                    )
                ):
                    raise PersistenceConflictError()
            return result

    def resume(self, claim: ProductJobClaim) -> ProductJobStarted:
        """Read a proven saved checkpoint under a newly claimed execution fence."""
        context = claim.context
        execution = current_product_job_execution(self._owner)
        if (
            context.owner_user_id != self._owner
            or execution is None
            or execution.product != context
            or execution.worker_id != claim.lease.worker_id
            or execution.fence != claim.lease.fence
            or execution.authorization != claim.authorization
        ):
            raise PersistenceValidationError()
        with self._transaction():
            raw = self._session.scalar(
                _RESUME,
                {
                    "owner": self._owner,
                    "request": context.attempt_id,
                    "worker": claim.lease.worker_id,
                    "fence": claim.lease.fence,
                },
            )
            try:
                result = ProductJobStarted.model_validate_json(canonical_json(raw))
            except (TypeError, ValueError, RecursionError):
                raise PersistenceValidationError() from None
            if (
                not result.replayed
                or result.job.request_id != context.attempt_id
                or result.job.kind != claim.stored.command.kind
                or result.attempt.owner_user_id != self._owner
                or result.attempt.request_sha256 != context.request_sha256
                or (
                    result.attempt.original is None
                    and (
                        result.attempt.execution_budget is None
                        or (
                            claim.quote.version,
                            result.attempt.execution_budget.version,
                        )
                        not in {
                            ("product-job-quote-v3", "automatic-product-v5"),
                            ("product-job-quote-v4", "automatic-product-v6"),
                        }
                        or result.attempt.closed_at is not None
                        or result.attempt.result is not None
                        or (
                            any(s.state != "planned" for s in result.attempt.stages)
                            and recoverable_root_stages(result.attempt, claim.stored)
                            is None
                        )
                    )
                )
            ):
                raise PersistenceConflictError()
            return result

    @contextmanager
    def _transaction(self) -> Iterator[None]:
        self._assert_active()
        try:
            with self._session.begin_nested():
                if (
                    admit_product_transaction(self._session)
                    not in PRODUCT_JOB_CONTRACTS
                ):
                    raise PersistenceValidationError()
                require_transaction_authorization(self._session, self._owner)
                yield
        except SQLAlchemyError as error:
            raise translate_postgresql_error(error) from None

    def _owned_command(
        self, statement: TextClause, request_id: UUID
    ) -> PublicProductJob | None:
        _request(request_id)
        with self._transaction():
            raw = self._session.scalar(
                statement, {"owner": self._owner, "request": request_id}
            )
            if raw is None:
                return None
            job = _public(raw)
            if job.request_id != request_id:
                raise PersistenceConflictError()
            return job

    def capture_phase(self, context: ProductExecutionContext) -> ProductPhaseSnapshot:
        """Batch custody reads while retaining the caller's execution lock."""
        if context.owner_user_id != self._owner:
            raise PersistenceValidationError()
        with self._transaction():
            return capture_phase(self._session, context)

    def execution_phase(self, context: ProductExecutionContext, command: str) -> bytes:
        """Fixed commands; SQL retains authority over clocks and saved proof."""
        from game_market_intel.storage.postgresql.product_phase_commands import (
            execution_phase,
        )

        if context.owner_user_id != self._owner:
            raise PersistenceValidationError()
        with self._transaction():
            return execution_phase(self._session, context, command)

    def checkpoint(
        self,
        context: ProductExecutionContext,
        phase: ProductJobPhase,
        report_id: str | None = None,
    ) -> PublicProductJob:
        """Record an observed stage under the current database execution fence."""
        execution = current_product_job_execution(self._owner)
        if (
            context.owner_user_id != self._owner
            or execution is None
            or execution.product != context
        ):
            raise PersistenceValidationError()
        with self._transaction():
            job = _public(
                self._session.scalar(
                    _CHECKPOINT,
                    {
                        "owner": self._owner,
                        "request": context.attempt_id,
                        "phase": phase,
                        "report": report_id,
                    },
                )
            )
            if (
                job.request_id != context.attempt_id
                or job.state != "processing"
                or job.phase != phase
                or job.cancellation_requested_at is not None
                or (report_id is not None and job.report_id != report_id)
            ):
                raise PersistenceConflictError()
            return job

    def read(self, request_id: UUID) -> PublicProductJob | None:
        return self._owned_command(_READ, request_id)

    def cancel(self, request_id: UUID) -> PublicProductJob | None:
        """Record a request; recovering never promises remote cancellation."""
        return self._owned_command(_CANCEL, request_id)

    def reauthorize(self, request_id: UUID) -> PublicProductJob | None:
        """Rebind current authentication without changing the task's clocks."""
        return self._owned_command(_REAUTHORIZE, request_id)

    def list(
        self,
        *,
        limit: int = 20,
        before: tuple[datetime, UUID] | None = None,
    ) -> tuple[PublicProductJob, ...]:
        if type(limit) is not int or not 1 <= limit <= 50:
            raise PersistenceValidationError()
        if before is not None:
            require_utc(before[0])
            _request(before[1])
        with self._transaction():
            raw = self._session.scalar(
                _LIST,
                {
                    "owner": self._owner,
                    "limit": limit,
                    "before": before[0] if before else None,
                    "request": before[1] if before else None,
                },
            )
            if type(raw) is not list or len(raw) > limit:
                raise PersistenceValidationError()
            jobs = tuple(_public(value) for value in raw)
            keys = tuple((job.accepted_at, job.request_id) for job in jobs)
            if (
                len(set(job.request_id for job in jobs)) != len(jobs)
                or keys != tuple(sorted(keys, reverse=True))
                or (before is not None and any(key >= before for key in keys))
            ):
                raise PersistenceValidationError()
            return jobs

    def preflight(
        self, context: ProductExecutionContext
    ) -> ProductJobAccepted | ProductJobRejected | None:
        """Replay or refuse unavailable capacity; None never grants admission."""
        if context.owner_user_id != self._owner:
            raise PersistenceValidationError()
        _request(context.attempt_id)
        with self._transaction():
            raw = self._session.scalar(
                _PREFLIGHT,
                {
                    "owner": self._owner,
                    "request": context.attempt_id,
                    "hash": context.request_sha256,
                },
            )
            if raw is None:
                return None
            result = _admission(raw)
            if isinstance(result, ProductJobAccepted) and (
                not result.replayed or result.job.request_id != context.attempt_id
            ):
                raise PersistenceConflictError()
            return result

    def replay_request(
        self, context: ProductExecutionContext
    ) -> ProductJobAccepted | None:
        """Return an exact original HTTP request before consuming one-shot input."""
        if context.owner_user_id != self._owner:
            raise PersistenceValidationError()
        _request(context.attempt_id)
        with self._transaction():
            raw = self._session.scalar(
                _REPLAY_REQUEST,
                {
                    "owner": self._owner,
                    "request": context.attempt_id,
                    "hash": context.request_sha256,
                },
            )
            if raw is None:
                return None
            result = _admission(raw)
            if (
                not isinstance(result, ProductJobAccepted)
                or not result.replayed
                or result.job.request_id != context.attempt_id
            ):
                raise PersistenceConflictError()
            return result

    def replay(
        self,
        context: ProductExecutionContext,
        stored: StoredProductCommand,
    ) -> ProductJobAccepted:
        """Read an existing exact request without a fresh quote or permission.

        SQL compares the immutable command hash before reading its saved status.
        The empty quote can never authorize new acceptance: fresh tasks fail the
        ordinary quote validator. The caller first checks that the task exists.
        """
        if context.owner_user_id != self._owner:
            raise PersistenceValidationError()
        with self._transaction():
            result = _admission(
                self._session.scalar(
                    _ADMIT,
                    {
                        "owner": self._owner,
                        "request": context.attempt_id,
                        "hash": context.request_sha256,
                        "command": stored.encoded(),
                        "quote": b"{}",
                    },
                )
            )
            if (
                not isinstance(result, ProductJobAccepted)
                or not result.replayed
                or result.job.request_id != context.attempt_id
                or result.job.kind != stored.command.kind
            ):
                raise PersistenceConflictError()
            return result

    def admit(
        self,
        context: ProductExecutionContext,
        stored: StoredProductCommand,
        quote: ProductJobQuote,
    ) -> ProductJobAccepted | ProductJobRejected:
        """Store validated inputs; SQL checks current policy for new tasks.

        Replays keep their original quote and deadline. This method deliberately
        does not reissue a plan or require an old identity to become current just
        to read an already accepted task. Changed payloads still conflict in SQL.
        """
        if (
            context.owner_user_id != self._owner
            or quote.owner_user_id != self._owner
            or quote.request_id != context.attempt_id
            or quote.request_sha256 != context.request_sha256
            or quote.kind != stored.command.kind
        ):
            raise PersistenceValidationError()
        with self._transaction():
            raw = self._session.scalar(
                _ADMIT,
                {
                    "owner": self._owner,
                    "request": context.attempt_id,
                    "hash": context.request_sha256,
                    "command": stored.encoded(),
                    "quote": canonical_json(quote.model_dump(mode="json")),
                },
            )
            result = _admission(raw)
            if isinstance(result, ProductJobAccepted):
                if (
                    result.job.request_id != context.attempt_id
                    or result.job.kind != stored.command.kind
                    or (
                        not result.replayed
                        and (
                            result.job.state != "queued"
                            or result.job.revision != 1
                            or result.job.execution_started_at is not None
                            or result.job.report_id is not None
                        )
                    )
                ):
                    raise PersistenceConflictError()
            return result
