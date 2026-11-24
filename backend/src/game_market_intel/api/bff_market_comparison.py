"""Read two saved reports through the active account's publication permissions."""

from __future__ import annotations

import json

from fastapi import Request
from pydantic import ValidationError
from starlette.responses import Response

from game_market_intel.api import bff_http_common as common
from game_market_intel.api.bff_report_history_models import MAX_DETAIL_RESPONSE_BYTES
from game_market_intel.api.bff_report_history_runtime import BffReportHistoryRuntime
from game_market_intel.api.bff_strategy import (
    ReportAuthorizationResponse,
    authorize_strategy,
    strategy_failure,
)
from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.authentication.mutation_guard import (
    SessionMutationRequestMetadata,
)
from game_market_intel.research_reports.market_event_changes import EventComparison
from game_market_intel.research_reports.market_price_changes import SavedPriceComparison
from game_market_intel.research_reports.market_price_chart import SavedChartComparison
from game_market_intel.research_reports.market_selection import (
    MarketObservationOrder,
    SavedMarketSelection,
)


def read_market_comparison(
    runtime: BffReportHistoryRuntime,
    metadata: SessionMutationRequestMetadata,
    selection: SavedMarketSelection,
) -> Response:
    from game_market_intel.api.bff_report_history_http import safe_report_error

    try:
        context = authorize_strategy(runtime, metadata, execute=True, activity=True)
        if isinstance(context, Response):
            return context

        def check() -> None:
            current = authorize_strategy(
                runtime, metadata, execute=False, activity=False
            )
            if isinstance(current, Response):
                raise ReportAuthorizationResponse(current)
            if (
                current.user_id != context.user_id
                or current.session_id != context.session_id
                or current.credential_digest != context.credential_digest
                or current.policy_version != context.policy_version
            ):
                raise SessionAuthorizationRequired()

        strategy = runtime.strategy
        if strategy is None:
            return safe_report_error(503, "service_unavailable")
        first, second = selection.baseline_id, selection.update_id
        comparison: EventComparison | SavedPriceComparison | SavedChartComparison | None
        state = "ready"
        try:
            if selection.scope == "events":
                if strategy.news is None:
                    return safe_report_error(503, "service_unavailable")
                comparison = strategy.news.compare_saved_events(
                    context.user_id,
                    first,
                    second,
                    channel="web",
                    check=lambda _: check(),
                )
            else:
                if selection.scope == "price_chart":
                    comparison = strategy.service.compare_saved_price_charts(
                        context.user_id, first, second
                    )
                else:
                    comparison = strategy.service.compare_saved_prices(
                        context.user_id, first, second
                    )
                if comparison is None:
                    state = "missing_analysis"
        except MarketObservationOrder:
            comparison = None
            state = "update_not_later"

        body = json.dumps(
            {
                "data": {
                    **selection.model_dump(),
                    "state": state,
                    "comparison": comparison.model_dump(mode="json")
                    if comparison
                    else None,
                },
                "warnings": [],
                "errors": [],
            },
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        ).encode("utf-8")
        if len(body) > MAX_DETAIL_RESPONSE_BYTES:
            raise ValueError("Saved comparison response exceeds its bound.")
        check()
        return Response(
            body, media_type="application/json", headers=dict(common.SECURITY_HEADERS)
        )
    except Exception as error:
        return strategy_failure(error)


async def market_comparison_request(
    request: Request,
    runtime: BffReportHistoryRuntime,
    metadata: SessionMutationRequestMetadata,
    report_id: str,
    length: int | None,
) -> Response:
    body = await common.bounded_body(
        request, length, mutation=True, fields=frozenset({"update_id", "scope"})
    )
    try:
        selection = SavedMarketSelection.model_validate(
            {"baseline_id": report_id, **body}
        )
    except ValidationError:
        raise common.RejectedRequest() from None
    return await common.await_worker(
        lambda: read_market_comparison(runtime, metadata, selection)
    )
