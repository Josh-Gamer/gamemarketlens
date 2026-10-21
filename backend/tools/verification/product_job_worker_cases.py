"""Real restricted UoW and owned-thread bindings, without provider dispatch."""

import asyncio
import time
from concurrent.futures import ThreadPoolExecutor
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.orm import Session, sessionmaker

from game_market_intel.api.bff_http_common import await_worker
from game_market_intel.authentication.business_session import (
    authorization_scope,
    current_authorization,
)
from game_market_intel.product_job_execution import (
    current_product_job_execution,
    product_job_execution_scope,
)
from game_market_intel.services.owned_product_job import OwnedProductJobService
from game_market_intel.services.product_job_claim import ProductJobClaim
from game_market_intel.storage.postgresql.owner_context import (
    set_transaction_local_owner_context,
)
from game_market_intel.storage.postgresql.password_authorization import (
    bind_transaction_authorization,
)
from game_market_intel.storage.postgresql.session_families import (
    AuthenticatedPostgresqlSessionFactory,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.product_job_claim_cases import CANCEL, RENEW
from tools.verification.product_job_execution_cases import GATE, denied

FENCE = (
    "SELECT NULLIF(current_setting('app.product_job_worker',true),''),"
    "NULLIF(current_setting('app.product_job_fence',true),'')"
)


def verify(resources, proof, start, receipt):
    admin, runtime, *_ = resources
    before = snapshot_data(admin)
    with runtime.authenticated_engine.connect() as c:
        now = c.scalar(text("SELECT clock_timestamp()"))
    claim = ProductJobClaim.decode(receipt, worker=UUID(start["worker"]), now=now)
    assert claim.authorization == proof
    assert claim.authorization.admission_deadline <= proof.deadline
    factory = AuthenticatedPostgresqlSessionFactory(
        sessionmaker(runtime.authenticated_engine, expire_on_commit=False)
    )
    args = start | dict(hash=claim.context.request_sha256, operation=uuid4(), bind=True)

    def protected():
        with PostgresqlAuthenticatedPersistenceUnitOfWork(
            factory, owner_user_id=proof.owner
        ) as uow:
            # Raw protected function calls keep the unfrozen successor catalog
            # out of this test; no catalog admission is bypassed in runtime code.
            s = uow._session
            assert s is not None
            assert tuple(s.execute(text(FENCE)).one()) == (
                str(claim.lease.worker_id),
                str(claim.lease.fence),
            )
            assert s.scalar(text(GATE), args)
            uow.rollback()
        return current_product_job_execution(proof.owner)

    async def owned():
        with product_job_execution_scope(
            claim.lease, claim.authorization, now=now
        ) as job:
            assert await await_worker(protected) == job
        assert current_product_job_execution(proof.owner) is None
        assert current_authorization() is None

    asyncio.run(owned())
    assert snapshot_data(admin) == before

    with (
        authorization_scope(proof),
        PostgresqlAuthenticatedPersistenceUnitOfWork(
            factory, owner_user_id=proof.owner
        ) as uow,
    ):
        assert uow._session is not None
        assert tuple(uow._session.execute(text(FENCE)).one()) == (None, None)
        denied(uow._session, GATE, args)
        uow.rollback()

    with (
        product_job_execution_scope(
            claim.lease.model_copy(update=dict(fence=claim.lease.fence + 1)),
            claim.authorization,
            now=now,
        ),
        PostgresqlAuthenticatedPersistenceUnitOfWork(
            factory, owner_user_id=proof.owner
        ) as uow,
    ):
        assert uow._session is not None
        denied(uow._session, GATE, args)
        uow.rollback()

    # Real cancel within a rollback-only transaction. The old captured context
    # stays unchanged and must be rejected by stored state, not a local timer.
    with admin.connect() as c:
        c.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
        with product_job_execution_scope(claim.lease, claim.authorization, now=now):
            with Session(bind=c) as s:
                set_transaction_local_owner_context(s, proof.owner)
                bind_transaction_authorization(s, proof.owner)
                assert s.scalar(text(GATE), args)
                cancelled = s.scalar(text(CANCEL), args)
                assert cancelled["state"] == "recovering"
                bind_transaction_authorization(s, proof.owner)
                denied(s, GATE, args)
        c.rollback()
    assert snapshot_data(admin) == before
    return [
        "private claim decodes exact stored input/quote and current session deadlines",
        "owned async worker propagates its lease through the real authenticated UoW",
        "later plain transactions clear worker context and cannot dispatch that job",
        "changed fence and cancelled captured worker are refused by the database",
        "worker-binding checks preserve all usage, fee, report and session rows",
    ]


def checkpoint_isolation(resources, claim, factory, now):
    """A waiting real checkpoint must not transfer cost contention to renewal."""
    admin, runtime, *_ = resources
    before = snapshot_data(admin)
    service = OwnedProductJobService(
        lambda owner: PostgresqlAuthenticatedPersistenceUnitOfWork(
            factory, owner_user_id=owner
        )
    )

    def checkpoint():
        with product_job_execution_scope(claim.lease, claim.authorization, now=now):
            return service.checkpoint(claim.context, "preparation")

    with (
        admin.connect() as blocker,
        admin.connect().execution_options(isolation_level="AUTOCOMMIT") as observer,
        ThreadPoolExecutor(max_workers=1) as pool,
    ):
        blocker.exec_driver_sql("SELECT pg_advisory_xact_lock(18413,14)")
        blocker_pid = blocker.scalar(text("SELECT pg_backend_pid()"))
        pending = pool.submit(checkpoint)
        try:
            deadline = time.monotonic() + 2
            waiting = None
            while time.monotonic() < deadline and not pending.done():
                waiting = (
                    observer.execute(
                        text(
                            "SELECT pid,left(split_part(query,chr(40),1),100) command "
                            "FROM pg_stat_activity WHERE datname=current_database() "
                            "AND :blocker=ANY(pg_blocking_pids(pid))"
                        ),
                        dict(blocker=blocker_pid),
                    )
                    .mappings()
                    .one_or_none()
                )
                if waiting is not None:
                    break
                time.sleep(0.01)
            assert waiting is not None, "Checkpoint did not reach the held cost mutex."
            assert waiting["command"] == "SELECT gmi.lock_daily_product_execution"
            # Original renewal timeout, not a relaxed or retried heartbeat.
            with runtime.authenticated_engine.begin() as c:
                c.exec_driver_sql("SET LOCAL lock_timeout='250ms'")
                c.exec_driver_sql("SET LOCAL statement_timeout='2s'")
                renewed = c.scalar(
                    text(RENEW),
                    dict(
                        owner=claim.context.owner_user_id,
                        request=claim.context.attempt_id,
                        worker=claim.lease.worker_id,
                        fence=claim.lease.fence,
                    ),
                )
                assert renewed is not None
                assert renewed["fence"] == claim.lease.fence
                assert renewed["worker_id"] == str(claim.lease.worker_id)
        finally:
            blocker.rollback()
        result = pending.result(timeout=5)
        assert result.request_id == claim.context.attempt_id
        assert result.state == "processing" and result.phase == "preparation"
    after = snapshot_data(admin)
    assert all(after[k] == value for k, value in before.items() if k != "product_jobs")
