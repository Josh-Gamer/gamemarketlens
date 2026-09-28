"""Dedicated PG18.6, normal protected entry and mocked provider wire only."""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import io
import json
import os
import subprocess
import sys
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

import httpx
from pypdf import PdfReader
from sqlalchemy import text

from game_market_intel.api.bff_application_database import admit_application_database
from game_market_intel.api.protected_app import create_protected_app
from game_market_intel.publication.visual_configuration import VISUAL_KEY
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.visual_cache_schema import (
    upgrade_visual_cache_schema,
)
from game_market_intel.storage.postgresql.visual_catalog import (
    admit_visual_catalog,
    visual_catalog_snapshot,
)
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
    ledger,
    login,
    receipt,
    seed,
    transports,
)
from tools.verification.saved_visual_retry_cases import verify_upgrade

BACKEND = Path(__file__).resolve().parents[2]


async def acceptance(resources, output, value):
    admin, runtime, _, _, _, _, owners = resources
    before = ledger(admin)
    for index, owner in enumerate(owners):
        candidate = seed(admin, owner, value)
        c = replace(
            configuration(owner, candidate),
            version="saved-report-visual-v2",
            ends_at=datetime.now(UTC).replace(microsecond=0) + timedelta(seconds=30),
            display_ends_at=datetime.now(UTC).replace(microsecond=0)
            + timedelta(days=2),
        )
        adopt(runtime, c)
        values = app_inputs(resources)
        values[VISUAL_KEY] = json.dumps(c.document())
        scenario, identity = VisualScenario(game_id=c.game_id), Identity()
        path = "/api/v1/reports/" + candidate.report_id
        originals = {}
        with transports(identity, scenario):
            for generation in range(2):
                if generation:
                    # Real PostgreSQL clock crosses the acquisition cutoff.
                    remaining = (c.ends_at - datetime.now(UTC)).total_seconds()
                    if remaining > 0:
                        await asyncio.sleep(remaining + 0.05)
                    assert datetime.now(UTC) >= c.ends_at
                # No factories: simulate a deployment/process restart and fresh login.
                app = create_protected_app(values)
                identity.attach(app)
                async with app.router.lifespan_context(app):
                    initial_calls, initial_reads = (
                        tuple(scenario.calls),
                        values.image_reads,
                    )
                    async with httpx.AsyncClient(
                        transport=httpx.ASGITransport(app),
                        base_url=ORIGIN,
                    ) as client:
                        headers = await login(client, 931 + index)
                        assert (
                            await client.get(path, headers=headers)
                        ).status_code == 200
                        assert (
                            await client.get(path + "/presentation", headers=headers)
                        ).status_code == 405
                        assert (
                            tuple(scenario.calls) == initial_calls
                            and values.image_reads == initial_reads
                        )
                        order = ("web", "pdf") if index == 0 else ("pdf", "web")
                        for use in order:
                            suffix = "/presentation" if use == "web" else "/pdf"
                            if use == "web" and not generation:
                                pair = await asyncio.gather(
                                    *(
                                        client.post(
                                            path + suffix, headers=headers, json={}
                                        )
                                        for _ in range(2)
                                    )
                                )
                                assert {r.status_code for r in pair} <= {200, 404}
                                response = next(
                                    r
                                    for r in pair
                                    if r.status_code == 200
                                    and not receipt(r)["cache_reused"]
                                )
                            else:
                                response = await client.post(
                                    path + suffix, headers=headers, json={}
                                )
                            assert response.status_code == 200, (
                                index,
                                generation,
                                use,
                                response.status_code,
                            )
                            proof = receipt(response)
                            assert len(proof["images"]) == 3
                            assert proof["cache_reused"] == bool(generation), proof
                            assert (
                                proof["delivered_sha256"]
                                == hashlib.sha256(response.content).hexdigest()
                            )
                            for key in (
                                "cache-control",
                                "cdn-cache-control",
                                "cloudflare-cdn-cache-control",
                            ):
                                assert response.headers[key] == "no-store"
                            if generation:
                                assert (
                                    proof["requests"] == {}
                                    and proof["cleanup"] == "not_requested"
                                )
                                assert proof["images"] == originals[use]
                            else:
                                originals[use] = proof["images"]
                            if use == "pdf":
                                reader = PdfReader(io.BytesIO(response.content))
                                assert len(reader.pages) > 10 and reader.pages[0].images
                                (
                                    output / f"cache-{index}-{generation}.pdf"
                                ).write_bytes(response.content)
                            else:
                                (
                                    output / f"cache-{index}-{generation}.jpg"
                                ).write_bytes(response.content)
                        if generation:
                            assert tuple(scenario.calls) == initial_calls
                            assert values.image_reads == initial_reads
                        for kind, expected in (
                            ("json", candidate.report_json_bytes),
                            ("markdown", candidate.report_markdown_bytes),
                        ):
                            assert (
                                await client.get(
                                    path + "/artifacts/" + kind, headers=headers
                                )
                            ).content == expected
                        if generation:
                            await failure_cases(
                                resources, c, client, headers, path, index
                            )
                            assert tuple(scenario.calls) == initial_calls
                            assert values.image_reads == initial_reads
            assert (
                scenario.calls.count("metadata") == 2
                and scenario.calls.count("cdn") == 6
            )
            assert values.image_reads == 4
        adopt(runtime, c, "close")
        with admin.connect() as connection:
            row = connection.execute(
                text(
                    "SELECT closed,web_cache IS NULL,pdf_cache IS NULL,"
                    "claims ? 'web',claims ? 'pdf' "
                    "FROM gmi.saved_report_visual_admissions WHERE admission_id=:id"
                ),
                {"id": c.admission_id},
            ).one()
            assert tuple(row) == (True, True, True, True, True)
        print(
            f"Owner {index}: restart/new login Web/PDF cache, "
            "zero extra providers, originals, close PASS",
            flush=True,
        )
    assert ledger(admin) == before


async def failure_cases(resources, config, client, headers, path, index):
    admin, runtime, _, _, _, _, _ = resources
    key = {"id": config.admission_id}
    with admin.begin() as connection:
        saved = connection.scalar(
            text(
                "SELECT web_cache FROM gmi.saved_report_visual_admissions "
                "WHERE admission_id=:id"
            ),
            key,
        )
        connection.execute(
            text(
                "UPDATE gmi.saved_report_visual_admissions "
                "SET web_cache=:value WHERE admission_id=:id"
            ),
            key | {"value": b"malformed"},
        )
    denied = await client.post(path + "/presentation", headers=headers, json={})
    assert denied.status_code == 503
    assert denied.headers["content-type"].startswith("application/json")
    with admin.begin() as connection:
        connection.execute(
            text(
                "UPDATE gmi.saved_report_visual_admissions "
                "SET web_cache=NULL WHERE admission_id=:id"
            ),
            key,
        )
    assert (
        await client.post(path + "/presentation", headers=headers, json={})
    ).status_code == 404
    with admin.begin() as connection:
        connection.execute(
            text(
                "UPDATE gmi.saved_report_visual_admissions "
                "SET web_cache=:value WHERE admission_id=:id"
            ),
            key | {"value": saved},
        )
    # An authenticated different owner cannot receive this report's bytes.
    async with httpx.AsyncClient(
        transport=client._transport,
        base_url=ORIGIN,
    ) as other:
        other_headers = await login(other, 932 if index == 0 else 931)
        assert (
            await other.post(path + "/presentation", headers=other_headers, json={})
        ).status_code == 404
    if index == 0:
        deleted = await client.request("DELETE", path, headers=headers, json={})
        assert deleted.status_code == 200
        with admin.connect() as connection:
            row = connection.execute(
                text(
                    "SELECT closed,web_cache IS NULL,pdf_cache IS NULL "
                    "FROM gmi.saved_report_visual_admissions WHERE admission_id=:id"
                ),
                key,
            ).one()
            assert tuple(row) == (True, True, True)
    else:
        # Synthetic clock displacement of this exact row; never production SQL.
        with runtime.authenticated_engine.begin() as connection:
            assert (
                connection.scalar(
                    text("SELECT gmi.expire_saved_report_visual_cache(:id)"), key
                )
                is False
            )
        with admin.begin() as connection:
            connection.execute(
                text(
                    "UPDATE gmi.saved_report_visual_admissions "
                    "SET display_ends_at=ends_at WHERE admission_id=:id"
                ),
                key,
            )
        with runtime.authenticated_engine.begin() as connection:
            assert (
                connection.scalar(
                    text("SELECT gmi.expire_saved_report_visual_cache(:id)"), key
                )
                is True
            )
    assert (
        await client.post(path + "/presentation", headers=headers, json={})
    ).status_code == 404


def verify(resources, output, derive):
    _, runtime, url, roles, _receiver, _checker, _owners = resources
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        verify_upgrade(resources, migration)
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", "r6sc0028")
        with migration.begin() as c:
            if derive:
                # Offline catalog derivation only; never an application admission.
                with patch(
                    "game_market_intel.storage.postgresql.visual_catalog.admit_visual_catalog"
                ):
                    upgrade_visual_cache_schema(c)
                snapshot = visual_catalog_snapshot(c)
                (output / "catalog.json").write_text(
                    json.dumps(snapshot, indent=2), encoding="utf-8"
                )
                print(
                    "Derived visual catalog:", catalog_fingerprint(snapshot), flush=True
                )
                c.rollback()
                return
            upgrade_visual_cache_schema(c)
            admit_visual_catalog(c, durable=True)
        for kind, engine in (
            ("authenticated", runtime.authenticated_engine),
            ("auth", runtime.auth_engine),
            ("pre_auth", runtime.pre_auth_engine),
        ):
            assert admit_application_database(engine, kind) == "gml-security-v1"
        value = JointReportExport.model_validate_json(canonical("rich-artwork"))
        asyncio.run(acceptance(resources, output, value))
    finally:
        migration.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--derive", action="store_true")
    parser.add_argument("--child", action="store_true")
    args = parser.parse_args()
    assert args.output.is_absolute()
    if not args.child:
        command = [
            sys.executable,
            "-m",
            "tools.verification.durable_visual_pg",
            "--child",
            "--container",
            args.container,
            "--output",
            str(args.output),
        ]
        if args.derive:
            command.append("--derive")
        result = subprocess.run(
            command,
            cwd=BACKEND,
            env=build_offline_child_environment(BACKEND),
            timeout=240,
        )
        raise SystemExit(result.returncode)
    assert_canonical_offline_child_environment(os.environ, BACKEND)
    args.output.mkdir(exist_ok=False)
    with installed_offline_cli_guards(), database(args.container) as resources:
        verify(resources, args.output, args.derive)


if __name__ == "__main__":
    main()
