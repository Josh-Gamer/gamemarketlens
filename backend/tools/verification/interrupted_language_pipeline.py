"""Offline normal-flow acceptance for a settled, truncated event review."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import httpx
from sqlalchemy import text

from game_market_intel.daily_product_usage import DailyUsage, ProductAttempt
from game_market_intel.storage.postgresql import historical_search_catalog
from game_market_intel.storage.postgresql.report_stage_recovery_catalog import (
    REVISION,
    admit_catalog,
)
from tools.verification import daily_product_pipeline_setup
from tools.verification import postgresql_foundation as pg
from tools.verification import product_queue_pipeline as queue
from tools.verification.commercial_product_pipeline import (
    GENERATE,
    ORIGIN,
    PREPARE,
    SEARCH,
    diagnostic_lifespan,
    mock_source_sockets,
)
from tools.verification.event_product_accounting_fixture import AccountedEventSources
from tools.verification.event_product_pipeline_fixture import (
    OfficialWikidata,
    activate_events,
)
from tools.verification.event_semantic_pipeline import SemanticWire


class TruncatedReview(SemanticWire):
    def create(self, **request):
        data = super().create(**request)
        name = request["text"]["format"]["name"]
        if name == "NewsSemanticReview":
            return dict(
                data,
                status="incomplete",
                incomplete_details={"reason": "max_output_tokens"},
                output=[],
            )
        if name == "JointTranslationContent":
            units = json.loads(request["input"])["translation_units"]
            translations = [
                {
                    "unit_id": row["unit_id"],
                    "text": row["original"].replace(
                        "IGDB reports the first release date as",
                        "The first release date listed by IGDB is",
                    ),
                }
                for row in units
            ]
            data["output"][0]["content"][0]["text"] = json.dumps(
                {"translations": translations}
            )
        return data


async def _read_after_submission(
    resources, app, headers, calls, control, configure, out, previous_catalog
):
    admin, owner = resources[0], resources[-1][1]
    transport = httpx.ASGITransport(app)
    async with (
        diagnostic_lifespan(app),
        httpx.AsyncClient(transport=transport, base_url=ORIGIN) as browser,
    ):
        own = dict(headers[1])
        session = await browser.get("/api/v1/session", headers=own)
        session.raise_for_status()
        own["X-GMI-CSRF"] = session.json()["data"]["csrf_token"]
        title = "Clockwork Orchard"
        (
            await browser.post(
                SEARCH, headers=own, json={"game_name": title, "language": "en"}
            )
        ).raise_for_status()
        prepared = await browser.post(
            PREPARE,
            headers=own,
            json={"igdb_id": 1950, "selected_title": title, "language": "en"},
        )
        prepared.raise_for_status()
        request = uuid4()
        submit_headers = {**own, "Idempotency-Key": str(request)}
        body = {
            "selection": prepared.json()["data"]["selection"],
            "report_language": "en",
        }
        control.update(revision=control["revision"] + 1, claiming=False)
        configure()
        submitted = await browser.post(GENERATE, headers=submit_headers, json=body)
        duplicate = await browser.post(GENERATE, headers=submit_headers, json=body)
        assert submitted.status_code == duplicate.status_code == 202
        assert submitted.json()["data"] == duplicate.json()["data"]
        control.update(revision=control["revision"] + 1, claiming=True)
        configure()
        params = {"owner": owner, "request": request}
        async with asyncio.timeout(180):
            while True:
                with admin.connect() as connection:
                    connection.exec_driver_sql("SET TRANSACTION READ ONLY")
                    state = connection.scalar(
                        text(
                            "SELECT state FROM gmi.product_jobs "
                            "WHERE owner_user_id=:owner AND request_id=:request"
                        ),
                        params,
                    )
                if state in {"completed", "partial", "expired", "failed", "cancelled"}:
                    break
                await asyncio.sleep(2)
        assert state == "partial"
        with admin.connect() as connection:
            connection.exec_driver_sql("SET TRANSACTION READ ONLY")
            journal, counters = connection.execute(
                text(
                    "SELECT a.state,d.usage FROM gmi.daily_product_attempts a "
                    "JOIN gmi.daily_product_days d USING(owner_user_id,day) "
                    "WHERE a.owner_user_id=:owner AND a.attempt_id=:request"
                ),
                params,
            ).one()
        attempt = ProductAttempt.model_validate_json(json.dumps(journal))
        daily = DailyUsage.model_validate_json(json.dumps(counters))
        assert daily == DailyUsage.from_attempts(owner, attempt.window, (attempt,))
        assert attempt.original is not None
        if previous_catalog:
            assert attempt.review_output_limit_sha256 is None
            assert daily.successful_reports == daily.held_units == 0
            assert daily.paid_attempts == 1
            assert calls == [
                "JointExtractionContent",
                "JointSynthesisContent",
                "NewsEventDraft",
                "NewsSemanticReview",
            ]
            review = next(s for s in attempt.stages if s.stage == "news_review")
            assert review.state == "settled" and review.actual_units == 20_000
            with admin.connect() as connection:
                connection.exec_driver_sql("SET TRANSACTION READ ONLY")
                observation = connection.execute(
                    text(
                        "SELECT e.observation FROM gmi.model_executions e "
                        "JOIN gmi.daily_product_operations o "
                        "USING(owner_user_id,operation_id) "
                        "WHERE o.attempt_id=:request AND o.owner_user_id=:owner AND "
                        "e.kind='news' AND e.stage='synthesis'"
                    ),
                    params,
                ).scalar_one()
            assert set(observation) == {
                "binding",
                "response_id",
                "status",
                "response_sha256",
            }
            assert observation["status"] == "incomplete"
            return
        assert attempt.review_output_limit_sha256
        assert (
            daily.successful_reports == daily.held_units == 0
            and daily.paid_attempts == 1
        )
        assert [s.state for s in attempt.stages] == [
            "settled",
            "settled",
            "settled",
            "settled",
            "cancelled",
            "cancelled",
            "settled",
        ]
        assert calls == [
            "JointExtractionContent",
            "JointSynthesisContent",
            "NewsEventDraft",
            "NewsSemanticReview",
            "JointTranslationContent",
        ]
        report = "/api/v1/reports/" + attempt.original.report_id
        job = "/api/v1/research-products/" + str(request)
        async with httpx.AsyncClient(transport=transport, base_url=ORIGIN) as reopened:
            assert (await reopened.get(job, headers=headers[0])).status_code == 404
            status = await reopened.get(job, headers=own)
            assert status.json()["data"]["request_id"] == str(request)
            replay = await reopened.post(GENERATE, headers=submit_headers, json=body)
            assert replay.status_code in (200, 202)
            assert replay.json()["data"]["request_id"] == str(request)
            edition = await reopened.get(
                report + "/translation?language=en", headers=own
            )
            edition.raise_for_status()
            view = edition.json()["data"]
            assert view["language"] == "en" and view["source"] == "translation"
            revision = view["selected_revision"]
            assert (
                revision and "The first release date listed by IGDB is" in edition.text
            )
            query = "?language=en&revision=" + revision
            reread = await reopened.get(report + "/translation" + query, headers=own)
            assert reread.json()["data"] == view
            pdf = await reopened.post(report + "/pdf" + query, headers=own, json={})
            assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF-")
            assert (
                pdf.headers["cache-control"]
                == edition.headers["cache-control"]
                == "no-store"
            )
            (out / "selected-en.pdf").write_bytes(pdf.content)
            assert len(calls) == 5


def workflow(resources, output: Path, *, previous_catalog: bool = False) -> None:
    output.mkdir(parents=True, exist_ok=False)
    predecessor = queue.qualify_with_adoption

    def install_then_qualify(resources, *args, **kwargs):
        _, _, url, roles, *_ = resources
        migration = pg.create_postgresql_engine(
            pg._role_specific_url(url, pg._principal(roles, "migration"))
        )
        try:
            with migration.connect() as connection:
                revision = (
                    historical_search_catalog.REVISION if previous_catalog else REVISION
                )
                pg._run_alembic(connection, "upgrade", revision)
            with migration.connect() as connection:
                if previous_catalog:
                    historical_search_catalog.admit_historical_search_catalog(
                        connection
                    )
                else:
                    admit_catalog(connection)
        finally:
            migration.dispose()
        return predecessor(resources, *args, **kwargs)

    with (
        patch.object(queue, "qualify_with_adoption", install_then_qualify),
        patch.object(queue, "Sources", AccountedEventSources),
        patch.object(AccountedEventSources, "assessed_budget", True),
        patch.object(daily_product_pipeline_setup, "ProductWire", TruncatedReview),
    ):
        app, headers, fixtures, calls, _, control, configure, _ = queue.prepare_queue(
            resources,
            output,
            commercial_product=True,
            official_web=True,
            verified_web_receipts=True,
            continuing_web=True,
            accounting_wait=True,
            wait_verification=True,
            news_recovery=True,
            strategic_wait=True,
            event_semantics=True,
            commercial_regeneration=True,
            root_wait=True,
            wikidata_fixture=OfficialWikidata(),
        )
        activate_events(
            resources,
            assessed_budget=True,
            continuing_web=True,
            expanded_input=True,
            strategic_wait=True,
            root_wait=True,
        )
        with mock_source_sockets(fixtures):
            asyncio.run(
                _read_after_submission(
                    resources,
                    app,
                    headers,
                    calls,
                    control,
                    configure,
                    output,
                    previous_catalog,
                )
            )
