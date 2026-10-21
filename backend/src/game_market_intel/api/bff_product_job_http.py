"""Owned queue lookup and explicit actions; no worker or provider dispatch."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from contextlib import AbstractAsyncContextManager
from functools import partial
from typing import Literal

from fastapi import APIRouter, Request
from starlette.requests import ClientDisconnect
from starlette.responses import Response

from game_market_intel.api import bff_http_common as common
from game_market_intel.api.bff_direct_research_runtime import BffDirectResearchRuntime
from game_market_intel.api.bff_product_status import (
    job_status_response,
    metadata,
    read_status,
    request_identity,
)
from game_market_intel.api.bff_research_http_common import (
    _authorization,
    _metadata,
    completion_authorization,
    read_body,
    safe_research_error,
    validate_json_object,
)
from game_market_intel.api.bff_session_runtime import canonical_origin
from game_market_intel.authentication.business_session import bind_session
from game_market_intel.storage.persistence_errors import PersistenceNotFoundError

type JobAction = Literal["cancel", "reauthorize"]
type BorrowRuntime = Callable[[], AbstractAsyncContextManager[BffDirectResearchRuntime]]


async def mutate_job(
    runtime: BffDirectResearchRuntime, request: Request, action: JobAction
) -> Response:
    identity = request_identity(request)
    path = f"/api/v1/research-products/{identity}/{action}"
    value = _metadata(request, runtime, path)
    # Actions have no private input, owner override or configurable deadline.
    if validate_json_object(await read_body(request, value.content_length)):
        raise common.RejectedRequest()
    before = await common.await_worker(
        partial(_authorization, runtime, value.metadata, business_activity=True)
    )
    if isinstance(before, Response):
        return before
    bind_session(before)
    products = runtime.history.products
    jobs = (products.retained_jobs or products.jobs) if products is not None else None
    if jobs is None:
        return safe_research_error(503, "service_unavailable")
    command = jobs.cancel if action == "cancel" else jobs.reauthorize
    job = await common.await_owned(
        lambda: common.await_worker(partial(command, before.user_id, identity))
    )
    after = await completion_authorization(runtime, value.metadata, before)
    if isinstance(after, Response):
        return after
    if job is None:
        raise PersistenceNotFoundError()
    return job_status_response(job)


def build_product_job_router(
    *, expected_origin: str, borrow_runtime: BorrowRuntime
) -> APIRouter:
    if not canonical_origin(expected_origin) or not callable(borrow_runtime):
        raise ValueError("Product queue router configuration is invalid.")
    router = APIRouter(redirect_slashes=False)

    def endpoint(action: JobAction | None) -> Callable[[Request], Awaitable[Response]]:
        async def handle(request: Request) -> Response:
            try:
                async with borrow_runtime() as runtime:
                    if (
                        type(runtime) is not BffDirectResearchRuntime
                        or runtime.history.config.expected_origin != expected_origin
                    ):
                        return safe_research_error(503, "service_unavailable")
                    runtime.require_available()
                    if action is None:
                        value = metadata(request, runtime, list_jobs=True)
                        return await common.await_worker(
                            partial(read_status, runtime, value)
                        )
                    return await mutate_job(runtime, request, action)
            except common.RejectedRequest as error:
                return safe_research_error(
                    error.status,
                    "forbidden" if error.status == 403 else "invalid_request",
                )
            except ClientDisconnect:
                return safe_research_error(400, "invalid_request")
            except PersistenceNotFoundError:
                return safe_research_error(404, "research_product_unavailable")
            except Exception as error:
                from game_market_intel.api.bff_direct_research_http import (
                    _service_failure,
                )

                return _service_failure(error)

        return handle

    router.add_api_route(
        "/api/v1/research-products",
        endpoint(None),
        methods=["GET"],
        name="owned_product_jobs",
        response_model=None,
    )
    actions: tuple[JobAction, ...] = ("cancel", "reauthorize")
    for action in actions:
        router.add_api_route(
            "/api/v1/research-products/{request_id}/" + action,
            endpoint(action),
            methods=["POST"],
            name="owned_product_job_" + action,
            response_model=None,
        )
    return router
