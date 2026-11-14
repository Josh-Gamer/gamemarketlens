"""Probe-only SQL changes preserve all session predicates and fail on drift."""

from unittest.mock import MagicMock, patch

import pytest
from sqlalchemy.engine import Connection

from game_market_intel.api.bff_application_capabilities import application_capabilities
from game_market_intel.storage.postgresql.password_probe_read import definitions

BASIS = """CREATE OR REPLACE FUNCTION gmi.password_session_basis_guard(
BEGIN
    PERFORM gmi.password_policy_lock();
    SELECT * INTO account FROM gmi.users WHERE user_id=p_owner FOR UPDATE;
    SELECT * INTO sess FROM gmi.application_sessions
        WHERE session_id=p_session AND user_id=p_owner FOR UPDATE;
    RETURN account.status='active' AND account.deleted_at IS NULL
        AND sess.session_token_hash=p_digest AND sess.revoked_at IS NULL
        AND sess.idle_expires_at>clock_timestamp()
        AND sess.absolute_expires_at>clock_timestamp()
        AND evidence.auth_time>cutoff;
END;
"""
PROBE = """CREATE OR REPLACE FUNCTION gmi.check_password_revalidation(
BEGIN
    PERFORM pg_advisory_xact_lock_shared(18417,22);
    IF NOT gmi.password_session_basis_guard(p_owner,p_session,p_digest,NULL)
    THEN RETURN jsonb_build_object('outcome','invalid_session'); END IF;
    PERFORM user_id FROM gmi.users WHERE user_id=p_owner AND status='active'
        AND deleted_at IS NULL FOR UPDATE;
    RETURN jsonb_build_object('outcome','claim_required');
END;
"""


def test_probe_does_not_change_the_business_guard_or_session_predicates() -> None:
    with patch(
        "game_market_intel.storage.postgresql.password_probe_read.body",
        side_effect=[BASIS, PROBE],
    ) as read:
        basis, probe = definitions(MagicMock(spec=Connection))
    assert [call.args[1] for call in read.call_args_list] == [
        "password_session_basis_guard(uuid,uuid,bytea,timestamp with time zone)",
        "check_password_revalidation(uuid,uuid,text,uuid,bytea)",
    ]
    assert (
        basis.replace("password_session_probe_basis(", "password_session_basis_guard(")
        .replace("WHERE user_id=p_owner;", "WHERE user_id=p_owner FOR UPDATE;")
        .replace(
            "WHERE session_id=p_session AND user_id=p_owner;",
            "WHERE session_id=p_session AND user_id=p_owner FOR UPDATE;",
        )
        == BASIS
    )
    assert (
        probe.replace(
            "password_session_probe_basis(", "password_session_basis_guard("
        ).replace("AND deleted_at IS NULL;", "AND deleted_at IS NULL FOR UPDATE;")
        == PROBE
    )


@pytest.mark.parametrize(
    "basis,probe",
    [
        (BASIS.replace("FOR UPDATE;", "FOR SHARE;", 1), PROBE),
        (BASIS + "FOR UPDATE", PROBE),
        (
            BASIS,
            PROBE.replace(
                "pg_advisory_xact_lock_shared(18417,22)",
                "pg_advisory_xact_lock(18417,22)",
            ),
        ),
        (BASIS, PROBE + "FOR UPDATE"),
    ],
)
def test_changed_lock_or_guard_predecessor_is_refused(basis: str, probe: str) -> None:
    with (
        patch(
            "game_market_intel.storage.postgresql.password_probe_read.body",
            side_effect=[basis, probe],
        ),
        pytest.raises(ValueError),
    ):
        definitions(MagicMock(spec=Connection))


def test_probe_revision_does_not_add_product_capabilities() -> None:
    assert application_capabilities(
        "gml-security-v56-password-probe"
    ) == application_capabilities("gml-security-v55-root-wait")
