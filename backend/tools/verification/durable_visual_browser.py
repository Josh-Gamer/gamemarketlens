"""HTTP-only synthetic UI bridge to normal protected app + dedicated PostgreSQL.

No production identity, TLS claim, injected presentation factory or real provider.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import socket
from contextlib import AsyncExitStack, asynccontextmanager
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
import uvicorn
from fastapi import FastAPI, Request
from starlette.responses import HTMLResponse, Response

from game_market_intel.api.protected_app import create_protected_app
from game_market_intel.api.web_cache import PRIVATE_CACHE_HEADERS
from game_market_intel.publication.visual_configuration import VISUAL_KEY
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.storage.postgresql.visual_cache_schema import (
    upgrade_visual_cache_schema,
)
from game_market_intel.storage.postgresql.visual_schema import install_visual_schema
from tools.verification import postgresql_foundation as pg
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.publication_asset_scenario import VisualScenario
from tools.verification.publication_fixtures import canonical
from tools.verification.r6_browser_contract import ORIGIN
from tools.verification.r6_browser_database import database
from tools.verification.r6_browser_identity import Identity
from tools.verification.saved_visual_cases import adopt, configuration
from tools.verification.saved_visual_pg import (
    app_inputs,
    login,
    receipt,
    seed,
    transports,
)

BACKEND = Path(__file__).resolve().parents[2]


async def serve(resources, candidate, output):
    _, runtime, _, _, _, _, owners = resources
    config = replace(
        configuration(owners[0], candidate),
        version="saved-report-visual-v2",
        display_ends_at=datetime.now(UTC).replace(microsecond=0) + timedelta(days=2),
    )
    adopt(runtime, config)
    values = app_inputs(resources)
    values[VISUAL_KEY] = json.dumps(config.document())
    scenario, identity = VisualScenario(game_id=config.game_id), Identity()
    stack = AsyncExitStack()
    generation, records = 0, []

    async def rebuild():
        nonlocal stack, generation
        await stack.aclose()
        stack = AsyncExitStack()
        inner = create_protected_app(values)
        identity.attach(inner)
        await stack.enter_async_context(inner.router.lifespan_context(inner))
        client = await stack.enter_async_context(
            httpx.AsyncClient(
                transport=httpx.ASGITransport(inner),
                base_url=ORIGIN,
            )
        )
        headers = await login(client, 931)
        generation += 1
        return client, headers

    @asynccontextmanager
    async def lifespan(app):
        app.state.client, app.state.headers = await rebuild()
        try:
            yield
        finally:
            await stack.aclose()
            adopt(runtime, config, "close")

    app = FastAPI(lifespan=lifespan, docs_url=None, openapi_url=None)
    sock = socket.socket()
    sock.bind(("127.0.0.1", 8011))
    port = sock.getsockname()[1]
    root = "/api/v1/reports/" + candidate.report_id
    allowed = {
        ("GET", "/api/v1/session"),
        ("GET", "/api/v1/reports"),
        ("GET", root),
        ("GET", root + "/artifacts/json"),
        ("GET", root + "/artifacts/markdown"),
        ("POST", root + "/pdf"),
        ("POST", root + "/presentation"),
        ("POST", "/api/v1/auth/logout"),
    }

    async def handler(request: Request):
        if request.headers.get("host") != f"127.0.0.1:{port}":
            return Response(status_code=400)
        path = request.url.path
        if path == "/api/cache-control" and request.method == "GET":
            return HTMLResponse(
                "<h1>Synthetic PostgreSQL cache control</h1>"
                f"<p>Application generation {generation}; metadata requests "
                f"{scenario.calls.count('metadata')}; "
                f"key reads {values.image_reads}</p>"
                '<form method="post" action="/api/cache-rebuild">'
                "<button>Rebuild synthetic application</button></form>",
                headers=PRIVATE_CACHE_HEADERS,
            )
        if path == "/api/cache-rebuild" and request.method == "POST":
            app.state.client, app.state.headers = await rebuild()
            return Response(
                status_code=303,
                headers={
                    **PRIVATE_CACHE_HEADERS,
                    "Location": "/api/cache-control",
                },
            )
        if (request.method, path) not in allowed:
            return Response(status_code=404, headers=PRIVATE_CACHE_HEADERS)
        body = await request.body()
        if len(body) > 1024:
            return Response(status_code=413, headers=PRIVATE_CACHE_HEADERS)
        headers = dict(app.state.headers)
        if request.method == "POST":
            headers["Content-Type"] = "application/json"
            # UI must supply its current synthetic session's CSRF value.
            headers["X-GMI-CSRF"] = request.headers.get("x-gmi-csrf", "")
        result = await app.state.client.request(
            request.method,
            path + ("?" + request.url.query if request.url.query else ""),
            headers=headers,
            content=body,
        )
        record = dict(
            method=request.method,
            path=path,
            status=result.status_code,
            generation=generation,
            image_key_reads=values.image_reads,
            provider_calls=list(scenario.calls),
        )
        if "x-gml-visual-receipt" in result.headers:
            record["receipt"] = receipt(result)
        records.append(record)
        (output / "http.json").write_text(
            json.dumps(records, indent=2), encoding="utf-8"
        )
        if result.headers.get("content-type") == "application/pdf":
            (output / f"response-{generation}.pdf").write_bytes(result.content)
        return Response(
            result.content,
            status_code=result.status_code,
            headers={
                k: v for k, v in result.headers.items() if k.lower() != "set-cookie"
            },
        )

    app.add_route("/{path:path}", handler, methods=["GET", "POST"])
    print(f"DURABLE_SYNTHETIC_API=http://127.0.0.1:{port}", flush=True)
    with transports(identity, scenario):
        try:
            await uvicorn.Server(
                uvicorn.Config(
                    app,
                    access_log=False,
                    log_level="warning",
                    proxy_headers=False,
                )
            ).serve(sockets=[sock])
        finally:
            sock.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    assert args.output.is_absolute() and not args.output.exists()
    child_environment = build_offline_child_environment(BACKEND)
    os.environ.clear()
    os.environ.update(child_environment)
    assert_canonical_offline_child_environment(os.environ, BACKEND)
    args.output.mkdir()
    with installed_offline_cli_guards(), database(args.container) as resources:
        admin, _, url, roles, _, _, owners = resources
        migration = pg.create_postgresql_engine(
            pg._role_specific_url(url, pg._principal(roles, "migration"))
        )
        try:
            with migration.begin() as connection:
                install_visual_schema(connection)
            with migration.connect() as connection:
                pg._run_alembic(connection, "upgrade", "r6sc0028")
            with migration.begin() as connection:
                upgrade_visual_cache_schema(connection)
        finally:
            migration.dispose()
        candidate = seed(
            admin,
            owners[0],
            JointReportExport.model_validate_json(canonical("rich-artwork")),
        )
        asyncio.run(serve(resources, candidate, args.output))


if __name__ == "__main__":
    main()
