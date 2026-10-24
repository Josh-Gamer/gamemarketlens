"""Owned C phase with real SQL, shared queues and bounded synthetic providers."""

import asyncio
import json
from datetime import UTC, datetime
from types import SimpleNamespace

import httpx
from sqlalchemy import text

from game_market_intel.daily_product_usage import DailyUsage, ProductAttempt
from game_market_intel.product_job_checkpoint import ProductJobCheckpoint
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.cost_policy import ResearchCostUncertain
from game_market_intel.research_reports.news_model_input import known_news_records
from game_market_intel.research_reports.news_provider import NewsModelBinding
from game_market_intel.services.durable_source_scheduler import DurableSourceScheduler
from game_market_intel.services.owned_news_phase import OwnedNewsPhase
from game_market_intel.services.research_report_execution import (
    InlineResearchReportExecutor,
)
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.storage.postgresql.model_queue import PostgresqlModelQueue
from game_market_intel.storage.postgresql.news_model_admission import NewsModelAdmission
from game_market_intel.storage.postgresql.source_queue import PostgresqlSourceQueue
from tools.verification.c_news_cost_uow_cases import application
from tools.verification.c_news_model_cost_cases import COST
from tools.verification.c_news_reservation_cases import no_wait
from tools.verification.c_news_reviewed_cases import artifact_for
from tools.verification.c_phase_handoff_cases import ACCOUNTING, READ


def verify(c, p, captured, binding):
    before = c.execute(ACCOUNTING, p).one()
    cost_before = c.execute(COST, p).one()
    quote = ProductJobQuote.model_validate_json(
        bytes(
            c.scalar(
                text(
                    "SELECT quote_content FROM gmi.product_jobs "
                    "WHERE request_id=:request"
                ),
                p,
            )
        )
    )
    passed = []
    for outcome in (
        "reviewed",
        "empty",
        "source_unknown",
        "model_invalid",
        "model_unknown",
        "cancelled",
    ):
        # Keep the real worker heartbeat outside this case's rolled-back writes.
        # Reverting a renewal would let successive fake-provider cases age the
        # original lease without the background heartbeat used in production.
        assert c.scalar(
            text("SELECT gmi.renew_product_job(:owner,:request,:worker,:fence)"), p
        ), outcome
        with c.begin_nested() as case:
            source_calls, model_calls, clients = [], [], []
            cancelled = [False]
            source = binding.plan.sources[0]

            def source_response(request):
                source_calls.append(request.url.params["appid"])
                # No model queue ticket, C reservation or application SQL is
                # retained during this source call.
                count = c.scalar(
                    text(
                        "SELECT count(*) FROM gmi.news_model_operations "
                        "WHERE attempt_id=:request"
                    ),
                    p,
                )
                assert count == 0
                if outcome == "source_unknown":
                    raise httpx.ConnectError("Synthetic ambiguous source result")
                return httpx.Response(
                    503 if outcome == "empty" else 200,
                    json={
                        "appnews": {
                            "appid": source.request.steam_app_id,
                            "newsitems": [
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
                            ],
                        }
                    },
                )

            with application(c, p) as (factory, _proof):
                executor = InlineResearchReportExecutor()
                gate = SourceAcquisitionGate(
                    scheduler=DurableSourceScheduler(
                        PostgresqlSourceQueue(factory).command, executor
                    )
                )

                class Client:
                    def __init__(self):
                        self.responses = self
                        self.closed = False
                        clients.append(self)

                    def close(self):
                        assert not self.closed
                        self.closed = True

                    def create(self, **request):
                        index = len(model_calls)
                        model_calls.append(request)
                        raw_binding, run_id = c.execute(
                            text(
                                "SELECT binding_content,run_id "
                                "FROM gmi.news_model_operations "
                                "WHERE attempt_id=:request"
                            ),
                            p,
                        ).one()
                        model = NewsModelBinding.model_validate_json(bytes(raw_binding))
                        with factory(p["owner"]) as work:
                            journal = work.news_collection.read(
                                binding.original.report_id, run_id
                            )
                            projections = work.news_projections.capture_known(journal)
                        records = known_news_records(
                            journal, projections, now=datetime.now(UTC)
                        )
                        assert len(records) == 1 and len(source_calls) == 1
                        if outcome == "model_unknown":
                            raise TimeoutError("Synthetic ambiguous model response")
                        artifact = artifact_for(
                            SimpleNamespace(
                                records=records,
                                binding=model,
                                closed_at=datetime.now(UTC),
                            )
                        )
                        output = artifact.draft if index == 0 else artifact.review
                        if outcome == "cancelled":
                            cancelled[0] = True
                        return {
                            "id": "resp_synthetic_owned_news_" + str(index),
                            "created_at": 0,
                            "object": "response",
                            "model": request["model"],
                            "metadata": request["metadata"],
                            "status": "completed",
                            "service_tier": "default",
                            "parallel_tool_calls": False,
                            "tools": [],
                            "tool_choice": "none",
                            "store": request["store"],
                            "output": [
                                {
                                    "id": "msg_synthetic",
                                    "type": "message",
                                    "role": "assistant",
                                    "status": "completed",
                                    "content": [
                                        {
                                            "type": "output_text",
                                            "text": "{}"
                                            if outcome == "model_invalid"
                                            else output.model_dump_json(),
                                            "annotations": [],
                                        }
                                    ],
                                }
                            ],
                            "usage": {
                                "input_tokens": 100,
                                "output_tokens": 20,
                                "total_tokens": 120,
                                "input_tokens_details": {
                                    "cached_tokens": 0,
                                    "cache_write_tokens": 0,
                                },
                                "output_tokens_details": {"reasoning_tokens": 0},
                            },
                        }

                runner = OwnedNewsPhase(
                    factory,
                    executor,
                    gate,
                    NewsModelAdmission(
                        factory, PostgresqlModelQueue(factory, wait=no_wait)
                    ),
                    transport=httpx.MockTransport(source_response),
                )
                saved = None
                failed = None
                try:
                    from tools.verification.c_source_phase_routing import (
                        execute as route_sources,
                    )

                    publication = asyncio.run(
                        route_sources(
                            c,
                            p,
                            captured,
                            quote,
                            factory,
                            _proof,
                            gate,
                            runner,
                            Client,
                            lambda: cancelled[0],
                        )
                    )
                    saved = publication.snapshot
                    assert publication.progress.execution == captured.execution
                    assert publication.progress.attempt == saved.attempt
                    assert publication.progress.released_worker is None
                except Exception as error:
                    failed = error
                if outcome in {"reviewed", "empty", "source_unknown"}:
                    if failed is not None:
                        raise failed
                    assert saved is not None
                    value = saved.validate(
                        captured.original_bytes,
                        now=datetime.now(UTC),
                    )
                    assert value.original == captured.attempt.original
                    assert saved.attempt.original == captured.attempt.original
                    phase = ProductJobCheckpoint.model_validate_json(
                        bytes(c.scalar(READ, p))
                    )
                    assert phase.current.phase == "strategy"
                    assert (
                        phase.completed[-1].reference.content_sha256
                        == saved.seal.outcome_sha256
                    )
                    assert (saved.model_completion is not None) == (
                        outcome == "reviewed"
                    )
                    from tools.verification.c_strategy_clock_cases import (
                        verify as strategy_clock_cases,
                    )

                    strategy_clock_cases(c, p, captured, phase, factory, quote)
                    from tools.verification.c_news_strategy_cases import (
                        verify as strategy_publication_cases,
                    )

                    passed.extend(
                        strategy_publication_cases(
                            c,
                            p,
                            captured,
                            factory,
                            quote,
                            reviewed=outcome == "reviewed",
                        )
                    )
                else:
                    assert failed is not None and saved is None, outcome
                    if outcome == "model_unknown":
                        assert isinstance(failed, ResearchCostUncertain), type(failed)
                    count = c.scalar(
                        text(
                            "SELECT count(*) FROM gmi.saved_news_outcomes "
                            "WHERE attempt_id=:request"
                        ),
                        p,
                    )
                    assert count == 0
                assert len(source_calls) == 1
                expected_calls = {
                    "reviewed": 2,
                    "empty": 0,
                    "source_unknown": 0,
                    "model_invalid": 1,
                    "model_unknown": 1,
                    "cancelled": 1,
                }[outcome]
                assert len(model_calls) == expected_calls
                assert len(clients) == int(bool(model_calls))
                assert all(client.closed for client in clients)
                after = c.execute(ACCOUNTING, p).one()
                assert after[0]["original"] == before[0]["original"]
                assert after[0]["stages"][:2] == before[0]["stages"][:2]
                assert after[0]["result"] is None
                daily = DailyUsage.model_validate_json(json.dumps(after[1]))
                attempts = tuple(
                    ProductAttempt.model_validate_json(json.dumps(row))
                    for row in c.scalars(
                        text(
                            "SELECT state FROM gmi.daily_product_attempts "
                            "WHERE owner_user_id=:owner"
                        ),
                        p,
                    )
                )
                assert daily == DailyUsage.from_attempts(
                    p["owner"], daily.window, attempts
                )
                for field in (
                    "paid_attempts",
                    "successful_reports",
                    "reserved_attempts",
                    "reserved_reports",
                ):
                    assert after[1][field] == before[1][field]
                assert daily.successful_reports == 0
                active_sources = c.scalar(
                    text(
                        "SELECT count(*) FROM gmi.source_turns "
                        "WHERE owner_user_id=:owner AND state IN ('waiting','running')"
                    ),
                    p,
                )
                assert active_sources == 0
                if model_calls:
                    row = c.execute(
                        text(
                            "SELECT extraction_state,synthesis_state,"
                            "closed,slot_released,"
                            "extraction_spent,synthesis_spent,extraction_reserved "
                            "FROM gmi.news_model_operations WHERE attempt_id=:request"
                        ),
                        p,
                    ).one()
                    assert row[2:4] == (True, True)
                    expected = (
                        ("settled", "settled")
                        if outcome == "reviewed"
                        else (
                            "dispatched" if outcome == "model_unknown" else "settled",
                            "released",
                        )
                    )
                    assert row[:2] == expected
                    actual = sum(amount or 0 for amount in row[4:6])
                    unknown = row[6] if outcome == "model_unknown" else 0
                    assert c.execute(COST, p).one() == (
                        cost_before[0] + actual,
                        cost_before[1] + unknown,
                        cost_before[2],
                    )
                else:
                    assert c.execute(COST, p).one() == cost_before
            case.rollback()
        assert c.execute(ACCOUNTING, p).one() == before
        assert c.execute(COST, p).one() == cost_before
        if outcome in {"reviewed", "empty", "source_unknown"}:
            passed.append(
                f"C to strategy {outcome}: fixed database clock, no renewal or "
                "accounting change; collected path checks exact SQL expiry"
            )
        passed.append(
            f"C owned phase {outcome}: source/queue/models/publication with exact "
            "root, attempt, known/unknown fees and no retained execution leases"
        )
    return passed
