"""Offline reauthentication binding; no live provider calls or grants."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest

from game_market_intel.administration_access import (
    AdministrationAssurance,
    AdministrationGrant,
    AdministrationIdentity,
    administration_refusal,
)
from game_market_intel.authentication.administration_reauthentication import (
    AdministrationChallenge,
    verify_administration_handoff,
)
from game_market_intel.authentication.auth0_profile import (
    adapt_auth0_authorization_request,
)
from game_market_intel.authentication.oidc_authorization import (
    OidcAuthorizationAdaptationOutcome,
)
from game_market_intel.authentication.oidc_callback import (
    OidcCallbackHandoffMaterial,
    OidcTransactionBoundIdentity,
)
from game_market_intel.authentication.oidc_jwt import OidcValidatedIdTokenClaims

if TYPE_CHECKING:
    from test_auth0_profile import _generic, _intent, _profile
else:
    from tests.unit.test_auth0_profile import _generic, _intent, _profile

NOW = datetime(2026, 10, 10, 12, 0, 0, 400000, tzinfo=UTC)
ISSUER = "https://identity.example.test/"
SUBJECT = "auth0|synthetic-operator"
IDENTITY = AdministrationIdentity(
    user_id=UUID(int=1),
    external_identity_id=UUID(int=2),
    issuer_sha256=sha256(ISSUER.encode()).hexdigest(),
    subject_sha256=sha256(SUBJECT.encode()).hexdigest(),
)
GRANT = AdministrationGrant(
    identity=IDENTITY,
    revision=1,
    capabilities=("adjust_allowance", "observe"),
    changed_at=NOW - timedelta(days=1),
)
CHALLENGE = AdministrationChallenge(
    authorization_attempt_id=UUID(int=3),
    prior_session_id=UUID(int=4),
    grant=GRANT,
    created_at=NOW,
    expires_at=NOW + timedelta(minutes=5),
)
HANDOFF = OidcCallbackHandoffMaterial(
    authorization_attempt_id=CHALLENGE.authorization_attempt_id,
    intent="sign_in",
    identity=OidcTransactionBoundIdentity(
        ISSUER,
        SUBJECT,
        "synthetic@example.test",
        auth_time=int(NOW.timestamp()),
        issued_at=int(NOW.timestamp()),
        authentication_methods=("pwd", "mfa"),
    ),
    return_destination="administration",
    correlation_id=UUID(int=5),
)


def verify(
    handoff: OidcCallbackHandoffMaterial = HANDOFF, **overrides: Any
) -> AdministrationAssurance:
    arguments: dict[str, Any] = {
        "current_grant": GRANT,
        "current_role": "operator_admin",
        "new_session_id": UUID(int=6),
        "session_absolute_expires_at": NOW + timedelta(hours=4),
        "now": NOW,
        **overrides,
    }
    return verify_administration_handoff(CHALLENGE, handoff, **arguments)


def test_device_session_bounds_confirmation_from_active_authentication() -> None:
    receipt = verify(session_absolute_expires_at=NOW + timedelta(days=7))
    assert receipt.expires_at == receipt.authenticated_at + timedelta(hours=24)
    assert receipt.expires_at < receipt.verified_at + timedelta(hours=24)


@pytest.mark.parametrize("methods", [(), ("pwd",), ("otp",), ("pwd", "mfa")])
def test_receipt_binds_new_session_without_requiring_mfa(
    methods: tuple[str, ...],
) -> None:
    receipt = verify(
        replace(
            HANDOFF, identity=replace(HANDOFF.identity, authentication_methods=methods)
        )
    )
    assert receipt.identity == IDENTITY
    assert receipt.session_id == UUID(int=6)
    assert receipt.grant_revision == GRANT.revision
    assert receipt.authenticated_at == NOW.replace(microsecond=0)
    assert receipt.verified_at == NOW
    assert receipt.expires_at == NOW + timedelta(hours=4)
    # Email is neither authority nor a part of the retained assurance.
    alternate = replace(
        HANDOFF,
        identity=replace(HANDOFF.identity, raw_verified_email="other@test.test"),
    )
    assert verify(alternate) == receipt
    assert "example.test" not in receipt.model_dump_json()
    assert (
        administration_refusal(
            identity=IDENTITY,
            session_id=receipt.session_id,
            user_role="operator_admin",
            grant=GRANT,
            assurance=receipt,
            capability="adjust_allowance",
            now=NOW,
        )
        is None
    )


@pytest.mark.parametrize(
    "change",
    [
        {"auth_time": None},  # iat cannot substitute for auth_time.
        {"auth_time": int(NOW.timestamp()) - 1},
        {"auth_time": int(NOW.timestamp()) + 1},
        {"issuer": "https://other.example.test/"},
        {"subject": "another-operator"},
    ],
)
def test_missing_stale_future_or_wrong_identity_authentication_refused(
    change: dict[str, Any],
) -> None:
    with pytest.raises(ValueError, match="reauthentication refused"):
        verify(replace(HANDOFF, identity=replace(HANDOFF.identity, **change)))


@pytest.mark.parametrize(
    "change",
    [
        {"intent": "sign_up"},
        {"return_destination": "research"},
        {"authorization_attempt_id": UUID(int=9)},
    ],
)
def test_ordinary_or_different_transaction_cannot_elevate(
    change: dict[str, Any],
) -> None:
    with pytest.raises(ValueError, match="reauthentication refused"):
        verify(replace(HANDOFF, **change))


@pytest.mark.parametrize(
    "change",
    [
        {"current_role": "user"},
        {"current_grant": GRANT.model_copy(update={"revision": 2})},
        {"new_session_id": CHALLENGE.prior_session_id},
        {"new_session_id": UUID(int=0)},
        {"now": NOW - timedelta(microseconds=1)},
        {"now": CHALLENGE.expires_at},
        {"session_absolute_expires_at": NOW},
    ],
)
def test_current_role_rotation_expiry_and_regrant_boundaries(
    change: dict[str, Any],
) -> None:
    with pytest.raises(ValueError, match="reauthentication refused"):
        verify(**change)


def test_sensitive_authority_expires_by_auth_time_not_callback_completion() -> None:
    completed = NOW + timedelta(minutes=4)
    receipt = verify(now=completed, session_absolute_expires_at=NOW + timedelta(days=7))
    assert (
        administration_refusal(
            identity=IDENTITY,
            session_id=receipt.session_id,
            user_role="operator_admin",
            grant=GRANT,
            assurance=receipt,
            capability="adjust_allowance",
            now=receipt.authenticated_at + timedelta(hours=24),
        )
        == "reauthentication_required"
    )
    assert (
        administration_refusal(
            identity=IDENTITY,
            session_id=receipt.session_id,
            user_role="operator_admin",
            grant=GRANT,
            assurance=receipt,
            capability="observe",
            now=completed,
        )
        is None
    )


@pytest.mark.parametrize(
    "methods",
    [
        ["mfa"],
        ("mfa", "mfa"),
        ("",),
        ("é",),
        ("mfa\n",),
        (1,),
        ("x" * 65,),
        tuple(str(n) for n in range(9)),
    ],
)
def test_internal_claim_and_handoff_projections_reject_malformed_amr(
    methods: Any,
) -> None:
    with pytest.raises(ValueError):
        replace(HANDOFF.identity, authentication_methods=methods)
    valid = OidcValidatedIdTokenClaims(
        ISSUER,
        SUBJECT,
        "test@example.test",
        "bm5ubm5ubm5ubm5ubm5ubm5ubm5ubm5ubm5ubm5ubm4",
        authentication_methods=("pwd",),
    )
    with pytest.raises(ValueError):
        replace(valid, authentication_methods=methods)


@pytest.mark.parametrize("locale", ["en", "zh-CN", "zh-TW"])
def test_reauthentication_preserves_oauth_without_requesting_mfa(locale: str) -> None:
    intent = _intent()
    generic = _generic(intent)
    result = adapt_auth0_authorization_request(
        profile=_profile(),
        generic_result=generic,
        initiation_intent=intent,
        fresh_authentication=True,
        ui_locale=locale,
    )
    assert result.outcome is OidcAuthorizationAdaptationOutcome.AVAILABLE
    assert generic.redirect_intent is not None and result.redirect_intent is not None
    pairs = result.redirect_intent.parameters
    assert pairs[-8:] == generic.redirect_intent.parameters
    assert dict(pairs)["max_age"] == "0"
    assert "acr_values" not in dict(pairs)
    assert dict(pairs)["ui_locales"] == locale
    assert len(pairs) == 11


def test_unrelated_login_cannot_substitute_for_purpose_bound_reauthentication() -> None:
    ordinary = replace(HANDOFF, return_destination="research")
    for methods in ((), ("pwd",), ("pwd", "mfa")):
        with pytest.raises(ValueError, match="reauthentication refused"):
            verify(
                replace(
                    ordinary,
                    identity=replace(ordinary.identity, authentication_methods=methods),
                )
            )
