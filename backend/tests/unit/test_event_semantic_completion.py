"""Saved semantic exclusions keep valid content and fees without full success."""

from dataclasses import replace
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any
from unittest.mock import MagicMock, patch
from uuid import UUID

import pytest

from game_market_intel.daily_product_usage import (
    DailyUsage,
    ProductAttempt,
    ProductExecutionBinding,
    VerifiedProductResult,
)
from game_market_intel.research_reports.event_presentation import present_events
from game_market_intel.research_reports.model_execution import ModelRequestBinding
from game_market_intel.services.owned_product_completion import (
    OwnedProductCompletionService,
)
from game_market_intel.storage.persistence_errors import PersistenceConflictError
from game_market_intel.storage.report_history_snapshot import (
    StoredAutomaticReportSnapshot,
)

if TYPE_CHECKING:
    from test_event_semantic_saved import semantic_saved
    from test_strategy_mixed_events import saved_case
else:
    from tests.unit.test_event_semantic_saved import semantic_saved
    from tests.unit.test_strategy_mixed_events import saved_case


@pytest.mark.parametrize("fault", [None, "subject", "relation"])
def test_saved_semantics_drive_success_and_reader_notes(fault: str | None) -> None:
    def reviewed(source: str, **options: Any) -> Any:
        assert not any(options.values())
        return semantic_saved(source, fault=fault)

    with patch("tests.unit.test_event_snapshot.reviewed", side_effect=reviewed):
        canonical, snapshot, receipt, saved, _ = saved_case()
    current: ProductAttempt = snapshot.news.attempt
    # This old root fixture predates bound root-role receipts. Supply exact
    # synthetic bindings; every C/source/completion receipt remains validated.
    assert tuple(stage.stage for stage in current.stages[:2]) == (
        "extraction",
        "synthesis",
    )
    stages = tuple(
        stage.model_copy(
            update={
                "claimed_at": stage.dispatched_at,
                "execution": ProductExecutionBinding(
                    kind="research",
                    request=ModelRequestBinding(
                        operation_id=UUID(int=850),
                        stage="extraction" if index == 0 else "synthesis",
                        model=stage.cost_policy.model,
                        request_sha256=("6" if index == 0 else "7") * 64,
                    ),
                ),
            }
        )
        if index < 2 and stage.cost_policy is not None
        else stage
        for index, stage in enumerate(current.stages)
    )
    current = ProductAttempt.model_validate_json(
        current.model_copy(update={"stages": stages}).model_dump_json()
    )
    snapshot = replace(snapshot, news=replace(snapshot.news, attempt=current))
    context, owner = snapshot.product, current.owner_user_id
    assert context is not None and current.original is not None
    now = receipt.updated_at
    assert (
        snapshot.validate(receipt.report_id, receipt, canonical=canonical, now=now)
        == saved
    )
    original = StoredAutomaticReportSnapshot({}, (), owner)
    detail = SimpleNamespace(
        report=SimpleNamespace(
            owner_user_id=owner, report_family="joint_game_evidence"
        ),
        json_sha256=current.original.content_sha256,
        report_json_bytes=canonical,
    )
    uow = MagicMock()
    uow.owner_user_id = owner
    uow.__enter__.return_value = uow
    uow.__exit__.return_value = False
    uow.automatic_reports.read_active_snapshot.return_value = original
    uow.daily_products.read.side_effect = lambda _: current
    uow.strategy.read_product_snapshot.return_value = (snapshot, receipt)
    uow.daily_products.saved_verification_time.return_value = now

    def complete(result: VerifiedProductResult) -> ProductAttempt:
        nonlocal current
        current = current.complete(result, now)
        return current

    uow.daily_products.complete.side_effect = complete
    before = DailyUsage.from_attempts(owner, current.window, (current,))
    with (
        patch.object(StoredAutomaticReportSnapshot, "validate", return_value=detail),
        patch("game_market_intel.storage.news_strategy_snapshot.datetime") as clock,
    ):
        clock.now.return_value = now
        service = OwnedProductCompletionService(MagicMock(return_value=uow))
        if fault is not None:
            with pytest.raises(PersistenceConflictError):
                service.finish(context, None)
            uow.daily_products.complete.assert_not_called()
            uow.commit.assert_not_called()
        else:
            assert service.finish(context, None) == current
            uow.daily_products.complete.assert_called_once()
    after = DailyUsage.from_attempts(owner, current.window, (current,))
    assert after.successful_reports == int(fault is None)
    assert after.paid_attempts == before.paid_attempts == 1
    assert after.spent_units == before.spent_units
    for channel in ("web", "pdf"):
        view = present_events(
            saved.artifact.bundle.news,
            owner_user_id=owner,
            channel=channel,
            now=now,
            check=lambda: None,
        )
        assert view.events
        assert all(
            row.subject_review == "named_subject_and_relation" for row in view.events
        )
        assert view.excluded_events == int(fault == "subject")
        assert sum(row.relation_omitted for row in view.events) == int(
            fault == "relation"
        )
