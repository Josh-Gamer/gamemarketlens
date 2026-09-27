"""Bounded R6 actual Web/BFF/task-PG browser acceptance with no live providers."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import socket
import subprocess
import sys
import traceback
from datetime import UTC, datetime, timedelta
from pathlib import Path
from time import monotonic
from uuid import uuid4

import httpx
import uvicorn
from sqlalchemy.orm import Session

from game_market_intel.api.bff_application_resources import BffApplicationFactories
from game_market_intel.api.protected_web_app import create_protected_web_app
from game_market_intel.research_reports.controlled_research import (
    CURRENT_POLICY_VERSION,
    current_cost_policy,
)
from game_market_intel.research_reports.joint_contract import (
    STREAMS,
    JointIdentityManifest,
)
from game_market_intel.storage.postgresql.joint_registry import (
    JointPermissionSnapshot,
    JointRegistryConfiguration,
    JointSourceGrant,
    configure_joint_registry,
)
from tools.verification.g18f_protected_workflow import existing_task_tls
from tools.verification.itad_fixtures import KEY as ITAD_KEY
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    attest_offline_cli_guards,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.opencritic_fixtures import KEY as CRITIC_KEY
from tools.verification.opencritic_pg_flow import configure
from tools.verification.password_revalidation_http import configured_values
from tools.verification.password_revalidation_joint import MockModel
from tools.verification.r6_browser_contract import ORIGIN
from tools.verification.r6_browser_database import database
from tools.verification.r6_browser_identity import CLAIM, CLIENT, Identity, management
from tools.verification.r6_browser_samples import CASES, Sample

BACKEND = Path(__file__).resolve().parents[2]


def application(resources, bundle, sample):
    admin, runtime, url, roles, receiver, checker, owners = resources
    owner = owners[0]
    now = datetime.now(UTC)
    selected = sample.scope
    manifest = JointIdentityManifest(
        manifest_id=uuid4(),
        scope=selected,
        verified_at=now,
        expires_at=now + timedelta(hours=2),
    )
    grants = tuple(
        JointSourceGrant(
            grant_id=uuid4(),
            owner_user_id=owner,
            provider=provider,
            account_reference="not_applicable"
            if provider in {"wikidata", "steam"}
            else "r6-synthetic",
            window_reference=uuid4(),
            starts_at=now - timedelta(seconds=1),
            ends_at=now + timedelta(hours=2),
            scope_sha256=selected.sha256,
            request_limit=80,
            byte_limit=33554432,
            permission_snapshot=JointPermissionSnapshot(
                entitlement="public_no_account"
                if provider in {"wikidata", "steam"}
                else "prepaid_allowance",
                plan="not_applicable"
                if provider in {"wikidata", "steam"}
                else "synthetic-plan",
                approval_reference="synthetic:r6-browser",
                incremental_spend_ceiling=0,
                overage_exposure=False,
                use_versions={
                    stream: "synthetic:use-v1"
                    for stream in STREAMS
                    if ("steam" if stream.startswith("steam_") else stream) == provider
                },
            ),
        )
        for provider in ("igdb", "wikidata", "steam", "opencritic", "itad")
    )
    with Session(runtime.operator_engine) as transaction:
        configure_joint_registry(
            transaction,
            JointRegistryConfiguration(
                owner_user_id=owner, manifest=manifest, grants=grants
            ),
        )
        transaction.commit()
    configure(runtime, None)
    configure(runtime, owner)
    fixture, model, identity = sample.fixture, MockModel(), Identity()
    values = configured_values(url, roles, receiver, checker)
    values.update(
        {
            "GMI_BFF_EXPECTED_ORIGIN": ORIGIN,
            "GMI_BFF_CALLBACK_URI": ORIGIN + "/api/v1/auth/callback",
            "GMI_BFF_CLIENT_ID": CLIENT,
            "GMI_BFF_C1_CLAIM": CLAIM,
            "GMI_BFF_OIDC_ORIGINS": json.dumps(
                [values["GMI_BFF_ISSUER"].rstrip("/"), ORIGIN]
            ),
            "GMI_BFF_RESEARCH_MODE": "joint_selected",
            "GMI_BFF_REPORT_MODEL": current_cost_policy(synthetic=True).model,
            "GMI_BFF_IGDB_CLIENT_ID": "synthetic-client",
            "GMI_BFF_IGDB_CLIENT_SECRET": "synthetic-secret",
            "GMI_BFF_OPENCRITIC_API_KEY": CRITIC_KEY,
            "GMI_BFF_ITAD_API_KEY": ITAD_KEY,
            "GMI_WEB_BUNDLE_ROOT": str(bundle),
            "GMI_BFF_RESEARCH_JOINT": json.dumps(
                {
                    "owner": str(owner),
                    "start": (now - timedelta(minutes=1))
                    .isoformat()
                    .replace("+00:00", "Z"),
                    "end": (now + timedelta(minutes=45))
                    .isoformat()
                    .replace("+00:00", "Z"),
                    "policy": CURRENT_POLICY_VERSION,
                    "joint": {
                        "manifest_id": str(manifest.manifest_id),
                        "scope": selected.model_dump(mode="json"),
                        "configured_streams": list(STREAMS),
                    },
                }
            ),
        }
    )
    with sample.capture_runtime():
        app = create_protected_web_app(
            values,
            factories=BffApplicationFactories(
                oidc_transport=identity.transport,
                management_transport=lambda: httpx.MockTransport(management),
                joint_transport=fixture.transport,
                joint_synthetic=True,
                model_client=lambda settings: model,
                utc_clock=lambda: datetime.now(UTC),
                monotonic_clock=monotonic,
            ),
        )
    identity.attach(app)
    return app, fixture, model, identity


async def serve(resources, bundle, output, case):
    material = existing_task_tls()
    sample = Sample(case)
    app, fixture, model, identity = application(resources, bundle, sample)
    responses = []

    async def recorded(scope, receive, send):
        async def capture(message):
            if message["type"] == "http.response.start":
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
                                b"content-type",
                                b"cache-control",
                                b"cdn-cache-control",
                                b"cloudflare-cdn-cache-control",
                                b"content-security-policy",
                            }
                        },
                    }
                )
                (output / "http-evidence.json").write_text(
                    json.dumps(
                        {
                            "responses": responses,
                            "case": case,
                            "synthetic_source_requests": len(fixture.requests),
                            "synthetic_model_calls": len(model.requests),
                            "synthetic_visual_requests": len(sample.visual_calls),
                            "synthetic_oidc_calls": identity.calls,
                            "real_provider_calls": 0,
                        },
                        indent=2,
                    )
                    + "\n",
                    encoding="utf-8",
                )
            await send(message)

        await app(scope, receive, capture)

    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.bind(("127.0.0.1", 443))
    server = uvicorn.Server(
        uvicorn.Config(
            recorded,
            host="127.0.0.1",
            port=443,
            proxy_headers=False,
            access_log=False,
            log_config=None,
            log_level="critical",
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
        deadline, announced = monotonic() + 7200, False
        while not (output / "stop").exists() and monotonic() < deadline:
            if task.done():
                await task
                raise RuntimeError("R6 browser server stopped before acceptance")
            if server.started and not announced:
                print("R6 actual protected build ready: " + ORIGIN, flush=True)
                announced = True
            if server.started:
                sample.admit_visual(output, resources[-1][0])
            await asyncio.sleep(0.5)
        if not (output / "stop").exists():
            raise RuntimeError("R6 browser acceptance window expired")
    finally:
        server.should_exit = True
        await task
        listener.close()
        identity.pending.clear()
        identity.codes.clear()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--tls", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--case", choices=CASES, default=CASES[0])
    parser.add_argument("--child", action="store_true")
    args = parser.parse_args()
    from game_market_intel.api.web_bundle import load_protected_bundle

    load_protected_bundle(args.bundle)
    assert (
        args.bundle.is_absolute()
        and args.tls.is_absolute()
        and args.output.is_absolute()
    )
    if args.child:
        try:
            assert_canonical_offline_child_environment(os.environ, BACKEND)
            os.environ["GMI_G18F_TLS_DIRECTORY"] = str(args.tls)
            existing_task_tls()
            assert not args.output.exists()
            args.output.mkdir()
            with installed_offline_cli_guards():
                attest_offline_cli_guards()
                with database(args.container) as resources:
                    asyncio.run(serve(resources, args.bundle, args.output, args.case))
        except Exception as error:
            print("R6 acceptance failure: " + type(error).__name__, flush=True)
            from game_market_intel.api.bff_application_config import (
                BffApplicationConfigurationError,
            )

            if type(error) is BffApplicationConfigurationError:
                print(
                    str(error), flush=True
                )  # Fixed category and allowlisted field only.
            for frame in traceback.extract_tb(error.__traceback__):
                path = Path(frame.filename)
                if path.is_relative_to(BACKEND):
                    print(
                        f"{path.relative_to(BACKEND)}:{frame.lineno} {frame.name}",
                        flush=True,
                    )
            raise SystemExit(1) from None
        return
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "tools.verification.r6_browser",
            "--child",
            "--container",
            args.container,
            "--bundle",
            str(args.bundle),
            "--tls",
            str(args.tls),
            "--output",
            str(args.output),
            "--case",
            args.case,
        ],
        cwd=BACKEND,
        env=build_offline_child_environment(BACKEND),
        timeout=7260,
        check=False,
    )
    raise SystemExit(result.returncode)


if __name__ == "__main__":
    main()
