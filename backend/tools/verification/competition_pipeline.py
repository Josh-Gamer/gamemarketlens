"""Protected SC32 new-report pipeline, saved B reader and PDF; no live IO.

Run only on a fresh labelled task PostgreSQL container. Source/model transports
are fictional; the actual application, admission, queues and persistence run.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import io
import json
import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import httpx
from pypdf import PdfReader
from sqlalchemy import text

from game_market_intel.authentication.research_session_policy import V3
from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.research_reports.joint_report import JointReportExport
from tools.verification.competition_pipeline_fixture import Sources, activate, install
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
from tools.verification.research_trial_http import PREPARE

BACKEND = Path(__file__).resolve().parents[2]


def verify(resources, output):
    install(resources, output)
    admin, _, *_, owners = resources
    sources = Sources()
    app, headers, fixtures, observations, clients, faults = prepare(
        resources, source_fixture=sources, session_policy=V3
    )

    def attempt(identity):
        with admin.connect() as connection:
            raw = connection.scalar(
                text(
                    "SELECT state FROM gmi.daily_product_attempts WHERE attempt_id=:a"
                ),
                dict(a=identity),
            )
        return ProductAttempt.model_validate_json(json.dumps(raw))

    def counters():
        with admin.connect() as connection:
            values = tuple(
                connection.execute(
                    text(
                        "SELECT spent_units,held_units,active_count,"
                        "(SELECT count(*) FROM gmi.daily_product_events),"
                        "(SELECT count(*) FROM gmi.model_queue WHERE state='waiting') "
                        "FROM gmi.research_cost_control"
                    )
                ).one()
            )
        return (
            values,
            len(observations),
            len(fixtures.requests),
            len(sources.history_requests),
        )

    async def run():
        async with diagnostic_lifespan(app):
            with admin.connect() as connection:
                assert (
                    connection.scalar(text("SELECT gmi.security_contract_version()"))
                    == "gml-security-v32-competition-product"
                )
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app), base_url=ORIGIN
            ) as client:
                for item in headers:
                    session = await client.get("/api/v1/session", headers=item)
                    assert session.status_code == 200, session.text
                    item["X-GMI-CSRF"] = session.json()["data"]["csrf_token"]
                prepared = await client.post(
                    PREPARE,
                    headers=headers[0],
                    json=dict(
                        igdb_id=1950, selected_title="Clockwork Orchard", language="en"
                    ),
                )
                assert prepared.status_code == 200, prepared.text
                selection = prepared.json()["data"]["selection"]
                plan = activate(resources, selection, sources)
                results = []
                for failure in (False, True):
                    faults[0] = "correspondence" if failure else ""
                    identity = uuid4()
                    owned = dict(headers[0], **{"Idempotency-Key": str(identity)})
                    body = dict(selection=selection, report_language="zh-CN")
                    before_calls = len(observations)
                    response = await client.post(GENERATE, headers=owned, json=body)
                    assert response.status_code == (503 if failure else 200), (
                        response.text
                    )
                    assert observations[before_calls:] == STAGES, observations
                    current = attempt(identity)
                    assert (
                        current.original is not None and current.closed_at is not None
                    )
                    assert current.successful_report is (not failure)
                    assert current.held_units == 0
                    assert all(row.state == "settled" for row in current.stages)
                    report = current.original.report_id
                    path = "/api/v1/reports/" + report
                    with admin.connect() as connection:
                        collection = connection.execute(
                            text(
                                "SELECT state,collection_receipts,translation_required,"
                                "plan,product_attempt_id "
                                "FROM gmi.competition_collection_runs "
                                "WHERE owner_user_id=:o AND report_id=:r"
                            ),
                            dict(o=owners[0], r=report),
                        ).one()
                    assert collection.state == "collected"
                    assert (
                        collection.translation_required
                        and collection.product_attempt_id == identity
                    )
                    assert collection.plan == plan.model_dump(mode="json")
                    assert len(collection.collection_receipts) == 1
                    assert collection.collection_receipts[0]["state"] == "settled"
                    assert len(sources.history_requests) == len(results) + 1
                    before_read = counters()
                    original = await client.get(
                        path + "/artifacts/json", headers=headers[0]
                    )
                    assert original.status_code == 200, original.text
                    raw = JointReportExport.model_validate_json(original.content)
                    assert raw.report.report_id == report
                    status_path = "/api/v1/research-products/" + str(identity)
                    status = await client.get(status_path, headers=headers[0])
                    assert status.status_code == 200, status.text
                    assert status.json()["data"]["state"] == (
                        "partial" if failure else "completed"
                    )
                    strategy = await client.get(path + "/strategy", headers=headers[0])
                    assert strategy.status_code == 200, strategy.text
                    value = strategy.json()["data"]
                    assert value["state"] == "completed"
                    analysis = value["analysis"]
                    assert analysis["version"] == "strategy-reader-v2"
                    assert (
                        value["original_sha256"]
                        == hashlib.sha256(original.content).hexdigest()
                    )
                    assert len(analysis["history_figures"]) == 1
                    figure = analysis["history_figures"][0]
                    assert len(figure["points"]) == 3
                    assert [point["value"] for point in figure["points"]] == [
                        "100",
                        None,
                        "0",
                    ]
                    language = await client.get(
                        path + "/translation?language=zh-CN", headers=headers[0]
                    )
                    assert language.status_code == 200, language.text
                    assert language.json()["data"]["state"] == (
                        "failed_after_settlement" if failure else "completed"
                    )
                    replay = await client.post(GENERATE, headers=owned, json=body)
                    assert replay.status_code == 200, replay.text
                    assert replay.json()["data"] == status.json()["data"]
                    for suffix in ("", "/strategy", "/artifacts/json"):
                        denied = await client.get(path + suffix, headers=headers[1])
                        assert denied.status_code == 404, denied.text
                    denied = await client.get(status_path, headers=headers[1])
                    assert denied.status_code == 404, denied.text
                    pdf_result = None
                    if not failure:
                        selected = dict(
                            headers[0],
                            **{"X-GML-Strategy-SHA256": analysis["analysis_sha256"]},
                        )
                        pdf = await client.post(
                            path + "/pdf?language=zh-CN", headers=selected, json={}
                        )
                        assert pdf.status_code == 200, (
                            pdf.text[:200] if pdf.status_code != 200 else ""
                        )
                        assert (
                            pdf.headers["x-gml-strategy-sha256"]
                            == analysis["analysis_sha256"]
                        )
                        assert pdf.headers["cache-control"] == "no-store"
                        document = PdfReader(io.BytesIO(pdf.content))
                        extracted = "".join(
                            page.extract_text() for page in document.pages
                        )
                        assert analysis["analysis_sha256"] in "".join(extracted.split())
                        assert (
                            sum(len(page.get("/Annots", [])) for page in document.pages)
                            > 0
                        )
                        (output / "new-report-B-zh-CN.pdf").write_bytes(pdf.content)
                        pdf_result = dict(
                            bytes=len(pdf.content),
                            pages=len(document.pages),
                            sha256=hashlib.sha256(pdf.content).hexdigest(),
                        )
                        denied = await client.post(
                            path + "/pdf?language=zh-CN", headers=headers[1], json={}
                        )
                        assert denied.status_code == 404
                    unchanged = await client.get(
                        path + "/artifacts/json", headers=headers[0]
                    )
                    assert unchanged.content == original.content
                    assert counters() == before_read
                    assert counters()[0][1:3] == (0, 0) and counters()[0][4] == 0
                    results.append(
                        dict(
                            request_id=str(identity),
                            state=status.json()["data"]["state"],
                            report_id=report,
                            model_stages=observations[before_calls:],
                            spent_units=current.spent_units,
                            history_calls=1,
                            saved_reader_version=analysis["version"],
                            history_rows=3,
                            read_replay_pdf_no_dispatch=True,
                            cross_owner_denied=True,
                            pdf=pdf_result,
                        )
                    )
                return results

    # History uses AsyncClient\'s default transport constructor. Its private
    # alias is distinct from the explicit public constructor intercepted by the
    # shared fixture. Both remain behind canonical outbound socket guards.
    with (
        mock_source_sockets(fixtures),
        patch(
            "httpx._client.AsyncHTTPTransport",
            side_effect=lambda **_kwargs: sources.transport("itad"),
        ),
    ):
        results = asyncio.run(run())
    assert all(client.closed for client in clients)
    result = dict(
        scope="fresh SC32 PostgreSQL + protected ASGI + synthetic source/model IO",
        cases=results,
        live_provider_calls=0,
        production_sql=0,
        browser_acceptance=False,
        model_quality_evaluation=False,
    )
    (output / "competition-pipeline.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--child", action="store_true")
    args = parser.parse_args()
    if not args.child:
        result = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                "-m",
                "tools.verification.competition_pipeline",
                "--container",
                args.container,
                "--output",
                str(args.output),
                "--child",
            ],
            cwd=BACKEND,
            env=build_offline_child_environment(BACKEND),
            timeout=240,
        )
        raise SystemExit(result.returncode)
    assert_canonical_offline_child_environment(os.environ, BACKEND)
    assert not args.output.exists()
    with installed_offline_cli_guards(), database(args.container) as resources:
        attest_offline_cli_guards()
        verify(resources, args.output)


if __name__ == "__main__":
    main()
