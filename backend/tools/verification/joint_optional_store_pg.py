"""SC44 age-gated Store: normal durable generation and protected saved readback."""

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
from sqlalchemy.orm import Session

from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.research_reports.controlled_research import (
    calibrated_cost_policy,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.storage.postgresql.administration_freshness_catalog import (
    CONTRACT,
    REVISION,
    admit_freshness_catalog,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.daily_product_pipeline_setup import (
    configure_local_cost,
    mock_source_sockets,
)
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    attest_offline_cli_guards,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.opencritic_pg_flow import GENERATE
from tools.verification.private_research_http import diagnostic_lifespan
from tools.verification.product_queue_pipeline import prepare_queue
from tools.verification.r6_browser_contract import ORIGIN
from tools.verification.r6_browser_database import database
from tools.verification.research_trial_http import PREPARE, SEARCH


def verify(resources, output):
    admin, runtime, url, roles, *_, owners = resources
    app, headers, fixtures, observations, clients, control, configure, counts = (
        prepare_queue(resources, output / "foundation", news_product=True)
    )

    def cost(enabled):
        with Session(runtime.operator_engine) as session:
            configure_local_cost(
                session,
                calibrated_cost_policy(),
                limit=10_000_000_000,
                concurrent=2,
                enabled=enabled,
            )
            session.commit()

    # Adopt the actual current predecessor through its normal quiescent gates.
    control.update(revision=3, accepting=False, claiming=False)
    configure()
    cost(False)
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        with migration.connect() as connection:
            pg._run_alembic(connection, "upgrade", REVISION)
            admit_freshness_catalog(connection)
    finally:
        migration.dispose()
    cost(True)
    control.update(revision=4, accepting=True)
    configure()
    fixtures.store.case = "age"
    receipt = {}

    async def run():
        async with diagnostic_lifespan(app):
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app), base_url=ORIGIN
            ) as client:
                for owner_headers in headers:
                    response = await client.get(
                        "/api/v1/session", headers=owner_headers
                    )
                    assert response.status_code == 200
                    owner_headers["X-GMI-CSRF"] = response.json()["data"]["csrf_token"]
                # Only fictional bootstrap reports, through the owner deletion API.
                with admin.connect() as connection:
                    seeded = tuple(
                        connection.scalars(
                            text(
                                "SELECT report_id FROM gmi.automatic_reports "
                                "WHERE owner_user_id=:o AND lifecycle_state='active'"
                            ),
                            dict(o=owners[1]),
                        )
                    )
                for report in seeded:
                    deleted = await client.request(
                        "DELETE",
                        "/api/v1/reports/" + report,
                        headers=headers[1],
                        json={},
                    )
                    assert deleted.status_code == 200
                found = await client.post(
                    SEARCH,
                    headers=headers[1],
                    json=dict(game_name="Clockwork Orchard", language="en"),
                )
                assert found.status_code == 200
                prepared = await client.post(
                    PREPARE,
                    headers=headers[1],
                    json=dict(
                        igdb_id=1950, selected_title="Clockwork Orchard", language="en"
                    ),
                )
                assert prepared.status_code == 200
                body = dict(
                    selection=prepared.json()["data"]["selection"],
                    report_language="en",
                )
                # No manual decision, extension pairing or supplement is supplied.
                identity = uuid4()
                owned = dict(headers[1], **{"Idempotency-Key": str(identity)})
                path = "/api/v1/research-products/" + str(identity)
                before = counts()
                accepted = await client.post(GENERATE, headers=owned, json=body)
                assert accepted.status_code == 202, accepted.json().get("errors")
                assert accepted.json()["data"]["state"] == "queued"
                assert counts() == before
                replay = await client.post(GENERATE, headers=owned, json=body)
                assert replay.status_code == 202
                assert replay.json()["data"] == accepted.json()["data"]
                assert counts() == before
                foreign = await client.get(path, headers=headers[0])
                assert foreign.status_code == 404

            # The original request/client is gone before worker processing begins.
            control.update(revision=5, claiming=True)
            configure()
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app), base_url=ORIGIN
            ) as reopened:
                seen = []
                async with asyncio.timeout(60):
                    while True:
                        response = await reopened.get(path, headers=headers[1])
                        assert response.status_code in (200, 202)
                        job = response.json()["data"]
                        seen.append((job["state"], job["phase"]))
                        if response.status_code == 200:
                            break
                        await asyncio.sleep(1)
                assert job["state"] == "completed", (job["state"], seen, observations)
                report = job["report_id"]
                with admin.connect() as connection:
                    assert (
                        connection.scalar(
                            text("SELECT gmi.security_contract_version()")
                        )
                        == CONTRACT
                    )
                    raw = connection.scalar(
                        text(
                            "SELECT state FROM gmi.daily_product_attempts "
                            "WHERE owner_user_id=:o AND attempt_id=:a"
                        ),
                        dict(o=owners[1], a=identity),
                    )
                    assert isinstance(raw, dict) and "result" in raw and "stages" in raw
                    attempt = ProductAttempt.model_validate_json(json.dumps(raw))
                    terminal = connection.execute(
                        text(
                            "SELECT command_content IS NULL,quote_content IS NULL,"
                            "credential_digest IS NULL,reservation_pending,"
                            "worker_id IS NULL FROM gmi.product_jobs "
                            "WHERE owner_user_id=:o AND request_id=:a"
                        ),
                        dict(o=owners[1], a=identity),
                    ).one()
                assert attempt.closed_at is not None and attempt.successful_report
                assert attempt.original is not None
                assert attempt.original.report_id == report and attempt.held_units == 0
                assert all(
                    s.state in {"settled", "native_language"} for s in attempt.stages
                )
                assert tuple(terminal) == (True, True, True, False, True)
                assert counts()[2] == 0 and counts()[3:5] == (
                    before[3] + 1,
                    before[4] + 1,
                )
                detail = await reopened.get(
                    "/api/v1/reports/" + report,
                    headers=headers[1],
                )
                assert detail.status_code == 200
                export = await reopened.get(
                    "/api/v1/reports/" + report + "/artifacts/json",
                    headers=headers[1],
                )
                assert export.status_code == 200
                saved = JointReportExport.model_validate_json(export.content)
                store = next(o for o in saved.outcomes if o.stream == "steam_store")
                assert store.disposition == "missing" and store.reason == "age_gate"
                assert store.authorized_dispatch_count == 1
                assert any(o.disposition == "acquired" for o in saved.outcomes)
                assert all(
                    f.stream != "steam_store" for f in saved.report.structured_facts
                )
                assert fixtures.store.arrivals == 1
                assert saved.descriptor.steam_supplement is None
                hidden = await reopened.get(
                    "/api/v1/reports/" + report,
                    headers=headers[0],
                )
                assert hidden.status_code == 404
                finished = counts()
                replay = await reopened.post(GENERATE, headers=owned, json=body)
                assert replay.status_code == 200 and replay.json()["data"] == job
                assert counts() == finished and fixtures.store.arrivals == 1
                (output / "saved-report.json").write_bytes(export.content)
                (output / "reader.json").write_text(
                    json.dumps(detail.json(), indent=2) + "\n",
                    encoding="utf-8",
                )
                receipt.update(
                    request_id=str(identity),
                    report_id=report,
                    task_state=job["state"],
                    security_contract=CONTRACT,
                    raw_success_field_present="successful_report" in raw,
                    success_from_validated_result=attempt.successful_report,
                    single_product_attempt=True,
                    original_client_disconnected=True,
                    replay_without_dispatch=True,
                    protected_reopen=True,
                    foreign_task_and_report_hidden=True,
                    saved_store_outcome=store.model_dump(mode="json"),
                    store_requests=fixtures.store.arrivals,
                    spent_units=counts()[0],
                    held_units=counts()[1],
                    active_executions=counts()[2],
                    model_stages=observations,
                    live_provider_calls=0,
                    production_sql=0,
                    browser_acceptance=False,
                    pdf_acceptance=False,
                )

    with mock_source_sockets(fixtures):
        asyncio.run(run())
    assert all(client.closed for client in clients)
    (output / "result.json").write_text(
        json.dumps(receipt, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(receipt), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--child", action="store_true")
    args = parser.parse_args()
    backend = Path(__file__).resolve().parents[2]
    if not args.child:
        result = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                "-m",
                "tools.verification.joint_optional_store_pg",
                "--container",
                args.container,
                "--output",
                str(args.output),
                "--child",
            ],
            cwd=backend,
            env=build_offline_child_environment(backend),
            timeout=300,
        )
        raise SystemExit(result.returncode)
    assert_canonical_offline_child_environment(os.environ, backend)
    args.output.mkdir(exist_ok=False)
    with (
        installed_offline_cli_guards(),
        database(args.container, owner_seeds=(931, 932, 933)) as resources,
    ):
        attest_offline_cli_guards()
        verify(resources, args.output)


if __name__ == "__main__":
    main()
