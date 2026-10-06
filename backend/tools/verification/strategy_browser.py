"""Actual protected Web/BFF/SC13 browser case with task-only offline providers."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import socket
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from time import monotonic
from unittest.mock import patch

import httpx
import uvicorn
from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.api.bff_application_resources import BffApplicationFactories
from game_market_intel.api.protected_web_app import create_protected_web_app
from game_market_intel.api.web_bundle import load_protected_bundle
from game_market_intel.authentication.password_revalidation import (
    PasswordObservation,
    parse_observation,
)
from game_market_intel.storage.postgresql.research_cost import configure_synthetic_cost
from tools.verification.g18f_protected_workflow import create_task_tls
from tools.verification.issuer_cutover_pg import NEW
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.password_revalidation_cases import ISSUER, MANAGEMENT
from tools.verification.password_revalidation_http import configured_values
from tools.verification.r6_browser_contract import ORIGIN
from tools.verification.r6_browser_database import database
from tools.verification.r6_browser_identity import CLAIM, CLIENT, Identity
from tools.verification.strategy_cases import prepare
from tools.verification.strategy_languages import seed
from tools.verification.strategy_pg import verify
from tools.verification.strategy_wire import Wire

BACKEND = Path(__file__).resolve().parents[2]


async def serve(resources, retained, document, bundle, output):
    admin, _, url, roles, receiver, checker, owners = resources
    identity, wires, records = Identity(), [], []
    values = configured_values(url, roles, receiver, checker)
    values.update(
        {
            "GMI_BFF_ISSUER": NEW,
            "GMI_BFF_OIDC_ORIGINS": json.dumps([NEW.rstrip("/"), ORIGIN]),
            "GMI_BFF_PASSWORD_REVALIDATION_TENANT_ISSUER": ISSUER,
            "GMI_BFF_EXPECTED_ORIGIN": ORIGIN,
            "GMI_BFF_CALLBACK_URI": ORIGIN + "/api/v1/auth/callback",
            "GMI_BFF_C1_CLAIM": CLAIM,
            "GMI_BFF_CLIENT_ID": CLIENT,
            "GMI_BFF_RESEARCH_MODE": "joint_trial",
            "GMI_BFF_REPORT_MODEL": "gpt-6-luna",
            "GMI_WEB_BUNDLE_ROOT": str(bundle),
            "GMI_BFF_RESEARCH_TRIAL": json.dumps(
                {
                    "trial_id": str(document.trial_id),
                    "owner_user_id": str(owners[0]),
                }
            ),
        }
    )

    # Preserve the provider fact observed during preparation. A separately
    # recomputed timestamp can regress after the ten-minute cache expires.
    with admin.connect() as connection:
        reset_times = dict(
            connection.execute(
                text(
                    "SELECT i.subject,to_timestamp(o.reset_value) "
                    "FROM gmi.password_revalidation_observations o "
                    "JOIN gmi.external_identities i USING (external_identity_id)"
                )
            ).all()
        )
    assert set(reset_times) == {"auth0|r6-931", "auth0|r6-932"}

    def management(request):
        assert str(request.url).startswith(ISSUER)
        if request.method == "POST":
            return httpx.Response(
                200,
                json={
                    "access_token": "synthetic-strategy-management",
                    "token_type": "Bearer",
                    "expires_in": 3600,
                    "scope": "read:users",
                },
            )
        subject = request.url.path.removeprefix("/api/v2/users/")
        assert subject in {"auth0|r6-931", "auth0|r6-932"}
        return httpx.Response(
            200,
            json={
                "user_id": subject,
                "last_password_reset": (
                    reset_times[subject].isoformat().replace("+00:00", "Z")
                ),
                "identities": [
                    {
                        "provider": "auth0",
                        "connection": MANAGEMENT.connection,
                        "user_id": subject.removeprefix("auth0|"),
                        "isSocial": False,
                    }
                ],
            },
        )

    for subject in reset_times:
        response = management(httpx.Request("GET", ISSUER + "api/v2/users/" + subject))
        observation = parse_observation(
            response.content,
            subject=subject,
            connection=MANAGEMENT.connection,
            received_at=datetime.now(UTC),
        )
        assert isinstance(observation, PasswordObservation)
        assert datetime.fromisoformat(observation.reset_text) == reset_times[subject]

    def deny(_request):
        raise AssertionError("No external source request is authorized.")

    def model(_settings):
        wire = Wire(admin)
        wires.append(wire)
        return wire

    app = create_protected_web_app(
        values,
        factories=BffApplicationFactories(
            oidc_transport=identity.transport,
            management_transport=lambda: httpx.MockTransport(management),
            joint_transport=lambda _stream: httpx.MockTransport(deny),
            joint_synthetic=True,
            model_client=model,
            utc_clock=lambda: datetime.now(UTC),
        ),
        controlled_account_activation=True,
    )
    identity.attach(app)
    material = create_task_tls(output)
    (output / "public-browser.json").write_text(
        json.dumps(
            {
                "origin": ORIGIN,
                "root_certificate": str(material.root_certificate),
                "reports": [json.loads(raw)["report"]["report_id"] for raw in retained],
                "synthetic": True,
                "real_provider_calls": 0,
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    async def recorded(scope, receive, send):
        body = bytearray()
        content_type = ""

        async def capture(message):
            nonlocal content_type
            if message["type"] == "http.response.start":
                headers = {
                    k.decode().lower(): v.decode() for k, v in message["headers"]
                }
                content_type = headers.get("content-type", "")
                records.append(
                    {
                        "method": scope.get("method"),
                        "path": scope.get("path"),
                        "status": message["status"],
                        "cache_control": headers.get("cache-control"),
                        "strategy_hash": headers.get("x-gml-strategy-sha256"),
                        "model_calls": sum(len(w.requests) for w in wires),
                    }
                )
                (output / "http.json").write_text(
                    json.dumps(records, indent=2), encoding="utf-8"
                )
            elif message["type"] == "http.response.body":
                if content_type == "application/pdf":
                    body.extend(message.get("body", b""))
                    if not message.get("more_body"):
                        (
                            output / ("browser-" + str(len(records)) + ".pdf")
                        ).write_bytes(body)
            await send(message)

        await app(scope, receive, capture)

    listener = socket.socket()
    listener.bind(("127.0.0.1", 443))
    server = uvicorn.Server(
        uvicorn.Config(
            recorded,
            host="127.0.0.1",
            port=443,
            proxy_headers=False,
            access_log=False,
            log_level="warning",
            loop="asyncio",
            http="h11",
            ws="none",
            ssl_certfile=str(material.server_certificate),
            ssl_keyfile=str(material.server_key),
            timeout_graceful_shutdown=30,
        )
    )
    task = asyncio.create_task(server.serve(sockets=[listener]))
    try:
        deadline, announced = monotonic() + 3600, False
        while not (output / "stop").exists() and monotonic() < deadline:
            if task.done():
                await task
                raise RuntimeError("Protected browser server stopped early.")
            if server.started and not announced:
                print("Strategic protected browser ready: " + ORIGIN, flush=True)
                announced = True
            await asyncio.sleep(0.5)
    finally:
        server.should_exit = True
        await task
        listener.close()
        identity.pending.clear()
        identity.codes.clear()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--bundle", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--child", action="store_true")
    args = parser.parse_args()
    load_protected_bundle(args.bundle)
    assert args.bundle.is_absolute() and args.output.is_absolute()
    if not args.child:
        result = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                "-m",
                "tools.verification.strategy_browser",
                "--container",
                args.container,
                "--bundle",
                str(args.bundle),
                "--output",
                str(args.output),
                "--child",
            ],
            cwd=BACKEND,
            env=build_offline_child_environment(BACKEND),
            timeout=3660,
        )
        raise SystemExit(result.returncode)
    assert_canonical_offline_child_environment(os.environ, BACKEND)
    assert not args.output.exists()
    args.output.mkdir()
    with installed_offline_cli_guards(), database(args.container) as resources:
        verify(resources, args.output / "catalog", catalog_only=True)
        proofs, retained, plan, document = prepare(resources)
        with Session(resources[1].operator_engine) as session:
            configure_synthetic_cost(
                session, plan.cost, limit=1000000, concurrent=2, enabled=True
            )
            configure_synthetic_cost(
                session,
                plan.cost,
                limit=1000000,
                concurrent=2,
                enabled=True,
                owner=proofs[0].owner,
                owner_limit=1000000,
                owner_concurrent=1,
                eligible=True,
            )
            session.commit()
        seed(resources, proofs[0], retained[0], plan.cost)
        with resources[0].begin() as c:
            for owner, number in zip(resources[-1], (931, 932), strict=True):
                c.execute(
                    text(
                        "UPDATE gmi.external_identities SET subject=:s WHERE user_id=:o"
                    ),
                    dict(s="auth0|r6-" + str(number), o=owner),
                )
        with patch("tools.verification.r6_browser_identity.ISSUER", NEW):
            asyncio.run(serve(resources, retained, document, args.bundle, args.output))


if __name__ == "__main__":
    main()
