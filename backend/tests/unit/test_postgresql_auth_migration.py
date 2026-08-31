from __future__ import annotations

import ast
from pathlib import Path

MIGRATION = (
    Path(__file__).resolve().parents[2]
    / "alembic/versions/g16j0005_add_oidc_attempt_and_security_audit_foundation.py"
)
G16O_MIGRATION = (
    Path(__file__).resolve().parents[2]
    / "alembic/versions/g16n0007_add_existing_binding_sign_in_and_repeat_session.py"
)
G16Q_MIGRATION = (
    Path(__file__).resolve().parents[2]
    / "alembic/versions/g16p0008_add_stable_session_eviction.py"
)


def test_migration_identity_and_linear_parent_are_exact() -> None:
    tree = ast.parse(MIGRATION.read_text(encoding="utf-8"))
    assignments = {
        node.target.id: ast.literal_eval(node.value)
        for node in tree.body
        if isinstance(node, ast.AnnAssign)
        and isinstance(node.target, ast.Name)
        and node.value is not None
        and node.target.id
        in {"revision", "down_revision", "branch_labels", "depends_on"}
    }
    assert assignments == {
        "revision": "g16j0005",
        "down_revision": "g16i0004",
        "branch_labels": None,
        "depends_on": None,
    }
    assert G16Q_MIGRATION.is_file()
    assert 'down_revision: str | Sequence[str] | None = "g16n0007"' in (
        G16Q_MIGRATION.read_text(encoding="utf-8")
    )


def test_exact_tables_functions_policies_and_hardening_are_present() -> None:
    source = MIGRATION.read_text(encoding="utf-8")
    assert source.count("CREATE TABLE gmi.oidc_authorization_attempts") == 1
    assert source.count("CREATE TABLE gmi.security_audit_events") == 1
    for function in (
        "create_oidc_authorization_attempt",
        "consume_oidc_authorization_attempt",
        "record_oidc_authorization_attempt_failure",
        "cleanup_oidc_authorization_attempts",
    ):
        assert source.count(f"CREATE FUNCTION gmi.{function}(") == 1
        assert f"REVOKE EXECUTE ON FUNCTION gmi.{function}(" in source
        assert f"GRANT EXECUTE ON FUNCTION gmi.{function}(" in source
        assert f"DROP FUNCTION gmi.{function}(" in source
    policies = (
        "rls_oidc_authorization_attempts_auth_function_select",
        "rls_oidc_authorization_attempts_auth_function_insert",
        "rls_oidc_authorization_attempts_auth_function_update",
        "rls_oidc_authorization_attempts_auth_function_delete",
        "rls_security_audit_events_auth_function_select",
        "rls_security_audit_events_auth_function_insert",
    )
    assert all(f"CREATE POLICY {name}" in source for name in policies)
    assert source.count("ENABLE ROW LEVEL SECURITY") == 2
    assert source.count("FORCE ROW LEVEL SECURITY") == 2
    assert source.count("SECURITY DEFINER") == 4
    assert source.count("SET search_path = pg_catalog, gmi, pg_temp") == 4


def test_migration_has_no_forbidden_ddl_or_dynamic_sql() -> None:
    source = MIGRATION.read_text(encoding="utf-8").upper()
    forbidden = (
        "CREATE ROLE",
        "ALTER ROLE",
        "DROP ROLE",
        "IF EXISTS",
        "IF NOT EXISTS",
        "CASCADE",
        "EXECUTE FORMAT",
        "EXECUTE IMMEDIATE",
        "CREATE EXTENSION",
    )
    assert not any(fragment in source for fragment in forbidden)
    assert "REQUIRE EMPTY AUTH TABLES" not in source
    assert "G16J DOWNGRADE REQUIRES EMPTY AUTH TABLES" in source


def test_exact_inventory_and_storage_boundaries_are_frozen_in_source() -> None:
    source = MIGRATION.read_text(encoding="utf-8")
    assert "octet_length(handle_digest) = 32" in source
    assert "octet_length(state_digest) = 32" in source
    assert "octet_length(nonce_digest) = 32" in source
    assert "octet_length(sealed_pkce_verifier) = 61" in source
    assert "get_byte(sealed_pkce_verifier, 0) = 1" in source
    assert "expires_at = created_at + INTERVAL '8 minutes'" in source
    assert "FOR UPDATE SKIP LOCKED" in source
    assert "p_max_rows NOT BETWEEN 1 AND 500" in source
    assert "policy_count <> 14" in source
    assert "function_count <> 6" in source


def test_premature_consume_is_generic_rejection_not_expiry_mutation() -> None:
    source = MIGRATION.read_text(encoding="utf-8")

    assert "AND p_observed_at >= attempt.expires_at THEN" in source
    assert "OR p_observed_at < attempt.created_at" not in source


def test_g16o_extends_the_immutable_authdb1_revision_linearly() -> None:
    historical = MIGRATION.read_bytes()
    successor = G16O_MIGRATION.read_text(encoding="utf-8")

    assert b'revision: str = "g16j0005"' in historical
    assert 'down_revision: str | Sequence[str] | None = "g16l0006"' in successor
    assert "g16j0005_add_oidc_attempt_and_security_audit_foundation" not in successor
