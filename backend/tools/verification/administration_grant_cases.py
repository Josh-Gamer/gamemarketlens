"""Native controlled-grant tests using only synthetic identities and principals."""

from __future__ import annotations

from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.storage.postgresql.administration_grant_schema import TABLE
from tools.verification import postgresql_foundation as pg
from tools.verification.native_identity_pg import snapshot_data

CONFIGURE = text(
    "SELECT gmi.configure_administration_grant("
    ":request,:target,:identity,:issuer,:subject,:expected,:capabilities,:reason)"
)
ALL_CAPABILITIES = ["adjust_allowance", "manual_recovery", "observe"]


def parameters(admin, target, *, expected=0, capabilities=None, reason="initial"):
    with admin.connect() as connection:
        identity, issuer, subject = connection.execute(
            text(
                "SELECT external_identity_id,"
                "encode(sha256(convert_to(issuer,'UTF8')),'hex'),"
                "encode(sha256(convert_to(subject,'UTF8')),'hex') "
                "FROM gmi.external_identities WHERE user_id=:target"
            ),
            dict(target=target),
        ).one()
    return dict(
        request=uuid4(),
        target=target,
        identity=identity,
        issuer=issuer,
        subject=subject,
        expected=expected,
        capabilities=ALL_CAPABILITIES if capabilities is None else capabilities,
        reason=reason,
    )


def invoke(migration, values, *, commit=True):
    with migration.connect() as connection:
        transaction = connection.begin()
        connection.execute(text("SET LOCAL lock_timeout='3s'"))
        connection.execute(text("SET LOCAL statement_timeout='5s'"))
        connection.execute(text("SET LOCAL ROLE gmi_schema_owner"))
        result = connection.scalar(CONFIGURE, values)
        if commit:
            transaction.commit()
        else:
            transaction.rollback()
        return result


def refused(engine, values, *, migration=False):
    try:
        if migration:
            invoke(engine, values)
        else:
            with engine.begin() as connection:
                connection.scalar(CONFIGURE, values)
    except DBAPIError as error:
        assert error.orig.sqlstate == ("P0001" if migration else "42501")
        return
    raise AssertionError("A prohibited administrator grant change succeeded.")


def prepare_grants(resources, *, targets=None):
    admin, _, url, roles, _, _, owners = resources
    selected = owners[:2] if targets is None else targets
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        for owner in selected:
            receipt = invoke(migration, parameters(admin, owner))
            assert receipt["next_revision"] == 1
    finally:
        migration.dispose()


def state(admin, owner):
    with admin.connect() as connection:
        row = connection.execute(
            text(
                "SELECT u.role,g.revision,g.capabilities "
                "FROM gmi.users u LEFT JOIN gmi.administration_grants g "
                "ON g.user_id=u.user_id WHERE u.user_id=:owner"
            ),
            dict(owner=owner),
        ).one()
        count = connection.scalar(
            text(f"SELECT count(*) FROM gmi.{TABLE} WHERE target_user_id=:owner"),
            dict(owner=owner),
        )
        return tuple(row), count


def verify(resources, migration):
    admin, runtime, _, _, receiver, checker, owners = resources
    target = owners[2]
    initial_data = snapshot_data(admin)
    request = parameters(admin, target, capabilities=["observe"])
    for engine in (
        runtime.authenticated_engine,
        runtime.pre_auth_engine,
        runtime.auth_engine,
        runtime.operator_engine,
        receiver,
        checker,
    ):
        refused(engine, request)
    before = state(admin, target)
    assert before == (("user", None, None), 0)
    invoke(migration, request, commit=False)
    assert state(admin, target) == before
    invalid = (
        {"identity": uuid4()},
        {"target": owners[1]},
        {"subject": "0" * 64},
        {"issuer": "0" * 64},
        {"expected": 1},
        {"capabilities": ["adjust_allowance"]},
        {"capabilities": ["observe", "observe"]},
        {"capabilities": [None]},
        {"reason": "revoke"},
        {"request": None},
    )
    for change in invalid:
        refused(migration, {**request, **change}, migration=True)
        assert state(admin, target) == before
    with admin.begin() as connection:
        connection.execute(
            text("UPDATE gmi.users SET status='disabled' WHERE user_id=:owner"),
            dict(owner=target),
        )
    try:
        refused(migration, request, migration=True)
    finally:
        with admin.begin() as connection:
            connection.execute(
                text("UPDATE gmi.users SET status='active' WHERE user_id=:owner"),
                dict(owner=target),
            )
    receipt = invoke(migration, request)
    assert receipt["previous_role"] == "user"
    assert receipt["role"] == "operator_admin"
    assert receipt["capabilities"] == ["observe"]
    assert state(admin, target) == (("operator_admin", 1, ["observe"]), 1)
    assert invoke(migration, request) == receipt
    assert state(admin, target)[1] == 1
    for change in (
        {"capabilities": ALL_CAPABILITIES},
        {"request": uuid4()},
        {"target": owners[1]},
    ):
        refused(migration, {**request, **change}, migration=True)
    # Revocation updates the role/grant and audit atomically. Historical replay
    # must return its receipt without regranting or refreshing changed_at.
    revoke = parameters(admin, target, expected=1, capabilities=[], reason="revoke")
    revoked = invoke(migration, revoke)
    assert revoked["next_revision"] == 2
    assert state(admin, target) == (("user", 2, []), 2)
    assert invoke(migration, request) == receipt
    assert invoke(migration, revoke) == revoked
    assert state(admin, target) == (("user", 2, []), 2)
    final_data = snapshot_data(admin)
    excluded = {"users", "administration_grants", TABLE}
    assert {k: v for k, v in final_data.items() if k not in excluded} == {
        k: v for k, v in initial_data.items() if k not in excluded
    }
    original_users = {row["user_id"]: row for row in initial_data["users"]}
    for row in final_data["users"]:
        old = original_users[row["user_id"]]
        if row["user_id"] != str(target):
            assert row == old
        else:
            assert row["updated_at"] > old["updated_at"]
            assert {k: v for k, v in row.items() if k != "updated_at"} == {
                k: v for k, v in old.items() if k != "updated_at"
            }
    return dict(
        controlled_grant_principal_denials=6,
        stable_identity_and_revision_enforced=True,
        grant_and_audit_atomic_rollback=True,
        unrelated_accounts_sessions_reports_and_fees_preserved=True,
        revoked_grant_not_restored_by_replay=True,
    )
