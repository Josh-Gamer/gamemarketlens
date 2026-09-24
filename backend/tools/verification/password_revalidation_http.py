"""Configured BFF lifespan and real HTTP state semantics against task PG."""

from __future__ import annotations

import asyncio
import base64
import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from time import sleep

import httpx
from pydantic import SecretStr
from sqlalchemy import text

from game_market_intel.api.bff_application_config import (
    load_bff_application_configuration,
)
from game_market_intel.api.protected_app import create_protected_app
from game_market_intel.authentication.password_revalidation import (
    ManagementPasswordClient,
)
from game_market_intel.authentication.research_session_policy import V2
from game_market_intel.authentication.session_security import (
    ApplicationSessionTokenCodec,
)
from game_market_intel.storage.postgresql.password_revalidation_gateway import (
    PasswordRevalidationGateway,
)
from tools.verification.password_revalidation_cases import (
    CONFIG,
    ISSUER,
    MANAGEMENT,
    issue,
)
from tools.verification.research_cost_runtime import closed_factories, inputs_for


def configured_values(url, roles, receiver, checker):
    values = inputs_for(url, roles)
    values.update(
        {
            "GMI_BFF_ISSUER": ISSUER,
            "GMI_BFF_EXPECTED_ORIGIN": CONFIG.target_origin,
            "GMI_BFF_CALLBACK_URI": CONFIG.target_origin + "/api/v1/auth/callback",
            "GMI_BFF_C1_CLAIM": CONFIG.target_origin
            + "/claims/auth0-session-attestation",
            "GMI_BFF_OIDC_ORIGINS": json.dumps([ISSUER.rstrip("/")]),
            "GMI_BFF_CONNECTION_ID": CONFIG.connection_id,
            "GMI_BFF_CONNECTION_NAME": MANAGEMENT.connection,
            "GMI_BFF_PASSWORD_RECOVERY_MODE": "candidate",
            "GMI_BFF_PASSWORD_TENANT": CONFIG.tenant,
            "GMI_BFF_PASSWORD_KEY_ID": CONFIG.key_id,
            "GMI_BFF_PASSWORD_HMAC_KEY": base64.urlsafe_b64encode(CONFIG.key)
            .rstrip(b"=")
            .decode(),
            "GMI_BFF_PASSWORD_DATABASE_URL": receiver.url.update_query_dict(
                {"sslmode": "disable", "connect_timeout": "5"}
            ).render_as_string(hide_password=False),
            "GMI_BFF_RESEARCH_SESSION_POLICY": V2,
            "GMI_BFF_PASSWORD_REVALIDATION_MODE": "candidate",
            "GMI_BFF_PASSWORD_REVALIDATION_CLIENT_ID": MANAGEMENT.client_id,
            "GMI_BFF_PASSWORD_REVALIDATION_CLIENT_SECRET": (
                MANAGEMENT.client_secret.get_secret_value()
            ),
            "GMI_BFF_PASSWORD_REVALIDATION_DATABASE_URL": checker.url.update_query_dict(
                {"sslmode": "disable", "connect_timeout": "5"}
            ).render_as_string(hide_password=False),
        }
    )
    return values


def verify(admin, runtime, url, roles, receiver, checker, passed):
    values = configured_values(url, roles, receiver, checker)
    configuration = load_bff_application_configuration(values)
    assert configuration is not None
    with admin.connect() as connection:
        owner, identity = connection.execute(
            text(
                "SELECT user_id,external_identity_id FROM gmi.external_identities "
                "WHERE issuer=:i AND subject='auth0|independent-931'"
            ),
            {"i": ISSUER},
        ).one()
    status = [200]
    calls = []
    reset = (
        (datetime.now(UTC) - timedelta(minutes=10)).isoformat().replace("+00:00", "Z")
    )

    def handler(request):
        calls.append(request.method)
        if request.method == "POST":
            return httpx.Response(
                200,
                json={
                    "access_token": "synthetic-independent-component-token",
                    "token_type": "Bearer",
                    "expires_in": 3600,
                    "scope": "read:users",
                },
            )
        assert request.url.path == "/api/v2/users/auth0|independent-931"
        if status[0] != 200:
            return httpx.Response(status[0])
        return httpx.Response(
            200,
            json={
                "user_id": "auth0|independent-931",
                "last_password_reset": reset,
                "identities": [
                    {
                        "provider": "auth0",
                        "connection": MANAGEMENT.connection,
                        "user_id": "independent-931",
                        "isSocial": False,
                    }
                ],
            },
        )

    transport = httpx.MockTransport(handler)
    check = PasswordRevalidationGateway(
        SecretStr(values["GMI_BFF_PASSWORD_REVALIDATION_DATABASE_URL"]),
        MANAGEMENT,
        ManagementPasswordClient(MANAGEMENT, transport=transport),
    )
    with admin.connect() as connection:
        ready = connection.scalar(
            text(
                "SELECT greatest("
                "(SELECT max(deadline)+interval '5 seconds' "
                "FROM gmi.password_revalidation_requests),"
                "(SELECT max(next_token_at) FROM gmi.password_revalidation_budget))"
            )
        )
    wait = max(0, (ready - datetime.now(UTC)).total_seconds())
    assert wait <= 15
    sleep(wait + 0.02)
    token = ApplicationSessionTokenCodec(configuration.session_keys).issue()

    request, session = issue(
        runtime,
        owner,
        identity,
        931,
        V2,
        revalidate=check.ensure,
        auth_age=297,
        digest=token.session_digest,
    )
    factories = replace(closed_factories(), management_transport=lambda: transport)

    def expire():
        with admin.begin() as connection:
            connection.execute(
                text(
                    "UPDATE gmi.password_revalidation_requests SET "
                    "started_at=statement_timestamp()-interval '601 seconds',"
                    "deadline=statement_timestamp()-interval '591 seconds',"
                    "valid_until=statement_timestamp()-interval '1 second' "
                    "WHERE owner_user_id=:o"
                ),
                {"o": owner},
            )
            connection.execute(
                text(
                    "UPDATE gmi.password_revalidation_observations o "
                    "SET valid_until=r.valid_until "
                    "FROM gmi.password_revalidation_requests r "
                    "WHERE r.request_id=o.request_id AND r.owner_user_id=:u"
                ),
                {"u": owner},
            )
            available = connection.scalar(
                text("SELECT next_user_at FROM gmi.password_revalidation_budget")
            )
        wait = max(0, (available - datetime.now(UTC)).total_seconds())
        assert wait <= 1
        sleep(wait + 0.02)

    async def run():
        # Durable adoption rejects both omitted configuration and an old V1 graph.
        for change in (
            {"GMI_BFF_PASSWORD_REVALIDATION_MODE": "disabled"},
            {"GMI_BFF_RESEARCH_SESSION_POLICY": "r5-fresh-auth-300-v1"},
        ):
            rejected_app = create_protected_app(values | change, factories=factories)
            try:
                async with rejected_app.router.lifespan_context(rejected_app):
                    raise AssertionError("Adopted policy accepted incompatible graph.")
            except RuntimeError:
                pass
        before = len(calls)
        app = create_protected_app(values, factories=factories)
        headers = {
            "Origin": CONFIG.target_origin,
            "Sec-Fetch-Site": "same-origin",
            "Cookie": "__Host-gmi_session=" + token.wire_token,
        }
        async with app.router.lifespan_context(app):
            assert len(calls) == before
            passed("configured_graph_startup_no_management_call_missing_config_denied")
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app),
                base_url=CONFIG.target_origin,
            ) as client:
                first = await client.get("/api/v1/session", headers=headers)
                assert first.status_code == 200
                assert first.json()["data"]["authenticated"] is True
                headers["X-GMI-CSRF"] = first.json()["data"]["csrf_token"]
                with admin.connect() as connection:
                    deadlines = connection.execute(
                        text(
                            "SELECT last_seen_at,idle_expires_at,absolute_expires_at "
                            "FROM gmi.application_sessions WHERE session_id=:s"
                        ),
                        {"s": session.session_id},
                    ).one()
                assert tuple(deadlines) == (
                    session.session_created_at,
                    session.idle_expires_at,
                    session.absolute_expires_at,
                )
                passed("actual_http_passive_state_keeps_idle_and_absolute")

                with admin.connect() as connection:
                    token_at = connection.scalar(
                        text(
                            "SELECT next_token_at FROM gmi.password_revalidation_budget"
                        )
                    )
                token_wait = max(0, (token_at - datetime.now(UTC)).total_seconds())
                assert token_wait <= 10
                await asyncio.sleep(token_wait + 0.02)
                expire()
                status[0] = 429
                denied = await client.get("/api/v1/sessions", headers=headers)
                assert denied.status_code == 503
                assert "set-cookie" not in denied.headers
                count = len(calls)
                again = await client.get("/api/v1/sessions", headers=headers)
                assert again.status_code == 503 and len(calls) == count
                assert "set-cookie" not in again.headers
                passed("actual_http_503_retains_cookie_no_hidden_retry")

                expire()
                status[0] = 200
                retried = await client.get("/api/v1/sessions", headers=headers)
                assert retried.status_code == 200
                assert len(calls) == count + 1
                passed("explicit_http_retry_after_recovery_reuses_token")

                assert datetime.now(UTC).timestamp() > request.verified_auth_time + 300
                intent = await client.post(
                    "/api/v1/sessions/revocation-intent",
                    headers=headers,
                    json={
                        "action": "create",
                        "purpose": "revoke_all",
                        "target_session_id": None,
                    },
                )
                assert intent.status_code == 200
                iid = intent.json()["data"]["intent"]["intent_id"]
                sensitive = await client.post(
                    "/api/v1/sessions/revoke-all",
                    headers=headers,
                    json={"intent_id": iid},
                )
                assert sensitive.status_code == 409
                assert "set-cookie" not in sensitive.headers
                passed("actual_http_409_recent_auth_required_retains_ordinary_session")

                # Provider outage does not prevent ordinary logout.
                expire()
                status[0] = 429
                count = len(calls)
                logged_out = await client.post(
                    "/api/v1/auth/logout",
                    headers=headers,
                    json={},
                )
                assert logged_out.status_code == 200
                assert len(calls) == count
                assert "Max-Age=0" in logged_out.headers["set-cookie"]
                denied = await client.get("/api/v1/sessions", headers=headers)
                assert denied.status_code == 401
                assert "Max-Age=0" in denied.headers["set-cookie"]
                assert len(calls) == count
                passed("actual_http_logout_without_provider_then_true_401_clear_cookie")

    try:
        asyncio.run(run())
    finally:
        check.close()
