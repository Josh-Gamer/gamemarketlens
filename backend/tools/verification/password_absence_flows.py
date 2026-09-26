"""Existing real source/model/C17 owners exercised on the additive schema."""

from datetime import UTC, datetime
from decimal import Decimal

import httpx
from pydantic import SecretStr
from sqlalchemy import text

from game_market_intel.authentication.password_revalidation import (
    ManagementPasswordClient,
)
from game_market_intel.authentication.research_session_policy import V2
from game_market_intel.storage.postgresql.password_revalidation_gateway import (
    PasswordRevalidationGateway,
)
from tools.verification.password_revalidation_cases import MANAGEMENT, issue


def age(admin, owner):
    with admin.begin() as c:
        c.execute(
            text(
                "UPDATE gmi.password_revalidation_observations "
                "SET valid_until=valid_until-interval '601 seconds' "
                "WHERE external_identity_id IN (SELECT external_identity_id "
                "FROM gmi.external_identities WHERE user_id=:o)"
            ),
            dict(o=owner),
        )
        c.execute(
            text(
                "UPDATE gmi.password_revalidation_requests SET "
                "started_at=started_at-interval '601 seconds',"
                "deadline=deadline-interval '601 seconds',"
                "valid_until=valid_until-interval '601 seconds',"
                "received_at=received_at-interval '601 seconds',"
                "decision_at=decision_at-interval '601 seconds',"
                "confirmed_at=confirmed_at-interval '601 seconds' "
                "WHERE owner_user_id=:o"
            ),
            dict(o=owner),
        )


def verify(admin, runtime, receiver, checker, owners, url, roles, output, passed):
    from tools.verification.password_revalidation_business import verify as business
    from tools.verification.password_revalidation_joint import verify as joint

    owner, identity, seed = owners[1]
    with admin.connect() as c:
        value = c.scalar(
            text(
                "SELECT reset_value FROM gmi.owner_password_security "
                "WHERE owner_user_id=:o"
            ),
            dict(o=owner),
        )
    assert isinstance(value, Decimal)
    reset = datetime.fromtimestamp(float(value), UTC).isoformat().replace("+00:00", "Z")
    mode = {"status": 200}
    calls = []

    def handler(request):
        if request.method == "POST":
            return httpx.Response(
                200,
                json=dict(
                    access_token="synthetic-flow-token",
                    token_type="Bearer",
                    expires_in=3600,
                    scope="read:users",
                ),
            )
        calls.append("GET")
        assert request.url.path == "/api/v2/users/auth0|independent-" + str(seed)
        if mode["status"] != 200:
            return httpx.Response(mode["status"])
        return httpx.Response(
            200,
            json=dict(
                user_id="auth0|independent-" + str(seed),
                last_password_reset=reset,
                identities=[
                    dict(
                        connection=MANAGEMENT.connection,
                        provider="auth0",
                        user_id="independent-" + str(seed),
                        isSocial=False,
                    )
                ],
            ),
        )

    gateway = PasswordRevalidationGateway(
        SecretStr(checker.url.render_as_string(hide_password=False)),
        MANAGEMENT,
        ManagementPasswordClient(MANAGEMENT, transport=httpx.MockTransport(handler)),
    )
    try:
        business(
            admin,
            runtime,
            gateway,
            owner,
            lambda: issue(
                runtime, owner, identity, seed, V2, revalidate=gateway.ensure
            ),
            lambda: age(admin, owner),
            mode,
            calls,
            passed,
        )
        joint(
            admin,
            runtime,
            receiver,
            checker,
            gateway,
            owner,
            identity,
            seed,
            lambda: age(admin, owner),
            handler,
            calls,
            passed,
            url,
            roles,
            output / "c17",
        )
    finally:
        gateway.close()
