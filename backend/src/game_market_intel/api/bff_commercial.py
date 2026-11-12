"""Private saved commercial reader; never acquire sources or dispatch models."""

from __future__ import annotations

import hashlib
import json
from functools import partial

from fastapi import Request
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
from game_market_intel.services.owned_commercial import CommercialView


def read_commercial(
    runtime: BffReportHistoryRuntime,
    metadata: SessionMutationRequestMetadata,
    report_id: str,
) -> Response:
    try:
        context = authorize_strategy(runtime, metadata, execute=False, activity=True)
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

        service = runtime.strategy.commercial if runtime.strategy is not None else None
        if service is not None:
            view = service.read(context.user_id, report_id, channel="web", check=check)
        else:
            # Compatibility reads never query a commercial table on older schemas.
            original = runtime.reports.read(
                context.user_id, report_id
            ).report_json_bytes
            check()
            final = runtime.reports.read(context.user_id, report_id).report_json_bytes
            if final != original:
                raise ValueError("Saved original changed during commercial reading.")
            view = CommercialView(final, None)
        check()
        body = json.dumps(
            {
                "data": {
                    "report_id": report_id,
                    "original_sha256": hashlib.sha256(view.original).hexdigest(),
                    "commercial": None
                    if view.saved is None
                    else view.saved.model_dump(mode="json"),
                },
                "warnings": [],
                "errors": [],
            },
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        ).encode("utf-8")
        if len(body) > MAX_DETAIL_RESPONSE_BYTES:
            raise ValueError("Commercial reader response exceeds its bound.")
        return Response(
            body, media_type="application/json", headers=dict(common.SECURITY_HEADERS)
        )
    except Exception as error:
        return strategy_failure(error)


async def commercial_request(
    request: Request,
    runtime: BffReportHistoryRuntime,
    metadata: SessionMutationRequestMetadata,
    report_id: str,
    length: int | None,
) -> Response:
    await common.bounded_body(request, length, mutation=False)
    return await common.await_worker(
        partial(read_commercial, runtime, metadata, report_id)
    )
