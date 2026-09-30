"""Default-private browser/CDN policy around the protected web response boundary."""

from __future__ import annotations

from fastapi import Request
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from game_market_intel.api.request_diagnostics import response_reference

PUBLIC_ASSET_MARKER = "gmi.admitted_public_asset"
PUBLIC_ASSET_CACHE = "public, max-age=31536000, immutable"
PRIVATE_CACHE_HEADERS = {
    "Cache-Control": "no-store",
    "CDN-Cache-Control": "no-store",
    "Cloudflare-CDN-Cache-Control": "no-store",
}
_CACHE_NAMES = frozenset(key.lower().encode() for key in PRIVATE_CACHE_HEADERS)


async def private_server_error(request: Request, error: Exception) -> JSONResponse:
    """No exception details or accidental cacheable framework 500."""
    del error
    reference = {
        k.decode("ascii"): v.decode("ascii")
        for k, v in response_reference(request.scope)
    }
    return JSONResponse(
        {"detail": "Internal server error."},
        status_code=500,
        headers={
            **PRIVATE_CACHE_HEADERS,
            "X-Content-Type-Options": "nosniff",
            **reference,
        },
    )


class ProtectedWebCachePolicy:
    """Only the admitted static owner may opt a successful response into cache."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        # Server-owned scope state, never inferred from a request header or suffix.
        scope.pop(PUBLIC_ASSET_MARKER, None)

        async def send_response(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = message.get("headers", [])
                public = (
                    scope.get(PUBLIC_ASSET_MARKER) is True
                    and scope["method"] in {"GET", "HEAD"}
                    and message["status"] == 200
                    and not any(k.lower() == b"set-cookie" for k, _ in headers)
                )
                policy = PUBLIC_ASSET_CACHE if public else "no-store"
                message = {
                    **message,
                    "headers": [
                        (key, value)
                        for key, value in headers
                        if key.lower() not in _CACHE_NAMES
                    ]
                    + [(name, policy.encode("ascii")) for name in sorted(_CACHE_NAMES)],
                }
            await send(message)

        await self.app(scope, receive, send_response)
