"""Render Free Web entry with default-closed, finite R3 research admission."""

from __future__ import annotations

import os
import re
import sys
from collections.abc import Callable, Mapping

import uvicorn
from fastapi import FastAPI
from pydantic import SecretStr
from starlette.responses import JSONResponse, Response
from starlette.types import ASGIApp, Receive, Scope, Send

from game_market_intel import igdb_maintenance
from game_market_intel.api.bff_application_resources import BffApplicationFactories
from game_market_intel.api.bff_configuration_snapshot import BffInputSnapshot
from game_market_intel.api.bff_session_runtime import canonical_origin
from game_market_intel.api.protected_web_app import (
    create_protected_web_app,
    startup_fields,
)
from game_market_intel.api.web_bundle import WEB_BUNDLE_ROOT
from game_market_intel.api.web_cache import PRIVATE_CACHE_HEADERS
from game_market_intel.research_reports.controlled_modes import CONTROLLED_MODES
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
    """Exact-origin Render ingress; the class/config names retain compatibility.

    Render redirects public HTTP before forwarding HTTPS as HTTP. Free blocks
    private ingress; paid instances also trust the workspace's private peers.
    Host validation rejects ordinary internal-address requests but is not proof
    of a proxy source against a peer that forges the application Host. Paid
    deployment review must keep that workspace boundary explicit. No request
    forwarding header is trusted. The original ASGI lifespan passes through.
    """

    def __init__(
        self,
        app: ASGIApp,
        *,
        host: str,
        research_mode: str = "closed",
        research_families: tuple[str, ...] = (),
        ready: Callable[[], bool] | None = None,
    ) -> None:
        if (
            type(research_mode) is not str
            or research_mode not in CONTROLLED_MODES
            or type(research_families) is not tuple
            or research_families
            != (() if research_mode == "closed" else ("joint_game_evidence",))
        ):
            raise RenderPreparationError()
        self.app = app
        self.host = host.encode("ascii")
        self.ready = ready
        self.research_mode = research_mode
        self.research_families = research_families

    def _allows_research(self, scope: Scope) -> bool:
        path = scope["path"]
        if (
            self.research_mode == "closed"
            or scope["method"] != "POST"
            or scope.get("raw_path", path.encode()) != path.encode()
            or scope.get("query_string", b"")
            or scope.get("root_path", "")
        ):
            return False
        if path == "/api/v1/game-identities/matches/resolve":
            return True
        if path in {
            "/api/v1/game-identities/trial/prepare",
            "/api/v1/game-identities/trial/presentation",
        }:
            return self.research_mode == "joint_trial"
        return (
            path == "/api/v1/research-reports/available-sources"
            or path == "/api/v1/research-reports/regeneration-intents/run"
            or re.fullmatch(
                r"/api/v1/reports/report-[0-9a-f]{12}/regeneration-intents",
                path,
            )
            is not None
        )

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http":
            # Public constant readiness only: Render may choose any verified Host.
            # Never delegate this exception to business routes or inspect cookies.
            if (
                self.ready is not None
                and scope["scheme"] == "http"
                and scope["method"] in {"GET", "HEAD"}
                and scope["path"] == "/health/ready"
                and scope.get("raw_path") == b"/health/ready"
                and not scope.get("query_string", b"")
                and not scope.get("root_path", "")
            ):
                await Response(
                    status_code=204 if self.ready() is True else 503,
                    headers=PRIVATE_CACHE_HEADERS,
                )(scope, receive, send)
                return
            hosts = [v for k, v in scope["headers"] if k.lower() == b"host"]
            if hosts != [self.host] or scope["scheme"] != "http":
                await JSONResponse(
                    {"detail": "Not found."},
                    status_code=404,
                    headers=PRIVATE_CACHE_HEADERS,
                )(scope, receive, send)
                return
            scope = {**scope, "scheme": "https"}
            path = scope["path"]
            if (
                scope["method"] == "GET"
                and path == "/api/v1/session"
                and scope.get("raw_path", path.encode()) == path.encode()
                and not scope.get("query_string", b"")
                and not scope.get("root_path", "")
            ):
                # Server-owned ASGI marker, never copied from an HTTP header.
                scope["gmi.r3_owner_receipt"] = True
            # Deny the whole research namespace before body reads; only exact
            # approved method/raw-path pairs may reach the original BFF guards.
            if (
                path.startswith("/api/v1/game-identities/")
                or path.startswith("/api/v1/research-reports/")
                or path.startswith("/api/v1/reports/")
                and "/regeneration-intents" in path
            ) and not self._allows_research(scope):
                await JSONResponse(
                    {"detail": "Research is disabled for deployment verification."},
                    status_code=503,
                    headers=PRIVATE_CACHE_HEADERS,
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
        fields = tuple(
            key
            for key in (*startup_fields(factories), WEB_BUNDLE_ROOT)
            if key in inputs
            and (
                not key.startswith("GMI_BFF_PASSWORD_")
                or key == "GMI_BFF_PASSWORD_RECOVERY_MODE"
                or inputs.get("GMI_BFF_PASSWORD_RECOVERY_MODE", "disabled")
                == "candidate"
            )
        )
        snapshot = BffInputSnapshot(inputs, fields, default_research_mode="closed")
        database_fields = _DATABASE_FIELDS + (
            ("GMI_BFF_PASSWORD_DATABASE_URL",)
            if snapshot.get("GMI_BFF_PASSWORD_RECOVERY_MODE") == "candidate"
            else ()
        )
        for field in database_fields:
            url = parse_postgresql_url(SecretStr(snapshot[field]))
            if (
                not url.host
                or not url.host.endswith(".neon.tech")
                or "-pooler" in url.host
                or url.query.get("sslmode") != "verify-full"
            ):
                raise RenderPreparationError()
        # Default closed is part of the same explicit configuration snapshot.
        # Existing account/origin/credential configuration is unchanged.
        # Closed research is set by the snapshot; public signup defaults false.
        from game_market_intel.api.bff_application_config import (
            load_controlled_research,
            public_signup_enabled,
        )

        controlled = load_controlled_research(snapshot)
        assert controlled is not None
        app = create_protected_web_app(
            snapshot,
            factories=factories,
            controlled_account_activation=not public_signup_enabled(snapshot),
        )
    except Exception:
        raise RenderPreparationError() from None
    standing = factories.standing_controller if factories is not None else None
    if standing is not None and standing.receiver is not None:
        from game_market_intel.api.bff_choice_endpoint import ChoiceEndpoint

        if not standing.intake or standing.receiver.origin != origin:
            raise RenderPreparationError()
        app.add_middleware(
            ChoiceEndpoint,
            receiver=standing.receiver,
            ready=lambda: (
                app.state.gmi_web_ready is True
                and app.state.gmi_product_worker_running() is True
            ),
        )
    app.add_middleware(
        RenderFreeIngress,
        host=host,
        research_mode=controlled.mode,
        research_families=controlled.families,
        ready=lambda: app.state.gmi_web_ready is True,
    )
    return app


def main() -> None:
    pin = os.environ.get("GMI_RENDER_IGDB_HOLD")
    choice = pin is not None and pin.startswith("standing-choice")
    try:
        port = render_port(os.environ.get("PORT", "10000"))
        audience = None
        controller = None
        standing = None
        if pin is not None and pin.startswith("serial-v1:"):
            _, pin, audience = pin.split(":")
        elif pin is not None and pin.startswith(
            ("standing-choice-v1:", "standing-choice-z10-v1:")
        ):
            from dataclasses import replace

            from game_market_intel.api.bff_choice_endpoint import Receiver
            from game_market_intel.api.bff_provider_window import Controller
            from game_market_intel.api.bff_tenth_wait import FORMAT, TenthWait

            mode, audience, stamp, public, plan, scope = pin.split(":", 5)
            wait = None
            if mode == FORMAT:
                first, third, login, scope = scope.split(":", 3)
                wait = TenthWait(plan, first, third, login)
            receiver = Receiver(
                os.environ.get("GMI_BFF_EXPECTED_ORIGIN", ""), public, plan, wait=wait
            )
            standing = replace(
                Controller.from_product_hold(scope, standing=stamp, intake=True),
                receiver=receiver,
            )
            pin = standing.window.pin
        elif pin is not None and pin.startswith(
            ("product-v1:", "standing-v1:", "standing-intake-v1:")
        ):
            from game_market_intel.api.bff_provider_window import Controller

            if pin.startswith(("standing-v1:", "standing-intake-v1:")):
                mode, audience, stamp, scope = pin.split(":", 3)
                standing = Controller.from_product_hold(
                    scope, standing=stamp, intake=mode == "standing-intake-v1"
                )
                pin = standing.window.pin
            else:
                controller = Controller.from_product_hold(
                    pin.removeprefix("product-v1:")
                )
                pin = controller.window.pin
        policy = igdb_maintenance.issuance.bind(pin, audience=audience)
        if standing is not None:
            app = prepare_render_app(
                os.environ,
                factories=BffApplicationFactories(standing_controller=standing),
            )
        elif controller is None:
            app = prepare_render_app(os.environ)
        else:
            app = prepare_render_app(
                os.environ,
                factories=BffApplicationFactories(discovery_controller=controller),
            )
        print(policy, flush=True)
    except ValueError:
        if choice:
            print(
                '{"event":"standing_start_rejected","stage":"render_configuration",'
                '"reason":"invalid_inputs"}',
                flush=True,
            )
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
        # Cancel remaining HTTP tasks after this wait, then drain owned resources.
        # Lifespan/worker cleanup can outlive it; this is not a platform stop budget.
        timeout_graceful_shutdown=25,
    )


def _start_verified() -> None:
    from game_market_intel.runtime_dependencies import attest

    try:
        pins = attest()
    except ValueError:
        print("Render dependency check failed.", file=sys.stderr)
        raise SystemExit(2) from None
    print("GMI verified runtime", pins, flush=True)
    main()


if __name__ == "__main__":
    _start_verified()
