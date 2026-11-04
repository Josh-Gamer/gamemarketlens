"""Observe exact lease receipts and inject one bounded owner-row conflict."""

from contextlib import contextmanager
from datetime import UTC, datetime
from unittest.mock import patch

from sqlalchemy import text

from game_market_intel.storage.postgresql.product_job_worker import (
    PostgresqlProductJobWorkerStore,
)
from tools.verification.commercial_product_pipeline import save


@contextmanager
def observe_renewals(admin, output, *, inject=False, minimum_fence=1):
    assert type(minimum_fence) is int and minimum_fence >= 1
    original_renew = PostgresqlProductJobWorkerStore.renew
    rows, blocked = [], []
    injected = False

    def renew(store, claim):
        nonlocal injected
        forced = inject and not injected and claim.lease.fence >= minimum_fence
        injected = injected or forced
        fields = dict(
            request_id=str(claim.lease.request_id),
            worker_id=str(claim.lease.worker_id),
            fence=claim.lease.fence,
            initial_expires_at=claim.lease.expires_at.isoformat(),
            forced=forced,
        )

        @contextmanager
        def hold_owner():
            if not forced:
                yield
                return
            with admin.connect() as blocker:
                blocker.exec_driver_sql("SET LOCAL lock_timeout='2s'")
                blocker.exec_driver_sql("SET LOCAL statement_timeout='2s'")
                pid = blocker.scalar(text("SELECT pg_backend_pid()"))
                blocker.execute(
                    text(
                        "SELECT user_id FROM gmi.users WHERE user_id=:owner FOR UPDATE"
                    ),
                    dict(owner=claim.lease.owner_user_id),
                )
                observation = dict(pid=pid, acquired_at=datetime.now(UTC).isoformat())
                blocked.append(observation)
                try:
                    # The real renewal uses a different connection and the
                    # unchanged 250ms guard. Release as soon as that call returns;
                    # do not prolong blocking while waiting for a sampled trace.
                    yield
                finally:
                    blocker.rollback()
                    observation["released_at"] = datetime.now(UTC).isoformat()

        with hold_owner():
            rows.append(dict(event="begin", at=datetime.now(UTC).isoformat(), **fields))
            try:
                result = original_renew(store, claim)
            except Exception as error:
                rows.append(
                    dict(
                        event="unavailable",
                        at=datetime.now(UTC).isoformat(),
                        category=type(error).__name__,
                        **fields,
                    )
                )
                raise
            else:
                rows.append(
                    dict(
                        event="returned",
                        at=datetime.now(UTC).isoformat(),
                        accepted=result is not None,
                        expires_at=result.expires_at.isoformat() if result else None,
                        **fields,
                    )
                )
                return result

    try:
        with patch.object(PostgresqlProductJobWorkerStore, "renew", renew):
            yield rows
    finally:
        save(output, "renewal-receipts.json", rows)
        save(output, "forced-renewal-blockers.json", blocked)
