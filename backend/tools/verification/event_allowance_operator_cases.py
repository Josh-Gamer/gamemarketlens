"""Restricted supplier configuration, immutable audit and denial on real SC47.

Only fictional policies in the existing task database. No provider or production IO.
"""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.research_reports.official_web_allowance import WebAllowancePolicy
from game_market_intel.storage.postgresql.automatic_collection import canonical

CONFIGURE = text("SELECT gmi.configure_official_web_allowance(:revision,:content)")
ACTOR = text("SELECT set_config('app.operator_user_id',:actor,true)")
READ = text(
    "SELECT actor_user_id,revision,policy_sha256,content "
    "FROM gmi.official_web_allowance_policies WHERE account_sha256=:account "
    "ORDER BY revision"
)


def verify(resources: tuple[Any, ...]) -> list[str]:
    admin, runtime, *_rest, owners = resources
    stamp = datetime.now(UTC)
    policy = WebAllowancePolicy(
        revision=1,
        enabled=True,
        account_sha256="9" * 64,
        authority_sha256="e" * 64,
        period_starts_at=stamp - timedelta(hours=1),
        period_ends_at=stamp + timedelta(hours=1),
        verified_at=stamp,
        allocated_credits=Decimal(2),
        request_limit=2,
    )
    payload = canonical(policy)
    arguments = dict(revision=0, content=payload)
    actor = dict(actor=str(owners[0]))
    passed: list[str] = []

    def refused(engine: Any, statement: Any, parameters: Any, code: str) -> None:
        with engine.connect() as connection:
            transaction = connection.begin()
            try:
                connection.execute(ACTOR, actor)
                try:
                    connection.execute(statement, parameters)
                except DBAPIError as error:
                    assert getattr(error.orig, "sqlstate", None) == code
                else:
                    raise AssertionError(
                        "Supplier configuration unexpectedly admitted."
                    )
            finally:
                transaction.rollback()

    for engine in (
        runtime.pre_auth_engine,
        runtime.auth_engine,
        runtime.authenticated_engine,
    ):
        refused(engine, CONFIGURE, arguments, "42501")
    passed.append("all three BFF logins refuse operator configuration")
    refused(
        runtime.operator_engine,
        text("SELECT gmi.configure_official_web_allowance_internal(:actor,0,:content)"),
        dict(actor=owners[0], content=payload),
        "42501",
    )
    refused(runtime.operator_engine, READ, dict(account=policy.account_sha256), "42501")
    passed.append("operator has neither private helper nor direct table access")
    with runtime.operator_engine.connect() as connection:
        transaction = connection.begin()
        try:
            connection.execute(ACTOR, dict(actor=""))
            try:
                connection.execute(CONFIGURE, arguments)
            except DBAPIError as error:
                assert getattr(error.orig, "sqlstate", None) == "P0001"
            else:
                raise AssertionError("Missing audit actor accepted.")
        finally:
            transaction.rollback()
    passed.append("missing audit actor refused")
    for _ in range(2):
        with runtime.operator_engine.begin() as connection:
            connection.execute(ACTOR, actor)
            assert connection.scalar(CONFIGURE, arguments) == policy.sha256
    with admin.connect() as independent:
        rows = independent.execute(READ, dict(account=policy.account_sha256)).all()
    assert len(rows) == 1
    assert tuple(rows[0]) == (owners[0], 1, policy.sha256, payload)
    passed.append("restricted commit and replay independently read one exact audit row")
    next_policy = policy.model_copy(update={"revision": 2, "enabled": False})
    refused(
        runtime.operator_engine,
        CONFIGURE,
        dict(revision=0, content=canonical(next_policy)),
        "P0001",
    )
    passed.append("stale revision cannot replace an adopted supplier allocation")
    with runtime.operator_engine.connect() as connection:
        transaction = connection.begin()
        try:
            connection.execute(ACTOR, actor)
            assert (
                connection.scalar(
                    CONFIGURE, dict(revision=1, content=canonical(next_policy))
                )
                == next_policy.sha256
            )
        finally:
            transaction.rollback()
    with admin.connect() as independent:
        assert (
            independent.execute(READ, dict(account=policy.account_sha256)).all() == rows
        )
    passed.append("configuration rollback preserves the original audit exactly")
    return passed
