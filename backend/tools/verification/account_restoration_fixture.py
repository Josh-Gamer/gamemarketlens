"""An ordinary fixture logs in through the real password guard, with offline wire."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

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
from tools.verification.issuer_cutover_pg import NEW
from tools.verification.password_revalidation_cases import ISSUER, MANAGEMENT, issue


def controls(resources):
    """Explicit inert controls for a schema-only predecessor; never live policy."""
    admin, _, _, _, _, _, owners = resources
    with admin.begin() as c:
        assert c.scalar(text("SELECT count(*) FROM gmi.research_cost_control")) == 0
        assert c.scalar(text("SELECT count(*) FROM gmi.research_trials")) == 0
        c.execute(
            text(
                "INSERT INTO gmi.research_cost_control"
                "(singleton,policy,enabled,limit_units,max_active) "
                "VALUES(1,'{}',false,1000000,2)"
            )
        )
        c.execute(
            text(
                "INSERT INTO gmi.research_trials(trial_id,owner_user_id,"
                "prior_global_limit,prior_owner_limit,use_versions,closed)"
                " VALUES(:trial,:owner,1000000,1000000,'[{}]',true)"
            ),
            dict(trial=owners[0], owner=owners[0]),
        )


def session_for(resources, owner, identity, seed):
    admin, runtime, _, _, _, checker, _ = resources
    subject = f"auth0|independent-{seed}"
    with admin.begin() as c:
        c.execute(
            text(
                "UPDATE gmi.external_identities SET issuer=:i,subject=:s "
                "WHERE external_identity_id=:e"
            ),
            dict(i=NEW, s=subject, e=identity),
        )
    config = replace(MANAGEMENT, issuer=NEW, tenant_issuer=ISSUER)
    reset = (
        (datetime.now(UTC) - timedelta(minutes=10)).isoformat().replace("+00:00", "Z")
    )

    def respond(request):
        assert request.url.host == "synthetic-r5.us.auth0.com"
        if request.method == "POST":
            return httpx.Response(
                200,
                json=dict(
                    access_token="synthetic-restoration-token",
                    token_type="Bearer",
                    expires_in=600,
                    scope="read:users",
                ),
            )
        assert request.url.path == "/api/v2/users/" + subject
        return httpx.Response(
            200,
            json=dict(
                user_id=subject,
                last_password_reset=reset,
                identities=[
                    dict(
                        connection=config.connection,
                        provider="auth0",
                        user_id=subject.removeprefix("auth0|"),
                        isSocial=False,
                    )
                ],
            ),
        )

    # Match the predecessor's numeric-observation policy with synthetic wire.
    class ClockAlignedClient(ManagementPasswordClient):
        async def observe(self, *args, **kwargs):
            import asyncio

            result = await super().observe(*args, **kwargs)
            with admin.connect() as c:
                stamp = c.scalar(text("SELECT clock_timestamp()"))
            delay = max(0, (result.received_at - stamp).total_seconds())
            assert delay < 0.5
            if delay:
                await asyncio.sleep(delay + 0.02)
            return result

    gateway = PasswordRevalidationGateway(
        SecretStr(checker.url.render_as_string(hide_password=False)),
        config,
        ClockAlignedClient(config, transport=httpx.MockTransport(respond)),
    )
    with patch("tools.verification.password_revalidation_cases.ISSUER", NEW):
        request, signed = issue(
            runtime, owner, identity, seed, V2, revalidate=gateway.ensure
        )
    assert signed.absolute_expires_at > datetime.now(UTC)
    return signed.session_id, request.session_token_hash, NEW, subject
