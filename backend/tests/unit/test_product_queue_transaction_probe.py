"""Concurrent observer rejects caller transactions without contending on rows."""

from concurrent.futures import ThreadPoolExecutor
from contextvars import Context, copy_context

import pytest
from sqlalchemy import create_engine

from tools.verification.product_queue_transaction_probe import (
    observe_model_transactions,
    product_transaction_flow,
    require_no_model_transaction,
)


@pytest.mark.parametrize("end", ["commit", "rollback", "close"])
def test_retained_transaction_rejected_until_real_completion(end: str) -> None:
    engine = create_engine("sqlite://")
    try:
        with observe_model_transactions(), product_transaction_flow() as flow:
            connection = engine.connect()
            try:
                connection.exec_driver_sql("SELECT 1")
                with pytest.raises(AssertionError, match="retained"):
                    require_no_model_transaction()
                with ThreadPoolExecutor(max_workers=1) as pool:
                    copied = copy_context()
                    with pytest.raises(AssertionError, match="retained"):
                        pool.submit(copied.run, require_no_model_transaction).result()
                getattr(connection, end)()
                require_no_model_transaction()
                assert flow.checks == 1
            finally:
                connection.close()
            assert not flow.active
    finally:
        engine.dispose()


def test_other_operation_transaction_does_not_contaminate_model_caller() -> None:
    engine = create_engine("sqlite://")
    other = Context()
    try:
        with observe_model_transactions(), product_transaction_flow() as flow:
            scope = product_transaction_flow()
            other.run(scope.__enter__)
            connection = other.run(engine.connect)
            try:
                other.run(connection.exec_driver_sql, "SELECT 1")
                require_no_model_transaction()
                with pytest.raises(AssertionError, match="retained"):
                    other.run(require_no_model_transaction)
                assert flow.checks == 1 and not flow.active
            finally:
                other.run(connection.close)
                other.run(scope.__exit__, None, None, None)
    finally:
        engine.dispose()


def test_unobserved_model_boundary_fails_closed() -> None:
    with pytest.raises(AssertionError, match="no operation observer"):
        require_no_model_transaction()


def test_failed_operation_resets_observer_and_pool_reuse() -> None:
    engine = create_engine("sqlite://")
    try:
        with observe_model_transactions():
            with pytest.raises(ValueError, match="synthetic"):
                with product_transaction_flow() as first, engine.begin() as c:
                    c.exec_driver_sql("SELECT 1")
                    raise ValueError("synthetic")
            assert not first.active
            with product_transaction_flow() as second, engine.connect() as c:
                c.exec_driver_sql("SELECT 1")
                c.rollback()
                require_no_model_transaction()
                assert second.checks == 1
            assert not second.active
    finally:
        engine.dispose()
