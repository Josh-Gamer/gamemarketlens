"""Frozen synthetic Management responses; no live transport or database access."""

import json
import re
from collections.abc import Sequence

import httpx

from game_market_intel.authentication.password_revalidation import (
    ManagementConfiguration,
)


def password_transport(
    profiles: Sequence[Sequence[str | None]], configuration: ManagementConfiguration
) -> httpx.MockTransport:
    """Frozen fictional provider input; real checks and observation expiry remain.

    Use this fixture's frozen seeded identities. Never mirror later
    revocation/state changes back as provider truth or issue a network request.
    """
    frozen = {}
    for subject, kind, reset in profiles:
        assert isinstance(subject, str) and re.fullmatch(
            r"auth0\|independent-[0-9]+", subject
        )
        assert subject not in frozen and isinstance(kind, str)
        assert kind in {"present", "absent"}
        if kind == "present":
            assert isinstance(reset, str) and reset.endswith("Z")
        frozen[subject] = (kind, reset)
    assert 1 <= len(frozen) <= 100

    def respond(request: httpx.Request) -> httpx.Response:
        assert request.url.host == "synthetic-r5.us.auth0.com"
        assert "cookie" not in request.headers
        if request.method == "POST" and request.url.path == "/oauth/token":
            assert json.loads(request.content)["audience"] == configuration.audience
            return httpx.Response(
                200,
                json=dict(
                    access_token="synthetic-queue-password-token",
                    token_type="Bearer",
                    expires_in=600,
                    scope="read:users",
                ),
            )
        assert request.method == "GET"
        subject = request.url.path.removeprefix("/api/v2/users/")
        assert request.url.path.startswith("/api/v2/users/") and subject in frozen
        kind, reset = frozen[subject]
        return httpx.Response(
            200,
            json={
                "user_id": subject,
                "identities": [
                    dict(
                        connection=configuration.connection,
                        provider="auth0",
                        user_id=subject.removeprefix("auth0|"),
                        isSocial=False,
                    )
                ],
                **({"last_password_reset": reset} if kind == "present" else {}),
            },
        )

    return httpx.MockTransport(respond)
