"""Authenticated, same-origin inspection of a single reviewed exact lookup."""

from threading import Event

from fastapi import Request
from pydantic import ValidationError
from starlette.responses import JSONResponse, Response

from game_market_intel.authentication.mutation_guard import (
    SessionMutationRequestMetadata,
)

from . import bff_http_common as common
from .bff_lookup_host import Packet
from .bff_report_history_http import safe_report_error
from .bff_report_history_runtime import BffReportHistoryRuntime
from .bff_research_http_common import read_body, validate_json_object
from .bff_strategy import authorize_strategy


async def exact_lookup(
    request: Request,
    runtime: BffReportHistoryRuntime,
    metadata: SessionMutationRequestMetadata,
    length: int | None,
) -> Response:
    raw = await read_body(request, length, limit=65_536)
    validate_json_object(raw, limit=65_536)
    try:
        packet = Packet.model_validate_json(raw)
    except ValidationError:
        raise common.RejectedRequest() from None
    cancelled = Event()

    def execute() -> Response:
        try:
            context = authorize_strategy(runtime, metadata, execute=True, activity=True)
            if isinstance(context, Response):
                return context
            host = runtime.strategy.exact_lookup if runtime.strategy else None
            if host is None or context.user_id != packet.manifest.order.owner_id:
                return safe_report_error(403, "forbidden")
            host.run(
                packet,
                context.user_id,
                context.session_id,
                lambda: not cancelled.is_set(),
            )
            fresh = authorize_strategy(runtime, metadata, execute=True, activity=False)
            if isinstance(fresh, Response):
                return fresh
            if (
                cancelled.is_set()
                or fresh.user_id != context.user_id
                or fresh.session_id != context.session_id
                or fresh.credential_digest != context.credential_digest
                or fresh.policy_version != context.policy_version
            ):
                return safe_report_error(403, "forbidden")
            return JSONResponse(
                {
                    "data": {
                        "status": "closed",
                        "clearance": packet.manifest.order.clearance,
                    },
                    "errors": [],
                    "warnings": [],
                },
                headers=dict(common.SECURITY_HEADERS),
            )
        except Exception:
            return safe_report_error(503, "service_unavailable")

    return await common.await_connected_worker(request, cancelled, execute)
