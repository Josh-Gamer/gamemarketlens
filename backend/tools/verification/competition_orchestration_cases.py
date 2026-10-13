"""Restricted SC32 source/model/completion orchestration with synthetic transport."""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import httpx
from pydantic import SecretStr
from sqlalchemy import text

from game_market_intel.api.bff_http_common import BffWorkerExecutor
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.research_reports.collection_receipt import CollectionReceipt
from game_market_intel.research_reports.competition_budget import CompetitionBudget
from game_market_intel.research_reports.competition_inputs import CompetitionRequest
from game_market_intel.research_reports.competition_plan import CompetitionPlan
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.product_execution import (
    ProductExecutionContext,
    product_execution_scope,
)
from game_market_intel.services.durable_source_scheduler import DurableSourceScheduler
from game_market_intel.services.owned_competition_collection import (
    OwnedCompetitionCollection,
)
from game_market_intel.services.owned_competition_models import OwnedCompetitionModels
from game_market_intel.services.owned_competition_product import OwnedCompetitionProduct
from game_market_intel.services.owned_product_completion import (
    OwnedProductCompletionService,
)
from game_market_intel.services.owned_strategy import OwnedStrategyService
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.sources.competition_history_source import (
    CompetitiveHistorySource,
)
from game_market_intel.storage.persistence_errors import PersistenceError
from game_market_intel.storage.postgresql.model_execution_admission import (
    BoundModelExecution,
)
from game_market_intel.storage.postgresql.model_queue import PostgresqlModelQueue
from game_market_intel.storage.postgresql.source_queue import PostgresqlSourceQueue
from tools.verification.competition_saved_cases import SavedWire
from tools.verification.model_risk_cases import CONFIGURE
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.strategy_fixtures import request_for


def verify(resources, prepared, proof, service, original_ids):
    admin, runtime, *_ = resources
    _, other, factory, _, report, plan = prepared
    # These fixtures already have three saved subjects. One exact history call
    # exercises the durable source scheduler; no IGDB grant is needed for them.
    value = plan.model_dump()
    value["profiles"] = ()
    value["deadline_seconds"] = CompetitionBudget(
        0, len(plan.histories)
    ).strategy_seconds
    plan = CompetitionPlan.model_validate(value)
    receipts = [
        CollectionReceipt(call=call).model_dump(mode="json") for call in plan.calls
    ]
    with runtime.operator_engine.begin() as c:
        assert c.scalar(
            text(
                "SELECT gmi.configure_competition_collection("
                ":o,CAST(:p AS jsonb),CAST(:r AS jsonb),true)"
            ),
            dict(o=proof.owner, p=plan.model_dump_json(), r=json.dumps(receipts)),
        )
    # Only fictional local data; the previous verifier already proves the
    # corresponding operator grants and guarded production policy transition.
    with admin.begin() as c:
        c.execute(text("UPDATE gmi.research_cost_control SET enabled=false"))
    with runtime.operator_engine.begin() as c:
        digest = c.scalar(
            text(
                "SELECT encode(sha256(convert_to(coalesce("
                "(SELECT to_jsonb(t)::text FROM gmi.model_risk_control t "
                "WHERE singleton=1),'null'),'UTF8')),'hex')"
            )
        )
        c.scalar(CONFIGURE, dict(digest=digest, active=2, unresolved=3, held=1_000_000))
    with admin.begin() as c:
        c.execute(text("UPDATE gmi.research_cost_control SET enabled=true"))

    context = ProductExecutionContext(proof.owner, uuid4(), "e" * 64)
    with authorization_scope(proof):
        start = service.begin_extension(context, report, "strategy")
        with factory(proof.owner) as u:
            originals = tuple(
                u.automatic_reports.read_active(item).report_json_bytes
                for item in original_ids
            )
            u.rollback()
    request = CompetitionRequest.model_validate(
        request_for(originals, datetime.now(UTC)).model_dump()
    )
    history_requests = []
    client = SavedWire(admin)
    closed = []

    def history(request):
        history_requests.append(request.url.path)
        return httpx.Response(200, json=[])

    def close():
        closed.append(True)

    client.close = close
    executor = BffWorkerExecutor()
    collection = OwnedCompetitionCollection(
        factory,
        executor,
        SourceAcquisitionGate(
            scheduler=DurableSourceScheduler(
                PostgresqlSourceQueue(factory).command, executor
            )
        ),
        profiles=None,
        history=CompetitiveHistorySource(
            SecretStr("synthetic-history"),
            transport=httpx.MockTransport(history),
        ),
    )
    owner = OwnedCompetitionProduct(
        factory,
        executor,
        collection,
        OwnedCompetitionModels(factory, executor, PostgresqlModelQueue(factory)),
        lambda run, user, auth: BoundModelExecution(
            factory, "strategy", run, user, auth
        ),
    )

    async def execute():
        with authorization_scope(proof), product_execution_scope(context):
            return await owner.execute(
                start, report, request, client_factory=lambda: client
            )

    completed = asyncio.run(execute())
    run = completed.model_receipt.run_id
    assert len(client.requests) == 2 and len(history_requests) == 1 and closed == [True]
    assert completed.collection_receipt.state == "collected"
    assert all(
        row.state == "settled"
        for row in completed.collection_receipt.collection_receipts
    )
    with authorization_scope(proof):
        finished = OwnedProductCompletionService(factory).finish(context, None)
        assert finished is not None and finished.closed_at is not None
        assert finished.spent_units == 880 and finished.held_units == 0
        assert all(stage.state == "settled" for stage in finished.stages)
        with factory(proof.owner) as u:
            payload, receipt = u.strategy.read_product_snapshot(report, run)
            u.rollback()
        assert payload.validate(report, receipt) == completed.saved
        reader = OwnedStrategyService(
            factory, clock=lambda: receipt.plan.expires_at + timedelta(seconds=1)
        )
        view = reader.read(proof.owner, report, run_id=run)
        assert view.saved == completed.saved and view.saved_receipt == receipt
        assert view.original == originals[0]
        replay = service.begin_extension(context, report, "strategy")
        assert replay.replayed and replay.attempt == finished
    after = snapshot_data(admin)
    try:
        asyncio.run(execute())
    except (ResearchCostUnavailable, PersistenceError):
        pass
    else:
        raise AssertionError("Completed B product executed again.")
    assert snapshot_data(admin) == after
    assert len(client.requests) == 2 and len(history_requests) == 1 and closed == [True]
    with authorization_scope(other), factory(other.owner) as u:
        assert u.strategy.read_product_snapshot(report, run) is None
        u.rollback()
    with authorization_scope(other):
        try:
            reader.read(other.owner, report, run_id=run)
        except (ResearchCostUnavailable, PersistenceError):
            pass
        else:
            raise AssertionError("Saved product service crossed the owner boundary.")
    assert snapshot_data(admin) == after
    return [
        "sc32_admission_durable_source_turn_models_save_and_completion",
        "sc32_exact_readback_costs_and_readonly_replay",
        "sc32_protected_service_reads_b_after_execution_expiry",
        "sc32_repeat_execution_and_cross_owner_read_do_not_mutate_or_dispatch",
    ]
