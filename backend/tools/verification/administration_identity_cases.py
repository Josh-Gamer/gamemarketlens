"""Synthetic SQL identity scenarios; no live identity or provider traffic."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    authorization_scope,
)
from game_market_intel.authentication.oidc_callback import (
    OidcCallbackHandoffMaterial,
    OidcTransactionBoundIdentity,
)
from game_market_intel.authentication.research_session_policy import V2
from game_market_intel.storage.postgresql.administration import PostgresqlAdministration
from game_market_intel.storage.postgresql.password_authorization import (
    bind_transaction_authorization,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthPersistenceUnitOfWork,
)
from tools.verification import administration_grant_cases as grants
from tools.verification import postgresql_foundation as pg
from tools.verification.issuer_cutover_pg import NEW, gateway_for

ACCESS = text("SELECT gmi.read_administration_access(:owner,:request)")
BEGIN = text("SELECT gmi.begin_administration_challenge(:owner,:attempt,:request)")
COMPLETE = text(
    "SELECT gmi.complete_administration_challenge(:owner,:attempt,:request,:auth_time)"
)


def invoke(engine, proof, query, parameters, *, commit=True):
    with authorization_scope(proof), Session(engine) as session:
        bind_transaction_authorization(session, proof.owner)
        result = session.scalar(query, parameters)
        if commit:
            session.commit()
        return result


def refused(engine, proof, query, parameters):
    try:
        invoke(engine, proof, query, parameters)
    except DBAPIError as error:
        assert error.orig.sqlstate in ("42501", "P0001"), error.orig.sqlstate
        return
    raise AssertionError("A prohibited administration operation succeeded.")


def handoff(resources, prior, seed, *, digest=None):
    admin, runtime, _, _, _, _, _ = resources
    gateway = gateway_for(resources, NEW, absent_first=False)
    now = datetime.now(UTC)
    attempt = pg._auth_attempt_parameters(seed % 100, now, "sign_in")
    attempt.update(provider_issuer=NEW, return_destination="administration")
    for key in ("handle_digest", "state_digest", "nonce_digest"):
        attempt[key] = uuid4().bytes + uuid4().bytes
    attempt["sealed_pkce_verifier"] = b"\x01" + (uuid4().bytes * 4)[:60]
    with PostgresqlAuthPersistenceUnitOfWork(
        runtime.factories.auth, password_candidate=True, research_session_policy=V2
    ) as unit:
        unit.gateway.create_oidc_authorization_attempt(**attempt)
        unit.commit()
    parameters = dict(
        owner=prior.owner, attempt=attempt["authorization_attempt_id"], request=uuid4()
    )
    store = PostgresqlAdministration(runtime.factories.operator)
    with authorization_scope(prior):
        first = store.begin_challenge(parameters["attempt"], parameters["request"])
        assert (
            store.begin_challenge(parameters["attempt"], parameters["request"]) == first
        )
    refused(runtime.operator_engine, prior, BEGIN, {**parameters, "request": uuid4()})
    with PostgresqlAuthPersistenceUnitOfWork(
        runtime.factories.auth, password_candidate=True, research_session_policy=V2
    ) as unit:
        consumed = unit.gateway.consume_oidc_authorization_attempt(
            handle_digest=attempt["handle_digest"],
            state_digest=attempt["state_digest"],
            observed_at=datetime.now(UTC),
            audit_event_id=uuid4(),
            correlation_id=uuid4(),
        )
        assert consumed.outcome == "consumed"
        unit.commit()
    with admin.connect() as c:
        identity = c.scalar(
            text(
                "SELECT external_identity_id FROM gmi.external_identities "
                "WHERE user_id=:o"
            ),
            {"o": prior.owner},
        )
    now = datetime.now(UTC)
    request = replace(
        pg._sign_in_request(
            attempt,
            seed=seed,
            observed_at=now,
            user_id=prior.owner,
            identity_id=identity,
        ),
        provider_subject="auth0|independent-" + str(seed),
        session_token_hash=digest
        if digest is not None
        else uuid4().bytes + uuid4().bytes,
        verified_auth_time=int(now.timestamp()),
        verified_issued_at=int(now.timestamp()),
    )
    with PostgresqlAuthPersistenceUnitOfWork(
        runtime.factories.auth,
        password_candidate=True,
        research_session_policy=V2,
        revalidate=gateway.ensure,
    ) as unit:
        signed = unit.gateway.sign_in_existing_binding_and_issue_application_session(
            request
        )
        assert signed.outcome == "issued"
        unit.commit()
    proof = BusinessSessionAuthorization(
        prior.owner,
        signed.session_id,
        request.session_token_hash,
        signed.absolute_expires_at,
        V2,
        signed.idle_expires_at,
    )
    parameters.update(request=uuid4(), auth_time=request.verified_auth_time)
    return proof, parameters


def complete_through_adapter(runtime, proof, parameters, seed):
    # Internal synthetic callback after the actual auth gateway issued this session.
    # There is no AMR/MFA value: signed auth_time and exact transaction are required.
    bound = OidcCallbackHandoffMaterial(
        authorization_attempt_id=parameters["attempt"],
        intent="sign_in",
        identity=OidcTransactionBoundIdentity(
            NEW,
            "auth0|independent-" + str(seed),
            "synthetic@example.invalid",
            auth_time=parameters["auth_time"],
            issued_at=parameters["auth_time"],
        ),
        return_destination="administration",
        correlation_id=uuid4(),
    )
    store = PostgresqlAdministration(runtime.factories.operator)
    with authorization_scope(proof):
        assert store.complete_challenge(bound, parameters["request"]) is True


def changed_state_refuses(admin, proof, query, parameters, changes):
    """Fixture changes and the request see one transaction, then always roll back."""
    for label, statement, values in changes:
        with admin.connect() as connection:
            transaction = connection.begin()
            connection.execute(text(statement), values)
            connection.execute(text("SET LOCAL ROLE gmi_operator_runtime"))
            try:
                with authorization_scope(proof), Session(connection) as session:
                    bind_transaction_authorization(session, proof.owner)
                    session.scalar(query, parameters)
            except DBAPIError as error:
                assert error.orig.sqlstate in ("42501", "P0001"), (
                    label,
                    error.orig.sqlstate,
                )
            else:
                raise AssertionError(label)
            finally:
                if transaction.is_active:
                    transaction.rollback()


def verify(resources, proofs):
    admin, runtime, _, _, _, _, owners = resources
    grants.prepare_grants(resources)
    operator = runtime.operator_engine
    store = PostgresqlAdministration(runtime.factories.operator)
    for proof in proofs[:2]:
        with authorization_scope(proof):
            result = store.read_access(uuid4())
        assert result.reauthenticated is False
        assert result.capabilities == (
            "adjust_allowance",
            "manual_recovery",
            "observe",
        )
    refused(operator, proofs[2], ACCESS, dict(owner=owners[2], request=uuid4()))
    refused(operator, proofs[0], ACCESS, dict(owner=owners[1], request=uuid4()))
    refused(
        operator,
        replace(proofs[0], credential_digest=b"X" * 32),
        ACCESS,
        dict(owner=owners[0], request=uuid4()),
    )
    proof, parameters = handoff(resources, proofs[0], 931)
    for change in (
        {"auth_time": None},
        {"auth_time": parameters["auth_time"] - 301},
        {"auth_time": parameters["auth_time"] + 301},
        {"attempt": uuid4()},
        {"request": None},
    ):
        refused(operator, proof, COMPLETE, {**parameters, **change})
    changed_state_refuses(
        admin,
        proof,
        COMPLETE,
        parameters,
        [
            (
                "role removal",
                "UPDATE gmi.users SET role='user' WHERE user_id=:o",
                {"o": proof.owner},
            ),
            (
                "identity mismatch",
                "UPDATE gmi.administration_grants SET subject_sha256=repeat('0',64) "
                "WHERE user_id=:o",
                {"o": proof.owner},
            ),
            (
                "regrant",
                "UPDATE gmi.administration_grants SET revision=revision+1 "
                "WHERE user_id=:o",
                {"o": proof.owner},
            ),
            (
                "challenge expiry",
                "UPDATE gmi.administration_challenges "
                "SET created_at=created_at-interval '6 minutes',"
                "expires_at=expires_at-interval '6 minutes' WHERE owner_user_id=:o",
                {"o": proof.owner},
            ),
            (
                "prior session revoked",
                "UPDATE gmi.application_sessions SET revoked_at=clock_timestamp(),"
                "revocation_reason='logout' WHERE session_id=:s",
                {"s": proofs[0].session},
            ),
        ],
    )
    # Failure after consumption rolls back the receipt and audit together.
    count_receipts = text("SELECT count(*) FROM gmi.administration_assurances")
    count_events = text(
        "SELECT count(*) FROM gmi.administration_audit "
        "WHERE kind='reauthentication_completed'"
    )
    assert invoke(operator, proof, COMPLETE, parameters, commit=False) is True
    with admin.connect() as c:
        assert c.scalar(count_receipts) == 0
        assert c.scalar(count_events) == 0
    complete_through_adapter(runtime, proof, parameters, 931)
    complete_through_adapter(runtime, proof, parameters, 931)
    refused(operator, proof, COMPLETE, {**parameters, "request": uuid4()})
    with admin.connect() as c:
        assert c.scalar(count_receipts) == 1
        assert c.scalar(count_events) == 1
    current = dict(owner=proof.owner, request=uuid4())
    assert invoke(operator, proof, ACCESS, current)["reauthenticated"] is True
    old = dict(owner=proof.owner, request=uuid4())
    assert invoke(operator, proofs[0], ACCESS, old)["reauthenticated"] is False
    other, other_parameters = handoff(resources, proofs[1], 932)
    complete_through_adapter(runtime, other, other_parameters, 932)
    for current_proof in (proof, other, proof):
        with authorization_scope(current_proof):
            assert store.read_access(uuid4()).reauthenticated is True
    with operator.connect() as c:
        for setting in ("app.password_session_id", "app.password_credential_digest"):
            assert c.scalar(
                text("SELECT current_setting(:setting,true)"), dict(setting=setting)
            ) in (None, "")
    # Synthetic retention cutoff: the nonce/verifier row can be cleaned without
    # losing session-bound assurance. This does not simulate real elapsed time.
    with runtime.auth_engine.begin() as c:
        removed = c.scalar(
            text(
                "SELECT deleted_count FROM "
                "gmi.cleanup_oidc_authorization_attempts(:now,500)"
            ),
            {"now": datetime.now(UTC) + timedelta(hours=2)},
        )
        assert removed > 0
    with admin.connect() as c:
        remaining = c.scalar(
            text(
                "SELECT count(*) FROM gmi.oidc_authorization_attempts "
                "WHERE authorization_attempt_id=:a"
            ),
            {"a": parameters["attempt"]},
        )
        assert remaining == 0
    current["request"] = uuid4()
    assert invoke(operator, proof, ACCESS, current)["reauthenticated"] is True
    return proof, other
