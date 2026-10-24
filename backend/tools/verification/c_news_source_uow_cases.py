"""Native C collection adapter composition; fake HTTP, real bounded UoWs."""

import asyncio
import json
from datetime import UTC, datetime
from uuid import uuid4

import httpx
from sqlalchemy import text

from game_market_intel.research_reports.cost_policy import ResearchCostUncertain
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.services.durable_source_scheduler import DurableSourceScheduler
from game_market_intel.services.news_collection import collect_saved_news
from game_market_intel.services.news_collection_accounting import (
    register_news_collection,
)
from game_market_intel.services.research_report_execution import (
    InlineResearchReportExecutor,
)
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.storage.postgresql.source_queue import PostgresqlSourceQueue
from tools.verification.c_news_cost_uow_cases import application
from tools.verification.c_phase_handoff_cases import ACCOUNTING


def verify(c, p, binding):
    before = c.execute(ACCOUNTING, p).one()
    original_hash = binding.original.content_sha256
    passed = []
    for outcome in ("projection", "ordinary", "unknown"):
        with c.begin_nested() as case:
            renewed = c.scalar(
                text("SELECT gmi.renew_product_job(:owner,:request,:worker,:fence)"), p
            )
            assert renewed is not None
            run_id = uuid4()
            requests = []
            source = binding.plan.sources[0]
            items = [
                {
                    "appid": source.request.steam_app_id,
                    "gid": "123",
                    "title": "Synthetic retained update",
                    "url": "https://example.test/news",
                    "author": "",
                    "contents": "Synthetic substantive update.",
                    "date": int(source.request.window_end.timestamp()),
                    "is_external_url": True,
                    "feedname": source.feed_names[0],
                    "feedlabel": "Synthetic",
                }
            ]
            body = json.dumps(
                {"appnews": {"appid": source.request.steam_app_id, "newsitems": items}}
            ).encode()

            def handle(request):
                requests.append(request.url.params["appid"])
                if outcome == "unknown":
                    raise httpx.ConnectError("Synthetic no-response dispatch.")
                return httpx.Response(
                    503 if outcome == "ordinary" else 200,
                    content=body,
                    headers={"content-type": "application/json"},
                )

            with application(c, p) as (factory, _proof):
                executor = InlineResearchReportExecutor()
                gate = SourceAcquisitionGate(
                    scheduler=DurableSourceScheduler(
                        PostgresqlSourceQueue(factory).command, executor
                    )
                )

                async def collect():
                    accounting = await register_news_collection(
                        factory,
                        executor,
                        ProductExecutionContext(p["owner"], p["request"], p["hash"]),
                        binding,
                        run_id,
                        check=lambda: None,
                    )
                    try:
                        result = await collect_saved_news(
                            accounting,
                            gate,
                            check=lambda: None,
                            transport=httpx.MockTransport(handle),
                            clock=lambda: datetime.now(UTC),
                        )
                    except ResearchCostUncertain:
                        assert outcome == "unknown"
                        result = accounting.journal
                    with factory(p["owner"]) as work:
                        readback = work.news_collection.read(
                            binding.original.report_id, run_id
                        )
                        assert readback == result
                        if outcome != "unknown":
                            projections = work.news_projections.capture_known(readback)
                            assert len(projections) == int(outcome == "projection")
                            if projections:
                                assert len(projections[0].items) == 1
                    return result

                result = asyncio.run(collect())
            assert len(requests) == 1
            assert result.state == ("uncertain" if outcome == "unknown" else "known")
            assert result.original_sha256 == original_hash
            assert result.collection_receipts[0].spent_usd_nano == (
                None if outcome == "unknown" else 0
            )
            assert c.execute(ACCOUNTING, p).one() == before
            assert (
                c.scalar(
                    text(
                        "SELECT count(*) FROM gmi.source_turns WHERE operation_id=:run "
                        "AND state IN ('waiting','running')"
                    ),
                    dict(run=run_id),
                )
                == 0
            )
            case.rollback()
        assert c.execute(ACCOUNTING, p).one() == before
        passed.append(
            f"C application {outcome}: real queue/UoW, saved readback, "
            "unchanged root/attempt/fees and no retained source lease"
        )
    return passed
