"""Browser-independent first image preparation and retained partial report output."""

from __future__ import annotations

import asyncio
from threading import Event
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, MagicMock, Mock, patch

import pytest

from game_market_intel.api.bff_product_job_artwork import prepare_product_artwork
from game_market_intel.product_job_execution import product_job_execution_scope
from game_market_intel.publication.artwork_status import ArtworkStatus
from game_market_intel.publication.private_saved_visual import (
    PrivateSavedVisualDelivery,
)
from game_market_intel.storage.report_history_snapshot import (
    StoredAutomaticReportSnapshot,
)

if TYPE_CHECKING:
    from test_bff_product_job_operation import report_case
    from test_product_job_extension import saved as saved
    from test_strategy_core import NOW
else:
    from tests.unit.test_bff_product_job_operation import report_case
    from tests.unit.test_product_job_extension import saved as saved
    from tests.unit.test_strategy_core import NOW


@pytest.mark.parametrize("enabled", [False, True])
@pytest.mark.parametrize("web_state", ["not_started", "ready", "unknown", "expired"])
def test_background_prepares_only_unused_original_allowances(
    saved: tuple[StoredAutomaticReportSnapshot, ...], enabled: bool, web_state: str
) -> None:
    case = report_case(saved)
    delivery = MagicMock(spec=PrivateSavedVisualDelivery)
    delivery.durable_artwork = enabled
    case.runtime.history.saved_visual = delivery
    delivery.admission = Mock()
    delivery.admission.artwork_status.side_effect = [
        ArtworkStatus.model_validate(dict(state=web_state, can_prepare=False)),
        ArtworkStatus(state="not_started", can_prepare=False),
    ]
    check = Mock()
    cancel = Event()
    prepare_product_artwork(
        case.runtime.history,
        case.claim.context.owner_user_id,
        case.detail.report.report_id,
        case.detail.json_sha256,
        cancel,
        check,
    )
    uses = [call.args[0] for call in delivery.lease.call_args_list]
    assert uses == (
        (["web"] if web_state == "not_started" else []) + ["pdf"] if enabled else []
    )
    for call in delivery.lease.call_args_list:
        assert call.args[1:3] == (case.detail.report.report_id, case.detail.json_sha256)
        assert call.args[4:] == (case.claim.context.owner_user_id, cancel)
    preparation = delivery.lease.return_value.__enter__.return_value
    assert preparation.prepare.call_count == len(uses)
    assert bool(check.call_count) == enabled


@pytest.mark.parametrize("failure", ["web", "fence", "original"])
def test_image_failure_is_local_but_original_or_execution_loss_stops_work(
    saved: tuple[StoredAutomaticReportSnapshot, ...], failure: str
) -> None:
    case = report_case(saved)
    delivery = MagicMock(spec=PrivateSavedVisualDelivery)
    delivery.durable_artwork = True
    case.runtime.history.saved_visual = delivery
    delivery.admission = Mock()
    delivery.admission.artwork_status.return_value = ArtworkStatus(
        state="not_started",
        can_prepare=False,
    )
    check = Mock()
    if failure == "web":
        delivery.lease.return_value.__enter__.return_value.prepare.side_effect = [
            ValueError("synthetic image fetch failed"),
            None,
        ]
    elif failure == "fence":
        check.side_effect = [None, None, ValueError("synthetic fence lost")]
    args = (
        case.runtime.history,
        case.claim.context.owner_user_id,
        case.detail.report.report_id,
        "b" * 64 if failure == "original" else case.detail.json_sha256,
        Event(),
        check,
    )
    if failure == "web":
        prepare_product_artwork(*args)
        uses = [call.args[0] for call in delivery.lease.call_args_list]
        assert uses == ["web", "pdf"]
    else:
        with pytest.raises(ValueError):
            prepare_product_artwork(*args)
        assert delivery.lease.call_count == int(failure == "fence")
    case.runtime.history.reports.publish.assert_not_called()
    case.runtime.history.products.completion.finish.assert_not_called()


def test_images_run_after_saved_original_before_optional_analysis_failure(
    saved: tuple[StoredAutomaticReportSnapshot, ...],
) -> None:
    async def run() -> None:
        case = report_case(saved, "zh-CN")
        calls = []

        def images(*args: object) -> None:
            case.runtime.history.reports.publish.assert_called_once()
            assert args[1:4] == (
                case.claim.context.owner_user_id,
                case.detail.report.report_id,
                case.detail.json_sha256,
            )
            calls.append("images")

        async def strategy(*args: object, **kwargs: object) -> None:
            calls.append("strategy")
            raise ValueError("synthetic optional analysis failed")

        with (
            product_job_execution_scope(
                case.claim.lease, case.claim.authorization, now=NOW
            ),
            patch(
                "game_market_intel.api.bff_product_job_operation.prepare_product_artwork",
                side_effect=images,
            ),
            patch(
                "game_market_intel.api.bff_product_job_operation.execute_initial_product_strategy",
                new=AsyncMock(side_effect=strategy),
            ),
        ):
            with pytest.raises(ValueError, match="synthetic optional"):
                await case.operation(case.claim, case.product, Event())
        assert calls == ["images", "strategy"]
        case.runtime.history.products.completion.finish.assert_not_called()
        case.runtime.history.translation.execute.assert_not_called()

    asyncio.run(run())
