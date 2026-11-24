"""Reauthentication checks over the signed, nonce-bound OIDC result.

The adapter must load a current grant and one unconsumed challenge, validate the
old session, and consume that challenge atomically with the assurance insert on
its dedicated operator connection. This pure check grants no database authority
and stores neither an ID token nor an email address.
"""

from __future__ import annotations

from datetime import UTC, datetime
from hashlib import sha256
from typing import Literal, Self
from uuid import UUID

from pydantic import Field, model_validator

from game_market_intel.administration_access import (
    ADMINISTRATION_CONFIRMATION_LIFETIME,
    FRESH_REAUTHENTICATION,
    AdministrationAssurance,
    AdministrationGrant,
    AdministrationRecord,
)
from game_market_intel.authentication.oidc_callback import OidcCallbackHandoffMaterial
from game_market_intel.daily_product_usage import require_utc


class AdministrationChallenge(AdministrationRecord):
    authorization_attempt_id: UUID = Field(repr=False)
    prior_session_id: UUID = Field(repr=False)
    grant: AdministrationGrant = Field(repr=False)
    created_at: datetime
    expires_at: datetime

    @model_validator(mode="after")
    def check_challenge(self) -> Self:
        require_utc(self.created_at)
        require_utc(self.expires_at)
        if (
            not self.authorization_attempt_id.int
            or not self.prior_session_id.int
            or "observe" not in self.grant.capabilities
            or self.grant.changed_at > self.created_at
            or not self.created_at
            < self.expires_at
            <= self.created_at + FRESH_REAUTHENTICATION
        ):
            raise ValueError("Administrator challenge is invalid.")
        return self


def verify_administration_handoff(
    challenge: AdministrationChallenge,
    handoff: OidcCallbackHandoffMaterial,
    *,
    current_grant: AdministrationGrant,
    current_role: Literal["user", "operator_admin"],
    new_session_id: UUID,
    session_absolute_expires_at: datetime,
    now: datetime,
) -> AdministrationAssurance:
    """Require fresh authentication for this purpose, grant, identity and attempt.

    MFA is optional: password-only or another accepted provider method can pass.
    Signed auth_time is mandatory; iat is not a substitute. Its second precision
    may include the second in which the server created the challenge, but cannot
    predate it. Every use still checks the current session, role and grant.
    """
    require_utc(now)
    require_utc(session_absolute_expires_at)
    if type(handoff) is not OidcCallbackHandoffMaterial:
        raise ValueError("Administrator reauthentication refused.")
    handoff.__post_init__()
    identity = handoff.identity
    identity.__post_init__()
    if (
        current_role != "operator_admin"
        or current_grant != challenge.grant
        or not challenge.created_at <= now < challenge.expires_at
        or handoff.authorization_attempt_id != challenge.authorization_attempt_id
        or handoff.intent != "sign_in"
        or handoff.return_destination not in ("administration", "administration_device")
        or identity.auth_time is None
        or not int(challenge.created_at.timestamp())
        <= identity.auth_time
        <= now.timestamp()
        or sha256(identity.issuer.encode("utf-8")).hexdigest()
        != current_grant.identity.issuer_sha256
        or sha256(identity.subject.encode("utf-8")).hexdigest()
        != current_grant.identity.subject_sha256
        or type(new_session_id) is not UUID
        or not new_session_id.int
        or new_session_id == challenge.prior_session_id
        or session_absolute_expires_at <= now
    ):
        raise ValueError("Administrator reauthentication refused.")
    authenticated_at = datetime.fromtimestamp(identity.auth_time, UTC)
    if now - authenticated_at >= FRESH_REAUTHENTICATION:
        raise ValueError("Administrator reauthentication refused.")
    return AdministrationAssurance(
        identity=current_grant.identity,
        session_id=new_session_id,
        grant_revision=current_grant.revision,
        authenticated_at=authenticated_at,
        verified_at=now,
        expires_at=min(
            session_absolute_expires_at,
            authenticated_at + ADMINISTRATION_CONFIRMATION_LIFETIME,
        ),
    )
