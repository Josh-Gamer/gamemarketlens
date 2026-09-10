"""Add the owner lock and narrowly scoped report retirement permissions.

Revision ID: g17aj0013
Revises: g17ai0012
"""

import hashlib
from collections.abc import Sequence
from pathlib import Path

from alembic import op

revision: str = "g17aj0013"
down_revision: str | Sequence[str] | None = "g17ai0012"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_PREDECESSOR_HASHES = {
    "g16b0001_create_gmi_schema.py": (
        "980e7dff6a79e0387393003ea2e29bc014fc13d8c00e808ac28a8a86d563c26a"
    ),
    "g16c0002_create_account_identity_invitation_session_foundation.py": (
        "c6bf5a620df0dce866a6d39321ec2fcf8cb070f3448a9e122ed3c78ae21ad804"
    ),
    "g16g0003_add_account_rls_and_preauth_resolvers.py": (
        "27fc90541ac6e1335348b0e83c215ba57fbc0e95d04984d9bceb92941096c1b8"
    ),
    "g16i0004_remove_dormant_invitation_surface.py": (
        "f3c970d66ef81886ba44c6f8a4e512ea531b3db110a4c46bf0d0eec1c755fff7"
    ),
    "g16j0005_add_oidc_attempt_and_security_audit_foundation.py": (
        "f68774fe70ae0c3035af90806a6c3570ff84eb67607475b01cbb7c7b1f2e4c8f"
    ),
    "g16l0006_add_verified_activation_and_first_session.py": (
        "d98c6f206dbede7cfdb122842cf7f5f60b481e53e812c3f5af8ba63c2ebc7564"
    ),
    "g16n0007_add_existing_binding_sign_in_and_repeat_session.py": (
        "92740dd7386e2662ac7f7e17b27a9766bb7d92d350b6d0e17a9da214bd9f00f8"
    ),
    "g16p0008_add_stable_session_eviction.py": (
        "b24f9719d32fd3a79fbc453cbc225256d8baa9b7f2964fc599997562990d896c"
    ),
    "g16r0009_add_current_session_touch_and_revocation.py": (
        "784694d9a59a721ea0d6d708b47d8ec2afc3942b39a17aa44a922dca73aa272d"
    ),
    "g16t0010_add_application_session_rotation.py": (
        "6379f6ee0872766089be3cfa3a871827a2b03deb9bdeec5ff2949063405591f1"
    ),
    "g16v0011_add_own_session_inventory_and_revocation.py": (
        "50827c3fc7781a9e199b011a88f53271d8aba9dc812ccec3bdab38a69187c24e"
    ),
    "g17ai0012_add_automatic_report_history_foundation.py": (
        "e67565cce76c2ddb8ef2039baf6f9f2065f1d2ec85b18f67ea288b59ae586511"
    ),
}

RETIREMENT_COLUMNS = (
    "research_object_title",
    "research_object_metadata",
    "refinement_note",
    "parent_snapshot",
    "regeneration_descriptor",
    "source_summary",
    "section_status_summary",
    "provider_summary",
    "safe_operation_metadata",
    "retention_metadata",
    "lifecycle_state",
    "retired_at",
    "retirement_reason",
)
FUNCTION_SIGNATURE = "gmi.lock_automatic_report_owner(uuid)"
_OWNER_EXPRESSION = (
    "owner_user_id = NULLIF("
    "pg_catalog.current_setting('app.current_user_id', true), '')::uuid"
)
_LOCK_BODY = """
DECLARE
    context_text text;
    context_owner uuid;
    locked_owner uuid;
BEGIN
    IF p_owner_user_id IS NULL THEN
        RETURN false;
    END IF;
    context_text := pg_catalog.current_setting('app.current_user_id', true);
    IF context_text IS NULL OR context_text = '' THEN
        RETURN false;
    END IF;
    BEGIN
        context_owner := context_text::uuid;
    EXCEPTION WHEN invalid_text_representation THEN
        RETURN false;
    END;
    IF context_owner <> p_owner_user_id THEN
        RETURN false;
    END IF;
    SELECT account.user_id INTO locked_owner
      FROM gmi.users AS account
     WHERE account.user_id = p_owner_user_id
       AND account.status = 'active'
       AND account.deleted_at IS NULL
       FOR UPDATE;
    RETURN FOUND;
END;
"""
_LOCK_FUNCTION = (
    "CREATE FUNCTION gmi.lock_automatic_report_owner(p_owner_user_id uuid)\n"
    "RETURNS boolean\n"
    "LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE CALLED ON NULL INPUT\n"
    "SECURITY DEFINER SET search_path = pg_catalog, gmi, pg_temp\n"
    "AS $g17aj_lock$" + _LOCK_BODY + "$g17aj_lock$;"
)
_RETIREMENT_POLICY = (
    "CREATE POLICY automatic_reports_authenticated_retire "
    "ON gmi.automatic_reports AS PERMISSIVE FOR UPDATE "
    "TO gmi_authenticated_runtime "
    "USING (" + _OWNER_EXPRESSION + " AND lifecycle_state = 'active') "
    "WITH CHECK ("
    + _OWNER_EXPRESSION
    + " AND lifecycle_state IN ('user_deleted', 'retention_evicted'));"
)
_ROLE_GUARD = """
DO $g17aj_authority$
BEGIN
    IF current_user <> 'gmi_schema_owner'
       OR NOT EXISTS (
           SELECT 1 FROM pg_catalog.pg_roles
            WHERE rolname = session_user AND NOT rolsuper AND NOT rolbypassrls
       )
       OR NOT pg_catalog.pg_has_role(session_user, 'gmi_schema_owner', 'SET')
       OR NOT pg_catalog.pg_has_role(
           'gmi_schema_owner', 'gmi_auth_function_owner', 'SET'
       )
       OR EXISTS (
           SELECT 1 FROM pg_catalog.pg_roles
           WHERE rolname IN ('gmi_schema_owner', 'gmi_auth_function_owner',
                            'gmi_authenticated_runtime')
             AND (rolsuper OR rolbypassrls OR rolcanlogin)
       )
       OR NOT EXISTS (
           SELECT 1 FROM pg_catalog.pg_namespace
            WHERE nspname = 'gmi'
              AND pg_catalog.pg_get_userbyid(nspowner) = 'gmi_schema_owner'
       )
       OR NOT pg_catalog.has_schema_privilege(
           'gmi_auth_function_owner', 'gmi', 'USAGE,CREATE'
       )
       OR (SELECT count(*) FROM pg_catalog.pg_class
            WHERE oid IN ('gmi.users'::regclass,
                          'gmi.automatic_reports'::regclass,
                          'gmi.automatic_report_artifacts'::regclass)
              AND relkind = 'r' AND relrowsecurity AND relforcerowsecurity
              AND relowner = 'gmi_schema_owner'::regrole) <> 3
       OR NOT pg_catalog.has_column_privilege(
           'gmi_auth_function_owner', 'gmi.users', 'user_id', 'SELECT'
       )
       OR NOT pg_catalog.has_column_privilege(
           'gmi_auth_function_owner', 'gmi.users', 'status', 'SELECT'
       )
       OR NOT pg_catalog.has_column_privilege(
           'gmi_auth_function_owner', 'gmi.users', 'deleted_at', 'SELECT'
       )
       OR NOT pg_catalog.has_column_privilege(
           'gmi_auth_function_owner', 'gmi.users', 'updated_at', 'UPDATE'
       )
       OR (SELECT count(*) FROM pg_catalog.pg_policy
            WHERE polrelid = 'gmi.users'::regclass
              AND polname IN ('rls_users_auth_function_select',
                              'rls_users_auth_function_update')
              AND polpermissive
              AND polroles = ARRAY['gmi_auth_function_owner'::regrole::oid]
              AND pg_catalog.pg_get_expr(polqual, polrelid) = 'true') <> 2
       OR EXISTS (
           SELECT 1 FROM pg_catalog.pg_attribute AS c
            WHERE c.attrelid IN ('gmi.automatic_reports'::regclass,
                                'gmi.automatic_report_artifacts'::regclass)
              AND c.attnum > 0 AND NOT c.attisdropped
              AND (pg_catalog.has_column_privilege(
                  'gmi_auth_function_owner', c.attrelid, c.attnum, 'SELECT'
              ) OR pg_catalog.has_column_privilege(
                  'gmi_auth_function_owner', c.attrelid, c.attnum, 'UPDATE'
              ))
       ) THEN
        RAISE EXCEPTION 'g17aj migration authority rejected';
    END IF;
END;
$g17aj_authority$;
"""


def _assert_predecessor_hashes() -> None:
    versions = Path(__file__).resolve().parent
    actual = {
        name: hashlib.sha256((versions / name).read_bytes()).hexdigest()
        for name in _PREDECESSOR_HASHES
    }
    if actual != _PREDECESSOR_HASHES:
        raise RuntimeError("g17aj immutable predecessor verification failed")


def _executor_guard(head: str) -> str:
    return f"""
DO $g17aj_executor$
BEGIN
    IF current_user <> session_user
       OR (SELECT count(*) FROM public.gmi_alembic_version) <> 1
       OR (SELECT version_num FROM public.gmi_alembic_version) <> '{head}'
    THEN
        RAISE EXCEPTION 'g17aj executor or revision rejected';
    END IF;
END;
$g17aj_executor$;
"""


def _catalog_guard(*, installed: bool) -> str:
    column_names = ", ".join("'" + name + "'" for name in RETIREMENT_COLUMNS)
    expected_columns = (
        "ARRAY[" + column_names + "]::text[]" if installed else "ARRAY[]::text[]"
    )
    expected_policies = 7 if installed else 6
    normalized_owner = (
        "".join(_OWNER_EXPRESSION.replace("pg_catalog.", "").lower().split())
        .replace("(", "")
        .replace(")", "")
    )
    normalized_using = normalized_owner + "andlifecycle_state='active'"
    normalized_check = (
        normalized_owner
        + "andlifecycle_state=anyarray['user_deleted','retention_evicted']"
    )
    installed_function_guard = f"""
        (SELECT count(*) FROM pg_catalog.pg_proc
          WHERE pronamespace = 'gmi'::regnamespace
            AND proname = 'lock_automatic_report_owner') <> 1
        OR NOT EXISTS (
            SELECT 1 FROM pg_catalog.pg_proc AS p
            JOIN pg_catalog.pg_language AS l ON l.oid = p.prolang
            WHERE p.oid = 'gmi.lock_automatic_report_owner(uuid)'::regprocedure
              AND p.proowner = 'gmi_auth_function_owner'::regrole
              AND l.lanname = 'plpgsql' AND p.provolatile = 'v'
              AND p.proparallel = 'u' AND NOT p.proisstrict
              AND p.prosecdef AND NOT p.proleakproof AND p.prokind = 'f'
              AND p.prorettype = 'boolean'::regtype AND NOT p.proretset
              AND p.proargnames = ARRAY['p_owner_user_id']::text[]
              AND p.proconfig = ARRAY['search_path=pg_catalog, gmi, pg_temp']::text[]
              AND p.prosrc = $g17aj_expected_body${_LOCK_BODY}$g17aj_expected_body$
              AND (SELECT count(*) FROM pg_catalog.aclexplode(p.proacl) AS a
                    WHERE a.grantee <> p.proowner) = 1
              AND EXISTS (SELECT 1 FROM pg_catalog.aclexplode(p.proacl) AS a
                           WHERE a.grantee = 'gmi_authenticated_runtime'::regrole
                             AND a.privilege_type = 'EXECUTE'
                             AND NOT a.is_grantable)
        )
    """
    function_guard = (
        installed_function_guard
        if installed
        else "EXISTS (SELECT 1 FROM pg_catalog.pg_proc WHERE "
        "pronamespace = 'gmi'::regnamespace "
        "AND proname = 'lock_automatic_report_owner')"
    )
    return f"""
DO $g17aj_catalog$
DECLARE
    update_columns text[];
BEGIN
    SELECT coalesce(array_agg(c.attname::text ORDER BY c.attname), ARRAY[]::text[])
      INTO update_columns
      FROM pg_catalog.pg_attribute AS c
      CROSS JOIN LATERAL pg_catalog.aclexplode(c.attacl) AS a
     WHERE c.attrelid = 'gmi.automatic_reports'::regclass
       AND a.grantee = 'gmi_authenticated_runtime'::regrole
       AND a.privilege_type = 'UPDATE' AND NOT a.is_grantable;
    IF ({function_guard})
       OR update_columns <> ARRAY(
           SELECT value FROM unnest({expected_columns}) AS value ORDER BY value
       )
       OR EXISTS (
           SELECT 1 FROM pg_catalog.pg_class AS c
           CROSS JOIN LATERAL pg_catalog.aclexplode(c.relacl) AS a
           WHERE c.oid IN ('gmi.automatic_reports'::regclass,
                           'gmi.automatic_report_artifacts'::regclass)
             AND a.grantee <> c.relowner
             AND (a.grantee <> 'gmi_authenticated_runtime'::regrole
                  OR a.privilege_type NOT IN ('SELECT', 'INSERT', 'DELETE')
                  OR a.is_grantable)
       )
       OR (SELECT count(*) FROM pg_catalog.pg_class AS c
           CROSS JOIN LATERAL pg_catalog.aclexplode(c.relacl) AS a
           WHERE c.oid IN ('gmi.automatic_reports'::regclass,
                           'gmi.automatic_report_artifacts'::regclass)
             AND a.grantee = 'gmi_authenticated_runtime'::regrole
             AND a.privilege_type IN ('SELECT', 'INSERT', 'DELETE')
             AND NOT a.is_grantable) <> 6
       OR EXISTS (
           SELECT 1 FROM pg_catalog.pg_attribute AS c
           CROSS JOIN LATERAL pg_catalog.aclexplode(c.attacl) AS a
           WHERE c.attrelid IN ('gmi.automatic_reports'::regclass,
                                'gmi.automatic_report_artifacts'::regclass)
             AND (c.attrelid <> 'gmi.automatic_reports'::regclass
                  OR a.grantee <> 'gmi_authenticated_runtime'::regrole
                  OR a.privilege_type <> 'UPDATE' OR a.is_grantable
                  OR NOT c.attname::text = ANY({expected_columns}))
       )
       OR (SELECT count(*) FROM pg_catalog.pg_policy
            WHERE polrelid IN ('gmi.automatic_reports'::regclass,
                               'gmi.automatic_report_artifacts'::regclass))
          <> {expected_policies}
       OR (SELECT count(*) FROM pg_catalog.pg_policy AS p
            JOIN pg_catalog.pg_class AS c ON c.oid = p.polrelid
            WHERE p.polrelid IN ('gmi.automatic_reports'::regclass,
                                 'gmi.automatic_report_artifacts'::regclass)
              AND p.polpermissive
              AND p.polroles = ARRAY['gmi_authenticated_runtime'::regrole::oid]
              AND pg_catalog.regexp_replace(
                  pg_catalog.replace(pg_catalog.replace(pg_catalog.lower(
                      pg_catalog.pg_get_expr(coalesce(p.polqual, p.polwithcheck),
                                             p.polrelid)
                  ), 'pg_catalog.', ''), '::text', ''),
                  '[[:space:]()]', '', 'g'
              ) = $g17aj_expression${normalized_owner}$g17aj_expression$
              AND (
                  (p.polcmd = 'r' AND p.polname = c.relname || '_authenticated_select'
                   AND p.polqual IS NOT NULL AND p.polwithcheck IS NULL)
                  OR (p.polcmd = 'a'
                      AND p.polname = c.relname || '_authenticated_insert'
                      AND p.polqual IS NULL AND p.polwithcheck IS NOT NULL)
                  OR (p.polcmd = 'd'
                      AND p.polname = c.relname || '_authenticated_delete'
                      AND p.polqual IS NOT NULL AND p.polwithcheck IS NULL)
              )) <> 6
       OR (SELECT count(*) FROM pg_catalog.pg_policy AS p
            WHERE p.polrelid = 'gmi.automatic_reports'::regclass
              AND p.polname = 'automatic_reports_authenticated_retire'
              AND p.polcmd = 'w' AND p.polpermissive
              AND p.polroles = ARRAY['gmi_authenticated_runtime'::regrole::oid]
              AND pg_catalog.regexp_replace(
                  pg_catalog.replace(pg_catalog.replace(pg_catalog.lower(
                      pg_catalog.pg_get_expr(p.polqual, p.polrelid)
                  ), 'pg_catalog.', ''), '::text', ''),
                  '[[:space:]()]', '', 'g'
              ) = $g17aj_expression${normalized_using}$g17aj_expression$
              AND pg_catalog.regexp_replace(
                  pg_catalog.replace(pg_catalog.replace(pg_catalog.lower(
                      pg_catalog.pg_get_expr(p.polwithcheck, p.polrelid)
                  ), 'pg_catalog.', ''), '::text', ''),
                  '[[:space:]()]', '', 'g'
              ) = $g17aj_expression${normalized_check}$g17aj_expression$
          ) <> {int(installed)}
       OR EXISTS (
           SELECT 1 FROM pg_catalog.pg_default_acl AS d
           CROSS JOIN LATERAL pg_catalog.aclexplode(d.defaclacl) AS a
           WHERE d.defaclrole = 'gmi_auth_function_owner'::regrole
             AND d.defaclobjtype = 'f'
             AND d.defaclnamespace IN (0, 'gmi'::regnamespace)
             AND a.grantee <> d.defaclrole
       ) THEN
        RAISE EXCEPTION 'g17aj catalog precondition rejected';
    END IF;
END;
$g17aj_catalog$;
"""


def upgrade() -> None:
    """Create only the narrow lock, thirteen UPDATE columns and retire policy."""
    _assert_predecessor_hashes()
    op.execute(_executor_guard("g17ai0012"))
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute(_ROLE_GUARD)
    op.execute("LOCK TABLE gmi.automatic_reports IN ACCESS EXCLUSIVE MODE")
    op.execute("LOCK TABLE gmi.automatic_report_artifacts IN ACCESS EXCLUSIVE MODE")
    op.execute(_catalog_guard(installed=False))
    op.execute("SET LOCAL ROLE gmi_auth_function_owner")
    op.execute(_LOCK_FUNCTION)
    op.execute(
        "REVOKE ALL ON FUNCTION "
        + FUNCTION_SIGNATURE
        + " FROM PUBLIC, gmi_preauth_runtime, gmi_auth_runtime, "
        "gmi_operator_runtime, gmi_authenticated_runtime RESTRICT"
    )
    op.execute(
        "GRANT EXECUTE ON FUNCTION "
        + FUNCTION_SIGNATURE
        + " TO gmi_authenticated_runtime"
    )
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute(
        "GRANT UPDATE ("
        + ", ".join(RETIREMENT_COLUMNS)
        + ") ON TABLE gmi.automatic_reports TO gmi_authenticated_runtime"
    )
    op.execute(_RETIREMENT_POLICY)
    op.execute("SET LOCAL ROLE NONE")


def downgrade() -> None:
    """Preserve all rows, artifacts and tombstones while restoring G17AI ACLs."""
    _assert_predecessor_hashes()
    op.execute(_executor_guard("g17aj0013"))
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute(_ROLE_GUARD)
    op.execute("LOCK TABLE gmi.automatic_reports IN ACCESS EXCLUSIVE MODE")
    op.execute("LOCK TABLE gmi.automatic_report_artifacts IN ACCESS EXCLUSIVE MODE")
    op.execute(_catalog_guard(installed=True))
    op.execute(
        "REVOKE UPDATE ("
        + ", ".join(RETIREMENT_COLUMNS)
        + ") ON TABLE gmi.automatic_reports FROM gmi_authenticated_runtime RESTRICT"
    )
    op.execute(
        "DROP POLICY automatic_reports_authenticated_retire "
        "ON gmi.automatic_reports RESTRICT"
    )
    op.execute("SET LOCAL ROLE gmi_auth_function_owner")
    op.execute(
        "REVOKE EXECUTE ON FUNCTION "
        + FUNCTION_SIGNATURE
        + " FROM gmi_authenticated_runtime RESTRICT"
    )
    op.execute("DROP FUNCTION " + FUNCTION_SIGNATURE + " RESTRICT")
    op.execute("SET LOCAL ROLE NONE")
