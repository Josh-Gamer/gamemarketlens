from __future__ import annotations

import ast
import hashlib
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory

BACKEND_ROOT = Path(__file__).resolve().parents[2]
VERSIONS = BACKEND_ROOT / "alembic" / "versions"
MIGRATION = VERSIONS / ("g16n0007_add_existing_binding_sign_in_and_repeat_session.py")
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
    "g16l0006_add_verified_activation_and_first_session.py": (
        "d98c6f206dbede7cfdb122842cf7f5f60b481e53e812c3f5af8ba63c2ebc7564"
    ),
}


def _source() -> str:
    return MIGRATION.read_text(encoding="utf-8")


def test_revision_is_the_single_linear_g16n_head_and_history_is_immutable() -> None:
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
        "revision": "g16n0007",
        "down_revision": "g16l0006",
        "branch_labels": None,
        "depends_on": None,
    }
    script = ScriptDirectory.from_config(Config(str(BACKEND_ROOT / "alembic.ini")))
    assert tuple(script.get_heads()) == ("g16n0007",)
    assert len(list(script.walk_revisions())) == 7
    for name, expected in HISTORICAL_HASHES.items():
        assert hashlib.sha256((VERSIONS / name).read_bytes()).hexdigest() == expected


def test_exact_relational_and_constraint_delta_is_literal() -> None:
    source = _source()
    for column in (
        "sign_in_user_id uuid",
        "sign_in_external_identity_id uuid",
        "sign_in_session_id uuid",
        "sign_in_replay_digest bytea",
    ):
        assert source.count(f"ADD COLUMN {column}") == 1
    assert "ix_application_sessions_user_active_order" in source
    assert "user_id, last_seen_at, created_at, session_id" in source
    assert "WHERE revoked_at IS NULL" in source
    assert "ck_oidc_authorization_attempts_completion_linkage" in source
    assert "ck_oidc_authorization_attempts_sign_in_replay_digest_32" in source
    for constraint in (
        "ck_security_audit_events_name",
        "ck_security_audit_events_reason",
        "ck_security_audit_events_intent",
        "ck_security_audit_events_attempt",
        "ck_security_audit_events_subject_links",
    ):
        assert source.count(f"DROP CONSTRAINT {constraint} RESTRICT") == 2
    for value in (
        "'expired'",
        "'state_mismatch'",
        "'callback_rejected'",
        "'provider_unavailable'",
        "'provider_rejected'",
        "'token_validation_failed'",
        "'sealed_verifier_unavailable'",
        "'registration_paused'",
        "'activation_intent_rejected'",
        "'identity_conflict'",
        "'normalized_email_conflict'",
        "'account_unavailable'",
        "'session_issuance_conflict'",
        "'sign_in_intent_rejected'",
        "'identity_not_found'",
        "'session_capacity_reached'",
    ):
        assert value in source
    for event in (
        "oidc_authorization_started",
        "self_registration_started",
        "oidc_authorization_consumed",
        "oidc_callback_failed",
        "self_registration_completed",
        "account_activated",
        "session_issued",
        "self_registration_failed",
        "login_succeeded",
        "login_failed",
    ):
        assert f"'{event}'" in source


def test_exact_function_signature_results_hardening_and_lock_order() -> None:
    source = _source()
    signature = source[source.index("CREATE FUNCTION gmi.sign_in") :]
    parameters = signature[signature.index("(") + 1 : signature.index(")\nRETURNS")]
    assert tuple(
        line.strip().split()[0] for line in parameters.splitlines() if line.strip()
    ) == (
        "p_authorization_attempt_id",
        "p_provider_subject",
        "p_normalized_email",
        "p_identity_lock_key",
        "p_email_lock_key",
        "p_user_session_set_lock_key",
        "p_session_digest_lock_key",
        "p_expected_external_identity_id",
        "p_expected_user_id",
        "p_session_id",
        "p_session_token_hash",
        "p_sign_in_replay_digest",
        "p_safe_client_metadata",
        "p_observed_at",
        "p_login_succeeded_event_id",
        "p_session_issued_event_id",
        "p_login_failed_event_id",
        "p_correlation_id",
    )
    returns = signature[
        signature.index("RETURNS TABLE (") : signature.index(")\nLANGUAGE")
    ]
    assert tuple(
        line.strip().split()[0] for line in returns.splitlines()[1:] if line.strip()
    ) == (
        "outcome",
        "authorization_attempt_id",
        "user_id",
        "external_identity_id",
        "session_id",
        "signed_in_at",
        "session_created_at",
        "idle_expires_at",
        "absolute_expires_at",
        "replayed",
    )
    for token in (
        "LANGUAGE plpgsql",
        "VOLATILE",
        "PARALLEL UNSAFE",
        "STRICT",
        "SECURITY DEFINER",
        "SET search_path = pg_catalog, gmi, pg_temp",
        "FROM PUBLIC",
        "TO gmi_auth_runtime",
    ):
        assert token in signature
    locks = [
        "LOCK TABLE gmi.application_sessions IN ACCESS EXCLUSIVE MODE;",
        "LOCK TABLE gmi.authentication_control_state IN ACCESS EXCLUSIVE MODE;",
        "LOCK TABLE gmi.external_identities IN ACCESS EXCLUSIVE MODE;",
        "LOCK TABLE gmi.oidc_authorization_attempts IN ACCESS EXCLUSIVE MODE;",
        "LOCK TABLE gmi.security_audit_events IN ACCESS EXCLUSIVE MODE;",
        "LOCK TABLE gmi.users IN ACCESS EXCLUSIVE MODE;",
    ]
    first = source.index(locks[0])
    assert [source.index(lock, first) for lock in locks] == sorted(
        source.index(lock, first) for lock in locks
    )


def test_acl_inventory_preconditions_and_zero_policy_delta_are_exact() -> None:
    source = _source()
    for grant in (
        "GRANT SELECT (\n    sign_in_user_id",
        "GRANT UPDATE (\n    sign_in_user_id",
        "GRANT UPDATE (normalized_email, email_verified)",
    ):
        assert source.count(grant) == 1
    for inventory in (
        "column_count <> 65",
        "index_count <> 30",
        "policy_count <> 25",
        "function_count <> 7",
        "column_count <> 69",
        "index_count <> 31",
        "function_count <> 8",
    ):
        assert inventory in source
    upper = source.upper()
    for forbidden in (
        "CREATE ROLE",
        "ALTER ROLE",
        "DROP ROLE",
        "CREATE POLICY",
        "ALTER POLICY",
        "DROP POLICY",
        "EXECUTE FORMAT",
        "IF EXISTS",
        "IF NOT EXISTS",
        "CASCADE",
        "REASSIGN OWNED",
        "DROP OWNED",
    ):
        assert forbidden not in upper


def test_hard_cap_replay_audit_and_preserving_downgrade_are_literal() -> None:
    source = _source()
    for token in (
        "active_session_count >= 10",
        "session_capacity_reached",
        "INTERVAL '12 hours'",
        "INTERVAL '30 days'",
        "replayed boolean",
        "login_succeeded",
        "login_failed",
        "attempt.sign_in_replay_digest IS DISTINCT FROM",
        "DROP FUNCTION gmi.sign_in_existing_binding_and_issue_application_session",
        "DROP INDEX gmi.ix_application_sessions_user_active_order RESTRICT",
        "g16n downgrade has incompatible sign-in state",
        "column_count <> 65 OR index_count <> 30",
    ):
        assert token in source
    assert "UPDATE gmi.application_sessions" not in source
    assert "DELETE FROM gmi.application_sessions" not in source
    assert "TRUNCATE" not in source.upper()


def test_module_docstring_corrections_are_exact() -> None:
    gateway = (
        BACKEND_ROOT / "src/game_market_intel/storage/postgresql/auth_gateway.py"
    ).read_text(encoding="utf-8")
    models = (
        BACKEND_ROOT / "src/game_market_intel/storage/postgresql/auth_models.py"
    ).read_text(encoding="utf-8")
    assert gateway.startswith(
        '"""Function-only PostgreSQL gateway for bounded authentication persistence."""'
    )
    assert models.startswith(
        '"""Adapter-private PostgreSQL mappings for bounded authentication '
        'persistence."""'
    )
    assert "AuthDB-1 surface" not in gateway
    assert "AuthDB-1 mappings" not in models
