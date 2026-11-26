"""Background provider observations stay isolated and never own paid execution."""

from __future__ import annotations

import asyncio
import json
import time
from contextvars import Context
from dataclasses import replace
from threading import Barrier, Event
from typing import TYPE_CHECKING, Any
from uuid import UUID

import httpx
import pytest
from openai import APITimeoutError
from sqlalchemy.exc import ProgrammingError

from game_market_intel.api import product_job_diagnostics as diagnostics
from game_market_intel.api import request_diagnostics as http_diagnostics
from game_market_intel.api.bff_http_common import await_worker
from game_market_intel.authentication.business_session import current_authorization
from game_market_intel.product_job_claim import ProductJobClaim
from game_market_intel.research_reports.cost_policy import ResearchCostUncertain
from game_market_intel.research_reports.cost_provider import (
    CostBoundOpenAIClient,
    ProviderResponseMetadata,
)
from game_market_intel.services.owned_product_request import ProductStart

if TYPE_CHECKING:
    from test_bff_direct_research_runtime import SyntheticModel
    from test_bff_product_job_worker import setup
    from test_research_cost_provider import OWNER, invoke
else:
    from tests.unit.test_bff_direct_research_runtime import SyntheticModel
    from tests.unit.test_bff_product_job_worker import setup
    from tests.unit.test_research_cost_provider import OWNER, invoke

PRIVATE = "PRIVATE_INPUT_COOKIE_OR_ERROR"


@pytest.mark.parametrize(
    ("statement", "state", "name", "code"),
    [
        (
            "SELECT gmi.publish_reviewed_news(:private)",
            "42703",
            "publish_reviewed_news",
            "42703",
        ),
        (
            "SELECT * FROM gmi.read_saved_news_outcome(:private)",
            "P0001",
            "read_saved_news_outcome",
            "P0001",
        ),
        (
            "SELECT gmi.source_turn_command(:private)",
            "P0001",
            "source_turn_command",
            "P0001",
        ),
        (
            "SELECT gmi.request_site_check(:private)",
            "P0001",
            "request_site_check",
            "P0001",
        ),
        ("SELECT gmi.private_name(:private)", "TOKEN", "unclassified", None),
    ],
)
def test_product_database_receipt_is_finite_and_preserves_error(
    statement: str,
    state: str,
    name: str,
    code: str | None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class Original(Exception):
        sqlstate = state

    rows: list[str] = []
    monkeypatch.setattr(diagnostics, "_stderr", rows.append)
    error = ProgrammingError(statement, {"private": PRIVATE}, Original(PRIVATE))
    with diagnostics.product_job_diagnostics(UUID(int=1), UUID(int=2), 1):
        with (
            pytest.raises(ProgrammingError) as caught,
            diagnostics.observe_product_database("execute"),
        ):
            raise error
    assert caught.value is error
    assert len(rows) == 1 and PRIVATE not in rows[0] and "private" not in rows[0]
    record = json.loads(rows[0])
    assert (record["phase"], record["operation"], record["sqlstate"]) == (
        "execute",
        name,
        code,
    )
    assert "reason" not in record


def test_source_lease_rejection_reports_only_the_known_reason(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from types import SimpleNamespace

    class LeaseError(Exception):
        sqlstate = "P0001"
        diag = SimpleNamespace(
            message_primary="Product job execution lease unavailable.",
            message_detail=PRIVATE,
        )

    rows: list[str] = []
    monkeypatch.setattr(diagnostics, "_stderr", rows.append)
    error = ProgrammingError(
        "SELECT gmi.source_turn_command(:private)", {}, LeaseError()
    )
    with (
        diagnostics.product_job_diagnostics(UUID(int=1), UUID(int=2), 1),
        pytest.raises(ProgrammingError) as caught,
        diagnostics.observe_product_database("execute"),
    ):
        raise error
    assert caught.value is error
    assert json.loads(rows[0])["reason"] == "execution_lease_unavailable"
    assert PRIVATE not in rows[0]


def test_capture_guard_reasons_distinguish_failures_for_one_request(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from types import SimpleNamespace

    rows: list[str] = []
    monkeypatch.setattr(diagnostics, "_stderr", rows.append)
    request = UUID(int=27)
    cases = {
        "Event publication capture changed.": "event_publication_capture_changed",
        "News binding time unavailable.": "news_binding_time_unavailable",
        PRIVATE: "unclassified_event_guard",
    }

    class GuardRejection(Exception):
        sqlstate = "P0001"

        def __init__(self, message: str) -> None:
            super().__init__(PRIVATE)
            self.diag = SimpleNamespace(
                message_primary=message, message_detail=PRIVATE, context=PRIVATE
            )

    with diagnostics.product_job_diagnostics(request, UUID(int=28), 1):
        for message in cases:
            error = ProgrammingError(
                "SELECT gmi.capture_event_publication(:private)",
                {"x": PRIVATE},
                GuardRejection(message),
            )
            with (
                pytest.raises(ProgrammingError) as caught,
                diagnostics.observe_product_database("execute"),
            ):
                raise error
            assert caught.value is error
    records = [json.loads(line) for line in rows]
    assert [row["reason"] for row in records] == list(cases.values())
    assert all(
        (row["product_request_id"], row["operation"], row["sqlstate"])
        == (str(request), "capture_event_publication", "P0001")
        for row in records
    )
    assert PRIVATE not in "".join(rows)


def test_three_concurrent_calls_keep_separate_job_and_fee_bindings(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rows: list[str] = []
    monkeypatch.setattr(diagnostics, "_stderr", rows.append)
    barrier = Barrier(3)

    async def run() -> None:
        async def job(index: int) -> tuple[str, str]:
            model = SyntheticModel()
            create = model.create

            def overlap(**request: Any) -> dict[str, Any]:
                barrier.wait(timeout=5)
                return create(**request)

            monkeypatch.setattr(model, "create", overlap)
            operation = model.costs.reserve(OWNER, "synthetic-model")
            client = CostBoundOpenAIClient(
                model,
                model.costs,
                operation,
                on_response=http_diagnostics.diagnostic_provider_response,
            )
            request_id = UUID(int=index)
            assert current_authorization() is None
            with diagnostics.product_job_diagnostics(request_id, UUID(int=50), index):
                # Diagnostic scope cannot synthesize session/execution authority.
                assert current_authorization() is None
                assert http_diagnostics.request_reference() == {}
                await await_worker(lambda: invoke(client))
            assert diagnostics.current_product_job_trace() is None
            assert model.costs.spent == 440 and len(model.requests) == 1
            return str(request_id), str(operation.operation_id)

        bindings = dict(await asyncio.gather(*(job(i) for i in range(1, 4))))
        parsed = [json.loads(row) for row in rows]
        assert len(parsed) == 3
        assert {row["product_request_id"] for row in parsed} == set(bindings)
        for row in parsed:
            assert row["cost_operation_id"] == bindings[row["product_request_id"]]
            assert row["receipt"] == "gml-product-provider-v1"
            assert row["event"] == "openai_response"
            assert row["response_id"] == "resp_synthetic"
            assert row["provider_elapsed_ms"] >= 0
            assert row["provider_invoked_at"] == row["provider_transport_started_at"]
            assert (
                row["provider_response_received_at"]
                == row["provider_transport_finished_at"]
            )
            assert (
                row["provider_transport_elapsed_ms"]
                == row["provider_transport_total_ms"]
                == row["provider_response_received_elapsed_ms"]
            )
            assert 0 <= row["provider_transport_total_ms"] <= row["provider_elapsed_ms"]
            assert row["job_elapsed_ms"] >= row["provider_elapsed_ms"]
            assert (
                not {"request_id", "owner", "session", "input", "cookie"} & row.keys()
            )

    asyncio.run(run())


@pytest.mark.parametrize("outcome", ["valid", "invalid_result", "timeout"])
@pytest.mark.parametrize("broken_sink", [False, True])
def test_observation_failure_preserves_outcome_cost_and_single_invocation(
    monkeypatch: pytest.MonkeyPatch, outcome: str, broken_sink: bool
) -> None:
    rows: list[str] = []

    def sink(line: str) -> None:
        rows.append(line)
        if broken_sink:
            raise RuntimeError(PRIVATE)

    monkeypatch.setattr(diagnostics, "_stderr", sink)
    model = SyntheticModel()
    create = model.create
    attempts = 0

    def reply(**request: Any) -> dict[str, Any]:
        nonlocal attempts
        attempts += 1
        if outcome == "timeout":
            raise APITimeoutError(httpx.Request("POST", "https://offline.invalid/"))
        raw = create(**request)
        if outcome == "invalid_result":
            raw["output"][0]["content"][0]["text"] = PRIVATE
        return raw

    monkeypatch.setattr(model, "create", reply)
    operation = model.costs.reserve(OWNER, "synthetic-model")
    held = model.costs.held
    client = CostBoundOpenAIClient(
        model,
        model.costs,
        operation,
        on_response=http_diagnostics.diagnostic_provider_response,
    )
    with diagnostics.product_job_diagnostics(UUID(int=1), UUID(int=2), 1):
        if outcome == "valid":
            assert invoke(client) is not None
        else:
            with pytest.raises(ResearchCostUncertain):
                invoke(client)
    assert diagnostics.current_product_job_trace() is None
    assert attempts == len(rows) == 1
    assert PRIVATE not in "".join(rows)
    row = json.loads(rows[0])
    assert row["cost_operation_id"] == str(operation.operation_id)
    assert row["transport_outcome"] == (
        "timeout" if outcome == "timeout" else "response"
    )
    assert model.costs.spent == (0 if outcome == "timeout" else 440)
    if outcome == "timeout":
        assert model.costs.held == held
        assert (
            model.costs.operations[operation.operation_id][1]["extraction"]
            == "dispatched"
        )


def test_real_dispatcher_starts_clean_then_owns_only_its_claimed_trace(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rows: list[str] = []
    request_rows: list[str] = []
    monkeypatch.setattr(diagnostics, "_stderr", rows.append)

    async def run() -> None:
        worker, store, _, requests, operation, claim, _ = setup()
        store.claim.side_effect = [claim, None]
        done = asyncio.Event()
        loop = asyncio.get_running_loop()

        async def execute(
            value: ProductJobClaim, product: ProductStart, cancelled: Event
        ) -> None:
            assert value == claim and not cancelled.is_set()
            assert current_authorization() == claim.authorization
            assert http_diagnostics.request_reference() == {}
            trace = diagnostics.current_product_job_trace()
            assert trace is not None and trace.request_id == claim.lease.request_id
            assert trace.worker_id == claim.lease.worker_id
            assert trace.fence == claim.lease.fence
            # Exercise the production callback across the owned thread boundary.
            # A generic ledger fixture cannot reserve an unbound operation inside
            # this real product scope; separate tests above own cost behavior.
            metadata = ProviderResponseMetadata(
                "extraction",
                "resp_synthetic",
                None,
                True,
                True,
                cost_operation_id=str(UUID(int=37)),
            )
            await await_worker(
                lambda: http_diagnostics.diagnostic_provider_response(metadata)
            )

        operation.side_effect = execute
        requests.close_unfinished.side_effect = lambda _: loop.call_soon_threadsafe(
            done.set
        )
        parent = http_diagnostics.RequestTrace(
            PRIVATE, "research", time.monotonic(), request_rows.append
        )
        token = http_diagnostics._current.set(parent)
        try:
            with diagnostics.product_job_diagnostics(UUID(int=999), UUID(int=998), 9):
                worker.start()
                await asyncio.wait_for(done.wait(), timeout=5)
                await worker.quiesce()
                await worker.aclose()
                assert diagnostics.current_product_job_trace() is not None
        finally:
            http_diagnostics._current.reset(token)
        operation.assert_awaited_once()
        requests.close_unfinished.assert_called_once_with(claim.context)
        assert diagnostics.current_product_job_trace() is None
        assert current_authorization() is None
        assert request_rows == [] and len(rows) == 1
        row = json.loads(rows[0])
        assert row["product_request_id"] == str(claim.lease.request_id)
        assert PRIVATE not in rows[0]
        assert str(claim.authorization.owner) not in rows[0]
        assert str(claim.authorization.session) not in rows[0]
        assert claim.authorization.credential_digest.hex() not in rows[0]

    asyncio.run(run())


@pytest.mark.parametrize("expired", [False, True])
def test_cancel_or_invalid_claim_never_leaks_scope_or_fabricates_model_observation(
    monkeypatch: pytest.MonkeyPatch, expired: bool
) -> None:
    rows: list[str] = []
    monkeypatch.setattr(diagnostics, "_stderr", rows.append)

    async def run() -> None:
        worker, _, _, requests, operation, claim, _ = setup()
        if expired:
            claim = replace(
                claim,
                lease=claim.lease.model_copy(
                    update={"expires_at": claim.lease.claimed_at}
                ),
            )
        else:
            operation.side_effect = asyncio.CancelledError()
        task = asyncio.create_task(worker._execute(claim, Event()), context=Context())
        await task
        await worker.aclose()
        assert diagnostics.current_product_job_trace() is None
        assert rows == []
        if expired:
            operation.assert_not_awaited()
            requests.close_unfinished.assert_not_called()
        else:
            operation.assert_awaited_once()
            requests.close_unfinished.assert_called_once_with(claim.context)

    asyncio.run(run())
