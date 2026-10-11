"""Native allowance consumption, with explicit component/final catalog modes.

Historical component callers substitute only catalog admission. Final SC26
callers use the real transaction admission without substitution. Both exercise
real roles, RLS, session/owner locks, SQL and reservation arithmetic.
"""

from contextlib import contextmanager, nullcontext
from datetime import timedelta
from unittest.mock import patch
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.daily_product_usage import StageCharge
from game_market_intel.public_product_configuration import (
    APPROVED_STAGE_POLICIES,
    PUBLIC_DAILY_LIMITS,
)
from game_market_intel.storage.postgresql.daily_product import (
    DailyProductRefused,
    PostgresqlDailyProductRepository,
)
from game_market_intel.storage.postgresql.owned_allowance import (
    ADMINISTRATION_SECURITY_CONTRACT,
)
from game_market_intel.storage.postgresql.password_authorization import (
    bind_transaction_authorization,
)
from tools.verification.native_identity_pg import snapshot_data

QUERY = text("SELECT gmi.read_owned_daily_product_allowance(:owner,:day,:policy)")
CATALOG = "game_market_intel.storage.postgresql.daily_product.admit_product_transaction"
COST_STAGE = {
    "extraction": "extraction",
    "synthesis": "synthesis",
    "strategic_synthesis": "extraction",
    "strategic_review": "synthesis",
    "language": "translation",
}
PLAN = tuple(
    StageCharge(
        stage=name,
        state="planned",
        cost_policy=policy,
        reserved_units=policy.reserve(COST_STAGE[name]),
    )
    for name, policy in APPROVED_STAGE_POLICIES.items()
)


@contextmanager
def bound(engine, proof):
    with authorization_scope(proof), Session(engine) as session:
        session.execute(
            text("SELECT set_config('app.current_user_id',:owner,true)"),
            dict(owner=str(proof.owner)),
        )
        bind_transaction_authorization(session, proof.owner)
        yield session


def reject(engine, proof, params):
    try:
        with bound(engine, proof) as session:
            session.scalar(QUERY, params)
    except DBAPIError as error:
        assert error.orig.sqlstate in ("42501", "P0001")
        return
    raise AssertionError("An invalid owned allowance read was accepted.")


def permissions(resources, proof, state):
    _, runtime, _, _, receiver, checker, owners = resources
    params = dict(owner=proof.owner, day=state.day, policy=state.policy.version)
    rejected = 0
    for engine in (
        runtime.pre_auth_engine,
        runtime.auth_engine,
        runtime.operator_engine,
        receiver,
        checker,
    ):
        reject(engine, proof, params)
        rejected += 1
    engine = runtime.authenticated_engine
    for invalid in (
        {**params, "owner": owners[0]},
        {**params, "day": state.day - timedelta(days=1)},
        {**params, "day": state.day + timedelta(days=1)},
        {**params, "policy": "different-policy"},
        {**params, "owner": None},
    ):
        reject(engine, proof, invalid)
        rejected += 1
    # Correct role/owner without a session proof is still refused.
    with engine.connect() as c:
        try:
            c.execute(
                text("SELECT set_config('app.current_user_id',:owner,true)"),
                dict(owner=str(proof.owner)),
            )
            c.scalar(QUERY, params)
        except DBAPIError as error:
            assert error.orig.sqlstate == "42501"
            rejected += 1
        else:
            raise AssertionError("Sessionless allowance read succeeded.")
    return rejected


def catalog_admission(final_catalog):
    if final_catalog:
        return nullcontext()
    return patch(CATALOG, return_value=ADMINISTRATION_SECURITY_CONTRACT)


def verify(resources, proof, state, *, final_catalog=False):
    admin, runtime, *_ = resources
    assert proof.owner == state.target_user_id
    denied = permissions(resources, proof, state)
    baseline = snapshot_data(admin)
    with (
        catalog_admission(final_catalog),
        bound(runtime.authenticated_engine, proof) as session,
    ):
        repository = PostgresqlDailyProductRepository(
            session, proof.owner, lambda: None
        )
        current = repository.snapshot()
        assert current.limits == state.current.with_policy(state.policy)
        assert current.usage == state.usage and not current.exempt
    assert snapshot_data(admin) == baseline

    # Synthetic boundary usage is restored in finally; no provider was dispatched.
    threshold = state.usage.model_copy(
        update=dict(
            successful_reports=5,
            reserved_reports=0,
            paid_attempts=8,
            reserved_attempts=0,
        )
    )
    update = text(
        "UPDATE gmi.daily_product_days SET usage=CAST(:usage AS jsonb) "
        "WHERE owner_user_id=:owner AND day=:day"
    )
    params = dict(owner=proof.owner, day=state.day)
    try:
        with admin.begin() as c:
            c.execute(update, {**params, "usage": threshold.model_dump_json()})
        with (
            catalog_admission(final_catalog),
            bound(runtime.authenticated_engine, proof) as session,
        ):
            repository = PostgresqlDailyProductRepository(
                session, proof.owner, lambda: None
            )
            request = uuid4()
            result = repository.reserve(request, "a" * 64, "report", PLAN)
            assert not result.replayed
            assert repository.reserve(request, "a" * 64, "report", PLAN).replayed
            usage = repository.snapshot().usage
            assert usage.successful_reports == 5 and usage.reserved_reports == 1
            assert usage.paid_attempts == 8 and usage.reserved_attempts == 1
            assert usage.held_units == threshold.held_units + result.attempt.held_units
            for kind, plan, reason in (
                ("report", PLAN, "daily_reports"),
                ("translation", PLAN[-1:], "daily_attempts"),
            ):
                try:
                    repository.reserve(uuid4(), "b" * 64, kind, plan)
                except DailyProductRefused as error:
                    assert error.reason == reason
                else:
                    raise AssertionError("Supplement was used more than once.")
        # The whole request transaction rolled back, including usage and receipts.
        with admin.connect() as c:
            assert (
                c.scalar(
                    text(
                        "SELECT count(*) FROM gmi.daily_product_attempts "
                        "WHERE owner_user_id=:owner"
                    ),
                    params,
                )
                == 0
            )

        for expiry in ("day", "policy"):
            with admin.connect() as c:
                tx = c.begin()
                if expiry == "day":
                    c.execute(
                        text(
                            "UPDATE gmi.administration_allowances SET day=day-1 "
                            "WHERE owner_user_id=:owner"
                        ),
                        params,
                    )
                else:
                    c.execute(
                        text(
                            "INSERT INTO gmi.daily_product_policies(version,limits) "
                            "VALUES('synthetic-prior-policy',CAST(:limits AS jsonb))"
                        ),
                        dict(
                            limits=PUBLIC_DAILY_LIMITS.model_copy(
                                update={"version": "synthetic-prior-policy"}
                            ).model_dump_json()
                        ),
                    )
                    c.execute(
                        text(
                            "UPDATE gmi.administration_allowances "
                            "SET policy_version='synthetic-prior-policy' "
                            "WHERE owner_user_id=:owner"
                        ),
                        params,
                    )
                c.execute(text("SET LOCAL ROLE gmi_authenticated_runtime"))
                with (
                    catalog_admission(final_catalog),
                    bound(c, proof) as session,
                ):
                    repository = PostgresqlDailyProductRepository(
                        session, proof.owner, lambda: None
                    )
                    assert repository.snapshot().limits == PUBLIC_DAILY_LIMITS
                    try:
                        repository.reserve(uuid4(), "c" * 64, "report", PLAN)
                    except DailyProductRefused as error:
                        assert error.reason == "daily_reports"
                    else:
                        raise AssertionError("Expired supplement granted admission.")
                tx.rollback()
    finally:
        with admin.begin() as c:
            c.execute(update, {**params, "usage": state.usage.model_dump_json()})
    assert snapshot_data(admin) == baseline
    return dict(
        owned_allowance_permission_denials=denied,
        owned_allowance_read_and_reservation=True,
        owned_allowance_replay_no_duplicate_usage=True,
        owned_allowance_utc_day_policy_expiry=True,
        owned_allowance_component_catalog_fixture=not final_catalog,
        owned_allowance_final_catalog=final_catalog,
        owned_allowance_model_invocations=0,
    )
