"""Loopback-only real-build cache comparison; no auth/provider/database wiring."""

from __future__ import annotations

import argparse
import json
import socket
from collections import Counter
from pathlib import Path

import uvicorn
from fastapi import FastAPI
from starlette.responses import JSONResponse

from game_market_intel.api.render_entry import RenderFreeIngress
from game_market_intel.api.web_bundle import WebBundleResources, load_protected_bundle
from game_market_intel.api.web_cache import (
    PRIVATE_CACHE_HEADERS,
    ProtectedWebCachePolicy,
    private_server_error,
)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--baseline", action="store_true")
    args = parser.parse_args()
    assert args.bundle.is_absolute() and args.output.is_absolute()
    assert not args.output.exists()
    counts, responses = Counter(), []
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None)
    static = WebBundleResources(f"https://127.0.0.1:{port}")
    static.files = load_protected_bundle(args.bundle)
    static.attach(app)
    app.add_exception_handler(Exception, private_server_error)

    async def session(request):
        del request
        return JSONResponse(
            {"detail": "Synthetic signed-out session."},
            status_code=401,
            headers=PRIVATE_CACHE_HEADERS,
        )

    app.add_route("/api/v1/session", session)
    app.add_middleware(ProtectedWebCachePolicy)
    app.add_middleware(RenderFreeIngress, host=f"127.0.0.1:{port}")

    async def recorded(scope, receive, send):
        if scope["type"] != "http":
            return await app(scope, receive, send)

        async def capture(message):
            if message["type"] == "http.response.start":
                if args.baseline:
                    names = {k.lower().encode() for k in PRIVATE_CACHE_HEADERS}
                    message = {
                        **message,
                        "headers": [
                            (k, v)
                            for k, v in message["headers"]
                            if k.lower() not in names
                        ]
                        + [(name, b"no-store") for name in sorted(names)],
                    }
                counts[scope["path"]] += 1
                responses.append(
                    {
                        "path": scope["path"],
                        "method": scope["method"],
                        "status": message["status"],
                        "headers": {
                            k.decode(): v.decode()
                            for k, v in message["headers"]
                            if k.lower()
                            in {
                                b"cache-control",
                                b"cdn-cache-control",
                                b"cloudflare-cdn-cache-control",
                                b"content-length",
                            }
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

    print(f"LOCAL_CACHE_ORIGIN=http://127.0.0.1:{port}", flush=True)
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
