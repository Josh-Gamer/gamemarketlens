"""Extension admission validates outside locks and replays without new reservations."""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import patch

import pytest

from game_market_intel.daily_product_usage import ProductAttempt, StageCharge
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.services.product_extension_admission import ExtensionKind
from game_market_intel.storage.persistence_errors import PersistenceConflictError
from game_market_intel.storage.report_history_records import (
    AutomaticReportIntegrityError,
    OwnedAutomaticReportDetail,
)
from game_market_intel.storage.report_history_snapshot import (
    StoredAutomaticReportSnapshot,
)

if TYPE_CHECKING:
    from test_owned_product_request import setup
    from test_report_collection_snapshot import original
    from test_strategy_core import NOW
    from test_strategy_provider import OWNER
else:
    from tests.unit.test_owned_product_request import setup
    from tests.unit.test_report_collection_snapshot import original
    from tests.unit.test_strategy_core import NOW
    from tests.unit.test_strategy_provider import OWNER

REPORT = "report-000000000001"


@pytest.mark.parametrize("kind", ["translation", "strategy"])
def test_extension_binds_exact_owned_original_after_unlocked_validation(
    kind: ExtensionKind,
) -> None:
    service, unit, context = setup()
    snapshot = original(OWNER)
    unit.automatic_reports.read_active_snapshot.return_value = snapshot
    validate = StoredAutomaticReportSnapshot.validate

    def check(value: StoredAutomaticReportSnapshot) -> OwnedAutomaticReportDetail:
        unit.daily_products.lock_execution.assert_not_called()
        unit.__exit__.assert_called_once()
        return validate(value)

    def bind(
        received: ProductExecutionContext, report: str, digest: str
    ) -> ProductAttempt:
        assert received == context and report == REPORT
        reserved = unit.daily_products.reserve.call_args
        candidate = unit.daily_products.reserve.side_effect(
            *reserved.args, **reserved.kwargs
        )
        bound: ProductAttempt = candidate.attempt.bind_original(report, digest, NOW)
        return bound

    unit.daily_products.bind_original.side_effect = bind
    with patch.object(StoredAutomaticReportSnapshot, "validate", check):
        start = service.begin_extension(context, REPORT, kind)
    assert start.attempt.kind == kind and not start.replayed
    assert start.attempt.original is not None
    assert start.attempt.original.content_sha256 == snapshot.validate().json_sha256
    expected = (
        ("language",)
        if kind == "translation"
        else ("strategic_synthesis", "strategic_review")
    )
    assert tuple(row.stage for row in start.attempt.stages) == expected
    assert not start.attempt.successful_report
    unit.research_cost.policy.assert_not_called()
    unit.commit.assert_called_once()
    unit.daily_products.lock_execution.assert_called_once()
    unit.reset_mock()
    unit.daily_products.read.return_value = start.attempt
    replay = service.begin_extension(context, REPORT, kind)
    assert replay.replayed and replay.attempt == start.attempt
    unit.automatic_reports.read_active_snapshot.assert_not_called()
    unit.daily_products.lock_execution.assert_not_called()
    unit.daily_products.reserve.assert_not_called()
    unit.commit.assert_not_called()


@pytest.mark.parametrize("corrupt", [False, True])
def test_deleted_changed_or_invalid_original_never_reserves(corrupt: bool) -> None:
    service, unit, context = setup()
    unit.automatic_reports.read_active_snapshot.side_effect = (
        original(OWNER, corrupt=corrupt),
        original(OWNER, index=2),
    )
    with pytest.raises(
        AutomaticReportIntegrityError if corrupt else PersistenceConflictError
    ):
        service.begin_extension(context, REPORT, "translation")
    unit.daily_products.reserve.assert_not_called()
    unit.commit.assert_not_called()


@pytest.mark.parametrize("changed", ["body", "kind", "original"])
def test_extension_id_cannot_be_rebound(changed: str) -> None:
    service, unit, context = setup()
    candidate = unit.daily_products.reserve.side_effect(
        context.attempt_id,
        context.request_sha256,
        "translation",
        (
            StageCharge(
                stage="language",
                state="planned",
                reserved_units=1,
            ),
        ),
    ).attempt.bind_original(REPORT, "a" * 64, NOW)
    unit.daily_products.read.return_value = candidate
    other = (
        ProductExecutionContext(OWNER, context.attempt_id, "c" * 64)
        if changed == "body"
        else context
    )
    with pytest.raises(PersistenceConflictError):
        service.begin_extension(
            other,
            "report-000000000002" if changed == "original" else REPORT,
            "strategy" if changed == "kind" else "translation",
        )
    unit.daily_products.reserve.assert_not_called()
    unit.commit.assert_not_called()
