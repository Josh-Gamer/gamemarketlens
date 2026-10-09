"""Actual SC23 protected search/preparation during two slow-source product roots.

Original synthetic fixtures only; no production credentials, real model/source
calls, delay distribution claim or resource cap. Capacity has a separate verifier.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import subprocess
import sys
import time
from contextlib import nullcontext
from pathlib import Path
from uuid import uuid4

import httpx
from sqlalchemy import text

from game_market_intel.api.request_diagnostics import RequestDiagnostics
from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.research_reports.joint_contract import STREAMS
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.storage.postgresql import saved_image_read_catalog
from tools.verification import postgresql_foundation as pg
from tools.verification.automatic_recovery_pg import verify as bootstrap
from tools.verification.daily_product_pg import install
from tools.verification.daily_product_pipeline_setup import mock_source_sockets, prepare
from tools.verification.daily_product_pipeline_wire import ProductWire
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.opencritic_pg_flow import GENERATE
from tools.verification.private_research_http import diagnostic_lifespan
from tools.verification.publication_asset_scenario import VisualScenario
from tools.verification.r6_browser_contract import ORIGIN
from tools.verification.r6_browser_database import database
from tools.verification.research_trial_http import PREPARE, SEARCH
from tools.verification.source_interactive_fixtures import InteractiveSources
from tools.verification.source_process_diagnostics import observe_process_pauses
from tools.verification.source_read_diagnostics import observe
from tools.verification.source_saved_reads import SavedReads
from tools.verification.source_wait_diagnostics import observe_database_waits

BACKEND = Path(__file__).resolve().parents[2]


def verify(resources, output, *, browser_port=0, profile_reads=False):
    bootstrap(resources, output / "predecessor", catalog_only=True)
    admin, runtime, url, roles, *_, owners = resources
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        with migration.connect() as c:
            install(c)
        with migration.begin() as c:
            saved_image_read_catalog.install(c)
        for revision in ("r4qw0053", "r6ss0054"):
            with migration.connect() as c:
                pg._run_alembic(c, "upgrade", revision)
        with migration.connect() as c:
            saved_image_read_catalog.admit(c)
    finally:
        migration.dispose()
    fixtures = InteractiveSources(admin)
    visual = VisualScenario(game_id=100)
    app, headers, _, observations, clients, _ = prepare(
        resources,
        capacity_wire=ProductWire,
        source_streams=STREAMS,
        source_fixture=fixtures,
        wikidata_fixture=fixtures.wikidata,
        visual_fixture=visual,
        browser_revalidation=bool(browser_port),
    )
    saved_reads = SavedReads(admin, runtime, owners[0], visual, output)
    diagnostics, read_costs, database_waits, process_pauses = [], [], {}, {}

    def diagnostic_sink(line):
        if len(diagnostics) < 5000:
            diagnostics.append(json.loads(line))

    app.add_middleware(RequestDiagnostics, sink=diagnostic_sink)

    def state(identity):
        with admin.connect() as c:
            raw = c.scalar(
                text(
                    "SELECT state FROM gmi.daily_product_attempts WHERE attempt_id=:a"
                ),
                {"a": identity},
            )
        return ProductAttempt.model_validate_json(json.dumps(raw))

    def counters():
        with admin.connect() as c:
            return tuple(
                c.execute(
                    text(
                        "SELECT (SELECT held_units FROM gmi.research_cost_control),"
                        "(SELECT active_count FROM gmi.research_cost_control),"
                        "(SELECT count(*) FROM gmi.model_queue "
                        "WHERE state IN ('waiting','ready','running','recovering'))"
                    )
                ).one()
            )

    timings = []
    body = {
        "igdb_id": 1950,
        "selected_title": "Clockwork Orchard",
        "wikidata_qid": "Q42",
        "language": "en",
    }

    async def run():
        pauses = (
            observe_process_pauses(process_pauses) if profile_reads else nullcontext()
        )
        async with diagnostic_lifespan(app), pauses:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app), base_url=ORIGIN
            ) as client:
                for item in headers:
                    response = await client.get("/api/v1/session", headers=item)
                    assert response.status_code == 200, response.text
                    item["X-GMI-CSRF"] = response.json()["data"]["csrf_token"]
                await saved_reads.prepare(client, headers[0])
                selected = []
                for index in (0, 1):
                    if index == 0:
                        fixtures.pause_preparation = True
                        preparing = asyncio.create_task(
                            client.post(PREPARE, headers=headers[0], json=body)
                        )
                        try:
                            await asyncio.wait_for(
                                fixtures.preparation_started.wait(), 10
                            )
                            tick = time.monotonic()
                            found = await asyncio.wait_for(
                                client.post(
                                    SEARCH,
                                    headers=headers[1],
                                    json={
                                        "game_name": "Clockwork Orchard",
                                        "language": "en",
                                    },
                                ),
                                6,
                            )
                            assert found.status_code == 200, found.text
                            assert all(
                                item["status"] == "completed"
                                for item in found.json()["data"]["matches"][
                                    "provider_statuses"
                                ]
                            )
                            assert not preparing.done()
                            timings.append(
                                {
                                    "kind": "search_during_preparation",
                                    "start": tick,
                                    "finish": time.monotonic(),
                                }
                            )
                        finally:
                            fixtures.preparation_release.set()
                            response = await preparing
                            fixtures.pause_preparation = False
                    else:
                        response = await client.post(
                            PREPARE, headers=headers[index], json=body
                        )
                    assert response.status_code == 200, response.text
                    assert not response.json()["data"]["binding_exclusions"], (
                        response.text
                    )
                    selected.append(response.json()["data"]["selection"])

                fixtures.enabled = True
                identities = [uuid4(), uuid4()]
                owned_headers = [
                    dict(headers[index], **{"Idempotency-Key": str(identity)})
                    for index, identity in enumerate(identities)
                ]
                bodies = [
                    {"selection": selection, "report_language": "zh-CN"}
                    for selection in selected
                ]
                pending = [
                    asyncio.create_task(client.post(GENERATE, headers=h, json=b))
                    for h, b in zip(owned_headers, bodies, strict=True)
                ]
                try:
                    await asyncio.wait_for(fixtures.started.wait(), timeout=20)
                    read_task = asyncio.create_task(
                        saved_reads.during(client, headers[0], headers[1])
                    )
                    # Independent search should complete while Steam is still slow.
                    for arrival in range(3):
                        tick = time.monotonic()
                        found = await client.post(
                            SEARCH,
                            headers=headers[2],
                            json={"game_name": "Clockwork Orchard", "language": "en"},
                        )
                        elapsed = time.monotonic() - tick
                        assert found.status_code == 200, found.text
                        statuses = found.json()["data"]["matches"]["provider_statuses"]
                        assert all(row["status"] == "completed" for row in statuses), (
                            statuses
                        )
                        assert elapsed < 10, ("interactive search", elapsed)
                        timings.append(
                            {
                                "kind": "search",
                                "arrival": arrival,
                                "start": tick,
                                "finish": time.monotonic(),
                            }
                        )
                    tick = time.monotonic()
                    prepared = await client.post(PREPARE, headers=headers[2], json=body)
                    assert prepared.status_code == 200, prepared.text
                    assert not prepared.json()["data"]["binding_exclusions"], (
                        prepared.text
                    )
                    assert time.monotonic() - tick < 40
                    timings.append(
                        {"kind": "prepare", "start": tick, "finish": time.monotonic()}
                    )
                    replies = await asyncio.wait_for(
                        asyncio.gather(*pending), timeout=90
                    )
                    await read_task
                    assert [r.status_code for r in replies] == [200, 200], [
                        (r.status_code, r.text[:500]) for r in replies
                    ]
                finally:
                    if "read_task" in locals():
                        await asyncio.gather(read_task, return_exceptions=True)
                    for task in pending:
                        if not task.done():
                            task.cancel()
                    await asyncio.gather(*pending, return_exceptions=True)
                reports = []
                for index, identity in enumerate(identities):
                    attempt = state(identity)
                    assert attempt.successful_report and attempt.original is not None
                    assert len(attempt.stages) == 5
                    assert all(stage.state == "settled" for stage in attempt.stages)
                    report = attempt.original.report_id
                    path = "/api/v1/reports/" + report
                    frozen = (len(observations), len(fixtures.events), counters())
                    saved = await client.get(
                        path + "/artifacts/json", headers=headers[index]
                    )
                    assert saved.status_code == 200, saved.text
                    original = JointReportExport.model_validate_json(saved.content)
                    assert {
                        row.stream
                        for row in original.outcomes
                        if row.disposition == "acquired"
                    } == set(STREAMS)
                    strategy = await client.get(
                        path + "/strategy", headers=headers[index]
                    )
                    assert strategy.status_code == 200, strategy.text
                    assert strategy.json()["data"]["state"] == "completed"
                    replay = await client.post(
                        GENERATE, headers=owned_headers[index], json=bodies[index]
                    )
                    assert replay.status_code == 200, replay.text
                    assert replay.json()["data"]["state"] == "completed"
                    denied = await client.get(
                        path + "/artifacts/json", headers=headers[2]
                    )
                    assert denied.status_code == 404
                    assert frozen == (
                        len(observations),
                        len(fixtures.events),
                        counters(),
                    )
                    reports.append(
                        {
                            "report_id": report,
                            "sha256": hashlib.sha256(saved.content).hexdigest(),
                        }
                    )
                if browser_port:
                    from tools.verification.source_browser_bridge import serve

                    frozen = (len(observations), len(fixtures.events), counters())
                    await serve(
                        client,
                        headers[0],
                        [
                            reports[0]["report_id"],
                            saved_reads.original.report.report_id,
                        ],
                        output,
                        browser_port,
                    )
                    assert frozen == (
                        len(observations),
                        len(fixtures.events),
                        counters(),
                    ), "Browser reads must not dispatch new research."
                return reports

    try:
        with (
            mock_source_sockets(fixtures),
            observe(read_costs) if profile_reads else nullcontext(),
            observe_database_waits(admin, database_waits)
            if profile_reads
            else nullcontext(),
        ):
            reports = asyncio.run(run())
    finally:
        (output / "process-pauses.json").write_text(
            json.dumps(process_pauses, indent=2) + "\n", encoding="utf-8"
        )
        (output / "database-waits.json").write_text(
            json.dumps(database_waits, indent=2, default=str) + "\n", encoding="utf-8"
        )
        (output / "read-component-timings.json").write_text(
            json.dumps(read_costs, indent=2) + "\n", encoding="utf-8"
        )
        (output / "request-timings.json").write_text(
            json.dumps(diagnostics, indent=2) + "\n", encoding="utf-8"
        )
        (output / "source-wire-events.json").write_text(
            json.dumps(fixtures.events, indent=2) + "\n", encoding="utf-8"
        )
        (output / "interactive-timings.json").write_text(
            json.dumps(timings, indent=2) + "\n", encoding="utf-8"
        )
    assert all(client.closed for client in clients)
    assert len(observations) == 10 and counters() == (0, 0, 0)
    with admin.connect() as c:
        rows = [
            dict(row)
            for row in c.execute(
                text(
                    "SELECT owner_user_id,purpose,provider,step,state,"
                    "extract(epoch FROM (granted_at-arrived_at)) AS wait_seconds,"
                    "extract(epoch FROM (finished_at-granted_at)) AS run_seconds,"
                    "arrived_at,granted_at,finished_at FROM gmi.source_turns "
                    "ORDER BY arrived_at"
                )
            ).mappings()
        ]
    assert rows and all(row["state"] == "finished" for row in rows)
    assert {str(row["owner_user_id"]) for row in rows} == {str(o) for o in owners}
    slow = [
        event for event in fixtures.events if event["turn"] == str(fixtures.slow_turn)
    ]
    assert len(slow) == 4 and slow[-1]["finish"] - slow[0]["start"] > 10
    first_search = next(timing for timing in timings if timing["kind"] == "search")
    assert first_search["finish"] < slow[-1]["finish"]
    result = {
        "scope": "native SC23/protected ASGI/synthetic source delay and model outputs",
        "reports": reports,
        "timings": timings,
        "turns": rows,
        "peak_simultaneous_wire_requests": fixtures.peak,
        "source_delay_seconds_per_response": 3.2,
        "six_streams_each_report": True,
        "five_stages_each_report": True,
        "read_replay_no_new_dispatch": True,
        "search_during_other_owner_preparation": True,
        "saved_body_evidence_artwork_pdf_during_source_wait": True,
        "zero_local_occupancy": True,
        "real_provider_calls": 0,
        "production_sql": 0,
        "resource_cap": False,
        "profile_reads": profile_reads,
        "browser_acceptance": False,
    }
    (output / "interactive.json").write_text(
        json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8"
    )
    print(json.dumps(result, default=str), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--child", action="store_true")
    parser.add_argument("--browser-port", type=int, default=0)
    parser.add_argument("--profile-reads", action="store_true")
    args = parser.parse_args()
    if not args.child:
        result = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                "-m",
                "tools.verification.source_interactive_pg",
                "--container",
                args.container,
                "--output",
                str(args.output),
                "--browser-port",
                str(args.browser_port),
                "--child",
                *(["--profile-reads"] if args.profile_reads else []),
            ],
            cwd=BACKEND,
            env=build_offline_child_environment(BACKEND),
            # Interactive browser hold is separately bounded to 15 minutes.
            timeout=1200 if args.browser_port else 240,
        )
        raise SystemExit(result.returncode)
    assert_canonical_offline_child_environment(os.environ, BACKEND)
    assert not args.output.exists()
    with (
        installed_offline_cli_guards(),
        database(args.container, owner_seeds=(931, 932, 933)) as resources,
    ):
        verify(
            resources,
            args.output,
            browser_port=args.browser_port,
            profile_reads=args.profile_reads,
        )


if __name__ == "__main__":
    main()
