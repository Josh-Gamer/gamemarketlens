from __future__ import annotations

from typing import cast

from sqlalchemy import CheckConstraint, Table, UniqueConstraint
from sqlalchemy.dialects.postgresql import BYTEA
from sqlalchemy.orm import RelationshipProperty

from game_market_intel.storage.postgresql import (
    AUTH_DIGEST_BYTE_LENGTH,
    AUTHENTICATION_CONTROL_SINGLETON_ID,
    EXISTING_BINDING_SIGN_IN_FAILURE_CATEGORIES,
    OIDC_AUTHORIZATION_FAILURE_CATEGORIES,
    POSTGRESQL_METADATA,
    SEALED_PKCE_ENVELOPE_BYTE_LENGTH,
    SELF_REGISTRATION_ACTIVATION_FAILURE_CATEGORIES,
    AuthenticationControlStateRow,
    OidcAuthorizationAttemptRow,
    SecurityAuditEventRow,
)


def test_auth_mappings_have_exact_tables_and_columns() -> None:
    assert AUTH_DIGEST_BYTE_LENGTH == 32
    assert SEALED_PKCE_ENVELOPE_BYTE_LENGTH == 61
    assert AUTHENTICATION_CONTROL_SINGLETON_ID == 1
    assert OIDC_AUTHORIZATION_FAILURE_CATEGORIES == (
        "expired",
        "state_mismatch",
        "callback_rejected",
        "provider_unavailable",
        "provider_rejected",
        "token_validation_failed",
        "sealed_verifier_unavailable",
        "registration_paused",
        "activation_intent_rejected",
        "identity_conflict",
        "normalized_email_conflict",
        "account_unavailable",
        "session_issuance_conflict",
        "sign_in_intent_rejected",
        "identity_not_found",
        "session_capacity_reached",
    )
    assert SELF_REGISTRATION_ACTIVATION_FAILURE_CATEGORIES == (
        "registration_paused",
        "activation_intent_rejected",
        "identity_conflict",
        "normalized_email_conflict",
        "account_unavailable",
        "session_issuance_conflict",
    )
    assert EXISTING_BINDING_SIGN_IN_FAILURE_CATEGORIES == (
        "sign_in_intent_rejected",
        "identity_not_found",
        "account_unavailable",
        "normalized_email_conflict",
        "session_issuance_conflict",
        "session_capacity_reached",
    )
    expected = {
        "authentication_control_state": (
            "singleton_id",
            "registration_enabled",
            "version",
            "created_at",
            "changed_at",
            "changed_by",
            "change_reason",
        ),
        "oidc_authorization_attempts": (
            "authorization_attempt_id",
            "handle_digest",
            "provider_issuer",
            "client_identity",
            "intent",
            "state_digest",
            "nonce_digest",
            "sealed_pkce_verifier",
            "sealing_key_id",
            "return_destination",
            "created_at",
            "expires_at",
            "consumed_at",
            "completed_at",
            "failed_at",
            "failure_category",
            "correlation_id",
            "activation_user_id",
            "activation_external_identity_id",
            "activation_session_id",
            "activation_replay_digest",
            "sign_in_user_id",
            "sign_in_external_identity_id",
            "sign_in_session_id",
            "sign_in_replay_digest",
        ),
        "security_audit_events": (
            "security_audit_event_id",
            "occurred_at",
            "event_name",
            "outcome",
            "reason_code",
            "authorization_attempt_id",
            "provider_alias",
            "intent",
            "correlation_id",
            "subject_user_id",
            "external_identity_id",
            "application_session_id",
        ),
    }
    for name, columns in expected.items():
        table = POSTGRESQL_METADATA.tables[f"gmi.{name}"]
        assert tuple(table.columns.keys()) == columns
        assert table.schema == "gmi"


def test_attempt_indexes_uniques_checks_and_binary_types_are_exact() -> None:
    table = OidcAuthorizationAttemptRow.__table__
    assert isinstance(table, Table)
    assert {index.name for index in table.indexes} == {
        "uq_oidc_authorization_attempts_envelope_nonce",
        "ix_oidc_authorization_attempts_active_expiry",
        "ix_oidc_authorization_attempts_consumed_pending",
        "ix_oidc_authorization_attempts_completed",
        "ix_oidc_authorization_attempts_failed",
        "ix_oidc_authorization_attempts_correlation",
    }
    assert {
        constraint.name
        for constraint in table.constraints
        if isinstance(constraint, UniqueConstraint)
    } == {
        "uq_oidc_authorization_attempts_handle_digest",
        "uq_oidc_authorization_attempts_state_digest",
        "uq_oidc_authorization_attempts_nonce_digest",
    }
    checks = " ".join(
        str(constraint.sqltext)
        for constraint in table.constraints
        if isinstance(constraint, CheckConstraint)
    )
    assert "octet_length(sealed_pkce_verifier) = 61" in checks
    assert "get_byte(sealed_pkce_verifier, 0) = 1" in checks
    assert "octet_length(activation_replay_digest) = 32" in checks
    assert "octet_length(sign_in_replay_digest) = 32" in checks
    assert "activation_user_id IS NOT NULL" in checks
    assert "sign_in_user_id IS NOT NULL" in checks
    assert "intent IN ('sign_up', 'operator_step_up')" in checks
    for column in (
        "handle_digest",
        "state_digest",
        "nonce_digest",
        "sealed_pkce_verifier",
    ):
        assert isinstance(table.c[column].type, BYTEA)


def test_audit_is_minimal_append_only_shape_without_relationships_or_foreign_keys() -> (
    None
):
    table = SecurityAuditEventRow.__table__
    assert isinstance(table, Table)
    assert not table.foreign_keys
    assert {index.name for index in table.indexes} == {
        "ix_security_audit_events_occurred",
        "ix_security_audit_events_correlation",
        "ix_security_audit_events_attempt",
        "ix_security_audit_events_name",
        "ix_security_audit_events_subject_user",
        "ix_security_audit_events_external_identity",
        "ix_security_audit_events_application_session",
    }
    for mapped in (
        AuthenticationControlStateRow,
        OidcAuthorizationAttemptRow,
        SecurityAuditEventRow,
    ):
        assert not any(
            isinstance(attribute, RelationshipProperty)
            for attribute in mapped.__mapper__.attrs
        )
        assert all(column.default is None for column in mapped.__table__.columns)
        assert all(column.server_default is None for column in mapped.__table__.columns)


def test_audit_constraints_include_the_exact_session_eviction_shape() -> None:
    table = cast(Table, SecurityAuditEventRow.__table__)
    checks = {
        constraint.name: str(constraint.sqltext)
        for constraint in table.constraints
        if isinstance(constraint, CheckConstraint)
    }
    assert set(checks) >= {
        "ck_security_audit_events_name",
        "ck_security_audit_events_reason",
        "ck_security_audit_events_intent",
        "ck_security_audit_events_attempt",
        "ck_security_audit_events_subject_links",
    }
    combined = " ".join(checks.values())
    assert combined.count("session_evicted") >= 5
    assert "session_capacity_eviction" in combined
    assert "outcome = 'succeeded'" in combined
    assert "intent = 'sign_in'" in combined
    assert "subject_user_id IS NOT NULL" in combined
    assert "external_identity_id IS NULL" in combined
    assert "application_session_id IS NOT NULL" in combined


def test_audit_constraints_include_exact_current_session_lifecycle_shapes() -> None:
    table = cast(Table, SecurityAuditEventRow.__table__)
    checks = {
        constraint.name: str(constraint.sqltext)
        for constraint in table.constraints
        if isinstance(constraint, CheckConstraint)
    }
    assert checks["ck_security_audit_events_provider"] == "provider_alias = 'auth0'"
    assert table.c.provider_alias.nullable is False
    combined = " ".join(checks.values())
    assert combined.count("session_touched") >= 5
    assert combined.count("session_revoked") >= 5
    assert "reason_code IN ('user_logout', 'user_revoked_session')" in combined
    assert combined.count("all_sessions_revoked") >= 5
    assert "reason_code = 'user_revoked_all_sessions'" in combined
    assert "authorization_attempt_id IS NULL" in combined
    assert "intent IS NULL" in combined
    assert "subject_user_id IS NOT NULL" in combined
    assert "external_identity_id IS NULL" in combined
    assert "application_session_id IS NOT NULL" in combined


def test_audit_constraints_include_exact_session_rotation_shape() -> None:
    table = cast(Table, SecurityAuditEventRow.__table__)
    checks = {
        constraint.name: str(constraint.sqltext)
        for constraint in table.constraints
        if isinstance(constraint, CheckConstraint)
    }
    assert checks["ck_security_audit_events_provider"] == "provider_alias = 'auth0'"
    assert table.c.provider_alias.nullable is False
    combined = " ".join(checks.values())
    assert combined.count("session_rotated") >= 5
    assert "outcome = 'succeeded' AND reason_code IS NULL" in combined
    assert "authorization_attempt_id IS NULL" in combined
    assert "intent IS NULL" in combined
    assert "subject_user_id IS NOT NULL" in combined
    assert "external_identity_id IS NULL" in combined
    assert "application_session_id IS NOT NULL" in combined


def test_registration_control_singleton_shape_and_constraints_are_exact() -> None:
    table = AuthenticationControlStateRow.__table__
    assert isinstance(table, Table)
    assert not table.foreign_keys
    assert not table.indexes
    assert {constraint.name for constraint in table.constraints} == {
        "pk_authentication_control_state",
        "ck_authentication_control_state_singleton",
        "ck_authentication_control_state_version",
        "ck_authentication_control_state_time",
        "ck_authentication_control_state_change",
    }
    checks = {
        constraint.name: str(constraint.sqltext)
        for constraint in table.constraints
        if isinstance(constraint, CheckConstraint)
    }
    assert "singleton_id = 1" in checks["ck_authentication_control_state_singleton"]
    assert "version >= 1" in checks["ck_authentication_control_state_version"]
