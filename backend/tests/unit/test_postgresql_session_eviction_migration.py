from __future__ import annotations

import ast
import hashlib
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory

BACKEND_ROOT = Path(__file__).resolve().parents[2]
MIGRATION_PATH = (
    BACKEND_ROOT / "alembic/versions/g16p0008_add_stable_session_eviction.py"
)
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
    "g16n0007_add_existing_binding_sign_in_and_repeat_session.py": (
        "92740dd7386e2662ac7f7e17b27a9766bb7d92d350b6d0e17a9da214bd9f00f8"
    ),
}


def _source() -> str:
    return MIGRATION_PATH.read_text(encoding="utf-8")


def test_revision_is_exact_linear_g16p_head() -> None:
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
        "revision": "g16p0008",
        "down_revision": "g16n0007",
        "branch_labels": None,
        "depends_on": None,
    }
    script = ScriptDirectory.from_config(Config(str(BACKEND_ROOT / "alembic.ini")))
    assert tuple(script.get_heads()) == ("r6cr0184",)
    assert tuple(script.get_bases()) == ("g16b0001",)
    assert len(tuple(script.walk_revisions())) == 183


def test_historical_migration_hashes_are_immutable() -> None:
    versions = BACKEND_ROOT / "alembic/versions"
    assert {
        name: hashlib.sha256((versions / name).read_bytes()).hexdigest()
        for name in HISTORICAL_HASHES
    } == HISTORICAL_HASHES


def test_migration_has_zero_structural_role_and_policy_delta() -> None:
    source = _source()
    forbidden = (
        "CREATE TABLE",
        "DROP TABLE",
        "ADD COLUMN",
        "DROP COLUMN",
        "CREATE INDEX",
        "DROP INDEX",
        "CREATE POLICY",
        "DROP POLICY",
        "ALTER POLICY",
        "CREATE ROLE",
        "ALTER ROLE",
        "DROP ROLE",
        "GRANT gmi_",
        "REVOKE gmi_",
        "CREATE DATABASE",
        "DROP DATABASE",
        "CREATE OR REPLACE FUNCTION",
    )
    for token in forbidden:
        assert token not in source
    assert source.count("GRANT UPDATE (revoked_at, revocation_reason)") == 1
    assert source.count("REVOKE UPDATE (revoked_at, revocation_reason)") == 1


def test_same_function_signature_and_neutral_seventeenth_argument_are_exact() -> None:
    source = _source()
    function_name = "gmi.sign_in_existing_binding_and_issue_application_session("
    assert source.count(f"CREATE FUNCTION {function_name}") == 2
    assert source.count(f"DROP FUNCTION {function_name}") == 2
    assert source.count(") RESTRICT;") >= 2
    assert "p_terminal_event_id uuid" in source
    assert "p_login_failed_event_id uuid" in source
    assert "p_terminal_event_id uuid" in source[source.index("def upgrade") :]
    assert "RETURNS TABLE (" in source
    for field in (
        "outcome text",
        "authorization_attempt_id uuid",
        "user_id uuid",
        "external_identity_id uuid",
        "session_id uuid",
        "signed_in_at timestamptz",
        "session_created_at timestamptz",
        "idle_expires_at timestamptz",
        "absolute_expires_at timestamptz",
        "replayed boolean",
    ):
        assert field in source
    assert "PARALLEL UNSAFE" in source
    assert "STRICT" in source
    assert "SECURITY DEFINER" in source
    assert "SET search_path = pg_catalog, gmi, pg_temp" in source


def test_exact_audit_constraints_and_new_event_are_present() -> None:
    source = _source()
    for name in (
        "ck_security_audit_events_name",
        "ck_security_audit_events_reason",
        "ck_security_audit_events_intent",
        "ck_security_audit_events_attempt",
        "ck_security_audit_events_subject_links",
    ):
        assert source.count(f"DROP CONSTRAINT {name} RESTRICT") == 2
        assert source.count(f"ADD CONSTRAINT {name}") == 2
    assert "'session_evicted'" in source
    assert "'session_capacity_eviction'" in source
    assert "p_terminal_event_id, p_observed_at" in source
    assert "p_expected_user_id, NULL, victim_session.session_id" in source


def test_protocol_transition_guard_and_lexical_locks_are_exact() -> None:
    source = _source()
    guard = (
        "attempt.intent = 'sign_in'\n"
        "           AND attempt.completed_at IS NULL\n"
        "           AND attempt.failed_at IS NULL\n"
        "           AND (attempt.consumed_at IS NOT NULL\n"
        "                OR attempt.expires_at > transaction_timestamp())"
    )
    assert source.count(guard) == 4
    locks = (
        "LOCK TABLE gmi.application_sessions IN ACCESS EXCLUSIVE MODE;",
        "LOCK TABLE gmi.authentication_control_state IN ACCESS EXCLUSIVE MODE;",
        "LOCK TABLE gmi.external_identities IN ACCESS EXCLUSIVE MODE;",
        "LOCK TABLE gmi.oidc_authorization_attempts IN ACCESS EXCLUSIVE MODE;",
        "LOCK TABLE gmi.security_audit_events IN ACCESS EXCLUSIVE MODE;",
        "LOCK TABLE gmi.users IN ACCESS EXCLUSIVE MODE;",
    )
    first = tuple(source.index(lock) for lock in locks)
    assert first == tuple(sorted(first))


def test_count_branches_victim_order_and_mutation_are_exact() -> None:
    source = _source()
    assert "IF active_session_count > 10 THEN" in source
    assert "ELSIF active_session_count = 10 THEN" in source
    assert "active_session_count >= 10" in source  # restored G16O downgrade body
    assert (
        "ORDER BY session_row.last_seen_at, session_row.created_at,\n"
        "                  session_row.session_id"
    ) in source
    assert "LIMIT 1;" in source
    assert (
        "SET revoked_at = p_observed_at,\n"
        "                   revocation_reason = 'session_capacity_eviction'"
    ) in source
    assert "GET DIAGNOSTICS matching_row_count = ROW_COUNT;" in source
    assert "DELETE FROM gmi.application_sessions" not in source
    assert "SKIP LOCKED" not in source


def test_replay_has_historical_and_v2_eviction_branches() -> None:
    source = _source()
    assert "terminal_audit_count NOT IN (2, 3)" in source
    assert "terminal_audit_count = 2" in source
    assert "terminal_audit_count = 3" in source
    assert "victim.revoked_at = attempt.completed_at" in source
    assert (
        "victim.revocation_reason\n"
        "                            = 'session_capacity_eviction'"
    ) in source
    assert "'session_capacity_reached'" in source
    assert "attempt.sign_in_replay_digest IS DISTINCT FROM" in source
    assert "USING ERRCODE = '23505'" in source


def test_downgrade_is_preserve_compatible_and_fail_closed() -> None:
    source = _source()
    downgrade = source[source.index("def downgrade") :]
    assert "event_name = 'session_evicted'" in downgrade
    assert "revocation_reason = 'session_capacity_eviction'" in downgrade
    assert "DROP FUNCTION" in downgrade
    assert "p_login_failed_event_id uuid" in downgrade
    assert "DELETE FROM" not in downgrade
    assert "TRUNCATE" not in downgrade
    assert "CASCADE" not in source
    assert "IF EXISTS" not in source
    assert "IF NOT EXISTS" not in source
    assert "CREATE OR REPLACE FUNCTION" not in source
