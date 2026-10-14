"""Lost-model-response and fresh-app replay on isolated SC33/34 PostgreSQL."""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import httpx
from sqlalchemy import text

from game_market_intel.authentication.research_session_policy import V3
from game_market_intel.daily_product_usage import ProductAttempt
from tools.verification.automatic_pipeline_fixture import Sources, activate
from tools.verification.automatic_plan_fixture import canonical
from tools.verification.competition_pipeline_fixture import install
from tools.verification.daily_product_pipeline import STAGES
from tools.verification.daily_product_pipeline_setup import mock_source_sockets, prepare
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    attest_offline_cli_guards,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.opencritic_pg_flow import GENERATE
from tools.verification.private_research_http import diagnostic_lifespan
from tools.verification.r6_browser_contract import ORIGIN
from tools.verification.r6_browser_database import database
from tools.verification.research_trial_http import PREPARE, SEARCH

BACKEND = Path(__file__).resolve().parents[2]


def verify(resources, output, *, continuing=False):
    install(resources, output)
    admin, runtime, *_, owners = resources
    factories = []
    app, headers, sources, observations, clients, faults = prepare(
        resources,
        source_fixture=Sources(),
        discovery_wikidata=True,
        session_policy=V3,
        all_accounts=True,
        app_factory_sink=factories,
    )
    policy = activate(resources, continuing=continuing)
    identity = uuid4()

    def state():
        with admin.connect() as connection:
            raw = connection.scalar(
                text(
                    "SELECT state FROM gmi.daily_product_attempts "
                    "WHERE owner_user_id=:o AND attempt_id=:a"
                ),
                dict(o=owners[0], a=identity),
            )
            usage = connection.scalar(
                text(
                    "SELECT usage FROM gmi.daily_product_days "
                    "WHERE owner_user_id=:o AND day="
                    "(clock_timestamp() AT TIME ZONE 'UTC')::date"
                ),
                dict(o=owners[0]),
            )
            plan = connection.scalar(
                text(
                    "SELECT content FROM gmi.automatic_research_plans "
                    "WHERE owner_user_id=:o AND attempt_id=:a"
                ),
                dict(o=owners[0], a=identity),
            )
        current = ProductAttempt.model_validate_json(json.dumps(raw))
        assert current.original is not None and not current.successful_report
        # An unfenced uncertain operation keeps the product lease and future
        # reservations. HTTP failure alone cannot release them or assert zero cost.
        assert current.closed_at is None
        stages = {stage.stage: stage for stage in current.stages}
        assert stages["extraction"].state == stages["synthesis"].state == "settled"
        uncertain = stages["strategic_synthesis"]
        assert uncertain.state == "dispatched" and uncertain.actual_units is None
        assert stages["strategic_review"].state == stages["language"].state == "planned"
        assert (
            current.held_units
            == sum(
                stages[name].reserved_units
                for name in ("strategic_synthesis", "strategic_review", "language")
            )
            > 0
        )
        assert usage["paid_attempts"] == 1 and usage["successful_reports"] == 0
        assert usage["reserved_reports"] == 1
        assert usage["held_units"] == current.held_units
        return current, hashlib.sha256(bytes(plan)).hexdigest()

    def calls():
        return (
            tuple(observations),
            len(sources.requests),
            len(sources.profile_requests),
            len(sources.history_requests),
        )

    async def run():
        async with diagnostic_lifespan(app):
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app), base_url=ORIGIN
            ) as client:
                for item in headers:
                    session = await client.get("/api/v1/session", headers=item)
                    assert session.status_code == 200, session.text
                    item["X-GMI-CSRF"] = session.json()["data"]["csrf_token"]
                # Retire only this new task's seeded fictional reports, as in
                # the normal-flow verifier; production data is never involved.
                with admin.connect() as connection:
                    seeded = tuple(
                        connection.scalars(
                            text(
                                "SELECT report_id FROM gmi.automatic_reports "
                                "WHERE owner_user_id=:o AND lifecycle_state='active'"
                            ),
                            dict(o=owners[0]),
                        )
                    )
                for report in seeded:
                    retired = await client.request(
                        "DELETE",
                        "/api/v1/reports/" + report,
                        headers=headers[0],
                        json={},
                    )
                    assert retired.status_code == 200, retired.text
                assert observations == []
                found = await client.post(
                    SEARCH,
                    headers=headers[0],
                    json=dict(game_name="Clockwork Orchard", language="zh-CN"),
                )
                assert found.status_code == 200, found.text
                prepared = await client.post(
                    PREPARE,
                    headers=headers[0],
                    json=dict(
                        igdb_id=1950,
                        selected_title="Clockwork Orchard",
                        language="zh-CN",
                    ),
                )
                assert prepared.status_code == 200, prepared.text
                body = dict(
                    selection=prepared.json()["data"]["selection"],
                    report_language="zh-CN",
                )
                owned = dict(headers[0], **{"Idempotency-Key": str(identity)})
                faults[0] = "unknown:StrategySynthesisContent"
                response = await client.post(GENERATE, headers=owned, json=body)
                assert response.status_code == 503, response.text
                assert observations == STAGES[:3], observations
                first, plan_sha = state()
                assert first.original is not None
                report = "/api/v1/reports/" + first.original.report_id
                original = await client.get(
                    report + "/artifacts/json", headers=headers[0]
                )
                assert original.status_code == 200, original.text
                original_bytes = original.content
                before = calls()

        # Reconstruct application ownership and database pools. This verifies
        # persisted replay after a clean lifespan shutdown, not OS SIGKILL.
        assert all(client.closed for client in clients)
        with runtime.operator_engine.begin() as connection:
            assert connection.scalar(
                text("SELECT gmi.configure_uniform_research_policy(:p,false)"),
                dict(p=canonical(policy)),
            )
        restarted = factories[0]()
        assert restarted is not app
        async with diagnostic_lifespan(restarted):
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(restarted), base_url=ORIGIN
            ) as client:
                session = await client.get("/api/v1/session", headers=headers[0])
                assert session.status_code == 200, session.text
                owned["X-GMI-CSRF"] = session.json()["data"]["csrf_token"]
                status_path = "/api/v1/research-products/" + str(identity)
                for _ in range(2):
                    status = await client.get(status_path, headers=headers[0])
                    assert status.status_code == 202, status.text
                    assert status.json()["data"]["state"] == "running", status.text
                    replay = await client.post(GENERATE, headers=owned, json=body)
                    assert replay.status_code == 202, replay.text
                    assert replay.json()["data"] == status.json()["data"]
                    reopened = await client.get(
                        report + "/artifacts/json", headers=headers[0]
                    )
                    assert reopened.status_code == 200
                    assert reopened.content == original_bytes
                    for address in (report + "/artifacts/json", status_path):
                        denied = await client.get(address, headers=headers[1])
                        assert denied.status_code == 404, denied.text
                    current, frozen_sha = state()
                    assert current == first and frozen_sha == plan_sha
                    assert calls() == before
                rejected = await client.post(
                    GENERATE,
                    headers=dict(owned, **{"Idempotency-Key": str(uuid4())}),
                    json=body,
                )
                assert rejected.status_code == 503, rejected.text
                assert calls() == before and state() == (first, plan_sha)
        return dict(
            scope=("SC34 continuing policy" if continuing else "SC33 finite policy")
            + " protected HTTP, real task PostgreSQL, synthetic providers",
            simulated_failure="strategy synthesis response lost after invocation",
            model_stages=observations,
            paid_attempts=1,
            successful_reports=0,
            retained_risk_units=first.held_units,
            plan_sha256=plan_sha,
            saved_original_unchanged=True,
            application_reconstruction_no_redispatch=True,
            disabled_policy_replay_preserves_risk=True,
            cross_owner_denied=True,
            live_provider_calls=0,
            production_sql=0,
            os_process_kill_tested=False,
            verified_fee_recovery_tested=False,
            waiting_for_fence=True,
            report_reservation_retained=True,
        )

    with (
        mock_source_sockets(sources),
        patch(
            "httpx._client.AsyncHTTPTransport",
            side_effect=lambda **kwargs: httpx.AsyncHTTPTransport(**kwargs),
        ),
    ):
        result = asyncio.run(run())
    assert all(client.closed for client in clients)
    (output / "automatic-fault-pipeline.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--child", action="store_true")
    parser.add_argument("--continuing", action="store_true")
    args = parser.parse_args()
    if not args.child:
        result = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                "-m",
                "tools.verification.automatic_fault_pipeline",
                "--container",
                args.container,
                "--output",
                str(args.output),
                "--child",
                *(["--continuing"] if args.continuing else []),
            ],
            cwd=BACKEND,
            env=build_offline_child_environment(BACKEND),
            timeout=240,
        )
        raise SystemExit(result.returncode)
    assert_canonical_offline_child_environment(os.environ, BACKEND)
    assert not args.output.exists()
    with (
        installed_offline_cli_guards(),
        database(args.container, owner_seeds=(931, 932, 933)) as resources,
    ):
        attest_offline_cli_guards()
        verify(resources, args.output, continuing=args.continuing)


if __name__ == "__main__":
    main()
