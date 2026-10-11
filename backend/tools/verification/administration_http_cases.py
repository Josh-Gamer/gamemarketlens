"""Native allowance HTTP bridge using task-only PostgreSQL and opaque cookies.

Existing native auth sessions receive temporary synthetic codec bindings, restored
afterward. Session/CSRF resolution, operator SQL, RLS, transactions and receipts
are real. This does not test provider login or final application pool admission.
"""

from __future__ import annotations

import asyncio
import json
import secrets
from contextlib import asynccontextmanager, contextmanager
from datetime import UTC, datetime, timedelta
from time import monotonic
from uuid import uuid4

import httpx
from sqlalchemy import text

from game_market_intel.administration_allowance import (
    AllowanceChange,
    AllowancePreview,
    AllowanceState,
    AllowanceValues,
)
from game_market_intel.api.bff_administration_allowance import ALLOWANCE_PATH
from game_market_intel.api.bff_auth_app import create_authentication_bff_app
from game_market_intel.api.bff_auth_runtime import (
    BffAuthenticationHttpConfig,
    build_bff_authentication_runtime,
)
from game_market_intel.api.bff_http_common import SESSION_COOKIE_NAME
from game_market_intel.authentication.auth0_profile import (
    Auth0ProviderProfileConfiguration,
)
from game_market_intel.authentication.auth_mutation_security import (
    AuthMutationHmacKeyring,
)
from game_market_intel.authentication.csrf import CsrfHmacKeyring
from game_market_intel.authentication.oidc_discovery import OidcEndpointOriginPolicy
from game_market_intel.authentication.oidc_initiation import (
    OidcInitiationProviderConfiguration,
)
from game_market_intel.authentication.oidc_provider import OidcTokenClientCredential
from game_market_intel.authentication.oidc_transaction import (
    OidcPkceSealingKeyring,
    OidcTransactionHmacKeyring,
)
from game_market_intel.authentication.research_session_policy import V2
from game_market_intel.authentication.session_security import (
    ApplicationSessionTokenCodec,
    SessionHmacKeyring,
)
from game_market_intel.storage.postgresql.administration import PostgresqlAdministration
from game_market_intel.storage.postgresql.administration_allowance_schema import TABLES
from game_market_intel.storage.postgresql.allowance_notifications import (
    PostgresqlAllowanceNotifications,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
    PostgresqlAuthPersistenceUnitOfWork,
    PostgresqlPreAuthPersistenceUnitOfWork,
)
from tools.verification import allowance_notice_http_cases as notice_http
from tools.verification.administration_allowance_cases import counts
from tools.verification.issuer_cutover_pg import NEW, gateway_for
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.password_revalidation_cases import CONFIG
from tools.verification.r6_browser_contract import ORIGIN

SAME = {"Origin": ORIGIN, "Sec-Fetch-Site": "same-origin"}
CLAIM = "https://synthetic-gmi.example.invalid/claims/auth0-session-attestation"


def make_app(resources, codec, calls, *, recovery_lookup=None):
    _, runtime, *_ = resources
    gateway = gateway_for(resources, NEW, absent_first=False)
    configuration = BffAuthenticationHttpConfig(
        "auth0",
        ORIGIN,
        OidcInitiationProviderConfiguration(
            NEW,
            "synthetic-admin",
            ORIGIN + "/api/v1/auth/callback",
            ("openid", "email"),
        ),
        Auth0ProviderProfileConfiguration(
            "synthetic-admin", CONFIG.connection_id, "SyntheticDatabase", CLAIM
        ),
        password_candidate=True,
        research_session_policy=V2,
        administration_enabled=True,
    )

    def no_provider(request):
        calls.append(request.url.path)
        raise AssertionError("Allowance HTTP must not invoke an identity provider.")

    @asynccontextmanager
    async def factory():
        yield await build_bff_authentication_runtime(
            configuration,
            token_codec=codec,
            csrf_keyring=CsrfHmacKeyring(
                active_key_id="adminsynthetic", active_key_bytes=b"C" * 32
            ),
            transaction_hmac_keyring=OidcTransactionHmacKeyring(
                active_bundle_key_id="adminh01",
                active_handle_key_bytes=b"H" * 32,
                active_state_key_bytes=b"T" * 32,
                active_nonce_key_bytes=b"N" * 32,
            ),
            pkce_sealing_keyring=OidcPkceSealingKeyring(
                active_key_id="adminsynthetic", active_key_bytes=b"K" * 32
            ),
            auth_mutation_hmac_keyring=AuthMutationHmacKeyring(
                current_key_id="adminsynthetic",
                current_key_bytes=b"M" * 32,
                current_effective_from=datetime.now(UTC) - timedelta(days=1),
            ),
            pre_auth_uow_factory=lambda: PostgresqlPreAuthPersistenceUnitOfWork(
                runtime.factories.pre_auth
            ),
            auth_uow_factory=lambda: PostgresqlAuthPersistenceUnitOfWork(
                runtime.factories.auth,
                password_candidate=True,
                research_session_policy=V2,
                revalidate=gateway.ensure,
            ),
            authenticated_uow_factory=lambda owner: (
                PostgresqlAuthenticatedPersistenceUnitOfWork(
                    runtime.factories.authenticated,
                    owner_user_id=owner,
                    revalidate=gateway.ensure,
                )
            ),
            clock=lambda: datetime.now(UTC),
            monotonic_clock=monotonic,
            uuid_factory=uuid4,
            entropy_source=secrets.token_bytes,
            endpoint_origin_policy=OidcEndpointOriginPolicy(
                frozenset({NEW.rstrip("/")})
            ),
            token_client_credential=OidcTokenClientCredential(
                "synthetic-admin", "synthetic-admin-secret"
            ),
            administration_store=PostgresqlAdministration(runtime.factories.operator),
            administration_recovery_lookup=recovery_lookup,
            allowance_notice_store=PostgresqlAllowanceNotifications(
                runtime.factories.authenticated
            ),
            transport=httpx.MockTransport(no_provider),
        )

    return create_authentication_bff_app(configuration, runtime_factory=factory)


@contextmanager
def cookie_bindings(admin, proofs, codec):
    issued = [codec.issue() for _ in proofs]
    statement = text(
        "UPDATE gmi.application_sessions SET session_token_hash=:new "
        "WHERE session_id=:session AND user_id=:owner AND session_token_hash=:old"
    )
    with admin.begin() as c:
        for proof, token in zip(proofs, issued, strict=True):
            assert (
                c.execute(
                    statement,
                    dict(
                        new=token.session_digest,
                        old=proof.credential_digest,
                        session=proof.session,
                        owner=proof.owner,
                    ),
                ).rowcount
                == 1
            )
    try:
        yield issued
    finally:
        with admin.begin() as c:
            for proof, token in zip(proofs, issued, strict=True):
                assert (
                    c.execute(
                        statement,
                        dict(
                            new=proof.credential_digest,
                            old=token.session_digest,
                            session=proof.session,
                            owner=proof.owner,
                        ),
                    ).rowcount
                    == 1
                )


@contextmanager
def reject_notice(admin):
    # Commit only this isolated fault trigger so a separate request transaction
    # encounters failure after its allowance and receipt writes. Keep pg_temp alive.
    with admin.connect() as c:
        c.execute(
            text(
                "CREATE FUNCTION pg_temp.reject_http_notice() RETURNS trigger "
                "LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'synthetic failure' "
                "USING ERRCODE='XX000'; END $$"
            )
        )
        c.execute(
            text(
                "CREATE TRIGGER reject_http_notice BEFORE INSERT ON "
                "gmi.administration_allowance_notifications FOR EACH ROW "
                "EXECUTE FUNCTION pg_temp.reject_http_notice()"
            )
        )
        c.commit()
        try:
            yield
        finally:
            c.execute(
                text(
                    "DROP TRIGGER reject_http_notice ON "
                    "gmi.administration_allowance_notifications"
                )
            )
            c.execute(text("DROP FUNCTION pg_temp.reject_http_notice()"))
            c.commit()


async def headers(client, token):
    client.cookies.clear()
    client.cookies.set(SESSION_COOKIE_NAME, token.wire_token)
    response = await client.get("/api/v1/session", headers=SAME)
    assert response.status_code == 200, ("bootstrap", response.status_code)
    data = response.json()["data"]
    assert data["authenticated"] is True
    return {**SAME, "X-GMI-CSRF": data["csrf_token"]}


async def exercise(resources, app, tokens):
    admin, _, _, _, _, _, owners = resources
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url=ORIGIN
        ) as client,
    ):
        actor_headers = await headers(client, tokens[0])
        response = await client.post(
            ALLOWANCE_PATH + "/read",
            headers=actor_headers,
            json={"target_user_id": str(owners[2])},
        )
        assert response.status_code == 200, ("read", response.status_code)
        state = AllowanceState.model_validate_json(json.dumps(response.json()["data"]))
        change = AllowanceChange(
            request_id=uuid4(),
            target_user_id=state.target_user_id,
            day=state.day,
            policy_version=state.policy.version,
            expected_revision=state.revision,
            expected_usage=state.usage,
            values=AllowanceValues(
                successful_reports=state.current.successful_reports + 1,
                paid_attempts=state.current.paid_attempts + 1,
                risk_units=state.current.risk_units + 1_000_000_000,
            ),
            reason="approved_supplement",
        )
        proposal = {
            "state": state.model_dump(mode="json"),
            "change": change.model_dump(mode="json"),
        }
        before = counts(admin)
        preview = await client.post(
            ALLOWANCE_PATH + "/preview", headers=actor_headers, json=proposal
        )
        assert preview.status_code == 200, ("preview", preview.status_code)
        expected = state.preview(change).model_dump(mode="json")
        assert preview.json()["data"] == expected and counts(admin) == before

        with reject_notice(admin):
            failed = await client.post(
                ALLOWANCE_PATH + "/change", headers=actor_headers, json=proposal
            )
        assert failed.status_code == 503, ("injected", failed.status_code)
        assert failed.json() == {
            "data": None,
            "warnings": [],
            "errors": [{"code": "service_unavailable"}],
        }
        assert "set-cookie" not in failed.headers and counts(admin) == before

        for _ in range(2):
            result = await client.post(
                ALLOWANCE_PATH + "/change", headers=actor_headers, json=proposal
            )
            assert result.status_code == 200, ("change/replay", result.status_code)
            assert result.json()["data"] == expected
            assert result.headers["cache-control"] == "no-store"
            assert "set-cookie" not in result.headers
        assert counts(admin) == (before[0], before[1] + 1, before[2] + 1)

        stale = await client.post(
            ALLOWANCE_PATH + "/preview", headers=actor_headers, json=proposal
        )
        assert stale.status_code == 409
        other_headers = await headers(client, tokens[1])
        replay = await client.post(
            ALLOWANCE_PATH + "/change", headers=other_headers, json=proposal
        )
        assert replay.status_code == 409 and "set-cookie" not in replay.headers
        ordinary_headers = await headers(client, tokens[2])
        denied = await client.post(
            ALLOWANCE_PATH + "/read",
            headers=ordinary_headers,
            json={"target_user_id": str(owners[0])},
        )
        assert denied.status_code == 403 and "set-cookie" not in denied.headers
        assert counts(admin) == (before[0], before[1] + 1, before[2] + 1)
        with admin.connect() as c:
            saved = c.execute(
                text(
                    "SELECT actor_user_id,owner_user_id,receipt FROM "
                    "gmi.administration_allowance_changes WHERE request_id=:request"
                ),
                dict(request=change.request_id),
            ).one()
        assert saved[0] == owners[0] and saved[1] == owners[2]
        stored = AllowancePreview.model_validate_json(json.dumps(saved[2]))
        assert stored == state.preview(change)
        await notice_http.own(
            admin, client, ordinary_headers, owners[2], change.request_id
        )
        foreign_headers = await headers(client, tokens[0])
        await notice_http.foreign(admin, client, foreign_headers, change.request_id)
        assert not client.is_closed


def verify(resources, elevated, ordinary):
    admin, *_ = resources
    codec = ApplicationSessionTokenCodec(
        SessionHmacKeyring(active_key_id="adminsynthetic", active_key_bytes=b"S" * 32)
    )
    provider_calls = []
    before = snapshot_data(admin)
    with cookie_bindings(admin, (*elevated, ordinary), codec) as tokens:
        app = make_app(resources, codec, provider_calls)
        asyncio.run(exercise(resources, app, tokens))
    assert provider_calls == []
    after = snapshot_data(admin)
    changed = {*TABLES, "administration_audit"}
    assert {k: v for k, v in after.items() if k not in changed} == {
        k: v for k, v in before.items() if k not in changed
    }
    return dict(
        native_http_session_csrf_operator_chain=True,
        native_http_failure_atomic=True,
        native_http_actor_bound_replay_and_stale_preview=True,
        native_http_ordinary_account_refused=True,
        native_http_usage_fees_sessions_reports_unchanged=True,
        native_http_notice_owner_read_ack_and_independent_readback=True,
        native_http_notice_foreign_missing_same_refusal=True,
        native_http_notice_ack_no_allowance_fee_session_or_report_write=True,
        native_http_provider_calls=0,
    )
