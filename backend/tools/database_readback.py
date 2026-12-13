"""Fixed GML readback. Optional separately scoped receipt presence only."""

from __future__ import annotations

from typing import LiteralString

import psycopg

from game_market_intel.storage.postgresql.coverage_editions_catalog import (
    CONTRACT as CONTRACT,
)
from game_market_intel.storage.postgresql.coverage_editions_catalog import (
    REVISION as REVISION,
)
from tools.database_archive import Inventory, inspect_archive
from tools.database_diagnostics import Denied, Role, Stage, Trace
from tools.database_plan import Purpose

_SESSION: LiteralString = """
SELECT current_user = session_user AND current_role = session_user
  AND current_database() = %s AND session_user = %s
  AND NOT pg_is_in_recovery()
  AND current_setting('server_version_num')::integer BETWEEN 180000 AND 189999
  AND current_setting('transaction_read_only') = 'on'
  AND current_setting('transaction_isolation') = 'repeatable read'
  AND current_setting('row_security') = 'on'
  AND current_setting('search_path') = 'pg_catalog'
  AND current_setting('statement_timeout')::interval = interval '10 seconds'
  AND current_setting('lock_timeout')::interval = interval '1500 milliseconds'
  AND current_setting('idle_in_transaction_session_timeout')::interval
    = interval '12 seconds'
  AND current_setting('transaction_timeout')::interval = interval '70 seconds'
  AND (SELECT rolcanlogin FROM pg_roles WHERE rolname = session_user)
"""

_LIMITED: LiteralString = """
SELECT NOT (r.rolsuper OR r.rolreplication OR r.rolbypassrls
            OR r.rolcreaterole OR r.rolcreatedb)
  AND (SELECT count(*) = 1 AND bool_and(
      g.rolname = %s AND NOT m.admin_option
      AND m.inherit_option = (g.rolname = 'gmi_operator_runtime')
      AND m.set_option = (g.rolname = 'gmi_schema_owner'))
    FROM pg_auth_members m JOIN pg_roles g ON g.oid = m.roleid
    WHERE m.member = r.oid)
  AND (r.oid = (SELECT relowner FROM pg_class
       WHERE oid = 'public.gmi_alembic_version'::regclass)) = %s
  AND (SELECT count(*) = 2 AND bool_and(NOT has_table_privilege(oid, 'UPDATE'))
       FROM pg_class WHERE relnamespace = 'gmi'::regnamespace
       AND relname IN ('research_cost_control', 'product_queue_control'))
FROM pg_roles r WHERE r.rolname = current_user
"""

_AUDIT: LiteralString = """
SELECT NOT pg_has_role(current_user,'gmi_schema_owner','SET')
  AND NOT pg_has_role(current_user,'gmi_schema_owner','USAGE')
  AND current_user <> (SELECT pg_get_userbyid(relowner) FROM pg_class
                       WHERE oid = 'public.gmi_alembic_version'::regclass)
  AND count(*) = 158 AND bool_and(relkind = 'r' AND relrowsecurity
      AND relforcerowsecurity AND pg_get_userbyid(relowner) = 'gmi_schema_owner'
      AND has_table_privilege(oid,'SELECT') AND NOT row_security_active(oid))
FROM pg_class WHERE relnamespace = 'gmi'::regnamespace
  AND relkind IN ('r','f','p','m','S','v')
"""

_MARKER: LiteralString = """
SELECT count(*) = 1 AND bool_and(strpos(prosrc, %s) > 0)
FROM pg_proc WHERE pronamespace = 'gmi'::regnamespace
  AND proname = 'security_contract_version' AND pronargs = 0 AND provolatile = 'i'
"""

_REVISION: LiteralString = """
SELECT count(*) = 1 AND bool_and(version_num = %s)
FROM public.gmi_alembic_version
"""


async def readback(
    db: psycopg.AsyncConnection[tuple[object, ...]],
    role: Role,
    trace: Trace,
    purpose: Purpose = Purpose.READ,
) -> Inventory | None:
    async def require(sql: LiteralString, *params: object) -> None:
        cursor = await db.execute(sql, params)
        if await cursor.fetchall() != [(True,)]:
            raise Denied

    trace.enter(Stage.IDENTITY)
    await db.execute("BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY")
    await require(_SESSION, db.info.dbname, db.info.user)
    if role is Role.OWNER:
        await require(_AUDIT)
    elif role in (Role.MIGRATION, Role.OPERATOR):
        migration = role is Role.MIGRATION
        group = "gmi_schema_owner" if migration else "gmi_operator_runtime"
        await require(_LIMITED, group, migration)
    else:
        raise Denied
    trace.enter(Stage.READ)
    await require(_MARKER, CONTRACT)
    if role is not Role.OPERATOR:
        await require(_REVISION, REVISION)
    if purpose is Purpose.ORIGIN:
        from tools.database_origin import inspect_origin

        result = await inspect_origin(db, role)
    elif purpose is Purpose.ARCHIVE:
        result = await inspect_archive(db, role)
    elif purpose is Purpose.READ:
        result = None
    else:
        raise Denied
    trace.enter(Stage.ROLLBACK)
    await db.execute("ROLLBACK")
    if db.info.transaction_status is not psycopg.pq.TransactionStatus.IDLE:
        raise Denied()
    return result
