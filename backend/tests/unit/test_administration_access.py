"""Offline authorization boundaries; provider and SQL acceptance are separate."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
from pydantic import ValidationError

from game_market_intel.administration_access import (
    AdministrationAssurance,
    AdministrationCapability,
    AdministrationGrant,
    AdministrationIdentity,
    AdministrationRefusal,
    administration_refusal,
)

NOW = datetime(2026, 10, 10, 12, tzinfo=UTC)
IDENTITY = AdministrationIdentity(
    user_id=UUID(int=71),
    external_identity_id=UUID(int=72),
    issuer_sha256="a" * 64,
    subject_sha256="b" * 64,
)
SESSION = UUID(int=73)
GRANT = AdministrationGrant(
    identity=IDENTITY,
    revision=2,
    capabilities=("adjust_allowance", "manual_recovery", "observe"),
    changed_at=NOW - timedelta(hours=1),
)
ASSURANCE = AdministrationAssurance(
    identity=IDENTITY,
    session_id=SESSION,
    grant_revision=2,
    authenticated_at=NOW - timedelta(minutes=1),
    verified_at=NOW - timedelta(seconds=59),
    expires_at=NOW + timedelta(hours=1),
)


def refusal(
    *,
    grant: AdministrationGrant | None = GRANT,
    assurance: AdministrationAssurance | None = ASSURANCE,
    capability: AdministrationCapability = "observe",
    now: datetime = NOW,
) -> AdministrationRefusal | None:
    return administration_refusal(
        identity=IDENTITY,
        session_id=SESSION,
        user_role="operator_admin",
        grant=grant,
        assurance=assurance,
        capability=capability,
        now=now,
    )


def test_role_grant_and_reauthentication_are_independent_requirements() -> None:
    assert refusal() is None
    assert refusal(grant=None) == "access_denied"
    assert refusal(assurance=None) == "reauthentication_required"
    ordinary = administration_refusal(
        identity=IDENTITY,
        session_id=SESSION,
        user_role="user",
        grant=GRANT,
        assurance=ASSURANCE,
        capability="observe",
        now=NOW,
    )
    assert ordinary == "access_denied"
    # Neither email nor the long-term quota exemption is an authorization input.
    assert "email" not in AdministrationIdentity.model_fields
    assert "designated_test_account" not in AdministrationGrant.model_fields


@pytest.mark.parametrize(
    "field,value",
    [
        ("user_id", UUID(int=74)),
        ("external_identity_id", UUID(int=74)),
        ("issuer_sha256", "c" * 64),
        ("subject_sha256", "c" * 64),
    ],
)
def test_stable_identity_binding_rejects_every_substitution(
    field: str, value: object
) -> None:
    other = AdministrationIdentity.model_validate(
        {**IDENTITY.model_dump(), field: value}
    )
    grant = AdministrationGrant.model_validate(
        {**GRANT.model_dump(), "identity": other}
    )
    assert refusal(grant=grant) == "access_denied"
    assurance = AdministrationAssurance.model_validate(
        {**ASSURANCE.model_dump(), "identity": other}
    )
    assert refusal(assurance=assurance) == "session_changed"


def test_rotation_revocation_and_regrant_do_not_reuse_assurance() -> None:
    rotated = AdministrationAssurance.model_validate(
        {**ASSURANCE.model_dump(), "session_id": UUID(int=90)}
    )
    assert refusal(assurance=rotated) == "session_changed"
    revoked = AdministrationGrant.model_validate(
        {**GRANT.model_dump(), "capabilities": (), "revision": 3}
    )
    assert refusal(grant=revoked) == "access_denied"
    regranted = AdministrationGrant.model_validate(
        {**GRANT.model_dump(), "revision": 4}
    )
    assert refusal(grant=regranted) == "grant_changed"


def test_observe_does_not_grant_adjustment_or_manual_recovery() -> None:
    observer = AdministrationGrant.model_validate(
        {**GRANT.model_dump(), "capabilities": ("observe",)}
    )
    assert refusal(grant=observer) is None
    assert refusal(grant=observer, capability="adjust_allowance") == "access_denied"
    assert refusal(grant=observer, capability="manual_recovery") == "access_denied"


@pytest.mark.parametrize(
    "capability", ["observe", "adjust_allowance", "manual_recovery"]
)
def test_management_confirmation_ends_at_first_session_or_authentication_deadline(
    capability: AdministrationCapability,
) -> None:
    boundary = ASSURANCE.authenticated_at + timedelta(hours=24)
    device = ASSURANCE.model_copy(update={"expires_at": NOW + timedelta(days=7)})
    before = boundary - timedelta(microseconds=1)
    assert refusal(assurance=device, capability=capability, now=before) is None
    expired = refusal(assurance=device, capability=capability, now=boundary)
    assert expired == "reauthentication_required"
    session_end = refusal(capability=capability, now=ASSURANCE.expires_at)
    assert session_end == "reauthentication_required"


def test_future_or_pregrant_reauthentication_is_not_usable() -> None:
    future = AdministrationAssurance.model_validate(
        {**ASSURANCE.model_dump(), "verified_at": NOW + timedelta(seconds=1)}
    )
    assert refusal(assurance=future) == "reauthentication_required"
    changed = AdministrationGrant.model_validate(
        {**GRANT.model_dump(), "changed_at": NOW}
    )
    assert refusal(grant=changed) == "reauthentication_required"
    future_grant = AdministrationGrant.model_validate(
        {**GRANT.model_dump(), "changed_at": NOW + timedelta(seconds=1)}
    )
    assert refusal(grant=future_grant) == "access_denied"


@pytest.mark.parametrize(
    "capabilities",
    [("adjust_allowance",), ("observe", "observe"), ("observe", "adjust_allowance")],
)
def test_malformed_grants_fail_closed(capabilities: tuple[str, ...]) -> None:
    with pytest.raises(ValidationError):
        AdministrationGrant.model_validate(
            {**GRANT.model_dump(), "capabilities": capabilities}
        )


def test_assurance_record_rejects_invalid_clock_and_zero_session() -> None:
    for field, value in (
        ("authenticated_at", NOW + timedelta(seconds=1)),
        ("expires_at", ASSURANCE.verified_at),
        ("verified_at", NOW.replace(tzinfo=None)),
        ("session_id", UUID(int=0)),
    ):
        with pytest.raises(ValidationError):
            AdministrationAssurance.model_validate(
                {**ASSURANCE.model_dump(), field: value}
            )
