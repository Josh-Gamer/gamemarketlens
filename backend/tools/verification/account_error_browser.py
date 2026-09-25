"""Task-only loopback callback router plus the existing synthetic React fixture."""

from __future__ import annotations

import argparse
import json
import socket
from collections import Counter
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlsplit

import httpx
import uvicorn
from fastapi import FastAPI, Request
from starlette.responses import RedirectResponse, Response

from game_market_intel.api.bff_auth_http import build_bff_authentication_router
from game_market_intel.api.bff_auth_runtime import BffAuthenticationRuntime
from game_market_intel.api.render_entry import RenderFreeIngress
from game_market_intel.api.web_cache import (
    PRIVATE_CACHE_HEADERS,
    ProtectedWebCachePolicy,
)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--frontend-origin", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    origin = urlsplit(args.frontend_origin)
    assert origin.scheme == "http" and origin.hostname == "127.0.0.1"
    assert origin.port and not origin.username and not origin.password
    assert origin.path in ("", "/") and not origin.query and not origin.fragment
    assert args.output.is_absolute() and not args.output.exists()
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    expected = "https://account-errors.example.invalid"
    counts: Counter[str] = Counter()
    responses = []
    app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None)

    @asynccontextmanager
    async def unavailable() -> AsyncIterator[BffAuthenticationRuntime]:
        counts["borrow"] += 1
        raise RuntimeError("Synthetic unavailable resource")
        yield

    app.include_router(
        build_bff_authentication_router(
            expected_origin=expected,
            borrow_runtime=unavailable,
        )
    )

    async def start_unavailable(request: Request) -> Response:
        del request
        result = RedirectResponse(
            "/api/v1/auth/callback?state=synthetic&code=synthetic", status_code=303
        )
        result.set_cookie(
            "__Host-gmi_oidc_tx",
            "synthetic",
            secure=True,
            httponly=True,
            samesite="lax",
            path="/",
        )
        return result

    app.add_route("/fixture/unavailable", start_unavailable)

    async def frontend(request: Request) -> Response:
        path = request.url.path
        if path == "/":
            path = "/tools/r5-account-smoke.html"
        if not path.startswith(("/tools/", "/src/", "/node_modules/", "/@")):
            return Response(status_code=404, headers=PRIVATE_CACHE_HEADERS)
        if ".." in path.split("/") or path.startswith("//"):
            return Response(status_code=400, headers=PRIVATE_CACHE_HEADERS)
        url = args.frontend_origin.rstrip("/") + path
        if request.url.query:
            url += "?" + request.url.query
        # Never forward browser cookies, Authorization or environment proxies.
        async with httpx.AsyncClient(trust_env=False, follow_redirects=False) as client:
            result = await client.get(url)
        return Response(
            result.content,
            status_code=result.status_code,
            headers={
                **PRIVATE_CACHE_HEADERS,
                "Content-Type": result.headers.get(
                    "content-type", "application/octet-stream"
                ),
            },
        )

    app.add_route("/{path:path}", frontend, methods=["GET"])
    app.add_middleware(ProtectedWebCachePolicy)
    app.add_middleware(RenderFreeIngress, host="account-errors.example.invalid")

    async def recorded(scope, receive, send):
        if scope["type"] == "http":
            headers = scope["headers"]
            hosts = [v for k, v in headers if k.lower() == b"host"]
            if hosts != [f"127.0.0.1:{port}".encode()]:
                await Response(status_code=400)(scope, receive, send)
                return
            # Task-only ingress mapping; no production Host or TLS claim.
            scope = {
                **scope,
                "headers": [
                    (
                        k,
                        b"account-errors.example.invalid"
                        if k.lower() == b"host"
                        else v,
                    )
                    for k, v in headers
                ],
            }

        async def capture(message):
            if message["type"] == "http.response.start":
                path = scope["path"]
                counts[path] += 1
                if path.startswith(("/api/", "/fixture/")):
                    responses.append(
                        {
                            "path": path,
                            "status": message["status"],
                            "cache": {
                                k.decode(): v.decode()
                                for k, v in message["headers"]
                                if k.lower()
                                in {n.lower().encode() for n in PRIVATE_CACHE_HEADERS}
                            },
                        }
                    )
                args.output.write_text(
                    json.dumps(
                        {"counts": dict(counts), "responses": responses}, indent=2
                    )
                    + "\n",
                    encoding="utf-8",
                )
            await send(message)

        await app(scope, receive, capture)

    print(f"ACCOUNT_ERROR_BROWSER=http://127.0.0.1:{port}", flush=True)
    server = uvicorn.Server(
        uvicorn.Config(
            recorded,
            host="127.0.0.1",
            port=port,
            access_log=False,
            proxy_headers=False,
            forwarded_allow_ips="",
            log_level="warning",
        )
    )
    try:
        server.run(sockets=[sock])
    finally:
        sock.close()


if __name__ == "__main__":
    main()
