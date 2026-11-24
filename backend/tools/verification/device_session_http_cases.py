"""Verify remembered sign-in and revocation using synthetic accounts."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from http.cookies import SimpleCookie
from unittest.mock import patch
from urllib.parse import parse_qs
from uuid import UUID, uuid4

import httpx
from sqlalchemy import text

from game_market_intel.api.bff_http_common import SESSION_COOKIE_NAME
from game_market_intel.authentication.research_session_policy import V3, V4
from tools.verification import password_absence_oidc as oidc
from tools.verification.account_disablement_postgresql import DISABLE
from tools.verification.issuer_cutover_pg import NEW, gateway_for
from tools.verification.password_revalidation_cases import CONFIG
from tools.verification.password_session_scenarios import APPLY
from tools.verification.r6_browser_contract import ORIGIN

SAME = {"Origin": ORIGIN, "Sec-Fetch-Site": "same-origin"}


async def _login(browser, provider, seed):
    started = await browser.post(
        "/api/v1/auth/sign-in", headers=SAME, json={"session_duration": "seven_days"}
    )
    query = provider.authorize(started, seed=seed, auth_age=5)
    code = parse_qs(query)["code"][0]
    claims = provider.codes[code]["claims"]
    claims["sub"] = f"auth0|independent-{seed}"
    expected = datetime.fromtimestamp(claims["auth_time"], UTC)
    result = await browser.get("/api/v1/auth/callback?" + query, headers=oidc.NAV)
    assert result.status_code == 303, ("device callback", result.status_code)
    session = await _session(browser)
    assert session["authenticated"] and session["session_policy"] == V4
    deadline = datetime.fromisoformat(session["session"]["absolute_expires_at"])
    assert expected + timedelta(days=7) == deadline
    cookies = SimpleCookie()
    for item in result.headers.get_list("set-cookie"):
        cookies.load(item)
    cookie = cookies[SESSION_COOKIE_NAME]
    remaining = int((deadline - datetime.now(UTC)).total_seconds())
    assert abs(int(cookie["max-age"]) - remaining) <= 2
    assert cookie["secure"] and cookie["httponly"] and cookie["path"] == "/"
    assert cookie["samesite"].lower() == "lax" and not cookie["domain"]
    return session


async def _session(browser):
    reply = await browser.get("/api/v1/session", headers=SAME)
    assert reply.status_code == 200, ("session read", reply.status_code)
    return reply.json()["data"]


def _notify_password_change(receiver):
    stamp = datetime.now(UTC)
    value = Decimal(str(stamp.timestamp()))
    with receiver.begin() as connection:
        row = connection.scalar(
            APPLY,
            dict(
                delivery=uuid4(),
                digest=uuid4().bytes + uuid4().bytes,
                issuer=NEW,
                tenant=CONFIG.tenant,
                connection=CONFIG.connection_id,
                target=ORIGIN,
                subject="auth0|independent-931",
                reset=stamp.isoformat().replace("+00:00", "Z"),
                value=value,
                cutoff=int(value.to_integral_value(rounding="ROUND_CEILING")),
                sent=stamp,
                received=stamp,
            ),
        )
    assert row["outcome"] == "applied", ("password change", row["outcome"])


async def verify(resources):
    admin, runtime, _, _, receiver, _, owners = resources
    gateway = gateway_for(resources, NEW, absent_first=False)
    base_config = oidc.config

    def config():
        return replace(
            base_config(),
            public_sign_up_enabled=False,
            research_session_policy=V3,
            device_login_enabled=True,
        )

    try:
        with patch.object(oidc, "ORIGIN", ORIGIN), patch.object(oidc, "ISSUER", NEW):
            with patch.object(oidc, "config", config):
                provider = oidc.SignedProvider()
                app = oidc.make_app(runtime, provider, gateway.ensure)
                async with app.router.lifespan_context(app):
                    transport = httpx.ASGITransport(app)
                    async with httpx.AsyncClient(
                        transport=transport, base_url=ORIGIN
                    ) as browser:
                        first = await _login(browser, provider, 931)
                        session_id = UUID(first["session"]["session_id"])
                        logged_out = await browser.post(
                            "/api/v1/auth/logout",
                            headers={**SAME, "X-GMI-CSRF": first["csrf_token"]},
                            json={},
                        )
                        assert logged_out.status_code == 200
                        assert not (await _session(browser))["authenticated"]
                        with admin.connect() as connection:
                            assert (
                                connection.scalar(
                                    text(
                                        "SELECT revocation_reason "
                                        "FROM gmi.application_sessions "
                                        "WHERE user_id=:owner AND session_id=:session"
                                    ),
                                    {"owner": owners[0], "session": session_id},
                                )
                                == "user_logout"
                            )
                        second = await _login(browser, provider, 932)
                        assert second["account_email"] != first["account_email"]
                        with admin.connect() as connection:
                            assert (
                                connection.scalar(
                                    text(
                                        "SELECT user_id FROM gmi.application_sessions "
                                        "WHERE session_id=:session "
                                        "AND revoked_at IS NULL"
                                    ),
                                    {"session": UUID(second["session"]["session_id"])},
                                )
                                == owners[1]
                            )
                        # A distinct device session remains active for the first owner.
                        async with httpx.AsyncClient(
                            transport=transport, base_url=ORIGIN
                        ) as other:
                            await _login(other, provider, 931)
                            _notify_password_change(receiver)
                            assert not (await _session(other))["authenticated"]
                            assert (await _session(browser))["authenticated"]
                        now = datetime.now(UTC)
                        with runtime.operator_engine.begin() as connection:
                            disabled = connection.scalar(
                                text(DISABLE),
                                dict(
                                    owner=owners[1],
                                    request=uuid4(),
                                    action="disable_preserve_data",
                                    reason="author_verified_request",
                                    start=now - timedelta(seconds=1),
                                    end=now + timedelta(minutes=1),
                                ),
                            )
                        assert disabled["outcome"] == "disabled", (
                            "account disablement",
                            disabled["outcome"],
                        )
                        assert not (await _session(browser))["authenticated"]
    finally:
        gateway.close()
