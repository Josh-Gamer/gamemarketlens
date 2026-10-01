"""Explicit, quiesced Auth0 issuer data transition; no runtime alias matching."""

from __future__ import annotations

import re
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.authentication.auth0_domains import auth0_origin
from game_market_intel.storage.postgresql.private_research_catalog import (
    admit_private_catalog,
)

PLAN_ATTRIBUTE = "gml_issuer_cutover"
_POLICY = "issuer_cutover_transaction"

# Data outside these exact changed columns must survive byte-for-byte.
_PRESERVED: dict[str, tuple[str, ...]] = {
    "users": (),
    "external_identities": ("issuer",),
    "automatic_reports": (),
    "automatic_report_artifacts": (),
    "authentication_control_state": (),
    "owner_password_security": (),
    "password_security_policy": ("issuer",),
    "password_change_receipts": (),
    "password_first_bindings": ("identity_key",),
    "password_auth_attempts": (),
    "password_session_evidence": (),
    "password_cost_bindings": (),
    "password_revalidation_policy": (),
    "password_revalidation_budget": (),
    "password_revalidation_requests": (),
    "password_revalidation_observations": ("valid_until",),
    "application_sessions": ("revoked_at", "revocation_reason"),
    "oidc_authorization_attempts": ("failed_at", "failure_category"),
    "session_revocation_intents": ("state",),
    "research_cost_control": (),
    "research_cost_owners": (),
    "research_cost_operations": (),
    "private_research_members": (),
    "private_research_exclusions": (),
    "research_trials": (),
    "research_trial_sources": (),
    "research_trial_manifests": (),
    "research_trial_discovery_runs": (),
    "research_trial_discovery": (),
    "joint_identity_manifests": (),
    "joint_source_grants": (),
    "joint_source_permits": (),
    "joint_runs": (),
}
_TABLES = tuple(sorted((*_PRESERVED, "password_change_signals")))


@dataclass(frozen=True, slots=True)
class IssuerInventory:
    count: int
    sha256: str


@dataclass(frozen=True, slots=True, repr=False)
class IssuerCutoverPlan:
    old_issuer: str
    new_issuer: str
    tenant: str
    connection_id: str
    target_origin: str
    inventory: IssuerInventory
    service_quiesced: bool

    def __post_init__(self) -> None:
        auth0_origin(self.old_issuer, tenant=True)
        auth0_origin(self.new_issuer)
        auth0_origin(self.target_origin + "/")
        if (
            self.old_issuer == self.new_issuer
            or self.new_issuer.endswith(".auth0.com/")
            or re.fullmatch(r"[A-Za-z0-9_-]{1,128}", self.tenant) is None
            or re.fullmatch(r"[A-Za-z0-9_-]{1,128}", self.connection_id) is None
            or type(self.inventory) is not IssuerInventory
            or type(self.inventory.count) is not int
            or not 1 <= self.inventory.count <= 1000
            or re.fullmatch(r"[a-f0-9]{64}", self.inventory.sha256) is None
            or self.service_quiesced is not True
        ):
            raise ValueError("Issuer migration plan invalid.")


def _require(condition: bool, category: str) -> None:
    if not condition:
        raise ValueError("Issuer migration rejected: " + category + ".")


def _migration_role(connection: Connection) -> None:
    row = connection.execute(
        text(
            "SELECT rolcanlogin,rolsuper,rolcreatedb,rolcreaterole,rolreplication,"
            "rolbypassrls FROM pg_roles WHERE rolname=session_user"
        )
    ).one()
    _require(
        tuple(row) == (True, False, False, False, False, False),
        "migration principal",
    )
    members = connection.execute(
        text(
            "SELECT r.rolname,m.inherit_option,m.set_option,m.admin_option "
            "FROM pg_auth_members m JOIN pg_roles r ON r.oid=m.roleid "
            "WHERE m.member=(SELECT oid FROM pg_roles WHERE rolname=session_user)"
        )
    ).all()
    _require(
        [tuple(row) for row in members] == [("gmi_schema_owner", False, True, False)],
        "migration membership",
    )
    connection.execute(text("SET LOCAL ROLE gmi_schema_owner"))
    connection.execute(text("SET LOCAL lock_timeout='3s'"))
    connection.execute(text("SET LOCAL statement_timeout='10s'"))
    _require(
        connection.scalar(text("SELECT version_num FROM public.gmi_alembic_version"))
        == "r4pa0030",
        "predecessor",
    )
    admit_private_catalog(connection)


@contextmanager
def _access(connection: Connection) -> Iterator[None]:
    """Uncommitted policies, dropped before commit; no RLS or ACL relaxation remains."""
    # A caller catching a validation error cannot accidentally commit policies or data.
    with connection.begin_nested():
        _migration_role(connection)
        connection.execute(text("SELECT pg_advisory_xact_lock(18417,1)"))
        for table in _TABLES:
            connection.execute(text(f"LOCK TABLE gmi.{table} IN ACCESS EXCLUSIVE MODE"))
            connection.execute(
                text(
                    f"CREATE POLICY {_POLICY} ON gmi.{table} TO gmi_schema_owner "
                    "USING(true) WITH CHECK(true)"
                )
            )
        yield
        for table in reversed(_TABLES):
            connection.execute(text(f"DROP POLICY {_POLICY} ON gmi.{table}"))
        admit_private_catalog(connection)


def _inventory(connection: Connection, issuer: str) -> IssuerInventory:
    # Only bounded count/hash leave the database; subjects and emails do not.
    row = connection.execute(
        text(
            "SELECT count(*),encode(sha256(convert_to(coalesce(string_agg("
            "jsonb_build_array(external_identity_id,user_id,issuer,subject)::text,"
            "chr(10) ORDER BY external_identity_id),''),'UTF8')),'hex') "
            "FROM (SELECT external_identity_id,user_id,issuer,subject "
            "FROM gmi.external_identities WHERE issuer=:issuer "
            "ORDER BY external_identity_id LIMIT 1001) bounded"
        ),
        {"issuer": issuer},
    ).one()
    _require(type(row[0]) is int and row[0] <= 1000, "inventory bound")
    return IssuerInventory(row[0], row[1])


def review_issuer_inventory(connection: Connection, issuer: str) -> IssuerInventory:
    """Caller rolls back this preview with locks and temporary policies."""
    auth0_origin(issuer, tenant=True)
    with _access(connection):
        return _inventory(connection, issuer)


def _digest(connection: Connection, table: str, omit: tuple[str, ...]) -> str:
    _require(table in _PRESERVED, "snapshot table")
    _require(
        connection.scalar(text(f"SELECT count(*) FROM gmi.{table}")) <= 100000,
        "snapshot bound",
    )
    result = connection.scalar(
        text(
            "SELECT encode(sha256(convert_to(coalesce(string_agg(h,chr(10) "
            "ORDER BY h),''),'UTF8')),'hex') FROM (SELECT encode(sha256("
            "convert_to((to_jsonb(t)-CAST(:omit AS text[]))::text,'UTF8')),'hex') h "
            f"FROM gmi.{table} t) rows"
        ),
        {"omit": list(omit)},
    )
    _require(isinstance(result, str), "snapshot result")
    return str(result)


def _preconditions(connection: Connection, plan: IssuerCutoverPlan) -> None:
    parameters = {
        "old": plan.old_issuer,
        "new": plan.new_issuer,
        "tenant": plan.tenant,
        "connection": plan.connection_id,
        "origin": plan.target_origin,
    }
    _require(
        _inventory(connection, plan.old_issuer) == plan.inventory, "inventory changed"
    )
    _require(
        connection.scalar(
            text(
                "SELECT active AND issuer=:old AND tenant=:tenant "
                "AND connection_id=:connection AND target_origin=:origin "
                "FROM gmi.password_security_policy WHERE singleton=1"
            ),
            parameters,
        )
        is True,
        "password policy binding",
    )
    _require(
        connection.scalar(
            text(
                "SELECT registration_enabled=false "
                "FROM gmi.authentication_control_state WHERE singleton_id=1"
            )
        )
        is True,
        "registration must be closed",
    )
    # This bounded migration is one tenant, one identity per account, all bindings.
    _require(
        connection.scalar(
            text(
                "SELECT NOT EXISTS(SELECT 1 FROM gmi.external_identities "
                "WHERE issuer<>:old OR subject NOT LIKE 'auth0|%') "
                "AND NOT EXISTS(SELECT 1 FROM gmi.external_identities "
                "GROUP BY user_id HAVING count(*)<>1)"
            ),
            parameters,
        )
        is True,
        "identity conflict",
    )
    _require(
        connection.scalar(
            text(
                "SELECT NOT EXISTS(SELECT 1 FROM gmi.password_first_bindings b "
                "JOIN gmi.external_identities i USING(external_identity_id) "
                "WHERE b.owner_user_id<>i.user_id OR b.identity_key<>"
                "sha256(convert_to(i.issuer||chr(10)||i.subject,'UTF8'))) "
                "AND NOT EXISTS(SELECT 1 FROM gmi.password_change_signals s "
                "WHERE NOT EXISTS(SELECT 1 FROM gmi.external_identities i "
                "WHERE s.identity_key=sha256(convert_to("
                "i.issuer||chr(10)||i.subject,'UTF8'))))"
            )
        )
        is True,
        "unmapped password history",
    )
    _require(
        connection.scalar(
            text(
                "SELECT NOT EXISTS(SELECT 1 FROM gmi.research_cost_control "
                "WHERE active_count<>0 OR held_units<>0) "
                "AND NOT EXISTS(SELECT 1 FROM gmi.research_cost_owners "
                "WHERE active_count<>0 OR held_units<>0) "
                "AND NOT EXISTS(SELECT 1 FROM gmi.research_cost_operations "
                "WHERE NOT closed OR NOT slot_released) "
                "AND NOT EXISTS(SELECT 1 FROM gmi.joint_source_permits "
                "WHERE NOT completed) "
                "AND NOT EXISTS(SELECT 1 FROM gmi.research_trial_discovery "
                "WHERE NOT completed) "
                "AND NOT EXISTS(SELECT 1 FROM gmi.research_trial_discovery_runs "
                "WHERE NOT closed) "
                "AND NOT EXISTS(SELECT 1 FROM gmi.password_revalidation_requests "
                "WHERE deadline+interval '5 seconds'>clock_timestamp())"
            )
        )
        is True,
        "work not drained",
    )


def _change(connection: Connection, plan: IssuerCutoverPlan) -> None:
    params = {"old": plan.old_issuer, "new": plan.new_issuer}
    # Copy mapped signals, never discard the old irreversible hashed evidence.
    connection.execute(
        text(
            "INSERT INTO gmi.password_change_signals(identity_key,first_seen_at) "
            "SELECT sha256(convert_to(:new||chr(10)||i.subject,'UTF8')),"
            "s.first_seen_at FROM gmi.password_change_signals s "
            "JOIN gmi.external_identities i ON "
            "s.identity_key=sha256(convert_to(:old||chr(10)||i.subject,'UTF8'))"
        ),
        params,
    )
    connection.execute(
        text(
            "UPDATE gmi.password_first_bindings b SET identity_key="
            "sha256(convert_to(:new||chr(10)||i.subject,'UTF8')) "
            "FROM gmi.external_identities i "
            "WHERE b.external_identity_id=i.external_identity_id"
        ),
        params,
    )
    connection.execute(
        text("UPDATE gmi.external_identities SET issuer=:new WHERE issuer=:old"), params
    )
    connection.execute(
        text("UPDATE gmi.password_security_policy SET issuer=:new WHERE singleton=1"),
        params,
    )
    # Previously revoked sessions, completed attempts and consumed intents stay intact.
    connection.execute(
        text(
            "UPDATE gmi.application_sessions SET revoked_at=clock_timestamp(),"
            "revocation_reason='issuer_domain_cutover' WHERE revoked_at IS NULL"
        )
    )
    connection.execute(
        text(
            "UPDATE gmi.oidc_authorization_attempts SET failed_at=clock_timestamp(),"
            "failure_category='callback_rejected' WHERE completed_at IS NULL "
            "AND failed_at IS NULL"
        )
    )
    connection.execute(
        text(
            "UPDATE gmi.session_revocation_intents "
            "SET state='cancelled' WHERE state='pending'"
        )
    )
    connection.execute(
        text(
            "UPDATE gmi.password_revalidation_observations "
            "SET valid_until=least(valid_until,clock_timestamp())"
        )
    )


def migrate_issuer(connection: Connection, plan: object) -> None:
    """One forward data migration, atomic with Alembic; never commit or retry here."""
    with _access(connection):
        count = connection.scalar(text("SELECT count(*) FROM gmi.external_identities"))
        active = connection.scalar(
            text("SELECT active FROM gmi.password_security_policy WHERE singleton=1")
        )
        if count == 0 and active is False and plan is None:
            return
        _require(type(plan) is IssuerCutoverPlan, "explicit plan required")
        assert isinstance(plan, IssuerCutoverPlan)
        _preconditions(connection, plan)
        before = {
            name: _digest(connection, name, omit) for name, omit in _PRESERVED.items()
        }
        _change(connection, plan)
        _require(
            before
            == {
                name: _digest(connection, name, omit)
                for name, omit in _PRESERVED.items()
            },
            "preservation",
        )
        _require(
            connection.scalar(
                text("SELECT count(*) FROM gmi.external_identities WHERE issuer=:new"),
                {"new": plan.new_issuer},
            )
            == plan.inventory.count,
            "result inventory",
        )
