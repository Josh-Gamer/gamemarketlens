"""Read-only fourth-history visibility for the future position-zero definer.

The caller still checks its installed catalog, session, grant, original pins,
deadline and locks. Bind the other histories and current ledger in this same
snapshot. Never use an earlier visibility result to authorize a later read.
"""

import re
from collections.abc import Mapping, Sequence
from uuid import UUID

import psycopg
from psycopg.pq import TransactionStatus
from sqlalchemy import Connection, text

from game_market_intel.storage.postgresql import preview_history_fourth as fourth

# Exact SC175 read surface, including the relations behind NOT EXISTS.
_INTERNAL = """
evaluation_attestations evaluation_comparison_tasks evaluation_contacts
evaluation_decisions evaluation_drafts evaluation_entries evaluation_holds
evaluation_leases evaluation_packets evaluation_panel_marker_receipts
evaluation_panel_starts evaluation_plans evaluation_positions evaluation_postings
evaluation_prefixes evaluation_projections evaluation_results evaluation_risk_checks
evaluation_rosters evaluation_source_plan evaluation_source_proposals
evaluation_source_windows evaluation_tickets evaluation_transfers
""".split()
_ENROLLED = ("evaluation_mandates", "evaluation_panel_r2")
_PREVIEW = "evaluation_panel_preview"
_SHARED = ("model_queue", "source_turns")
TABLES = (*_INTERNAL, *_ENROLLED, _PREVIEW, *_SHARED)
_DEFINER = "{gmi_auth_function_owner}"
_SCHEMA = "{gmi_schema_owner}"
_POLICIES = (
    *((t, "internal", "ALL", _DEFINER) for t in _INTERNAL),
    *((t, "read", "SELECT", _DEFINER) for t in _ENROLLED),
    *((t, "enroll", "INSERT", _SCHEMA) for t in _ENROLLED),
    (_PREVIEW, "read", "SELECT", "{gmi_auth_function_owner,gmi_schema_owner}"),
    (_PREVIEW, "insert", "INSERT", _SCHEMA),
    *((t, "functions", "ALL", _DEFINER) for t in _SHARED),
    *((t, "operator", "SELECT", "{gmi_operator_runtime}") for t in _SHARED),
)
_INCIDENT = (
    "('model_queue','administration_incident_source',"
    "'SELECT','{gmi_operator_function_owner}')"
)


def _check_scope(sql: str) -> None:
    names = re.findall(r"\bgmi\.([a-z0-9_]+)\b", sql)
    if (
        len(set(TABLES)) != 29
        or len(TABLES) != 29
        or len(_POLICIES) != 34
        or set(names) != set(TABLES)
        or len(names) != sql.count("gmi.")
    ):
        raise ValueError("Unverified fourth visibility scope.")


_check_scope(fourth.PROJECTION)
_EXPECTED = ",\n".join(
    f"('{table}','{table}_{suffix}','{action}','{roles}')"
    for table, suffix, action, roles in _POLICIES
)

# The definer is subject to RLS. Its unconditional policies must actually
# exist. A successful SELECT, an Owner snapshot or a row count cannot prove it.
_CATALOG = """
principal AS (
    SELECT r.rolname, r.rolcanlogin, r.rolsuper, r.rolcreatedb, r.rolcreaterole,
        r.rolreplication, r.rolbypassrls, current_setting('row_security') AS rls,
        pg_get_userbyid(n.nspowner) AS schema_owner,
        has_schema_privilege(n.oid,'USAGE') AS usage_ok,
        has_schema_privilege(n.oid,'CREATE') AS can_create,
        EXISTS (SELECT 1 FROM pg_catalog.pg_auth_members m
            WHERE m.member=r.oid) AS member_of_other
    FROM pg_catalog.pg_roles r CROSS JOIN pg_catalog.pg_namespace n
    WHERE r.rolname=current_user AND n.nspname='gmi'
), relations AS (
    SELECT c.relname AS tab, c.relkind, c.relpersistence,
        pg_get_userbyid(c.relowner) AS table_owner,
        c.relrowsecurity, c.relforcerowsecurity, row_security_active(c.oid) AS active,
        has_table_privilege(c.oid,'SELECT') AS can_read,
        EXISTS (SELECT 1 FROM pg_catalog.aclexplode(c.relacl) a
            WHERE a.privilege_type='SELECT' AND NOT a.is_grantable
            AND a.grantee=(SELECT oid FROM pg_catalog.pg_roles
                           WHERE rolname=current_user)) AS direct_read,
        EXISTS (SELECT 1 FROM pg_catalog.aclexplode(c.relacl) a
            WHERE a.privilege_type='SELECT' AND a.grantee<>c.relowner
              AND (a.is_grantable OR NOT EXISTS (
                  SELECT 1 FROM pg_catalog.pg_roles gr WHERE gr.oid=a.grantee
                  AND (gr.rolname=current_user OR (gr.rolname='gmi_operator_runtime'
                      AND c.relname IN ('model_queue','source_turns')))
              ))) AS unsafe_read,
        EXISTS (SELECT 1 FROM pg_catalog.pg_inherits i
            WHERE i.inhparent=c.oid OR i.inhrelid=c.oid) AS inherited
    FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
    WHERE n.nspname='gmi' AND c.relname IN (SELECT tab FROM expected)
), incident_columns AS (
    SELECT col.attname AS field, (
        a.privilege_type='SELECT' AND NOT a.is_grantable AND
        a.grantee=(SELECT oid FROM pg_catalog.pg_roles
                   WHERE rolname='gmi_operator_function_owner')
    ) AS permitted
    FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
    JOIN pg_catalog.pg_attribute col ON col.attrelid=c.oid
    CROSS JOIN LATERAL pg_catalog.aclexplode(col.attacl) a
    WHERE n.nspname='gmi' AND c.relname='model_queue'
        AND col.attnum>0 AND NOT col.attisdropped
), policies AS (
    SELECT tablename AS tab, policyname AS rule_name, cmd,
        ARRAY(SELECT id FROM pg_catalog.unnest(roles) x(id)
              ORDER BY id::text COLLATE "C")::text AS grantees,
        permissive, qual, with_check
    FROM pg_catalog.pg_policies
    WHERE schemaname='gmi' AND tablename IN (SELECT tab FROM expected)
)
"""

# Compare the complete policy set, including the otherwise independent
# enrollment and operator policies. Missing, additional and NULL facts fail.
_VERDICT = """
SELECT (
    (SELECT count(*) FROM principal WHERE rolname='gmi_auth_function_owner'
        AND schema_owner='gmi_schema_owner' AND rls='on' AND usage_ok
        AND NOT (rolcanlogin OR rolsuper OR rolcreatedb OR rolcreaterole
            OR rolreplication OR rolbypassrls OR can_create OR member_of_other))=1
    AND (SELECT count(*) FROM relations)=29
    AND (SELECT count(*) FROM policies)=35
    AND (SELECT count(*) FROM incident_columns)=7
    AND NOT EXISTS (
        SELECT 1 FROM incident_columns
        WHERE NOT permitted OR permitted IS NULL OR field NOT IN (
            'owner_user_id','kind','operation_id','state','created_at','deadline','finished_at'
        )
    )
    AND (SELECT count(DISTINCT field) FROM incident_columns)=7
    AND NOT EXISTS (
        SELECT 1 FROM expected e
        WHERE NOT EXISTS (
            SELECT 1 FROM relations c JOIN policies p ON p.tab=c.tab
            WHERE c.tab=e.tab AND c.relkind='r' AND c.relpersistence='p'
                AND c.table_owner='gmi_schema_owner' AND NOT c.inherited
                AND c.relrowsecurity AND c.relforcerowsecurity AND c.active
                AND c.can_read AND c.direct_read AND NOT c.unsafe_read
                AND p.rule_name=e.rule_name AND p.cmd=e.cmd AND p.grantees=e.grantees
                AND p.permissive='PERMISSIVE'
                AND ((p.cmd='INSERT' AND p.qual IS NULL)
                  OR (p.cmd IN ('ALL','SELECT') AND p.qual='true'))
                AND ((p.cmd='SELECT' AND p.with_check IS NULL)
                  OR (p.cmd IN ('ALL','INSERT') AND p.with_check='true'))
        )
    )
) AS fourth_visible
"""
_MANIFEST = f"expected(tab,rule_name,cmd,grantees) AS (VALUES {_EXPECTED}, {_INCIDENT})"
VISIBILITY_SQL = f"WITH {_MANIFEST}, {_CATALOG} {_VERDICT}"

# LIMIT 0 prevents a filtered history from being interpreted as zero activity.
# Two results suffice to reject a duplicate. Preserve the native column types.
# Check the active transaction on the server, not the session defaults.
_SNAPSHOT = """
pg_catalog.current_setting('transaction_read_only') = 'on'
AND pg_catalog.current_setting('transaction_isolation')
    IN ('repeatable read', 'serializable')
"""
GUARDED_PROJECTION = f"""
WITH gate AS MATERIALIZED (
    SELECT checked.fourth_visible AND ({_SNAPSHOT}) AS fourth_visible
    FROM ({VISIBILITY_SQL}) AS checked
)
SELECT gate.fourth_visible, h.*
FROM gate
LEFT JOIN LATERAL (
    {fourth.PROJECTION}
    LIMIT CASE WHEN gate.fourth_visible IS TRUE THEN 2 ELSE 0 END
) h ON true
"""


def read_visible(
    connection: Connection,
    *,
    owner: UUID,
    old_study: UUID,
    old_task: UUID,
    ledger_pin: str,
    fourth_seal: str,
) -> tuple[dict[str, object]]:
    """Read inside the caller's protected snapshot, without switching roles."""
    ids = owner, old_study, old_task
    if (
        any(type(value) is not UUID or not value.int for value in ids)
        or len(set(ids)) != len(ids)
        or any(
            type(pin) is not str
            or re.fullmatch("[0-9a-f]{64}", pin) is None
            or pin == "0" * 64
            for pin in (ledger_pin, fourth_seal)
        )
    ):
        raise ValueError("Invalid fourth binding.")
    transaction = connection.get_transaction()
    if (
        connection.dialect.name != "postgresql"
        or transaction is None
        or not connection.in_transaction()
        or connection.engine.echo
        or not connection.engine.hide_parameters
    ):
        raise ValueError("Protected preview snapshot required.")
    driver = connection.connection.driver_connection

    def check_transaction() -> None:
        # SQLAlchemy can have a logical transaction before BEGIN or in autocommit.
        if (
            connection.get_transaction() is not transaction
            or connection.connection.driver_connection is not driver
            or not isinstance(driver, psycopg.Connection)
            or driver.autocommit is not False
            or driver.info.transaction_status is not TransactionStatus.INTRANS
        ):
            raise ValueError("Protected preview snapshot required.")

    check_transaction()
    if connection.get_isolation_level() not in ("REPEATABLE READ", "SERIALIZABLE"):
        raise ValueError("Protected preview snapshot required.")
    with connection.execute(
        text(GUARDED_PROJECTION),
        {
            "owner": owner,
            "old_study": old_study,
            "old_task": old_task,
            "ledger_pin": ledger_pin,
            "fourth_seal": fourth_seal,
        },
    ) as result:
        keys = tuple(result.keys())
        if len(set(keys)) != len(keys):
            raise ValueError("Ambiguous fourth columns.")
        rows = tuple(dict(zip(keys, row, strict=True)) for row in result)
    check_transaction()
    return visible_rows(rows)


def visible_rows(
    rows: Sequence[Mapping[str, object]],
) -> tuple[dict[str, object]]:
    """Pass this snapshot to services.experiment_preview_fourth.verify_preview."""
    if len(rows) != 1:
        raise ValueError("Missing or repeated fourth history.")
    row = dict(rows[0])
    if row.pop("fourth_visible", None) is not True:
        raise ValueError("Incomplete fourth visibility.")
    if row.get("enrollment__singleton") is None:
        raise ValueError("Missing or repeated fourth history.")
    return (row,)
