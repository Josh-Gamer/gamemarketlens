"""Sensitive-flow negatives through actual BFF services and synthetic task PG."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import httpx
from sqlalchemy import text
from sqlalchemy.engine import Engine

from game_market_intel.authentication.research_session_policy import V2
from tools.verification import postgresql_foundation as pg
from tools.verification.research_session_oidc import (
    NAV,
    ORIGIN,
    SAME,
    SignedProvider,
    make_app,
)
from tools.verification.research_session_scenarios import issue

INTENT = "/api/v1/sessions/revocation-intent"


async def verify(
    admin: Engine,
    runtime: pg._RoleSpecificRuntime,
    passed: Callable[[str], None],
) -> None:
    cases = (
        "target",
        "purpose",
        "foreign",
        "cancel",
        "replacement",
        "rotation",
        "all",
        "cancel_callback",
        "logout_callback",
        "other_owner_callback",
    )
    for index, case in enumerate(cases):
        provider = SignedProvider()
        app = make_app(runtime, provider)
        async with app.router.lifespan_context(app):
            seed = 840 + index
            owner, _ = pg._seed_sign_in_identity(
                admin, seed=seed, now=datetime.now(UTC) - timedelta(hours=1)
            )
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app),
                base_url=ORIGIN,
                follow_redirects=False,
            ) as client:

                async def bootstrap() -> dict[str, Any]:
                    response = await client.get("/api/v1/session", headers=SAME)
                    assert response.status_code == 200
                    return response.json()["data"]

                async def login() -> dict[str, Any]:
                    response = await client.post(
                        "/api/v1/auth/sign-in", headers=SAME, json={}
                    )
                    query = provider.authorize(response, seed=seed)
                    returned = await client.get(
                        "/api/v1/auth/callback?" + query, headers=NAV
                    )
                    assert returned.status_code == 303
                    return await bootstrap()

                first = await login()
                target = first["session"]["session_id"]
                second = await login()
                headers = {**SAME, "X-GMI-CSRF": second["csrf_token"]}
                shape = {
                    "action": "create",
                    "purpose": "revoke_other",
                    "target_session_id": target,
                }
                created = await client.post(INTENT, headers=headers, json=shape)
                assert created.status_code == 200
                intent = created.json()["data"]["intent"]
                iid = intent["intent_id"]
                if case == "target":
                    response = await client.request(
                        "DELETE",
                        "/api/v1/sessions/" + str(uuid4()),
                        headers=headers,
                        json={"intent_id": iid},
                    )
                    assert response.status_code == 403
                elif case == "purpose":
                    response = await client.post(
                        "/api/v1/sessions/revoke-all",
                        headers=headers,
                        json={"intent_id": iid},
                    )
                    assert response.status_code == 403
                elif case == "foreign":
                    foreign, identity = pg._seed_sign_in_identity(
                        admin, seed=855, now=datetime.now(UTC) - timedelta(hours=1)
                    )
                    request, _ = issue(
                        runtime, policy=V2, owner=foreign, identity=identity, seed=855
                    )
                    response = await client.post(
                        INTENT,
                        headers=headers,
                        json={**shape, "target_session_id": str(request.session_id)},
                    )
                    assert response.status_code == 403
                elif case in {"cancel", "replacement"}:
                    if case == "cancel":
                        response = await client.post(
                            INTENT,
                            headers=headers,
                            json={**shape, "action": "cancel", "intent_id": iid},
                        )
                        assert response.status_code == 200
                    else:
                        response = await client.post(
                            INTENT, headers=headers, json=shape
                        )
                        assert response.status_code == 200
                        assert response.json()["data"]["intent"]["intent_id"] != iid
                    rejected = await client.request(
                        "DELETE",
                        "/api/v1/sessions/" + target,
                        headers=headers,
                        json={"intent_id": iid},
                    )
                    assert rejected.status_code == 403
                elif case == "rotation":
                    response = await client.post(
                        "/api/v1/session/rotate", headers=headers, json={}
                    )
                    assert response.status_code == 200
                    rotated = response.json()["data"]
                    assert (
                        rotated["session"]["session_id"]
                        == second["session"]["session_id"]
                    )
                    headers["X-GMI-CSRF"] = rotated["csrf_token"]
                    rejected = await client.request(
                        "DELETE",
                        "/api/v1/sessions/" + target,
                        headers=headers,
                        json={"intent_id": iid},
                    )
                    assert rejected.status_code == 403
                    assert (
                        rotated["session"]["absolute_expires_at"]
                        == second["session"]["absolute_expires_at"]
                    )
                elif case == "all":
                    response = await client.post(
                        INTENT,
                        headers=headers,
                        json={
                            "action": "create",
                            "purpose": "revoke_all",
                            "target_session_id": None,
                        },
                    )
                    assert response.status_code == 200
                    all_id = response.json()["data"]["intent"]["intent_id"]
                    response = await client.post(
                        "/api/v1/sessions/revoke-all",
                        headers=headers,
                        json={"intent_id": all_id},
                    )
                    assert response.status_code == 200
                    assert (await bootstrap())["authenticated"] is False
                else:
                    started = await client.post(
                        "/api/v1/auth/sign-in",
                        headers=headers,
                        json={"revocation_intent_id": iid},
                    )
                    signing_seed = seed
                    if case == "other_owner_callback":
                        signing_seed = 856
                        pg._seed_sign_in_identity(
                            admin,
                            seed=856,
                            now=datetime.now(UTC) - timedelta(hours=1),
                        )
                    query = provider.authorize(started, seed=signing_seed)
                    if case == "cancel_callback":
                        response = await client.post(
                            INTENT,
                            headers=headers,
                            json={**shape, "action": "cancel", "intent_id": iid},
                        )
                        assert response.status_code == 200
                    if case == "logout_callback":
                        response = await client.post(
                            "/api/v1/auth/logout", headers=headers, json={}
                        )
                        assert response.status_code == 200
                    returned = await client.get(
                        "/api/v1/auth/callback?" + query, headers=NAV
                    )
                    # The existing generic callback contract redirects failures.
                    # Its separate 401/503 page contract remains out of this slice.
                    assert returned.status_code == 303
                    assert returned.headers["location"] == "/"
                    assert len(returned.headers.get_list("set-cookie")) == 1
                    # An invalid linked return publishes no new application session.
                    with admin.connect() as connection:
                        assert (
                            connection.scalar(
                                text(
                                    "SELECT count(*) FROM gmi.application_sessions "
                                    "WHERE user_id=:owner"
                                ),
                                {"owner": owner},
                            )
                            == 2
                        )
                if case != "all":
                    with admin.connect() as connection:
                        assert (
                            connection.scalar(
                                text(
                                    "SELECT revoked_at FROM gmi.application_sessions "
                                    "WHERE session_id=:target"
                                ),
                                {"target": UUID(target)},
                            )
                            is None
                        )
                passed("v2_bff_intent_" + case + "_exact_binding_no_implicit_revoke")
