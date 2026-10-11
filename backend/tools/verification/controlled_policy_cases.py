"""Restricted activation/restore, concurrency and atomicity on synthetic PostgreSQL."""

from concurrent.futures import ThreadPoolExecutor
from threading import Event
from time import monotonic, sleep
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.public_product_configuration import PUBLIC_DAILY_LIMITS
from game_market_intel.storage.postgresql.controlled_policy_schema import TABLES
from tools.verification.native_identity_pg import snapshot_data

READ = text("SELECT gmi.read_controlled_policy_state()")
APPLY = text(
    "SELECT gmi.configure_controlled_policies"
    "(:request,:revision,:expected_daily,:expected_manual,:daily,:manual,:reason)"
)
MUTABLE = {
    *TABLES,
    "daily_product_policies",
    "daily_product_control",
    "daily_product_policy_changes",
    "administration_recovery_control",
}


def parameters(state, *, daily=True, manual=True, reason="activate"):
    return dict(
        request=uuid4(),
        revision=state["revision"],
        expected_daily=state["daily_version"],
        expected_manual=state["manual_enabled"],
        daily=daily,
        manual=manual,
        reason=reason,
    )


def state(engine):
    with engine.connect() as c:
        c.execute(text("SET TRANSACTION READ ONLY"))
        return c.scalar(READ)


def apply(engine, values):
    with engine.begin() as c:
        c.execute(text("SET LOCAL statement_timeout='10s'"))
        c.execute(text("SET LOCAL lock_timeout='8s'"))
        return c.scalar(APPLY, values)


def refused(engine, command, values, *, code="P0001", prefix):
    with engine.begin() as c:
        try:
            c.scalar(command, values)
        except DBAPIError as error:
            assert error.orig.sqlstate == code
            assert str(error.orig).startswith(prefix)
        else:
            raise AssertionError("Prohibited policy operation succeeded.")


def protected_snapshot(admin):
    return {k: v for k, v in snapshot_data(admin).items() if k not in MUTABLE}


def lock_order(admin, operator, values):
    entered, pid = Event(), []

    def change():
        with operator.begin() as c:
            c.execute(text("SET LOCAL statement_timeout='10s'"))
            c.execute(text("SET LOCAL lock_timeout='8s'"))
            pid.append(c.scalar(text("SELECT pg_backend_pid()")))
            entered.set()
            return c.scalar(APPLY, values)

    with ThreadPoolExecutor(max_workers=1) as pool, admin.connect() as held:
        tx = held.begin()
        held.execute(text("SELECT singleton FROM gmi.research_cost_control FOR UPDATE"))
        holder = held.scalar(text("SELECT pg_backend_pid()"))
        pending = pool.submit(change)
        assert entered.wait(3)
        with admin.connect() as observer:
            deadline = monotonic() + 3
            while not observer.scalar(
                text("SELECT :holder=ANY(pg_blocking_pids(:worker))"),
                dict(holder=holder, worker=pid[0]),
            ):
                assert monotonic() < deadline, "Expected global wait was not observed."
                sleep(0.01)
            for table in ("users", "application_sessions", "daily_product_control"):
                observer.execute(text(f"SELECT * FROM gmi.{table} FOR UPDATE NOWAIT"))
            observer.rollback()
        assert not pending.done()
        tx.commit()
        return pending.result(timeout=10)


def verify(resources):
    admin, runtime, _, _, receiver, checker, _ = resources
    operator = runtime.operator_engine
    # Only this fresh task fixture creates/changes operational control state.
    with admin.begin() as c:
        c.execute(
            text(
                "INSERT INTO gmi.research_cost_control"
                "(singleton,policy,enabled,limit_units,max_active,active_count) "
                "VALUES(1,'{}',false,100000000000,2,0)"
            )
        )
        c.execute(text("UPDATE gmi.model_recovery_control SET enabled=true"))
    initial = state(operator)
    assert initial == dict(
        revision=0,
        daily_version=None,
        daily_limits=None,
        manual_enabled=False,
        manual_version="manual-response-review-v1",
        automatic_enabled=True,
    )
    protected = protected_snapshot(admin)
    values = parameters(initial)
    denied_count = 0
    for engine in (
        runtime.auth_engine,
        runtime.pre_auth_engine,
        runtime.authenticated_engine,
        receiver,
        checker,
    ):
        for command in (READ, APPLY):
            refused(engine, command, values, code="42501", prefix="permission denied")
            denied_count += 1
    for command in (
        "UPDATE gmi.controlled_policy_control "
        "SET revision=revision+1 RETURNING revision",
        "DELETE FROM gmi.controlled_policy_changes RETURNING revision",
        "UPDATE gmi.administration_recovery_control SET enabled=true RETURNING enabled",
        "SELECT gmi.configure_daily_product_policy(:request,NULL,'{}','initial')",
    ):
        refused(
            operator, text(command), values, code="42501", prefix="permission denied"
        )
        denied_count += 1
    for overrides in (
        dict(request=None),
        dict(revision=-1),
        dict(expected_manual=None),
        dict(daily=None),
        dict(manual=None),
        dict(reason="arbitrary"),
        dict(expected_daily="invalid/version"),
    ):
        refused(operator, APPLY, values | overrides, prefix="Controlled policy")
    for overrides in (
        dict(revision=1),
        dict(expected_daily=PUBLIC_DAILY_LIMITS.version),
        dict(expected_manual=True),
    ):
        refused(
            operator,
            APPLY,
            values | overrides,
            prefix="Controlled policy state changed.",
        )
    # Open admission and active execution refuse atomically, independently.
    for enabled, active in ((True, 0), (False, 1)):
        with admin.begin() as c:
            c.execute(
                text("UPDATE gmi.research_cost_control SET enabled=:e,active_count=:a"),
                dict(e=enabled, a=active),
            )
        refused(operator, APPLY, values, prefix="Close and drain")
        assert state(operator) == initial
    with admin.begin() as c:
        c.execute(
            text("UPDATE gmi.research_cost_control SET enabled=false,active_count=0")
        )
        c.execute(text("UPDATE gmi.model_recovery_control SET enabled=false"))
    refused(operator, APPLY, values, prefix="Automatic recovery must remain enabled.")
    with admin.begin() as c:
        c.execute(text("UPDATE gmi.model_recovery_control SET enabled=true"))
    # Transaction abort restores every control, immutable version and audit row.
    before = snapshot_data(admin)
    with operator.connect() as c:
        tx = c.begin()
        result = c.scalar(APPLY, values)
        assert result["revision"] == 1
        tx.rollback()
    assert snapshot_data(admin) == before
    result = lock_order(admin, operator, values)
    enabled = state(operator)
    assert enabled["revision"] == 1 and enabled["manual_enabled"] is True
    assert enabled["daily_limits"] == PUBLIC_DAILY_LIMITS.model_dump(mode="json")
    assert apply(operator, values) == result
    refused(
        operator,
        APPLY,
        values | dict(manual=False),
        prefix="Controlled policy request conflict.",
    )
    restore = parameters(enabled, daily=False, manual=False, reason="restore")
    restored = apply(operator, restore)
    assert restored["revision"] == 2
    assert state(operator) == initial | dict(revision=2)
    assert apply(operator, values) == result
    assert state(operator) == initial | dict(revision=2)
    assert protected_snapshot(admin) == protected

    # An older helper receipt must never be mistaken for this control request.
    legacy = uuid4()
    with admin.begin() as c:
        c.execute(
            text(
                "INSERT INTO gmi.daily_product_policy_changes "
                "SELECT :legacy,previous_version,next_version,limits,reason,"
                "actor_sha256,occurred_at,receipt||jsonb_build_object("
                "'request_id',CAST(:legacy AS text)) "
                "FROM gmi.daily_product_policy_changes LIMIT 1"
            ),
            dict(legacy=legacy),
        )
    refused(
        operator,
        APPLY,
        parameters(state(operator)) | dict(request=legacy),
        prefix="Controlled policy legacy request conflict.",
    )
    assert state(operator) == initial | dict(revision=2)

    # Two independent requests from the same preview cannot both overwrite it.
    def concurrent(value):
        try:
            return apply(operator, value)
        except DBAPIError as error:
            assert error.orig.sqlstate == "P0001"
            assert str(error.orig).startswith("Controlled policy state changed.")
            return None

    candidates = [parameters(state(operator)) for _ in range(2)]
    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(concurrent, candidates))
    assert sum(value is not None for value in outcomes) == 1
    assert state(operator)["revision"] == 3
    # Daily/cooldown and manual review can be restored independently.
    apply(
        operator,
        parameters(state(operator), daily=True, manual=False, reason="restore"),
    )
    assert state(operator)["daily_version"] == PUBLIC_DAILY_LIMITS.version
    assert state(operator)["manual_enabled"] is False
    apply(
        operator,
        parameters(state(operator), daily=False, manual=False, reason="restore"),
    )
    assert protected_snapshot(admin) == protected
    with admin.connect() as c:
        assert c.scalar(text("SELECT count(*) FROM gmi.controlled_policy_changes")) == 5
        assert c.scalar(text("SELECT count(*) FROM gmi.daily_product_policies")) == 1
    return dict(
        restricted_permission_refusals=denied_count,
        invalid_or_stale_inputs_refused=True,
        open_or_busy_admission_refused=True,
        automatic_recovery_preserved=True,
        full_transaction_rollback=True,
        original_receipt_replay_without_reactivation=True,
        concurrent_preview_one_winner=True,
        global_before_policy_and_no_owner_lock=True,
        independent_restore=True,
        protected_data_unchanged=True,
        production_sql=0,
        provider_calls=0,
    )
