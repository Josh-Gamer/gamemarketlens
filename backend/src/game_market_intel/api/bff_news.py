"""Read owned events and, when explicitly granted, review a retained draft."""

from __future__ import annotations

import hashlib
import json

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
from game_market_intel.research_reports.event_presentation import present_events
from game_market_intel.services.owned_news import NewsView


def read_news(
    runtime: BffReportHistoryRuntime,
    metadata: SessionMutationRequestMetadata,
    report_id: str,
) -> Response:
    try:
        context = authorize_strategy(runtime, metadata, execute=False, activity=True)
        if isinstance(context, Response):
            return context
        service = runtime.strategy.news if runtime.strategy is not None else None

        def read() -> NewsView:
            if service is not None:
                return service.read(context.user_id, report_id)
            # SC42 and historical reports remain readable without querying C tables.
            raw = runtime.reports.read(context.user_id, report_id).report_json_bytes
            return NewsView(raw, None)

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

        view = read()
        presentation = (
            present_events(
                view.saved,
                owner_user_id=context.user_id,
                channel="web",
                now=runtime.pdf_clock(),
                check=check,
            )
            if view.saved is not None
            else None
        )
        if presentation is None:
            check()
        # A delete, changed custody or a different saved version during projection
        # must not release the previously captured result.
        final = read()
        if final != view:
            raise ValueError("Saved news changed during reading.")
        body = json.dumps(
            {
                "data": {
                    "report_id": report_id,
                    "original_sha256": hashlib.sha256(view.original).hexdigest(),
                    **(
                        {"review_status": view.review_status}
                        if view.review_status
                        else {}
                    ),
                    "news": presentation.model_dump(mode="json")
                    if presentation is not None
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
            raise ValueError("Saved news response exceeds its bounded size.")
        return Response(
            body, media_type="application/json", headers=dict(common.SECURITY_HEADERS)
        )
    except Exception as error:
        return strategy_failure(error)


async def news_request(
    request: Request,
    runtime: BffReportHistoryRuntime,
    metadata: SessionMutationRequestMetadata,
    report_id: str,
    length: int | None,
) -> Response:
    await common.bounded_body(request, length, mutation=False)
    return await common.await_worker(lambda: read_news(runtime, metadata, report_id))


async def continue_review_request(
    request: Request,
    runtime: BffReportHistoryRuntime,
    metadata: SessionMutationRequestMetadata,
    report_id: str,
    length: int | None,
) -> Response:
    await common.bounded_body(request, length, mutation=True)

    def execute() -> Response:
        from game_market_intel.api.bff_report_history_http import safe_report_error

        try:
            context = authorize_strategy(runtime, metadata, execute=True, activity=True)
            if isinstance(context, Response):
                return context
            news = runtime.strategy.news if runtime.strategy else None
            if news is None or news.supplement is None:
                return safe_report_error(404, "report_not_found")

            def authorize() -> None:
                fresh = authorize_strategy(
                    runtime, metadata, execute=True, activity=False
                )
                if isinstance(fresh, Response):
                    raise ReportAuthorizationResponse(fresh)
                if (
                    fresh.user_id,
                    fresh.session_id,
                    fresh.credential_digest,
                    fresh.policy_version,
                ) != (
                    context.user_id,
                    context.session_id,
                    context.credential_digest,
                    context.policy_version,
                ):
                    raise SessionAuthorizationRequired()

            if news.supplement.status(context.user_id, report_id) is None:
                return safe_report_error(404, "report_not_found")
            status = news.supplement.execute(
                context.user_id, report_id, authorize=authorize
            )
            authorize()
            return Response(
                json.dumps({"data": {"status": status}, "warnings": [], "errors": []}),
                media_type="application/json",
                headers=dict(common.SECURITY_HEADERS),
            )
        except Exception as error:
            return strategy_failure(error)

    return await common.await_worker(execute)
