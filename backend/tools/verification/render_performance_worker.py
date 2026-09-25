"""Full configured BFF in a real process; stdin fixtures and mocked providers only."""

from __future__ import annotations

import json
import sys
import traceback
from pathlib import Path

# Parent must assign aggregate CPU/memory limits before heavy imports.
# ruff: noqa: E402
initial = json.loads(sys.stdin.readline())
assert initial["operation"] == "start"

import asyncio
import threading
from dataclasses import replace
from time import monotonic
from types import SimpleNamespace
from urllib.parse import unquote
from uuid import UUID

import httpx
from sqlalchemy import event
from starlette.concurrency import run_in_threadpool

from game_market_intel.api import bff_application_resources as resource_module
from game_market_intel.api.bff_application_config import (
    load_bff_application_configuration,
)
from game_market_intel.api.protected_web_app import create_protected_web_app
from game_market_intel.authentication.research_session_policy import V2
from game_market_intel.authentication.session_security import (
    ApplicationSessionTokenCodec,
)
from game_market_intel.storage.postgresql.engine import create_postgresql_engine
from game_market_intel.storage.postgresql.session import (
    create_postgresql_session_factory,
)
from game_market_intel.storage.postgresql.session_families import (
    AuthPostgresqlSessionFactory,
)
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    attest_offline_cli_guards,
    installed_offline_cli_guards,
)
from tools.verification.password_revalidation_cases import MANAGEMENT, issue
from tools.verification.research_cost_runtime import closed_factories

BACKEND = Path(__file__).resolve().parents[2]
engines, gateways, calls = [], [], []
pool_get, connects, queries = [], [], []
settings = {"status": 200, "delay": 0.05}
local = threading.local()


def measured_engine(url):
    assert url.host == "127.0.0.1" and url.database.startswith("gmi_g16w_")
    engine = create_postgresql_engine(
        url.update_query_dict({"application_name": "gmi-r5-performance-worker"})
    )
    get = engine.pool._do_get
    creator = engine.pool._creator

    def create(*args, **kwargs):
        before = monotonic()
        result = creator(*args, **kwargs)
        duration = monotonic() - before
        connects.append(duration)
        local.connect_seconds = duration
        return result

    def acquire():
        local.connect_seconds = 0
        before = monotonic()
        try:
            return get()
        finally:
            pool_get.append(max(0, monotonic() - before - local.connect_seconds))

    engine.pool._creator = create
    engine.pool._do_get = acquire

    @event.listens_for(engine, "before_cursor_execute")
    def before_query(conn, cursor, statement, parameters, context, executemany):
        context.perf_start = monotonic()

    @event.listens_for(engine, "after_cursor_execute")
    def after_query(conn, cursor, statement, parameters, context, executemany):
        queries.append(monotonic() - context.perf_start)

    engines.append(engine)
    return engine


original_gateway = resource_module.PasswordRevalidationGateway


def measured_gateway(*args, **kwargs):
    result = original_gateway(*args, **kwargs)
    result._parameters["application_name"] = "gmi-r5-performance-worker"
    gateways.append(result)
    return result


resource_module.PasswordRevalidationGateway = measured_gateway


async def provider(request):
    assert request.url.host == "synthetic-r5.us.auth0.com"
    calls.append((request.method, monotonic()))
    await asyncio.sleep(settings["delay"])
    if request.method == "POST":
        return httpx.Response(
            200,
            json={
                "access_token": "synthetic-performance-token",
                "expires_in": 86400,
                "scope": "read:users",
                "token_type": "Bearer",
            },
        )
    if settings["status"] != 200:
        return httpx.Response(settings["status"], headers={"Retry-After": "60"})
    subject = unquote(request.url.path.split("/")[-1])
    return httpx.Response(
        200,
        json={
            "user_id": subject,
            "last_password_reset": "2020-01-01T00:00:00Z",
            "identities": [
                {
                    "connection": MANAGEMENT.connection,
                    "provider": "auth0",
                    "user_id": subject.removeprefix("auth0|"),
                    "isSocial": False,
                }
            ],
        },
    )


def emit(value):
    print(json.dumps(value), flush=True)


async def run():
    values = initial["values"]
    config = load_bff_application_configuration(values)
    transport = httpx.MockTransport(provider)
    factories = replace(
        closed_factories(),
        engine=measured_engine,
        management_transport=lambda: transport,
    )
    app = create_protected_web_app(values, factories=factories)
    start = monotonic()
    async with app.router.lifespan_context(app):
        assert len(engines) == 5 and len(gateways) == 1
        runtime = SimpleNamespace(
            factories=SimpleNamespace(
                auth=AuthPostgresqlSessionFactory(
                    create_postgresql_session_factory(engines[2])
                )
            )
        )
        codec = ApplicationSessionTokenCodec(config.session_keys)
        emit(
            {
                "ready": True,
                "startup_seconds": monotonic() - start,
                "engines": len(engines),
            }
        )
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app, raise_app_exceptions=False),
            base_url=values["GMI_BFF_EXPECTED_ORIGIN"],
        ) as client:
            while True:
                command = json.loads(await asyncio.to_thread(sys.stdin.readline))
                if command["operation"] == "stop":
                    break
                settings["status"] = command.get("provider_status", 200)
                before = (len(calls), len(pool_get), len(connects), len(queries))
                semaphore = asyncio.Semaphore(command.get("concurrency", 8))
                await asyncio.sleep(max(0, command["start_at"] - monotonic()))

                async def one(item):
                    started = monotonic()
                    async with semaphore:
                        dispatched = monotonic()
                        try:
                            async with asyncio.timeout(16):
                                if item["operation"] == "login":
                                    token = codec.issue()
                                    request, session = await run_in_threadpool(
                                        lambda: issue(
                                            runtime,
                                            UUID(item["owner"]),
                                            UUID(item["identity"]),
                                            item["seed"],
                                            V2,
                                            revalidate=gateways[0].ensure,
                                            digest=token.session_digest,
                                        )
                                    )
                                    result = {
                                        "status": 200,
                                        "cookie": token.wire_token,
                                        "session_id": str(session.session_id),
                                    }
                                else:
                                    headers = {
                                        "Origin": values["GMI_BFF_EXPECTED_ORIGIN"],
                                        "Sec-Fetch-Site": "same-origin",
                                    }
                                    if item.get("cookie"):
                                        headers["Cookie"] = (
                                            "__Host-gmi_session=" + item["cookie"]
                                        )
                                    if item["operation"] == "logout":
                                        current = await client.get(
                                            "/api/v1/session", headers=headers
                                        )
                                        headers["X-GMI-CSRF"] = current.json()["data"][
                                            "csrf_token"
                                        ]
                                        response = await client.post(
                                            "/api/v1/auth/logout",
                                            headers=headers,
                                            json={},
                                        )
                                    else:
                                        response = await client.get(
                                            item["path"], headers=headers
                                        )
                                    result = {"status": response.status_code}
                        except TimeoutError:
                            result = {"status": 598}
                        except Exception as error:
                            result = {"status": 599, "error_type": type(error).__name__}
                    return {
                        **result,
                        "seconds": monotonic() - started,
                        "service_seconds": monotonic() - dispatched,
                        "client_queue_seconds": dispatched - started,
                    }

                results = await asyncio.gather(
                    *(one(item) for item in command["items"])
                )
                emit(
                    {
                        "results": results,
                        "calls": calls[before[0] :],
                        "pool_seconds": pool_get[before[1] :],
                        "connect_seconds": connects[before[2] :],
                        "query_seconds": queries[before[3] :],
                        "pool_connections": [
                            engine.pool.size() + engine.pool.overflow()
                            for engine in engines
                        ],
                    }
                )
    emit({"stopped": True})


def main():
    import os

    assert_canonical_offline_child_environment(os.environ, BACKEND)
    with installed_offline_cli_guards():
        attest_offline_cli_guards()
        with asyncio.Runner(loop_factory=asyncio.SelectorEventLoop) as runner:
            runner.run(run())


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        emit(
            {
                "failure": type(error).__name__,
                "frames": [
                    f"{Path(f.filename).name}:{f.lineno}"
                    for f in traceback.extract_tb(error.__traceback__)
                    if Path(f.filename).is_relative_to(BACKEND)
                ],
            }
        )
        raise SystemExit(1) from None
