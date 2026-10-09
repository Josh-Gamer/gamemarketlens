"""Read-only loopback browser bridge to the live synthetic SC23 protected BFF."""

from __future__ import annotations

import asyncio
import hashlib
import json
import socket

import uvicorn
from fastapi import FastAPI, Request
from starlette.responses import Response

from game_market_intel.api.web_cache import PRIVATE_CACHE_HEADERS


async def serve(client, headers, reports, output, port):
    """Hold only this fixture's session; no research route or external transport."""
    assert 1024 <= port <= 65535
    sock = socket.socket()
    sock.bind(("127.0.0.1", port))
    app = FastAPI(docs_url=None, openapi_url=None, redoc_url=None)
    allowed = {
        ("GET", "/api/v1/session"),
        ("GET", "/api/v1/reports"),
        ("POST", "/api/v1/sessions/revocation-intent"),
    }
    for report in reports:
        root = "/api/v1/reports/" + report
        allowed.update(
            (method, root + suffix)
            for method, suffix in (
                ("GET", ""),
                ("GET", "/strategy"),
                ("GET", "/translation"),
                ("POST", "/pdf"),
                ("POST", "/presentation"),
            )
        )
    records = []

    async def handler(request: Request):
        if request.headers.get("host") != f"127.0.0.1:{port}":
            return Response(status_code=400, headers=PRIVATE_CACHE_HEADERS)
        path = request.url.path
        if (request.method, path) not in allowed:
            return Response(status_code=404, headers=PRIVATE_CACHE_HEADERS)
        if (
            path.endswith("/presentation")
            and request.query_params.get("read") != "saved"
        ):
            return Response(status_code=404, headers=PRIVATE_CACHE_HEADERS)
        body = await request.body()
        if len(body) > 1024:
            return Response(status_code=413, headers=PRIVATE_CACHE_HEADERS)
        if path.endswith("/revocation-intent") and json.loads(body) != {
            "action": "read"
        }:
            return Response(status_code=404, headers=PRIVATE_CACHE_HEADERS)
        forwarded = dict(headers)
        if request.method == "POST":
            forwarded["Content-Type"] = "application/json"
            forwarded["X-GMI-CSRF"] = request.headers.get("x-gmi-csrf", "")
            if request.headers.get("x-gml-strategy-sha256"):
                forwarded["X-GML-Strategy-SHA256"] = request.headers[
                    "x-gml-strategy-sha256"
                ]
        target = path + ("?" + request.url.query if request.url.query else "")
        result = await client.request(
            request.method, target, headers=forwarded, content=body
        )
        record = {
            "method": request.method,
            "path": target,
            "status": result.status_code,
            "bytes": len(result.content),
        }
        if result.status_code >= 400:
            record["errors"] = result.json().get("errors", [])
        if result.headers.get("content-type") == "application/pdf":
            digest = hashlib.sha256(result.content).hexdigest()
            record["sha256"] = digest
            (output / f"browser-{digest}.pdf").write_bytes(result.content)
        records.append(record)
        (output / "browser-http.json").write_text(
            json.dumps(records, indent=2) + "\n", encoding="utf-8"
        )
        return Response(
            result.content,
            status_code=result.status_code,
            headers={
                key: value
                for key, value in result.headers.items()
                if key.lower() != "set-cookie"
            },
        )

    app.add_route("/{path:path}", handler, methods=["GET", "POST"])
    server = uvicorn.Server(
        uvicorn.Config(app, access_log=False, log_level="warning", proxy_headers=False)
    )
    print(f"SC23_SYNTHETIC_READ_ONLY_BROWSER=http://127.0.0.1:{port}", flush=True)

    async def stop_when_finished():
        for _ in range(900):
            if (output / "browser-stop").exists():
                break
            await asyncio.sleep(1)
        server.should_exit = True

    stop_task = asyncio.create_task(stop_when_finished())
    try:
        await asyncio.wait_for(server.serve(sockets=[sock]), timeout=905)
    finally:
        server.should_exit = True
        stop_task.cancel()
        await asyncio.gather(stop_task, return_exceptions=True)
        sock.close()
