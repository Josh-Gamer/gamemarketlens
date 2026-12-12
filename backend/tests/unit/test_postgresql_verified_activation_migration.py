from __future__ import annotations

import ast
import hashlib
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory

BACKEND_ROOT = Path(__file__).resolve().parents[2]
VERSIONS = BACKEND_ROOT / "alembic" / "versions"
MIGRATION = VERSIONS / "g16l0006_add_verified_activation_and_first_session.py"

HISTORICAL_HASHES = {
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
}


def _source() -> str:
    return MIGRATION.read_text(encoding="utf-8")


def test_revision_is_the_single_linear_g16l_head_and_history_is_immutable() -> None:
    tree = ast.parse(_source())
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
        "revision": "g16l0006",
        "down_revision": "g16j0005",
        "branch_labels": None,
        "depends_on": None,
    }
    config = Config(str(BACKEND_ROOT / "alembic.ini"))
    script = ScriptDirectory.from_config(config)
    assert tuple(script.get_heads()) == ("r6rr0155",)
    assert len(tuple(script.walk_revisions())) == 154
    for filename, expected in HISTORICAL_HASHES.items():
        assert (
            hashlib.sha256((VERSIONS / filename).read_bytes()).hexdigest() == expected
        )


def test_upgrade_has_exact_table_columns_constraints_indexes_and_inventory() -> None:
    source = _source()
    assert source.count("CREATE TABLE gmi.authentication_control_state") == 1
    for column in (
        "singleton_id smallint NOT NULL",
        "registration_enabled boolean NOT NULL",
        "version bigint NOT NULL",
        "created_at timestamptz NOT NULL",
        "changed_at timestamptz NOT NULL",
        "changed_by uuid",
        "change_reason text",
        "activation_user_id uuid",
        "activation_external_identity_id uuid",
        "activation_session_id uuid",
        "activation_replay_digest bytea",
        "subject_user_id uuid",
        "external_identity_id uuid",
        "application_session_id uuid",
    ):
        assert column in source
    for constraint in (
        "pk_authentication_control_state",
        "ck_authentication_control_state_singleton",
        "ck_authentication_control_state_version",
        "ck_authentication_control_state_time",
        "ck_authentication_control_state_change",
        "uq_external_identities_user_id",
        "uq_external_identities_normalized_email",
        "ck_external_identities_issuer_auth_lexical",
        "ck_external_identities_subject_auth_lexical",
        "ck_external_identities_normalized_email_auth_lexical",
        "ck_oidc_authorization_attempts_activation_replay_digest_32",
        "ck_oidc_authorization_attempts_activation_linkage",
        "ck_security_audit_events_subject_links",
    ):
        assert constraint in source
    for index in (
        "ix_security_audit_events_subject_user",
        "ix_security_audit_events_external_identity",
        "ix_security_audit_events_application_session",
    ):
        assert source.count(f"CREATE INDEX {index}") == 1
    for exact_count in (
        "table_count <> 6",
        "column_count <> 65",
        "index_count <> 30",
        "policy_count <> 25",
        "function_count <> 7",
    ):
        assert exact_count in source


def test_rls_acl_and_activation_function_contract_are_exact() -> None:
    source = _source()
    policies = (
        "rls_users_auth_function_select",
        "rls_users_auth_function_insert",
        "rls_users_auth_function_update",
        "rls_external_identities_auth_function_select",
        "rls_external_identities_auth_function_insert",
        "rls_external_identities_auth_function_update",
        "rls_application_sessions_auth_function_select",
        "rls_application_sessions_auth_function_insert",
        "rls_application_sessions_auth_function_update",
        "rls_authentication_control_state_auth_function_select",
        "rls_authentication_control_state_auth_function_update",
    )
    for policy in policies:
        assert source.count(f"CREATE POLICY {policy}") == 1
        assert source.count(f"DROP POLICY {policy}") == 1
    signature = (
        "uuid, text, text, bigint, bigint, bigint, uuid, uuid, uuid, bytea, bytea, "
        "jsonb, timestamptz, uuid, uuid, uuid, uuid, uuid"
    )
    assert (
        source.count("CREATE FUNCTION gmi.activate_verified_self_registered_account(")
        == 1
    )
    assert signature in " ".join(source.split())
    assert "RETURNS TABLE (" in source
    for output in (
        "outcome text",
        "authorization_attempt_id uuid",
        "user_id uuid",
        "external_identity_id uuid",
        "session_id uuid",
        "activated_at timestamptz",
        "session_created_at timestamptz",
        "idle_expires_at timestamptz",
        "absolute_expires_at timestamptz",
        "replayed boolean",
    ):
        assert output in source
    assert "LANGUAGE plpgsql" in source
    assert "VOLATILE" in source
    assert "PARALLEL UNSAFE" in source
    assert "STRICT" in source
    assert "SECURITY DEFINER" in source
    assert "SET search_path = pg_catalog, gmi, pg_temp" in source
    assert "SET LOCAL ROLE gmi_auth_function_owner" in source
    assert "FROM PUBLIC" in source
    assert "TO gmi_auth_runtime" in source


def test_function_locking_replay_and_failure_categories_are_bounded() -> None:
    source = _source()
    function_source = source.split(
        "CREATE FUNCTION gmi.activate_verified_self_registered_account(", 1
    )[1].split(
        "REVOKE EXECUTE ON FUNCTION gmi.activate_verified_self_registered_account(",
        1,
    )[0]
    normalized = " ".join(function_source.split())
    ordered_tokens = (
        (
            "WHERE candidate.authorization_attempt_id = "
            "p_authorization_attempt_id FOR UPDATE"
        ),
        "pg_advisory_xact_lock(1196247297, 1)",
        "WHERE control.singleton_id = 1 FOR SHARE",
        "pg_advisory_xact_lock(p_identity_lock_key)",
        "pg_advisory_xact_lock(p_email_lock_key)",
        "ORDER BY account.user_id FOR UPDATE",
        "pg_advisory_xact_lock(p_session_lock_key)",
        "ORDER BY session_row.session_id FOR UPDATE",
        "pg_advisory_xact_lock(event_lock_key)",
    )
    positions = [normalized.index(token) for token in ordered_tokens]
    assert positions == sorted(positions)
    for category in (
        "registration_paused",
        "activation_intent_rejected",
        "identity_conflict",
        "normalized_email_conflict",
        "account_unavailable",
        "session_issuance_conflict",
    ):
        assert category in source
    assert "activation_replay_digest = p_activation_replay_digest" in source
    assert "ERRCODE = '23505'" in source
    assert "ERRCODE = '23514'" in source
    assert "INTERVAL '12 hours'" in source
    assert "INTERVAL '30 days'" in source


def test_upgrade_and_untouched_downgrade_are_literal_and_nonconditional() -> None:
    source = _source()
    upper = source.upper()
    for forbidden in (
        "IF EXISTS",
        "IF NOT EXISTS",
        "CASCADE",
        "CREATE ROLE",
        "ALTER ROLE",
        "DROP ROLE",
        "EXECUTE FORMAT",
    ):
        assert forbidden not in upper
    assert "completed_at IS NOT NULL" in source
    assert "changed_by IS NULL" in source
    assert "changed_reason IS NULL" not in source
    assert "control.change_reason IS NULL" in source
    assert "DROP FUNCTION gmi.activate_verified_self_registered_account(" in source
    assert ") RESTRICT;" in source
    assert "DROP TABLE gmi.authentication_control_state RESTRICT" in source
    assert "SET LOCAL ROLE NONE" in source
    for count in (
        "table_count <> 5",
        "column_count <> 51",
        "index_count <> 24",
        "policy_count <> 14",
        "function_count <> 6",
    ):
        assert count in source
