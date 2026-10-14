"""Synthetic SC35 membership changes preserve risk, quotas and saved data."""

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from hashlib import sha256
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.storage.postgresql.ordinary_research_catalog import (
    admit_ordinary_research_catalog,
)
from game_market_intel.storage.postgresql.ordinary_research_schema import SIGNATURE
from tools.verification import postgresql_foundation as pg
from tools.verification.controlled_policy_cases import apply, parameters, state
from tools.verification.native_identity_pg import snapshot_data

CALL = text(
    "SELECT gmi.configure_ordinary_research"
    "(:request,:target,:identity,:issuer,:subject,:trial,:expected,:enabled,:authorization)"
)
MUTABLE = {
    "private_research_members",
    "research_cost_owners",
    "ordinary_research_changes",
}


def configure(migration, values):
    with migration.begin() as c:
        c.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
        c.exec_driver_sql("SET LOCAL statement_timeout='10s'")
        c.exec_driver_sql("SET LOCAL lock_timeout='8s'")
        return c.scalar(CALL, values)


def denied(engine, values, *, migration=False, code="P0001", prefix):
    with engine.begin() as c:
        if migration:
            c.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
        try:
            c.scalar(CALL, values)
        except DBAPIError as exc:
            assert exc.orig.sqlstate == code
            assert str(exc.orig).startswith(prefix), str(exc.orig)
        else:
            raise AssertionError("Forbidden ordinary qualification succeeded.")


def verify(resources, migration, output):
    admin, runtime, _, _, receiver, checker, owners = resources
    target, identity = pg._seed_sign_in_identity(
        admin,
        seed=934,
        now=datetime.now(UTC),
        normalized_email="ordinary-adoption@example.invalid",
    )
    trial = uuid4()
    values = dict(
        request=uuid4(),
        target=target,
        identity=identity,
        issuer=sha256(b"https://synthetic-issuer.example.invalid/").hexdigest(),
        subject=sha256(b"synthetic-existing-subject-934").hexdigest(),
        trial=trial,
        expected=False,
        enabled=True,
        authorization="fictional-ordinary-research-approval",
    )
    with admin.begin() as c:
        c.execute(
            text(
                "INSERT INTO gmi.research_trials "
                "(trial_id,owner_user_id,closed,prior_global_limit,prior_owner_limit,"
                "use_versions,private_enabled,private_use_versions,"
                "starts_at,ends_at,retention_until) "
                "VALUES(:trial,:owner,false,123,456,'[{}]',true,'[{}]',"
                "now()-interval '2 days',now()-interval '1 day',"
                "now()+interval '6 days')"
            ),
            dict(trial=trial, owner=owners[0]),
        )
        c.execute(
            text(
                "UPDATE gmi.research_cost_control SET "
                "held_units=531144000,spent_units=352531570"
            )
        )
        c.execute(
            text(
                "INSERT INTO gmi.research_cost_owners"
                "(owner_user_id,eligible,limit_units,max_active,"
                "held_units,spent_units) "
                "VALUES(:o,true,NULL,1,531144000,352531570)"
            ),
            dict(o=owners[0]),
        )
    before = snapshot_data(admin)
    denied(migration, values, migration=True, prefix="Ordinary daily protection")
    assert snapshot_data(admin) == before
    apply(
        runtime.operator_engine,
        parameters(state(runtime.operator_engine), daily=True, manual=False),
    )
    protected = snapshot_data(admin)

    # Neither a browser/admin principal nor an elevated session can use the entry.
    engines = (
        runtime.authenticated_engine,
        runtime.auth_engine,
        runtime.pre_auth_engine,
        runtime.operator_engine,
        receiver,
        checker,
    )
    for engine in engines:
        denied(engine, values, code="42501", prefix="permission denied")
    denied(admin, values, code="42501", prefix="Ordinary research adoption denied.")
    for overrides, prefix in (
        (dict(request=None), "Ordinary research adoption input invalid."),
        (dict(expected=True), "Ordinary research adoption input invalid."),
        (dict(target=uuid4()), "Ordinary research target unavailable."),
        (dict(identity=uuid4()), "Ordinary research identity mismatch."),
        (dict(subject="0" * 64), "Ordinary research identity mismatch."),
        (dict(trial=uuid4()), "Ordinary research authority unavailable."),
    ):
        denied(migration, values | overrides, migration=True, prefix=prefix)
    assert snapshot_data(admin) == protected

    # All fixture changes are restored; a denial must make no application write.
    for mutate, restore, prefix in (
        (
            "UPDATE gmi.research_cost_control SET enabled=true",
            "UPDATE gmi.research_cost_control SET enabled=false",
            "Close and drain",
        ),
        (
            "UPDATE gmi.research_cost_control SET active_count=1",
            "UPDATE gmi.research_cost_control SET active_count=0",
            "Close and drain",
        ),
        (
            "UPDATE gmi.research_cost_owners SET active_count=1",
            "UPDATE gmi.research_cost_owners SET active_count=0",
            "Close and drain",
        ),
        (
            "UPDATE gmi.users SET status='disabled' WHERE user_id=:target",
            "UPDATE gmi.users SET status='active' WHERE user_id=:target",
            "Ordinary research target is not ordinary.",
        ),
        (
            "UPDATE gmi.users SET role='operator_admin' WHERE user_id=:target",
            "UPDATE gmi.users SET role='user' WHERE user_id=:target",
            "Ordinary research target is not ordinary.",
        ),
        (
            "UPDATE gmi.external_identities SET email_verified=false "
            "WHERE user_id=:target",
            "UPDATE gmi.external_identities SET email_verified=true "
            "WHERE user_id=:target",
            "Ordinary research identity mismatch.",
        ),
    ):
        with admin.begin() as c:
            c.execute(text(mutate), values)
        changed = snapshot_data(admin)
        try:
            denied(migration, values, migration=True, prefix=prefix)
            assert snapshot_data(admin) == changed
        finally:
            with admin.begin() as c:
                c.execute(text(restore), values)
    assert snapshot_data(admin) == protected

    # A transaction abort must undo both eligibility and the audit receipt.
    with migration.connect() as c:
        tx = c.begin()
        c.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
        pending = c.scalar(CALL, values)
        assert pending["enabled"] is True
        tx.rollback()
    assert snapshot_data(admin) == protected
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(configure, migration, values) for _ in range(2)]
        first, replay = [future.result(timeout=12) for future in futures]
    assert first == replay and first["cost_owner_created"] is True
    assert first["shared_held_units"] == 531144000
    assert first["shared_spent_units"] == 352531570
    granted = snapshot_data(admin)
    assert all(granted[k] == v for k, v in protected.items() if k not in MUTABLE)
    assert len(granted["ordinary_research_changes"]) == 1
    with admin.connect() as c:
        owner = c.execute(
            text(
                "SELECT eligible,limit_units,max_active,active_count,"
                "held_units,spent_units "
                "FROM gmi.research_cost_owners WHERE owner_user_id=:target"
            ),
            values,
        ).one()
        assert tuple(owner) == (True, None, 1, 0, 0, 0)
        assert (
            c.scalar(
                text(
                    "SELECT enabled FROM gmi.private_research_members "
                    "WHERE trial_id=:trial AND owner_user_id=:target"
                ),
                values,
            )
            is True
        )

    denied(
        migration,
        values | dict(authorization="different-approval"),
        migration=True,
        prefix="Ordinary research request conflict.",
    )
    denied(
        migration,
        values | dict(request=uuid4()),
        migration=True,
        prefix="Ordinary research membership conflict.",
    )
    assert snapshot_data(admin) == granted
    revoked_values = values | dict(request=uuid4(), expected=True, enabled=False)
    revoked = configure(migration, revoked_values)
    assert revoked["enabled"] is False
    revoked_state = snapshot_data(admin)
    assert configure(migration, values) == first
    assert snapshot_data(admin) == revoked_state  # Old grant cannot undo revocation.
    assert configure(migration, revoked_values) == revoked
    assert all(revoked_state[k] == v for k, v in protected.items() if k not in MUTABLE)

    # Re-admission preserves the target's existing risk, custom ceiling and concurrency.
    with admin.begin() as c:
        c.execute(
            text(
                "UPDATE gmi.research_cost_owners SET held_units=123,spent_units=456,"
                "limit_units=987654321,max_active=2 WHERE owner_user_id=:target"
            ),
            values,
        )
    before_regrant = snapshot_data(admin)
    second = configure(migration, values | dict(request=uuid4()))
    assert second["cost_owner_created"] is False
    assert (second["owner_held_units"], second["owner_spent_units"]) == (123, 456)
    with admin.connect() as c:
        row = c.execute(
            text(
                "SELECT eligible,limit_units,max_active,held_units,spent_units "
                "FROM gmi.research_cost_owners WHERE owner_user_id=:target"
            ),
            values,
        ).one()
        assert tuple(row) == (True, 987654321, 2, 123, 456)
    regranted = snapshot_data(admin)
    assert all(regranted[k] == v for k, v in before_regrant.items() if k not in MUTABLE)
    assert len(regranted["ordinary_research_changes"]) == 3

    # Immutable audit and exact permission drift remain independently enforced.
    with migration.connect() as c:
        for sql in (
            "UPDATE gmi.ordinary_research_changes SET occurred_at=clock_timestamp()",
            "DELETE FROM gmi.ordinary_research_changes",
        ):
            c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
            try:
                c.exec_driver_sql(sql)
            except DBAPIError as exc:
                assert exc.orig.sqlstate == "42501"
            else:
                raise AssertionError("Audit history was mutable by the function owner.")
            c.rollback()
    for sql in (
        f"GRANT EXECUTE ON FUNCTION gmi.{SIGNATURE} TO PUBLIC",
        "ALTER TABLE gmi.ordinary_research_changes DISABLE ROW LEVEL SECURITY",
    ):
        with admin.connect() as c:
            c.exec_driver_sql(sql)
            try:
                admit_ordinary_research_catalog(c)
            except ValueError:
                pass
            else:
                raise AssertionError("Expanded ordinary admission catalog accepted.")
            c.rollback()
            admit_ordinary_research_catalog(c)
    assert snapshot_data(admin) == regranted
    result = dict(
        migration_principal_only=True,
        ordinary_identity_and_daily_guards=True,
        concurrent_replay=True,
        stale_grant_cannot_reenable=True,
        transaction_rollback=True,
        existing_risk_limits_and_saved_data_preserved=True,
        audit_append_only=True,
        permission_drift_rejected=True,
        production_sql=0,
        live_calls=0,
    )
    (output / "ordinary-behavior.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result), flush=True)
