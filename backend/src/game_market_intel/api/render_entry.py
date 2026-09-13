"""Render Free preparation over the existing Web factory; paid work stays closed."""

from __future__ import annotations

import os
import re
import sys
from collections.abc import Mapping

import uvicorn
from fastapi import FastAPI
from pydantic import SecretStr
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from game_market_intel.api.bff_application_config import BFF_CONFIGURATION_KEYS
from game_market_intel.api.bff_application_resources import BffApplicationFactories
from game_market_intel.api.bff_session_runtime import canonical_origin
from game_market_intel.api.protected_web_app import create_protected_web_app
from game_market_intel.api.web_bundle import WEB_BUNDLE_ROOT
from game_market_intel.storage.postgresql.configuration import parse_postgresql_url

CA_BUNDLE = "/etc/ssl/certs/ca-certificates.crt"
_DATABASE_FIELDS = (
    "GMI_BFF_AUTHENTICATED_DATABASE_URL",
    "GMI_BFF_PREAUTH_DATABASE_URL",
    "GMI_BFF_AUTH_DATABASE_URL",
)


class RenderPreparationError(ValueError):
    def __init__(self) -> None:
        super().__init__("Render preparation configuration invalid.")


def render_port(value: str = "10000") -> int:
    if type(value) is not str or re.fullmatch(r"[1-9][0-9]{0,4}", value) is None:
        raise RenderPreparationError()
    port = int(value)
    if port > 65535 or port in {18012, 18013, 19099}:
        raise RenderPreparationError()
    return port


class RenderFreeIngress:
    """TLS-only isolated Render ingress, NOT a general trusted-header proxy.

    Free services cannot receive private traffic and the bound port is not
    public. Render redirects public HTTP before forwarding HTTPS as HTTP.
    Deployment admission must verify that topology; environment labels alone
    do not establish it. Host, raw_path, client and forwarding headers are
    never rewritten or trusted. The original ASGI lifespan passes through.
    """

    def __init__(self, app: ASGIApp, *, host: str) -> None:
        self.app = app
        self.host = host.encode("ascii")

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http":
            hosts = [v for k, v in scope["headers"] if k.lower() == b"host"]
            if hosts != [self.host] or scope["scheme"] != "http":
                await JSONResponse(
                    {"detail": "Not found."},
                    status_code=404,
                    headers={"Cache-Control": "no-store"},
                )(scope, receive, send)
                return
            scope = {**scope, "scheme": "https"}
            path = scope["path"]
            # No enabling switch: a later approved cost-control slice is needed.
            # Cover all source search, generation, pairing and regeneration paths,
            # including decoded aliases. Do not read a body or enter their owners.
            if (
                path.startswith("/api/v1/game-identities/")
                or path.startswith("/api/v1/research-reports/")
                or path.startswith("/api/v1/reports/")
                and path.endswith("/regeneration-intents")
            ):
                await JSONResponse(
                    {"detail": "Research is disabled for deployment verification."},
                    status_code=503,
                    headers={"Cache-Control": "no-store"},
                )(scope, receive, send)
                return
        await self.app(scope, receive, send)


def prepare_render_app(
    inputs: Mapping[str, str], *, factories: BffApplicationFactories | None = None
) -> FastAPI:
    """Use one explicit snapshot and the original factory/resource ownership."""
    mode = inputs.get("GMI_BFF_MODE", "disabled")
    if mode == "disabled":
        return create_protected_web_app({"GMI_BFF_MODE": mode}, factories=factories)
    try:
        platform_host = inputs.get("RENDER_EXTERNAL_HOSTNAME", "")
        ingress = inputs.get("GMI_RENDER_INGRESS")
        origin = inputs.get("GMI_BFF_EXPECTED_ORIGIN")
        if (
            mode != "auth0"
            or inputs.get("RENDER") != "true"
            or ingress not in {"tls-only-free", "tls-only-free-custom-origin"}
            or type(platform_host) is not str
            or re.fullmatch(
                r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.onrender\.com",
                platform_host,
            )
            is None
            or type(origin) is not str
            or not canonical_origin(origin)
            or ":" in origin.removeprefix("https://")
            or inputs.get("PGSSLROOTCERT") != CA_BUNDLE
        ):
            raise RenderPreparationError()
        # Platform identity stays separate from the sole configured application
        # origin. Neither request headers nor an alias list can select this host.
        host = origin.removeprefix("https://")
        if ingress == "tls-only-free":
            if host != platform_host:
                raise RenderPreparationError()
        elif host == "onrender.com" or host.endswith(".onrender.com"):
            raise RenderPreparationError()
        snapshot = {
            key: inputs[key]
            for key in (*BFF_CONFIGURATION_KEYS, WEB_BUNDLE_ROOT)
            if key in inputs
        }
        for field in _DATABASE_FIELDS:
            url = parse_postgresql_url(SecretStr(snapshot[field]))
            if (
                not url.host
                or not url.host.endswith(".neon.tech")
                or "-pooler" in url.host
                or url.query.get("sslmode") != "verify-full"
            ):
                raise RenderPreparationError()
        # Pre-created demo accounts authenticate before the original sign_up binds
        # their identity. Auth0 public signup stays disabled at the connection.
        app = create_protected_web_app(
            snapshot, factories=factories, controlled_account_activation=True
        )
    except Exception:
        raise RenderPreparationError() from None
    app.add_middleware(RenderFreeIngress, host=host)
    return app


def main() -> None:
    try:
        port = render_port(os.environ.get("PORT", "10000"))
        app = prepare_render_app(os.environ)
    except ValueError:
        print("Render preparation configuration invalid.", file=sys.stderr)
        raise SystemExit(2) from None
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=port,
        workers=1,
        reload=False,
        lifespan="on",
        proxy_headers=False,
        forwarded_allow_ips="",
        access_log=False,
        # Free has a 30-second platform stop window; reserve time for cleanup.
        # This request-drain budget does not bound the application's lifespan.
        timeout_graceful_shutdown=25,
    )


if __name__ == "__main__":
    main()
