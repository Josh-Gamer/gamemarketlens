"""Read two saved reports through the active account's publication permissions."""

from __future__ import annotations

import json

from fastapi import Request
from pydantic import ValidationError
from starlette.responses import Response

from game_market_intel.api import bff_http_common as common
from game_market_intel.api.bff_market_versions import (
    MarketCommand,
    command_adapter,
    market_result,
)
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
from game_market_intel.services.market_comparison import MarketVersionUnavailable


def read_market_comparison(
    runtime: BffReportHistoryRuntime,
    metadata: SessionMutationRequestMetadata,
    command: MarketCommand,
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
        data = market_result(context.user_id, strategy, command, check)
        body = json.dumps(
            {"data": data, "warnings": [], "errors": []},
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
    except MarketVersionUnavailable:
        return safe_report_error(409, "market_version_unavailable")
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
        request,
        length,
        mutation=True,
        fields=frozenset(
            {
                "action",
                "update_id",
                "scope",
                "version_sha256",
                "after",
                "operation",
                "library",
            }
        ),
    )
    try:
        command = command_adapter.validate_python(
            {"action": "compare", "baseline_id": report_id, **body}
        )
    except ValidationError:
        raise common.RejectedRequest() from None
    return await common.await_worker(
        lambda: read_market_comparison(runtime, metadata, command)
    )
