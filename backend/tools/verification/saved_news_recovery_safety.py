"""SC51 absence and lost-response safety through the real isolated worker.

No source/model traffic, changed runtime deadlines or weakened fee guards.
The predecessor/corruption probes roll back before the worker continues.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import traceback
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import httpx
from sqlalchemy import text

from game_market_intel.daily_product_usage import DailyUsage, ProductAttempt
from game_market_intel.services.owned_product_source_phases import (
    OwnedProductSourcePhases,
    ProductSourcesReady,
)
from tools.verification.c_product_pipeline_fixture import NewsWire
from tools.verification.commercial_product_pipeline import save
from tools.verification.daily_product_pipeline_setup import mock_source_sockets
from tools.verification.event_product_accounting_fixture import AccountedEventSources
from tools.verification.event_product_pipeline_fixture import (
    OfficialWikidata,
    activate_events,
)
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    attest_offline_cli_guards,
    installed_offline_cli_guards,
)
from tools.verification.opencritic_pg_flow import GENERATE
from tools.verification.private_research_http import diagnostic_lifespan
from tools.verification.product_queue_pipeline import prepare_queue
from tools.verification.r6_browser_contract import ORIGIN
from tools.verification.r6_browser_database import database
from tools.verification.research_trial_http import PREPARE, SEARCH
from tools.verification.saved_news_recovery_pipeline import inspect_boundary


def readback(admin, owner, request):
    p = dict(o=owner, a=request)
    with admin.connect() as c:
        rows = list(
            c.scalars(
                text(
                    "SELECT state FROM gmi.daily_product_attempts "
                    "WHERE owner_user_id=:o"
                ),
                p,
            )
        )
        assert rows, "Missing stored attempts are not zero success."
        typed = [ProductAttempt.model_validate_json(json.dumps(r)) for r in rows]
        attempt = next(a for a in typed if a.attempt_id == request)
        raw_usage = c.scalar(
            text(
                "SELECT usage FROM gmi.daily_product_days "
                "WHERE owner_user_id=:o AND day=:d"
            ),
            p | dict(d=attempt.window.day),
        )
        assert raw_usage is not None
        usage = DailyUsage.model_validate_json(json.dumps(raw_usage))
        assert usage == DailyUsage.from_attempts(owner, attempt.window, typed)
        job = c.scalar(
            text(
                "SELECT to_jsonb(j) FROM gmi.product_jobs j "
                "WHERE owner_user_id=:o AND request_id=:a"
            ),
            p,
        )
        assert job is not None and attempt.original is not None
        content, digest = c.execute(
            text(
                "SELECT content,sha256 FROM gmi.automatic_report_artifacts "
                "WHERE owner_user_id=:o AND report_id=:r AND artifact_kind='json'"
            ),
            p | dict(r=attempt.original.report_id),
        ).one()
        assert hashlib.sha256(bytes(content)).hexdigest() == digest
        assert digest == attempt.original.content_sha256
        global_cost = dict(
            c.execute(
                text(
                    "SELECT spent_units,held_units,active_count "
                    "FROM gmi.research_cost_control"
                )
            )
            .mappings()
            .one()
        )
        strategy = [
            dict(r)
            for r in c.execute(
                text(
                    "SELECT run_id,state,slot_released,synthesis_reserved,"
                    "review_reserved,synthesis_spent,review_spent "
                    "FROM gmi.strategy_attempts WHERE owner_user_id=:o"
                ),
                p,
            ).mappings()
        ]
    return attempt, dict(
        job_state=job["state"],
        closed=job["closed_at"] is not None,
        worker_released=job["worker_id"] is None,
        original_sha256=digest,
        usage=raw_usage,
        global_cost=global_cost,
        strategy=strategy,
        attempt=attempt.model_dump(mode="json"),
    )


def verify(resources, output, case):
    admin, _runtime, *_rest, owners = resources
    owner = owners[1]
    boundary = []
    original_execute = OwnedProductSourcePhases.execute

    async def checked(self, claim, product, **kwargs):
        try:
            result = await original_execute(self, claim, product, **kwargs)
        except Exception as error:
            save(
                output,
                "source-phase-error.json",
                dict(type=type(error).__name__, trace=traceback.format_exc()),
            )
            raise
        if isinstance(result, ProductSourcesReady):
            kind = result.progress.checkpoint.completed[-1].reference.kind
            assert kind == ("news_absence" if case == "absence" else "news")
            try:
                inspect_boundary(
                    admin, owner, claim.context.attempt_id, owners[0], output
                )
            except Exception as error:
                save(
                    output,
                    "boundary-error.json",
                    dict(
                        type=type(error).__name__,
                        sqlstate=getattr(
                            getattr(error, "orig", None), "sqlstate", None
                        ),
                        detail=str(error),
                        trace=traceback.format_exc(),
                    ),
                )
                raise
            boundary.append(kind)
        return result

    class SafetySources(AccountedEventSources):
        assessed_budget = True

        def transport(self, stream):
            original = super().transport(stream)
            if case != "absence" or stream != "official_web":
                return original

            async def empty_search(request):
                assert request.url.path == "/search"
                response = await original.handle_async_request(request)
                body = response.json()
                body["results"] = []
                return httpx.Response(200, json=body)

            return httpx.MockTransport(empty_search)

    class RecoveryWire(NewsWire):
        def create(self, **request):
            if case == "dispatched-unknown":
                self.fault = "unknown:DraftSynthesis"
            return super().create(**request)

    with (
        patch("tools.verification.product_queue_pipeline.Sources", SafetySources),
        patch(
            "tools.verification.daily_product_pipeline_setup.ProductWire", RecoveryWire
        ),
    ):
        app, headers, fixtures, calls, clients, _control, _configure, counts = (
            prepare_queue(
                resources,
                output,
                commercial_product=True,
                official_web=True,
                verified_web_receipts=True,
                continuing_web=True,
                accounting_wait=True,
                wait_verification=True,
                news_recovery=True,
                wikidata_fixture=OfficialWikidata(),
            )
        )
    # Current mixed-event seals are required; legacy Steam-only seals have a
    # different private internal reference contract. Immediate matched receipts
    # isolate this saved-news proof from the already accepted delayed-Logs case.
    activate_events(resources, assessed_budget=True, continuing_web=True)
    fixtures.mode = "all-failed" if case == "absence" else "normal"
    _control.update(revision=_control["revision"] + 1, claiming=True)
    _configure()
    identity = uuid4()
    path = "/api/v1/research-products/" + str(identity)

    async def run():
        async with (
            diagnostic_lifespan(app),
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app), base_url=ORIGIN
            ) as browser,
        ):
            for h in headers:
                response = await browser.get("/api/v1/session", headers=h)
                assert response.status_code == 200
                h["X-GMI-CSRF"] = response.json()["data"]["csrf_token"]
            with admin.connect() as c:
                seeded = list(
                    c.scalars(
                        text(
                            "SELECT report_id FROM gmi.automatic_reports "
                            "WHERE owner_user_id=:o AND lifecycle_state='active'"
                        ),
                        dict(o=owner),
                    )
                )
            for report in seeded:
                assert (
                    await browser.request(
                        "DELETE",
                        "/api/v1/reports/" + report,
                        headers=headers[1],
                        json={},
                    )
                ).status_code == 200
            found = await browser.post(
                SEARCH,
                headers=headers[1],
                json=dict(game_name="Clockwork Orchard", language="en"),
            )
            assert found.status_code == 200
            selected = await browser.post(
                PREPARE,
                headers=headers[1],
                json=dict(
                    igdb_id=1950, selected_title="Clockwork Orchard", language="en"
                ),
            )
            assert selected.status_code == 200
            body = dict(
                selection=selected.json()["data"]["selection"], report_language="en"
            )
            owned = dict(headers[1], **{"Idempotency-Key": str(identity)})
            accepted = await browser.post(GENERATE, headers=owned, json=body)
            save(output, "admission.json", accepted.json())
            assert accepted.status_code == 202
            timeline = []
            async with asyncio.timeout(360):
                while True:
                    response = await browser.get(path, headers=headers[1])
                    assert response.status_code in (200, 202), response.json()
                    task = response.json()["data"]
                    timeline.append(dict(state=task["state"], phase=task["phase"]))
                    save(output, "status-timeline.json", timeline)
                    if response.status_code == 200:
                        break
                    await asyncio.sleep(5)
            assert boundary == ["news_absence" if case == "absence" else "news"]
            attempt, proof = readback(admin, owner, identity)
            save(output, "independent-before-assertions.json", proof)
            assert attempt.closed_at is not None and proof["worker_released"]
            assert proof["global_cost"]["active_count"] == 0
            if case == "absence":
                assert all(
                    s.state == "no_evidence"
                    for s in attempt.stages
                    if s.stage.startswith("news_")
                )
                assert "NewsEventDraft" not in calls and "NewsEventReview" not in calls
                assert attempt.held_units == 0
            else:
                assert calls.count("DraftSynthesis") == 1
                assert (
                    "DraftReview" not in calls
                    and "JointTranslationContent" not in calls
                )
                charge = next(
                    s for s in attempt.stages if s.stage == "strategic_synthesis"
                )
                assert charge.state == "uncertain" and charge.actual_units is None
                assert attempt.held_units == charge.reserved_units > 0
                assert proof["global_cost"]["held_units"] == charge.reserved_units
                assert task["state"] == "partial" and not attempt.successful_report
            assert proof["usage"]["successful_reports"] == int(
                attempt.successful_report
            )
            before = list(calls), counts()
            report = "/api/v1/reports/" + attempt.original.report_id
            for endpoint in (report, report + "/news", path):
                assert (
                    await browser.get(endpoint, headers=headers[1])
                ).status_code == 200
                assert (
                    await browser.get(endpoint, headers=headers[0])
                ).status_code == 404
            replay = await browser.post(GENERATE, headers=owned, json=body)
            assert replay.status_code == 200
            assert replay.json()["data"]["request_id"] == str(identity)
            assert before == (list(calls), counts())
            again, after = readback(admin, owner, identity)
            assert again == attempt and after == proof
            save(
                output,
                "result.json",
                dict(
                    passed=True,
                    case=case,
                    schema="gml-security-v51-news-recovery",
                    boundary=boundary,
                    model_calls=calls,
                    independent=proof,
                    restored_caller_guards=True,
                    replay_no_dispatch=True,
                    saved_read_isolation=True,
                    live_calls=0,
                    production_changes=0,
                ),
            )

    with (
        mock_source_sockets(fixtures),
        patch(
            "tools.verification.daily_product_pipeline_setup.ProductWire", RecoveryWire
        ),
        patch.object(OwnedProductSourcePhases, "execute", checked),
    ):
        asyncio.run(run())
    assert all(client.closed for client in clients)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--case", choices=("absence", "dispatched-unknown"), required=True
    )
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    assert_canonical_offline_child_environment(os.environ, root)
    assert not args.output.exists()
    with (
        installed_offline_cli_guards(),
        database(args.container, owner_seeds=(931, 932, 933)) as resources,
    ):
        attest_offline_cli_guards()
        verify(resources, args.output, args.case)


if __name__ == "__main__":
    main()
