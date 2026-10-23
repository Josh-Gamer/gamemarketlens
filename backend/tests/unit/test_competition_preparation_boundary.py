"""Separate saved collection from model work without changing A/B ownership."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.product_execution import product_execution_scope

if TYPE_CHECKING:
    from test_owned_automatic_original import OriginalOwner
    from test_owned_automatic_product import AutomaticProductOwner
    from test_owned_competition_product import ProductOwner
else:
    from tests.unit.test_owned_automatic_original import OriginalOwner
    from tests.unit.test_owned_automatic_product import AutomaticProductOwner
    from tests.unit.test_owned_competition_product import ProductOwner


@pytest.mark.parametrize("path", ["automatic", "extension", "original"])
def test_saved_boundary_never_acquires_models_or_recollects(path: str) -> None:
    async def run() -> None:
        db = (
            AutomaticProductOwner()
            if path == "automatic"
            else ProductOwner()
            if path == "extension"
            else OriginalOwner()
        )
        models = db.model_db if isinstance(db, AutomaticProductOwner) else db
        report = db.request.selections[0].report_id
        with authorization_scope(db.proof), product_execution_scope(db.product):
            prepared = await db.service.prepare(db.start, report, db.request)
            assert prepared.operation.product == db.product
            assert prepared.request == db.request
            assert (prepared.collected is None) == (path == "original")
            assert not db.client_threads and not models.transport.requests
            models.queue.acquire.assert_not_called()
            original_sources = tuple(db.profiles.called)
            result = await db.service.analyze(prepared, client_factory=db.client)
            assert result.model_receipt.state == "completed"
            assert len(models.transport.requests) == 2
            assert tuple(db.profiles.called) == original_sources
            db.daily_products.reserve.assert_not_called()
            db.daily_products.finish.assert_not_called()
            with pytest.raises(ResearchCostUnavailable):
                await db.service.analyze(prepared, client_factory=db.client)
            assert len(models.transport.requests) == 2
            assert tuple(db.profiles.called) == original_sources

    asyncio.run(run())


@pytest.mark.parametrize("fault", ["logout", "expired", "cancel", "report"])
def test_prepared_value_does_not_extend_session_or_authorize_models(fault: str) -> None:
    async def run() -> None:
        db = AutomaticProductOwner()
        with authorization_scope(db.proof), product_execution_scope(db.product):
            prepared = await db.service.prepare(
                db.start, db.target.original_report_id, db.request
            )
            frozen = db.payload
            sources = tuple(db.profiles.called)
            if fault == "expired":
                db.clock = db.proof.admission_deadline
            elif fault == "report":
                prepared = replace(prepared, report_id="report-ffffffffffff")
            proof = None if fault == "logout" else db.proof
            with authorization_scope(proof), pytest.raises(ResearchCostUnavailable):
                await db.service.analyze(
                    prepared,
                    client_factory=db.client,
                    cancelled=lambda: fault == "cancel",
                )
            assert not db.client_threads and not db.model_db.transport.requests
            db.model_db.queue.acquire.assert_not_called()
            assert db.payload == frozen and tuple(db.profiles.called) == sources
            db.daily_products.finish.assert_not_called()

    asyncio.run(run())


def test_model_owner_independently_rechecks_saved_collection_after_boundary() -> None:
    async def run() -> None:
        db = AutomaticProductOwner()
        with authorization_scope(db.proof), product_execution_scope(db.product):
            prepared = await db.service.prepare(
                db.start, db.target.original_report_id, db.request
            )
            sources = tuple(db.profiles.called)
            db.payload = b"{}"
            with pytest.raises(ResearchCostUnavailable):
                await db.service.analyze(prepared, client_factory=db.client)
            assert not db.model_db.transport.requests
            assert tuple(db.profiles.called) == sources
            db.model_db.daily_products.settle_bound.assert_not_called()
            db.daily_products.finish.assert_not_called()

    asyncio.run(run())
