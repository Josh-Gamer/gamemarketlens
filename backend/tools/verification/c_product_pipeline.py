"""SC43 normal C requests through real protected HTTP, worker and isolated SQL."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import subprocess
import sys
import traceback
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import httpx
from sqlalchemy import text

from game_market_intel.api.bff_product_job_operation import BffProductJobOperation
from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.research_reports.saved_news import SavedNewsOutcome
from tools.verification.c_product_pipeline_fixture import (
    NewsSources,
    NewsWire,
    activate_news,
)
from tools.verification.daily_product_pipeline_setup import mock_source_sockets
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

BACKEND = Path(__file__).resolve().parents[2]


def verify(resources, output, cases):
    admin, _runtime, *_rest, owners = resources
    with (
        patch("tools.verification.product_queue_pipeline.Sources", NewsSources),
        patch("tools.verification.daily_product_pipeline_setup.ProductWire", NewsWire),
    ):
        app, headers, fixtures, observations, clients, control, configure, counts = (
            prepare_queue(resources, output, news_product=True)
        )
    activate_news(resources)
    results = []
    original_operation = BffProductJobOperation.__call__

    async def diagnostic_operation(self, claim, product, cancelled):
        try:
            return await original_operation(self, claim, product, cancelled)
        except BaseException as error:
            print(
                json.dumps(
                    dict(
                        worker_error=type(error).__name__,
                        frames=[
                            (Path(f.filename).name, f.lineno, f.name)
                            for f in traceback.extract_tb(error.__traceback__)
                        ],
                    )
                ),
                flush=True,
            )
            raise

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
                for index, owner in enumerate(owners):
                    with admin.connect() as c:
                        reports = tuple(
                            c.scalars(
                                text(
                                    "SELECT report_id FROM gmi.automatic_reports "
                                    "WHERE owner_user_id=:o "
                                    "AND lifecycle_state='active'"
                                ),
                                dict(o=owner),
                            )
                        )
                    for report in reports:
                        deleted = await client.request(
                            "DELETE",
                            "/api/v1/reports/" + report,
                            headers=headers[index],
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
                    selection=prepared.json()["data"]["selection"], report_language="en"
                )

            for mode in cases:
                fixtures.mode = NewsWire.mode = mode
                identity = uuid4()
                owned = dict(headers[1], **{"Idempotency-Key": str(identity)})
                path = "/api/v1/research-products/" + str(identity)
                control.update(revision=control["revision"] + 1, claiming=False)
                configure()
                before, stage_start = counts(), len(observations)
                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(app), base_url=ORIGIN
                ) as submitter:
                    accepted = await submitter.post(GENERATE, headers=owned, json=body)
                    assert accepted.status_code == 202, accepted.json().get("errors")
                    assert accepted.json()["data"]["state"] == "queued"
                    assert counts() == before
                    replay = await submitter.post(GENERATE, headers=owned, json=body)
                    assert replay.json()["data"] == accepted.json()["data"]
                control.update(revision=control["revision"] + 1, claiming=True)
                configure()
                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(app), base_url=ORIGIN
                ) as reader:
                    seen = []
                    async with asyncio.timeout(75):
                        while True:
                            response = await reader.get(path, headers=headers[1])
                            assert response.status_code in (200, 202)
                            job = response.json()["data"]
                            seen.append((job["state"], job["phase"]))
                            if response.status_code == 200:
                                break
                            await asyncio.sleep(0.5)
                    with admin.connect() as c:
                        raw = c.scalar(
                            text(
                                "SELECT state FROM gmi.daily_product_attempts "
                                "WHERE owner_user_id=:o AND attempt_id=:a"
                            ),
                            dict(o=owners[1], a=identity),
                        )
                        attempt = ProductAttempt.model_validate_json(json.dumps(raw))
                        saved = c.scalar(
                            text(
                                "SELECT content FROM gmi.saved_news_outcomes "
                                "WHERE owner_user_id=:o AND attempt_id=:a"
                            ),
                            dict(o=owners[1], a=identity),
                        )
                        terminal = c.execute(
                            text(
                                "SELECT command_content IS NULL,quote_content IS NULL,"
                                "credential_digest IS NULL,reservation_pending,"
                                "worker_id IS NULL FROM gmi.product_jobs "
                                "WHERE owner_user_id=:o AND request_id=:a"
                            ),
                            dict(o=owners[1], a=identity),
                        ).one()
                    stages = observations[stage_start:]
                    receipt = dict(
                        mode=mode,
                        task=job,
                        phases=seen,
                        stages=stages,
                        successful_report=attempt.successful_report,
                        closed=attempt.closed_at is not None,
                        held_units=attempt.held_units,
                        spent_units=attempt.spent_units,
                        saved_news=saved is not None,
                        terminal=list(terminal),
                        source_calls=[
                            app
                            for outcome, app in fixtures.news_calls
                            if outcome == mode
                        ],
                    )
                    (output / (mode + ".json")).write_text(
                        json.dumps(receipt, indent=2) + "\n", encoding="utf-8"
                    )
                    partial_result = mode in {"model-invalid", "strategy-invalid"}
                    assert job["state"] == (
                        "partial" if partial_result else "completed"
                    ), receipt
                    assert attempt.closed_at is not None and attempt.held_units == 0
                    assert attempt.successful_report == (not partial_result)
                    assert attempt.original is not None
                    assert job["report_id"] == attempt.original.report_id
                    assert tuple(terminal) == (True, True, True, False, True)
                    assert counts()[2] == 0 and counts()[3:5] == (
                        before[3] + 1,
                        before[4] + 1,
                    )
                    assert receipt["source_calls"] == [
                        fixtures.itad.app_id,
                        fixtures.itad.app_id + 1,
                    ]
                    assert stages.count("NewsEventDraft") == (mode != "all-failed")
                    assert stages.count("NewsEventReview") == (
                        mode in {"timeout", "first-timeout", "strategy-invalid"}
                    )
                    if mode == "model-invalid":
                        assert saved is None
                    else:
                        assert saved is not None
                        outcome = SavedNewsOutcome.model_validate_json(bytes(saved))
                        assert outcome.original == attempt.original
                        assert len(outcome.collection) == 2
                        if mode in {"timeout", "first-timeout"}:
                            blocked_index = 0 if mode == "first-timeout" else 1
                            blocked_app = fixtures.itad.app_id + blocked_index
                            assert fixtures.timed_out.count(blocked_app) == 1
                            assert outcome.outcome.kind == "reviewed"
                            assert len(outcome.outcome.artifact.records) == 1
                            failed = outcome.collection[blocked_index].outcome
                            assert failed is not None
                            assert failed.kind == "transport_failure"
                            assert failed.reason == "news_timeout"
                            survivor = outcome.collection[1 - blocked_index]
                            assert survivor.outcome is not None
                            assert survivor.outcome.kind == "projection"
                            record = outcome.outcome.artifact.records[0]
                            assert record.request.steam_app_id == (
                                fixtures.itad.app_id + 1 - blocked_index
                            )
                        elif mode == "all-failed":
                            assert outcome.outcome.kind == "no_evidence"
                            assert attempt.news_absence is not None
                        else:
                            assert mode == "strategy-invalid"
                            assert outcome.outcome.kind == "reviewed"
                            assert len(outcome.outcome.artifact.records) == 2
                    report = "/api/v1/reports/" + job["report_id"]
                    own = await reader.get(report, headers=headers[1])
                    assert own.status_code == 200
                    news_read = await reader.get(report + "/news", headers=headers[1])
                    assert news_read.status_code == 200, news_read.json()
                    assert news_read.headers["cache-control"] == "no-store"
                    projection = news_read.json()["data"]["news"]
                    assert (projection is None) == (mode == "model-invalid")
                    if projection is not None:
                        assert projection["saved_sha256"] == outcome.sha256
                        assert bool(projection["events"]) == (mode != "all-failed")
                    if mode == "strategy-invalid":
                        strategy = await reader.get(
                            report + "/strategy", headers=headers[1]
                        )
                        assert strategy.status_code == 200
                        assert strategy.json()["data"]["analysis"] is None
                    assert (
                        await reader.get(report + "/news", headers=headers[0])
                    ).status_code == 404
                    (output / (mode + "-news-read.json")).write_text(
                        json.dumps(news_read.json(), indent=2) + "\n", encoding="utf-8"
                    )
                    assert (
                        await reader.get(report, headers=headers[0])
                    ).status_code == 404
                    assert (
                        await reader.get(path, headers=headers[0])
                    ).status_code == 404
                    final_counts = counts()
                    replay = await reader.post(GENERATE, headers=owned, json=body)
                    # Admission replays the immutable public job; GET additionally
                    # reads the saved attempt to explain a partial outcome.
                    replayed = replay.json()["data"]
                    (output / (mode + "-replay.json")).write_text(
                        json.dumps(
                            dict(status=replay.status_code, replay=replayed, get=job),
                            indent=2,
                        )
                        + "\n",
                        encoding="utf-8",
                    )
                    public_job = {
                        key: value
                        for key, value in job.items()
                        if key != "reading_outcome"
                    }
                    assert replay.status_code == 200 and replayed == public_job
                    reread = await reader.get(path, headers=headers[1])
                    assert reread.status_code == 200 and reread.json()["data"] == job
                    assert counts() == final_counts
                    results.append(receipt)

    with (
        mock_source_sockets(fixtures),
        patch("tools.verification.daily_product_pipeline_setup.ProductWire", NewsWire),
        patch.object(BffProductJobOperation, "__call__", diagnostic_operation),
    ):
        asyncio.run(run())
    assert all(client.closed for client in clients)
    final = dict(
        cases=results,
        production_sql=0,
        live_calls=0,
        os_restart_verified=False,
        browser_pdf_verified=False,
    )
    (output / "result.json").write_text(
        json.dumps(final, indent=2) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(dict(passed=[r["mode"] for r in results], live_calls=0)), flush=True
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--child", action="store_true")
    parser.add_argument(
        "--case",
        action="append",
        choices=(
            "timeout",
            "first-timeout",
            "all-failed",
            "model-invalid",
            "strategy-invalid",
        ),
    )
    args = parser.parse_args()
    cases = args.case or [
        "timeout",
        "first-timeout",
        "all-failed",
        "model-invalid",
        "strategy-invalid",
    ]
    assert len(cases) == len(set(cases))
    if not args.child:
        result = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                "-m",
                "tools.verification.c_product_pipeline",
                "--container",
                args.container,
                "--output",
                str(args.output),
                "--child",
                *[value for case in cases for value in ("--case", case)],
            ],
            cwd=BACKEND,
            env=build_offline_child_environment(BACKEND),
            timeout=300,
        )
        raise SystemExit(result.returncode)
    assert_canonical_offline_child_environment(os.environ, BACKEND)
    assert not args.output.exists()
    with (
        installed_offline_cli_guards(),
        database(args.container, owner_seeds=(931, 932, 933)) as resources,
    ):
        attest_offline_cli_guards()
        verify(resources, args.output, cases)


if __name__ == "__main__":
    main()
