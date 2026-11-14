"""Real PostgreSQL probe contention, isolation and revocation-race regression.

Uses only the bootstrap's synthetic owners and restricted application/checker
principals. Final synthetic session revocation intentionally remains committed.
"""

from time import monotonic
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
    authorization_scope,
)
from game_market_intel.storage.postgresql.password_authorization import (
    bind_transaction_authorization,
    require_transaction_authorization,
)
from game_market_intel.storage.postgresql.password_probe_read import BASIS
from tools.verification.password_revalidation_cases import MANAGEMENT


def verify(resources, proofs):
    admin, runtime, _url, _roles, _receiver, checker, _owners = resources
    proof = proofs[1]
    rows = []

    def probe(**overrides):
        params = (
            dict(
                owner=proof.owner,
                request=uuid4(),
                client=MANAGEMENT.client_id,
                session=proof.session,
                digest=proof.credential_digest,
            )
            | overrides
        )
        with checker.begin() as c:
            c.exec_driver_sql("SET LOCAL lock_timeout='1s'")
            c.exec_driver_sql("SET LOCAL statement_timeout='2s'")
            return c.scalar(
                text(
                    "SELECT gmi.check_password_revalidation("
                    ":owner,:request,:client,:session,:digest)"
                ),
                params,
            )

    def business():
        with authorization_scope(proof), Session(runtime.authenticated_engine) as s:
            bind_transaction_authorization(s, proof.owner)
            require_transaction_authorization(s, proof.owner)
            s.rollback()

    def locked_case(kind, expected):
        with admin.begin() as hold:
            if kind == "account":
                hold.execute(
                    text("SELECT user_id FROM gmi.users WHERE user_id=:id FOR UPDATE"),
                    dict(id=proof.owner),
                ).one()
            else:
                hold.execute(
                    text(
                        "SELECT session_id FROM gmi.application_sessions "
                        "WHERE session_id=:id FOR UPDATE"
                    ),
                    dict(id=proof.session),
                ).one()
            began = monotonic()
            try:
                observed = probe()
            except DBAPIError as e:
                assert e.orig.sqlstate == "55P03", e.orig.sqlstate
                observed = "55P03"
            elapsed = round((monotonic() - began) * 1000)
            assert observed == expected, (kind, observed, expected)
            rows.append(
                dict(
                    case=kind, expected=expected, observed=observed, elapsed_ms=elapsed
                )
            )
            # A probe result never bypasses the actual business lock.
            if expected == {"outcome": "fresh"}:
                try:
                    business()
                except DBAPIError as e:
                    assert e.orig.sqlstate == "55P03"
                else:
                    raise AssertionError("Business guard bypassed held lock")
        business()

    for kind in ("account", "session"):
        locked_case(kind, {"outcome": "fresh"})
    for changed in (
        dict(digest=b"x" * 32),
        dict(session=uuid4()),
        dict(owner=proofs[0].owner),
    ):
        assert probe(**changed) == {"outcome": "invalid_session"}
    with checker.connect() as c:
        assert (
            c.scalar(
                text(
                    "SELECT has_function_privilege(current_user,'gmi."
                    + BASIS
                    + "','EXECUTE')"
                )
            )
            is False
        )
    with admin.begin() as c:
        observation = c.execute(
            text(
                "SELECT o.external_identity_id,o.valid_until "
                "FROM gmi.password_revalidation_observations o "
                "JOIN gmi.external_identities i USING(external_identity_id) "
                "WHERE i.user_id=:owner"
            ),
            dict(owner=proof.owner),
        ).one()
        c.execute(
            text(
                "UPDATE gmi.password_revalidation_observations "
                "SET valid_until=clock_timestamp()-interval '1 second' "
                "WHERE external_identity_id=:id"
            ),
            dict(id=observation[0]),
        )
    assert probe() == {"outcome": "claim_required"}
    try:
        business()
    except DBAPIError as e:
        assert e.orig.sqlstate == "P0002"
    else:
        raise AssertionError("Expired independent observation admitted")
    with admin.begin() as c:
        c.execute(
            text(
                "UPDATE gmi.password_revalidation_observations SET valid_until=:until "
                "WHERE external_identity_id=:id"
            ),
            dict(id=observation[0], until=observation[1]),
        )
    assert probe() == {"outcome": "fresh"}
    # The preflight may see the last committed state while revocation is in flight.
    # The unchanged business guard must wait, and must refuse after its commit.
    with admin.begin() as c:
        c.execute(
            text(
                "UPDATE gmi.application_sessions SET revoked_at=clock_timestamp() "
                "WHERE session_id=:session"
            ),
            dict(session=proof.session),
        )
        assert probe() == {"outcome": "fresh"}
        try:
            business()
        except DBAPIError as e:
            assert e.orig.sqlstate == "55P03"
        else:
            raise AssertionError("Uncommitted revocation was bypassed")
    assert probe() == {"outcome": "invalid_session"}
    try:
        business()
    except SessionAuthorizationRequired:
        pass
    else:
        raise AssertionError("Committed revocation was bypassed")
    return dict(
        cases=rows,
        business_lock_retained=True,
        invalid_credentials_and_owner_refused=True,
        expired_observation_refused=True,
        revocation_race_refused=True,
        helper_not_exposed_to_checker=True,
        production_changes=0,
        live_calls=0,
    )
