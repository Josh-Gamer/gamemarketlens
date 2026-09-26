"""Real HTTP/OIDC boundaries and function-only task-PG absence acceptance."""

from __future__ import annotations

import asyncio
import json
from uuid import uuid4

import httpx
from pydantic import SecretStr
from sqlalchemy import text

from game_market_intel.authentication.password_revalidation import (
    EXCLUDED_FIELDS,
    ManagementPasswordClient,
    PasswordRevalidationUnavailable,
)
from game_market_intel.storage.postgresql.password_revalidation_gateway import (
    PasswordRevalidationGateway,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.password_absence_oidc import (
    NAV,
    ORIGIN,
    SAME,
    SignedProvider,
    make_app,
)
from tools.verification.password_revalidation_cases import MANAGEMENT


def verify(admin, runtime, receiver, checker, owners, passed):
    calls = []
    variants = {}
    hooks = {}

    def respond(request):
        assert request.url.host == "synthetic-r5.us.auth0.com"
        assert "cookie" not in request.headers
        calls.append(request.method)
        if request.method == "POST":
            assert request.url.path == "/oauth/token"
            assert json.loads(request.content)["scope"] == "read:users"
            return httpx.Response(
                200,
                json=dict(
                    access_token="synthetic-absence-token",
                    expires_in=3600,
                    scope="read:users",
                    token_type="Bearer",
                ),
            )
        assert request.url.path.startswith("/api/v2/users/auth0|")
        assert dict(request.url.params) == dict(
            fields=EXCLUDED_FIELDS, include_fields="false"
        )
        subject = request.url.path.removeprefix("/api/v2/users/")
        if subject in hooks:
            hooks.pop(subject)()
        return httpx.Response(
            200,
            json=dict(
                **(
                    {"last_password_reset": variants[subject]}
                    if subject in variants
                    else {}
                ),
                user_id=subject,
                identities=[
                    dict(
                        connection=MANAGEMENT.connection,
                        provider="auth0",
                        user_id=subject.removeprefix("auth0|"),
                        isSocial=False,
                    )
                ],
            ),
        )

    gateway = PasswordRevalidationGateway(
        SecretStr(checker.url.render_as_string(hide_password=False)),
        MANAGEMENT,
        ManagementPasswordClient(MANAGEMENT, transport=httpx.MockTransport(respond)),
    )
    # Old accounts with only an absent local observation are not new first bindings.
    try:
        gateway.ensure(owners[0][0])
    except PasswordRevalidationUnavailable:
        pass
    else:
        raise AssertionError("Unadopted absence was accepted.")
    passed("absence_before_explicit_adoption_rejected")
    from time import sleep

    from sqlalchemy.exc import SQLAlchemyError

    try:
        with runtime.operator_engine.begin() as c:
            c.scalar(text("SELECT gmi.adopt_password_absence(:r)"), dict(r=uuid4()))
    except SQLAlchemyError:
        pass
    else:
        raise AssertionError("Adoption accepted an inflight observation.")
    # A real elapsed deadline, without altering any observation or policy row.
    with checker.connect() as c:
        assert (
            c.scalar(text("SELECT gmi.password_revalidation_state()"))["inflight"] == 1
        )
    sleep(15)
    with runtime.operator_engine.begin() as c:
        request = uuid4()
        assert c.scalar(text("SELECT gmi.adopt_password_absence(:r)"), dict(r=request))
        assert c.scalar(text("SELECT gmi.adopt_password_absence(:r)"), dict(r=request))
        assert (
            c.scalar(text("SELECT gmi.adopt_password_absence(:r)"), dict(r=uuid4()))
            is False
        )
    passed("explicit_idempotent_adoption_same_request_only")
    pg._reset_registration_control(admin)
    provider = SignedProvider()
    app = make_app(runtime, provider, gateway.ensure)

    async def run():
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app),
                base_url=ORIGIN,
                follow_redirects=False,
            ) as browser:
                started = await browser.post(
                    "/api/v1/auth/sign-up", headers=SAME, json={}
                )
                query = provider.authorize(started, seed=1501)
                returned = await browser.get(
                    "/api/v1/auth/callback?" + query, headers=NAV
                )
                assert returned.status_code == 303, (
                    "first_callback",
                    returned.status_code,
                )
                assert returned.headers["location"] == "/"
                assert any(
                    "gmi" in cookie
                    for cookie in returned.headers.get_list("set-cookie")
                )
                with admin.connect() as c:
                    owner = c.scalar(
                        text(
                            "SELECT user_id FROM gmi.external_identities "
                            "WHERE subject='auth0|new-1501'"
                        )
                    )
                    assert owner is not None
                    state = c.execute(
                        text(
                            "SELECT r.observation_kind,r.reset_value,"
                            "r.confirmed_at,r.valid_until-r.started_at FROM "
                            "gmi.password_revalidation_requests "
                            "r WHERE owner_user_id=:o"
                        ),
                        dict(o=owner),
                    ).one()
                    assert state[0] == "absent" and state[1] is None
                    assert state[2] is not None and state[3].total_seconds() == 600
                    assert (
                        c.scalar(
                            text(
                                "SELECT count(*) FROM gmi.application_sessions "
                                "WHERE user_id=:o"
                            ),
                            dict(o=owner),
                        )
                        == 1
                    )
                    assert (
                        c.scalar(
                            text(
                                "SELECT count(*) FROM gmi.owner_password_security "
                                "WHERE owner_user_id=:o"
                            ),
                            dict(o=owner),
                        )
                        == 0
                    )
                    assert (
                        c.scalar(
                            text(
                                "SELECT count(*) FROM gmi.research_cost_owners "
                                "WHERE owner_user_id=:o"
                            ),
                            dict(o=owner),
                        )
                        == 0
                    )
                    assert (
                        c.scalar(
                            text(
                                "SELECT count(*) FROM gmi.automatic_reports "
                                "WHERE owner_user_id=:o"
                            ),
                            dict(o=owner),
                        )
                        == 0
                    )
                    assert (
                        c.scalar(
                            text("SELECT role FROM gmi.users WHERE user_id=:o"),
                            dict(o=owner),
                        )
                        == "user"
                    )
                passed(
                    "signed_signup_verified_password_first_binding_http_absence_committed_cookie"
                )
                before = len(calls)
                await asyncio.to_thread(gateway.ensure, owner)
                assert len(calls) == before
                passed("fresh_absence_reused_without_provider_or_expiry_extension")
                from tools.verification.password_absence_safety import exercise

                await exercise(
                    admin,
                    runtime,
                    receiver,
                    checker,
                    browser,
                    provider,
                    owner,
                    gateway,
                    variants,
                    hooks,
                    calls,
                    passed,
                )

    try:
        asyncio.run(run())
    finally:
        gateway.close()
