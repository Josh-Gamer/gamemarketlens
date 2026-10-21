"""Short restricted queue-worker transactions, independent of HTTP sessions.

A private claim leaves this store only after its transaction commits. This store
never dispatches a provider or retries an uncertain commit; recovery owns it.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.exc import SQLAlchemyError

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.product_job_commands import canonical_json
from game_market_intel.product_jobs import ProductJobLease, PublicProductJob
from game_market_intel.services.product_job_claim import (
    ProductJobClaim,
    ProductJobVerification,
)
from game_market_intel.storage.persistence_errors import PersistenceValidationError
from game_market_intel.storage.postgresql.error_translation import (
    translate_postgresql_error,
)
from game_market_intel.storage.postgresql.model_capacity_catalog import (
    admit_product_job_catalog,
)


class PostgresqlProductJobWorkerStore:
    def __init__(
        self,
        engine: Engine,
        *,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        on_change: Callable[[], None] | None = None,
    ) -> None:
        self._engine, self._clock = engine, clock
        self._on_change = on_change

    def __repr__(self) -> str:
        return "PostgresqlProductJobWorkerStore()"

    @contextmanager
    def _transaction(self) -> Iterator[Connection]:
        try:
            with self._engine.begin() as connection:
                connection.execute(text("SET LOCAL lock_timeout='250ms'"))
                connection.execute(text("SET LOCAL statement_timeout='2s'"))
                admit_product_job_catalog(connection)
                yield connection
        except SQLAlchemyError as error:
            raise translate_postgresql_error(error) from None
        except (ValueError, TypeError):
            raise PersistenceValidationError() from None

    @staticmethod
    def _now(connection: Connection) -> datetime:
        now = connection.scalar(text("SELECT clock_timestamp()"))
        if type(now) is not datetime:
            raise PersistenceValidationError()
        require_utc(now)
        return now

    def claim(self, worker: UUID) -> ProductJobClaim | ProductJobVerification | None:
        """Claim one task, with a fresh worker identity for this acquisition.

        A malformed receipt rolls back. A commit failure returns no authority,
        even when its server outcome cannot be established. The scheduler must
        not reuse a worker UUID to assume it owns an uncertain earlier claim.
        """
        if type(worker) is not UUID or not worker.int:
            raise PersistenceValidationError()
        with self._transaction() as connection:
            value = connection.scalar(
                text("SELECT gmi.claim_product_job(:worker)"), {"worker": worker}
            )
            claim = (
                None
                if value is None
                else ProductJobVerification.decode(value, now=self._now(connection))
                if type(value) is dict and value.get("verification_required") is True
                else ProductJobClaim.decode(
                    value, worker=worker, now=self._now(connection)
                )
            )
        if isinstance(claim, ProductJobClaim):
            claim.lease.require_current(claim.context, worker, self._clock())
        elif (
            claim is not None
            and claim.authorization.admission_deadline <= self._clock()
        ):
            raise PersistenceValidationError()
        return claim

    def resume_verified(
        self, candidate: ProductJobVerification
    ) -> PublicProductJob | None:
        """Compare the paused revision and same-session proof; never rebind it."""
        if type(candidate) is not ProductJobVerification:
            raise PersistenceValidationError()
        proof = candidate.authorization
        if proof.admission_deadline <= self._clock():
            raise PersistenceValidationError()
        with self._transaction() as connection:
            connection.execute(
                text(
                    "SELECT set_config('app.current_user_id',:owner,true),"
                    "set_config('app.password_session_id',:session,true),"
                    "set_config('app.password_credential_digest',:digest,true),"
                    "set_config('app.password_policy_version',:policy,true),"
                    "set_config('app.password_deadline',:deadline,true)"
                ),
                dict(
                    owner=str(proof.owner),
                    session=str(proof.session),
                    digest=proof.credential_digest.hex(),
                    policy=proof.policy_version,
                    deadline=proof.deadline.isoformat(),
                ),
            )
            value = connection.scalar(
                text(
                    "SELECT gmi.resume_verified_product_job(:owner,:request,:revision)"
                ),
                dict(
                    owner=proof.owner,
                    request=candidate.request_id,
                    revision=candidate.revision,
                ),
            )
            result = (
                None
                if value is None
                else PublicProductJob.model_validate_json(canonical_json(value))
            )
            if result is not None and (
                result.request_id != candidate.request_id
                or result.revision != candidate.revision + 1
                or result.state not in {"queued", "recovering", "expired"}
            ):
                raise PersistenceValidationError()
        return result

    def renew(self, claim: ProductJobClaim) -> ProductJobLease | None:
        """Null means no current lease; it never means the remote call stopped."""
        if type(claim) is not ProductJobClaim:
            raise PersistenceValidationError()
        lease = claim.lease
        with self._transaction() as connection:
            value = connection.scalar(
                text("SELECT gmi.renew_product_job(:owner,:request,:worker,:fence)"),
                {
                    "owner": lease.owner_user_id,
                    "request": lease.request_id,
                    "worker": lease.worker_id,
                    "fence": lease.fence,
                },
            )
            renewed = (
                None
                if value is None
                else claim.renewal(value, now=self._now(connection))
            )
        if renewed is not None:
            renewed.require_current(claim.context, lease.worker_id, self._clock())
        return renewed

    def reject_unstarted(
        self,
        claim: ProductJobClaim,
        reason: Literal["plan_changed", "input_unavailable", "permission", "failed"],
    ) -> PublicProductJob | None:
        """End proven-unused work; never settle an uncertain start or dispatch.

        Stored authentication expiry yields awaiting_auth instead of a claimed
        execution failure. Null means the captured claim no longer owns this
        transition, including when a start actually committed.
        """
        if type(claim) is not ProductJobClaim or reason not in {
            "plan_changed",
            "input_unavailable",
            "permission",
            "failed",
        }:
            raise PersistenceValidationError()
        lease = claim.lease
        with self._transaction() as connection:
            value = connection.scalar(
                text(
                    "SELECT gmi.reject_unstarted_product_job("
                    ":owner,:request,:worker,:fence,:reason)"
                ),
                {
                    "owner": lease.owner_user_id,
                    "request": lease.request_id,
                    "worker": lease.worker_id,
                    "fence": lease.fence,
                    "reason": reason,
                },
            )
            result = (
                None
                if value is None
                else PublicProductJob.model_validate_json(canonical_json(value))
            )
            if result is not None and (
                result.request_id != lease.request_id
                or result.kind != claim.stored.command.kind
                or result.state not in {"failed", "expired", "awaiting_auth"}
                or result.execution_started_at is not None
                or result.report_id is not None
                or result.cancellation_requested_at is not None
            ):
                raise PersistenceValidationError()
        return result

    def reconcile(self) -> int:
        """Run one configured bounded recovery batch without dispatching work."""
        with self._transaction() as connection:
            value = connection.scalar(text("SELECT gmi.reconcile_product_jobs()"))
            if type(value) is not int or not 0 <= value <= 100:
                raise PersistenceValidationError()
        if value and self._on_change is not None:
            self._on_change()
        return value
