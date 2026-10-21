"""Worker fencing follows owned thread work without leaking to other requests."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING, cast
from unittest.mock import create_autospec
from uuid import UUID

import pytest
from sqlalchemy.orm import Session

from game_market_intel.api.bff_http_common import await_worker
from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
    authorization_scope,
    current_authorization,
)
from game_market_intel.product_job_execution import (
    current_product_job_execution,
    product_job_execution_scope,
)
from game_market_intel.research_reports.product_execution import (
    ProductExecutionContext,
    current_product_execution,
    product_execution_scope,
)
from game_market_intel.services.product_job_claim import ProductJobClaim
from game_market_intel.storage.persistence_errors import PersistenceUnitOfWorkStateError
from game_market_intel.storage.postgresql.password_authorization import (
    bind_transaction_authorization,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)

if TYPE_CHECKING:
    from test_postgresql_unit_of_work import _authenticated_dependencies
    from test_product_job_claim import WORKER, receipt
    from test_strategy_core import NOW
else:
    from tests.unit.test_postgresql_unit_of_work import _authenticated_dependencies
    from tests.unit.test_product_job_claim import WORKER, receipt
    from tests.unit.test_strategy_core import NOW


def claim() -> ProductJobClaim:
    return ProductJobClaim.decode(receipt(), worker=WORKER, now=NOW)


def test_nested_identity_is_restored_even_after_exception() -> None:
    value = claim()
    owner = value.context.owner_user_id
    assert current_product_job_execution(owner) is None
    assert current_authorization() is None
    with pytest.raises(RuntimeError, match="synthetic failure"):
        with product_job_execution_scope(
            value.lease, value.authorization, now=NOW
        ) as job:
            with product_job_execution_scope(value.lease, value.authorization, now=NOW):
                assert current_product_job_execution(owner) == job
                assert current_product_execution(owner) == value.context
            assert current_product_job_execution(owner) == job
            raise RuntimeError("synthetic failure")
    assert current_product_job_execution(owner) is None
    assert current_product_execution(owner) is None
    assert current_authorization() is None


def test_scope_cannot_replace_session_request_owner_or_worker() -> None:
    value = claim()
    owner = value.context.owner_user_id
    with product_job_execution_scope(value.lease, value.authorization, now=NOW):
        for change in (dict(worker_id=UUID(int=80)), dict(fence=2)):
            with pytest.raises(SessionAuthorizationRequired):
                with product_job_execution_scope(
                    value.lease.model_copy(update=change), value.authorization, now=NOW
                ):
                    pytest.fail("changed worker admitted")
        with pytest.raises(SessionAuthorizationRequired):
            current_product_job_execution(UUID(int=80))
        with authorization_scope(replace(value.authorization, session=UUID(int=80))):
            with pytest.raises(SessionAuthorizationRequired):
                bind_transaction_authorization(create_autospec(Session), owner)
        assert current_product_job_execution(owner) is not None
    other = ProductExecutionContext(owner, UUID(int=81), "b" * 64)
    with product_execution_scope(other), pytest.raises(RuntimeError):
        with product_job_execution_scope(value.lease, value.authorization, now=NOW):
            pytest.fail("changed request admitted")
    with authorization_scope(replace(value.authorization, session=UUID(int=80))):
        with pytest.raises(SessionAuthorizationRequired):
            with product_job_execution_scope(value.lease, value.authorization, now=NOW):
                pytest.fail("changed session admitted")
    with pytest.raises(ValueError):
        with product_job_execution_scope(
            value.lease, value.authorization, now=NOW + timedelta(seconds=30)
        ):
            pytest.fail("expired claim admitted")


def test_transaction_sets_and_clears_exact_job_binding() -> None:
    value = claim()
    session = create_autospec(Session, instance=True)
    owner = value.context.owner_user_id
    with product_job_execution_scope(value.lease, value.authorization, now=NOW):
        bind_transaction_authorization(session, owner)
        session.execute.assert_called_once()
        statement, parameters = session.execute.call_args.args
        assert str(statement).startswith(
            "SELECT pg_catalog.set_config('statement_timeout','5s',true),"
            "pg_catalog.set_config('lock_timeout','1s',true),"
            "pg_catalog.set_config('app.current_user_id',:owner,true),"
        )
        assert parameters["owner"] == str(owner)
        assert parameters["worker"] == str(WORKER)
        assert parameters["fence"] == "1"
        assert parameters["session"] == str(value.authorization.session)
        assert parameters["digest"] == value.authorization.credential_digest.hex()
    with authorization_scope(value.authorization):
        bind_transaction_authorization(session, owner)
        parameters = session.execute.call_args.args[1]
        assert parameters["worker"] == parameters["fence"] == ""
        assert parameters["session"] == str(value.authorization.session)
    bind_transaction_authorization(session, owner)
    assert session.execute.call_args.args[1] == {
        "owner": str(owner),
        "session": "",
        "digest": "",
        "deadline": "",
        "policy": "",
        "worker": "",
        "fence": "",
    }


def test_invalid_worker_context_rolls_back_and_closes_uow() -> None:
    value = claim()
    session, _, factory = _authenticated_dependencies()
    uow = PostgresqlAuthenticatedPersistenceUnitOfWork(
        factory, owner_user_id=value.context.owner_user_id
    )
    with product_job_execution_scope(value.lease, value.authorization, now=NOW):
        with authorization_scope(replace(value.authorization, session=UUID(int=80))):
            with pytest.raises(SessionAuthorizationRequired):
                uow.__enter__()
    session.rollback.assert_called_once_with()
    session.close.assert_called_once_with()
    session.commit.assert_not_called()
    assert uow._session is None
    with pytest.raises(PersistenceUnitOfWorkStateError):
        uow.__enter__()


def test_concurrent_owned_workers_and_plain_requests_do_not_share_context() -> None:
    first = claim()
    second = replace(
        first,
        lease=first.lease.model_copy(
            update=dict(
                owner_user_id=UUID(int=61),
                request_id=UUID(int=62),
                worker_id=UUID(int=63),
            )
        ),
        authorization=replace(
            first.authorization, owner=UUID(int=61), session=UUID(int=64)
        ),
    )

    async def run(value: ProductJobClaim) -> tuple[UUID, str]:
        with product_job_execution_scope(value.lease, value.authorization, now=NOW):
            await asyncio.sleep(0)

            def read() -> tuple[UUID, str]:
                job = current_product_job_execution(value.context.owner_user_id)
                assert job is not None and job.product == value.context
                session = create_autospec(Session, instance=True)
                bind_transaction_authorization(session, value.context.owner_user_id)
                return job.worker_id, cast(
                    str, session.execute.call_args.args[1]["session"]
                )

            return await await_worker(read)

    async def together() -> None:
        jobs = await asyncio.gather(run(first), run(second))
        assert tuple(jobs) == (
            (first.lease.worker_id, str(first.authorization.session)),
            (second.lease.worker_id, str(second.authorization.session)),
        )
        assert (
            await await_worker(
                lambda: current_product_job_execution(first.context.owner_user_id)
            )
            is None
        )
        assert current_authorization() is None

    asyncio.run(together())
