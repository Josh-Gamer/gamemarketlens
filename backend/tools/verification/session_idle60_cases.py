"""Real function-only session compatibility on a synthetic SC25 database.

Uses supplied verified synthetic claims, not live Auth0 or a JWT-provider test.
Wall-clock SQL checks cover issuance/touch/rotation/revocation; long elapsed
boundaries are separately verified with the application clock fixtures.
"""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from unittest.mock import patch
from uuid import uuid4

from sqlalchemy import text

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    SessionAuthorizationRequired,
)
from game_market_intel.authentication.research_session_policy import V2, V3
from game_market_intel.authentication.session_revocation_intent import (
    RevocationIntentCommand,
)
from game_market_intel.authentication.session_security import (
    _derive_session_digest_advisory_lock_key,
    _derive_user_session_set_advisory_lock_key,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthPersistenceUnitOfWork,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.issuer_cutover_pg import NEW, gateway_for
from tools.verification.password_revalidation_cases import issue
from tools.verification.session_intent_read_pg import cases as intent_cases


def verify(resources, old_proofs):
    admin, runtime, *_ = resources
    gateway = gateway_for(resources, NEW, absent_first=False)

    def unit():
        return PostgresqlAuthPersistenceUnitOfWork(
            runtime.factories.auth,
            password_candidate=True,
            research_session_policy=V3,
            revalidate=gateway.ensure,
        )

    def touch(proof, activity=False):
        command = replace(
            pg._current_session_touch_request(
                user_id=proof.owner,
                session_id=proof.session,
                token_hash=proof.credential_digest,
                lock_key=_derive_user_session_set_advisory_lock_key(proof.owner),
                observed_at=datetime.now(UTC),
            ),
            business_activity=activity,
        )
        with unit() as transaction:
            result = transaction.gateway.touch_current_application_session(command)
            transaction.commit()
            return result

    def sign_in(index, auth_age=1):
        old = old_proofs[index]
        with admin.connect() as c:
            identity = c.scalar(
                text(
                    "SELECT external_identity_id FROM gmi.external_identities "
                    "WHERE user_id=:o"
                ),
                {"o": old.owner},
            )
        with patch("tools.verification.password_revalidation_cases.ISSUER", NEW):
            request, signed = issue(
                runtime,
                old.owner,
                identity,
                931 + index,
                V3,
                revalidate=gateway.ensure,
                auth_age=auth_age,
            )
        assert signed.session_policy_version == V3
        assert signed.absolute_expires_at == datetime.fromtimestamp(
            request.verified_auth_time, UTC
        ) + timedelta(hours=4)
        assert signed.idle_expires_at == min(
            signed.session_created_at + timedelta(hours=1), signed.absolute_expires_at
        )
        return BusinessSessionAuthorization(
            old.owner,
            signed.session_id,
            request.session_token_hash,
            signed.absolute_expires_at,
            V3,
            signed.idle_expires_at,
        )

    proofs = tuple(sign_in(i) for i in range(3))
    for proof, policy, minutes in [
        (old_proofs[0], V2, 30),
        (proofs[0], V3, 60),
    ]:
        passive = touch(proof)
        assert passive.outcome == "available"
        assert passive.policy_version == policy
        assert passive.idle_expires_at == proof.idle_deadline
        assert not passive.timestamps_updated
        active = touch(proof, True)
        assert active.outcome == "available" and active.timestamps_updated
        assert active.idle_expires_at == min(
            active.database_checked_at + timedelta(minutes=minutes), proof.deadline
        )
        assert active.last_seen_at == passive.last_seen_at
        updated = replace(proof, idle_deadline=active.idle_expires_at)
        for _ in range(3):
            later = touch(updated)
            assert later.idle_expires_at == active.idle_expires_at
            assert later.last_seen_at == active.last_seen_at
            assert not later.timestamps_updated

    proof = proofs[1]
    digest = uuid4().bytes + uuid4().bytes
    command = pg._rotation_request(
        user_id=proof.owner,
        session_id=proof.session,
        old_digest=proof.credential_digest,
        new_digest=digest,
        observed_at=datetime.now(UTC),
        user_lock_key=_derive_user_session_set_advisory_lock_key(proof.owner),
        digest_lock_key=_derive_session_digest_advisory_lock_key(digest),
    )
    with unit() as transaction:
        rotated = transaction.gateway.rotate_application_session(command)
        assert rotated.outcome == "rotated"
        assert rotated.idle_expires_at == proof.idle_deadline
        assert rotated.absolute_expires_at == proof.deadline
        transaction.commit()
    assert touch(proof).outcome == "unavailable"
    rotated_proof = replace(proof, credential_digest=digest)
    assert touch(rotated_proof).outcome == "available"
    assert touch(replace(rotated_proof, owner=proofs[0].owner)).outcome == "unavailable"

    # SC24's closed/foreign-intent protections remain on newly issued V3 sessions.
    intent_results = intent_cases(resources, (proofs[2], rotated_proof), repaired=True)
    revoke = pg._all_session_revocation_request(
        user_id=proofs[2].owner,
        current_session_id=proofs[2].session,
        current_digest=proofs[2].credential_digest,
        observed_at=datetime.now(UTC),
        user_lock_key=_derive_user_session_set_advisory_lock_key(proofs[2].owner),
    )
    intent = RevocationIntentCommand(
        "create",
        proofs[2].owner,
        proofs[2].session,
        proofs[2].credential_digest,
        uuid4(),
        "revoke_all",
    )
    with unit() as transaction:
        assert (
            transaction.gateway.revoke_all_application_sessions(revoke).outcome
            == "unavailable"
        )
        transaction.rollback()
    with unit() as transaction:
        assert (
            transaction.gateway.session_revocation_intent(intent).outcome == "pending"
        )
        transaction.commit()
    with unit() as transaction:
        assert (
            transaction.gateway.session_revocation_intent(
                replace(intent, action="consume")
            ).outcome
            == "consumed"
        )
        assert (
            transaction.gateway.revoke_all_application_sessions(revoke).outcome
            == "revoked"
        )
        transaction.commit()
    assert touch(proofs[2]).outcome == "unavailable"
    assert touch(old_proofs[2]).outcome == "unavailable"

    # Issuance still requires fresh authentication; a longer ordinary idle
    # window does not loosen that gate or revive a revoked session.
    try:
        sign_in(2, auth_age=301)
    except SessionAuthorizationRequired:
        pass
    else:
        raise AssertionError("Stale authentication issued a new session.")
    fresh = sign_in(2)
    assert fresh.session != proofs[2].session
    assert touch(fresh).outcome == "available"
    assert touch(proofs[2]).outcome == "unavailable"

    return {
        "new_idle_seconds": 3600,
        "old_idle_seconds": 1800,
        "absolute_seconds": 14400,
        "sensitive_auth_seconds": 300,
        "passive_reads_do_not_renew": True,
        "rotation_does_not_renew": True,
        "stored_policy_controls_activity": True,
        "invalid_or_foreign_denied": True,
        "confirmation_required_and_revocation_effective": True,
        "new_login_does_not_revive_revoked_session": True,
        "stale_authentication_cannot_issue_session": True,
        "closed_intent_regression": intent_results,
        "live_auth0": False,
    }
