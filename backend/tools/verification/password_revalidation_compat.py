"""Exercise the archived production revision with the new disabled graph."""

from __future__ import annotations

import asyncio
import base64
import json
from dataclasses import replace

import httpx
from sqlalchemy import text

from game_market_intel.api.protected_app import create_protected_app
from game_market_intel.authentication.research_session_policy import V1
from tools.verification.password_revalidation_cases import (
    CONFIG,
    ISSUER,
    MANAGEMENT,
)
from tools.verification.research_cost_runtime import closed_factories, inputs_for


def verify(admin, runtime, url, roles, passed):
    login, password = "gmi_independent_compat", "synthetic-compat-receiver"
    with admin.begin() as connection:
        connection.exec_driver_sql(
            f"CREATE ROLE {login} LOGIN PASSWORD '{password}' "
            "NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS"
        )
        connection.exec_driver_sql(
            f'GRANT CONNECT ON DATABASE "{url.database}" TO {login}'
        )
        connection.exec_driver_sql(
            f"GRANT gmi_password_receiver_runtime TO {login} "
            "WITH INHERIT TRUE, SET FALSE, ADMIN FALSE"
        )
    with runtime.operator_engine.begin() as connection:
        assert connection.scalar(
            text("SELECT gmi.configure_password_security(:i,:t,:c,:o,true)"),
            dict(
                i=ISSUER,
                t=CONFIG.tenant,
                c=CONFIG.connection_id,
                o=CONFIG.target_origin,
            ),
        )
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
            "GMI_BFF_PASSWORD_DATABASE_URL": url.set(username=login, password=password)
            .update_query_dict({"sslmode": "disable", "connect_timeout": "5"})
            .render_as_string(hide_password=False),
            "GMI_BFF_RESEARCH_SESSION_POLICY": V1,
        }
    )

    def never_construct():
        raise AssertionError("Disabled Management client was constructed.")

    async def run():
        app = create_protected_app(
            values,
            factories=replace(closed_factories(), management_transport=never_construct),
        )
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app), base_url=CONFIG.target_origin
            ) as client:
                response = await client.get(
                    "/api/v1/session",
                    headers={
                        "Origin": CONFIG.target_origin,
                        "Sec-Fetch-Site": "same-origin",
                    },
                )
                assert response.status_code == 200
                assert response.json()["data"]["authenticated"] is False

    asyncio.run(run())
    with admin.connect() as connection:
        assert (
            connection.scalar(
                text("SELECT version_num FROM public.gmi_alembic_version")
            )
            == "r4oc0019"
        )
        assert (
            connection.scalar(
                text("SELECT version FROM gmi.password_security_policy WHERE active")
            )
            == V1
        )
    passed("old_production_schema_active_v1_startup_zero_management_client")
