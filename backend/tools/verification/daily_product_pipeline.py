"""Protected five-stage product, native ledger, partial failure and read-only replay.

Fresh labelled task PostgreSQL only; synthetic source/model wires. This proves
coordination and persistence, not real model quality or production adoption.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

import httpx
from sqlalchemy import text

from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.research_reports.joint_report import JointReportExport
from tools.verification import postgresql_foundation as pg
from tools.verification.automatic_recovery_pg import verify as bootstrap
from tools.verification.daily_product_continuation_cases import verify_continuation
from tools.verification.daily_product_extension_cases import (
    verify_extensions,
)
from tools.verification.daily_product_lock_probe import verify_model_lock_probe
from tools.verification.daily_product_pg import install
from tools.verification.daily_product_pipeline_setup import (
    mock_source_sockets,
    prepare,
)
from tools.verification.daily_product_saved_exports import verify_saved_exports
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.opencritic_pg_flow import GENERATE
from tools.verification.private_research_http import diagnostic_lifespan
from tools.verification.r6_browser_contract import ORIGIN
from tools.verification.r6_browser_database import database
from tools.verification.research_trial_http import PREPARE

BACKEND = Path(__file__).resolve().parents[2]
STAGES = [
    "JointExtractionContent",
    "JointSynthesisContent",
    "StrategySynthesisContent",
    "StrategyReviewContent",
    "JointTranslationContent",
]


def verify(resources, output, *, queue_budget=False, source_schedule=False):
    bootstrap(resources, output / "predecessor", catalog_only=True)
    admin, _, url, roles, *_ = resources
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        with migration.connect() as connection:
            install(connection)
        if queue_budget or source_schedule:
            with migration.connect() as connection:
                pg._run_alembic(connection, "upgrade", "r4qw0053")
        if source_schedule:
            with migration.connect() as connection:
                pg._run_alembic(connection, "upgrade", "r6ss0054")
    finally:
        migration.dispose()
    app, headers, fixtures, observations, clients, faults = prepare(resources)
    probe = verify_model_lock_probe(admin)

    def state(identity):
        with admin.connect() as connection:
            value = connection.scalar(
                text(
                    "SELECT state FROM gmi.daily_product_attempts WHERE attempt_id=:a"
                ),
                dict(a=identity),
            )
        return ProductAttempt.model_validate_json(json.dumps(value))

    def counters():
        with admin.connect() as connection:
            return tuple(
                connection.execute(
                    text(
                        "SELECT (SELECT spent_units FROM gmi.research_cost_control),"
                        "(SELECT held_units FROM gmi.research_cost_control),"
                        "(SELECT active_count FROM gmi.research_cost_control),"
                        "(SELECT count(*) FROM gmi.daily_product_events),"
                        "(SELECT count(*) FROM gmi.model_queue WHERE state='waiting')"
                    )
                ).one()
            )

    async def run():
        async with diagnostic_lifespan(app):
            if source_schedule:
                with admin.connect() as connection:
                    assert (
                        connection.scalar(
                            text("SELECT gmi.security_contract_version()")
                        )
                        == "gml-security-v23-source-schedule"
                    )
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app), base_url=ORIGIN
            ) as client:
                for item in headers:
                    auth = await client.get("/api/v1/session", headers=item)
                    assert auth.status_code == 200, auth.text
                    item["X-GMI-CSRF"] = auth.json()["data"]["csrf_token"]
                prepared = await client.post(
                    PREPARE,
                    headers=headers[0],
                    json={
                        "igdb_id": 1950,
                        "selected_title": "Clockwork Orchard",
                        "language": "en",
                    },
                )
                assert prepared.status_code == 200, prepared.text
                selected = prepared.json()["data"]["selection"]
                body = {"selection": selected, "report_language": "zh-CN"}
                cases = []
                for failure in (False, True):
                    faults[0] = "correspondence" if failure else ""
                    identity = uuid4()
                    owned_headers = dict(
                        headers[0], **{"Idempotency-Key": str(identity)}
                    )
                    before_calls = len(observations)
                    generated = await client.post(
                        GENERATE, headers=owned_headers, json=body
                    )
                    expected_status = 503 if failure else 200
                    assert generated.status_code == expected_status, generated.text
                    assert observations[before_calls:] == STAGES, observations
                    attempt = state(identity)
                    assert (
                        attempt.original is not None and attempt.closed_at is not None
                    )
                    assert attempt.successful_report is (not failure)
                    assert all(row.state == "settled" for row in attempt.stages)
                    report_id = attempt.original.report_id
                    path = "/api/v1/reports/" + report_id
                    before = (counters(), len(observations), len(fixtures.requests))
                    status_path = "/api/v1/research-products/" + str(identity)
                    status = await client.get(status_path, headers=headers[0])
                    assert status.status_code == 200, status.text
                    assert status.json()["data"]["state"] == (
                        "partial" if failure else "completed"
                    )
                    original = await client.get(
                        path + "/artifacts/json", headers=headers[0]
                    )
                    assert original.status_code == 200, original.text
                    raw = JointReportExport.model_validate_json(original.content)
                    assert raw.report.report_id == report_id
                    assert raw.descriptor.report_language == "zh-CN"
                    strategy = await client.get(path + "/strategy", headers=headers[0])
                    assert strategy.status_code == 200, strategy.text
                    assert strategy.json()["data"]["state"] == "completed"
                    assert strategy.json()["data"]["analysis"] is not None
                    language = await client.get(
                        path + "/translation?language=zh-CN", headers=headers[0]
                    )
                    assert language.status_code == 200, language.text
                    assert language.json()["data"]["state"] == (
                        "failed_after_settlement" if failure else "completed"
                    )
                    replay = await client.post(
                        GENERATE, headers=owned_headers, json=body
                    )
                    assert replay.status_code == 200, replay.text
                    assert replay.json()["data"] == status.json()["data"]
                    for suffix in ("", "/strategy", "/artifacts/json"):
                        denied = await client.get(path + suffix, headers=headers[1])
                        assert denied.status_code == 404, denied.text
                    denied = await client.get(status_path, headers=headers[1])
                    assert denied.status_code == 404, denied.text
                    assert before == (
                        counters(),
                        len(observations),
                        len(fixtures.requests),
                    )
                    assert counters()[1:3] == (0, 0) and counters()[4] == 0
                    cases.append(
                        {
                            "request_id": str(identity),
                            "result": "partial" if failure else "completed",
                            "actual_synthetic_stages": observations[before_calls:],
                            "settled_units": attempt.spent_units,
                            "saved_original": report_id,
                            "saved_strategy": True,
                            "saved_language": not failure,
                            "readonly_replay_no_dispatch": True,
                            "cross_owner_denied": True,
                        }
                    )
                    (output / ("case-" + str(len(cases)) + ".json")).write_text(
                        json.dumps(cases[-1], indent=2) + "\n", encoding="utf-8"
                    )
                extensions = await verify_extensions(
                    client,
                    headers,
                    cases[0]["saved_original"],
                    state,
                    counters,
                    observations,
                    fixtures,
                    faults,
                    admin,
                )
                continuation = await verify_continuation(
                    client,
                    headers,
                    cases[0]["saved_original"],
                    state,
                    counters,
                    observations,
                    fixtures,
                    faults,
                )
                exports = await verify_saved_exports(
                    client,
                    headers,
                    cases[0]["saved_original"],
                    continuation["saved_child"],
                    counters,
                    observations,
                    fixtures,
                    output,
                )
                return cases, extensions, continuation, exports

    with mock_source_sockets(fixtures):
        cases, extensions, continuation, exports = asyncio.run(run())
    assert all(client.closed for client in clients)
    source_turns = []
    if source_schedule:
        with admin.connect() as connection:
            source_turns = connection.execute(
                text(
                    "SELECT purpose,state,count(*) FROM gmi.source_turns "
                    "GROUP BY purpose,state ORDER BY purpose,state"
                )
            ).all()
        assert source_turns and all(row.state == "finished" for row in source_turns)
        assert {row.purpose for row in source_turns} == {"prepare", "report"}
    result = dict(
        scope="fresh native PostgreSQL + protected ASGI + synthetic source/model IO",
        queue_budget=queue_budget or source_schedule,
        source_schedule=source_schedule,
        source_turns=[list(row) for row in source_turns],
        cases=cases,
        extensions=extensions,
        continuation=continuation,
        model_io_lock_probe=probe,
        protected_pdf_exports=exports,
        accounting_locks_available_during_each_model_call=True,
        production_sql=0,
        real_provider_calls=0,
        browser_acceptance=False,
        model_quality_evaluation=False,
    )
    (output / "product-pipeline.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--child", action="store_true")
    parser.add_argument("--queue-budget", action="store_true")
    parser.add_argument("--source-schedule", action="store_true")
    args = parser.parse_args()
    if not args.child:
        completed = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                "-m",
                "tools.verification.daily_product_pipeline",
                "--container",
                args.container,
                "--output",
                str(args.output),
                "--child",
                *(["--queue-budget"] if args.queue_budget else []),
                *(["--source-schedule"] if args.source_schedule else []),
            ],
            cwd=BACKEND,
            env=build_offline_child_environment(BACKEND),
            timeout=240,
        )
        raise SystemExit(completed.returncode)
    assert_canonical_offline_child_environment(os.environ, BACKEND)
    assert not args.output.exists()
    with (
        installed_offline_cli_guards(),
        database(args.container, owner_seeds=(931, 932, 933)) as resources,
    ):
        verify(
            resources,
            args.output,
            queue_budget=args.queue_budget,
            source_schedule=args.source_schedule,
        )


if __name__ == "__main__":
    main()
