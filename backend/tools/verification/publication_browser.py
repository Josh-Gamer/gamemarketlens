"""Loopback-only synthetic browser bridge to the actual protected PDF BFF."""

from __future__ import annotations

import argparse
import hashlib
import json
import mimetypes
import socket
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path

import httpx
import uvicorn
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import FastAPI, Request
from starlette.responses import Response

from game_market_intel.api.web_cache import PRIVATE_CACHE_HEADERS
from game_market_intel.research_reports.joint_report import JointReportExport
from tests.integration.test_bff_auth_api import ProtocolTransport
from tests.integration.test_bff_report_history_api import (
    ORIGIN,
    SAME_ORIGIN,
    ReportMemory,
    signed_in,
)
from tests.integration.test_bff_report_pdf import saved_joint
from tools.verification.publication_fixtures import canonical


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frontend-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--port", type=int, default=0)
    args = parser.parse_args()
    frontend_root = args.frontend_root.resolve(strict=True)
    assert frontend_root.is_absolute() and frontend_root.is_dir()
    assert args.output.is_absolute() and not args.output.exists()
    args.output.mkdir()
    assert 0 <= args.port <= 65535
    sock = socket.socket()
    sock.bind(("127.0.0.1", args.port))
    port = sock.getsockname()[1]
    memory = ReportMemory()
    memory.now = datetime.now(UTC)
    provider = ProtocolTransport(
        rsa.generate_private_key(public_exponent=65537, key_size=2048), memory
    )
    inner = memory.app_for(provider)
    saved = JointReportExport.model_validate_json(
        canonical("rich-artwork"), strict=True
    )
    evidence = []

    @asynccontextmanager
    async def lifespan(app):
        async with inner.router.lifespan_context(inner):
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(inner), base_url=ORIGIN
            ) as client:
                owner, _ = await signed_in(client, provider)
                detail = memory.add(owner, saved_joint(owner, saved))
                app.state.client = client
                app.state.report_id = detail.report.report_id
                yield

    app = FastAPI(lifespan=lifespan, openapi_url=None, docs_url=None, redoc_url=None)

    async def handler(request: Request):
        if request.headers.get("host") != f"127.0.0.1:{port}":
            return Response(status_code=400, headers=PRIVATE_CACHE_HEADERS)
        path = request.url.path
        root = "/api/v1/reports/" + app.state.report_id
        allowed = {
            ("GET", "/api/v1/session"),
            ("GET", "/api/v1/reports"),
            ("GET", root),
            ("GET", root + "/artifacts/json"),
            ("GET", root + "/artifacts/markdown"),
            ("POST", root + "/pdf"),
            ("POST", "/api/v1/auth/logout"),
        }
        if (request.method, path) in allowed:
            body = await request.body()
            if len(body) > 1024:
                return Response(status_code=413, headers=PRIVATE_CACHE_HEADERS)
            headers = dict(SAME_ORIGIN)
            if (
                request.method == "POST"
                and request.headers.get("content-type") == "application/json"
            ):
                headers["Content-Type"] = "application/json"
            if request.headers.get("x-gmi-csrf"):
                headers["X-GMI-CSRF"] = request.headers["x-gmi-csrf"]
            result = await app.state.client.request(
                request.method, path, headers=headers, content=body
            )
            response_headers = {
                k: v for k, v in result.headers.items() if k.lower() != "set-cookie"
            }
            record = {
                "path": path,
                "method": request.method,
                "status": result.status_code,
            }
            if result.headers.get("content-type") == "application/pdf":
                record.update(
                    byte_count=len(result.content),
                    sha256=hashlib.sha256(result.content).hexdigest(),
                )
                (args.output / "expected-download.pdf").write_bytes(result.content)
            evidence.append(record)
            (args.output / "http-evidence.json").write_text(
                json.dumps(evidence, indent=2) + "\n", encoding="utf-8"
            )
            return Response(
                result.content, status_code=result.status_code, headers=response_headers
            )
        if path == "/":
            path = "/tools/pdf-smoke.html"
        if (
            request.method != "GET"
            or not path.startswith(("/tools/", "/assets/"))
            or ".." in path.split("/")
        ):
            return Response(status_code=404, headers=PRIVATE_CACHE_HEADERS)
        file = (frontend_root / path.lstrip("/")).resolve()
        if not file.is_relative_to(frontend_root) or not file.is_file():
            return Response(status_code=404, headers=PRIVATE_CACHE_HEADERS)
        media = mimetypes.guess_type(file.name)[0] or "application/octet-stream"
        return Response(
            file.read_bytes(), headers={**PRIVATE_CACHE_HEADERS, "Content-Type": media}
        )

    app.add_route("/{path:path}", handler, methods=["GET", "POST"])
    (args.output / "server.json").write_text(
        json.dumps({"url": f"http://127.0.0.1:{port}"}) + "\n", encoding="utf-8"
    )
    print(f"GML_SYNTHETIC_BROWSER=http://127.0.0.1:{port}", flush=True)
    server = uvicorn.Server(
        uvicorn.Config(
            app,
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
