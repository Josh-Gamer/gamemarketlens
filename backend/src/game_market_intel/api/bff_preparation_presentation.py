"""Authenticated, bounded artwork for one already verified prepared identity."""

from __future__ import annotations

import asyncio
import threading
from functools import partial
from time import monotonic
from typing import TYPE_CHECKING

from fastapi import APIRouter, Request
from pydantic import TypeAdapter, ValidationError
from starlette.requests import ClientDisconnect
from starlette.responses import Response

from game_market_intel.api import bff_http_common as common
from game_market_intel.api import bff_standing_delivery as delivery
from game_market_intel.api.bff_direct_research_runtime import BffDirectResearchRuntime
from game_market_intel.api.bff_provider_visual import ArtworkReceipt
from game_market_intel.api.bff_research_admission import ResearchAdmissionRejected
from game_market_intel.api.bff_research_http_common import (
    _authorization,
    _Input,
    _metadata,
    completion_authorization,
    read_body,
    safe_research_error,
    validate_json_object,
)
from game_market_intel.authentication.business_session import bind_session
from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.research_reports.joint_selection import JointSelection

if TYPE_CHECKING:
    from game_market_intel.api.bff_direct_research_http import BorrowRuntime

PATH = "/api/v1/game-identities/trial/presentation"
_SELECTION: TypeAdapter[JointSelection] = TypeAdapter(JointSelection)
# Match the whole #image exchange in bffTransport, including admission and waiting.
_IMAGE_EXCHANGE_SECONDS = 60.0


async def _operation(
    runtime: BffDirectResearchRuntime,
    value: _Input,
    selected: JointSelection,
    cancelled: threading.Event,
    deadline: float,
) -> Response:
    context = await common.await_worker(
        partial(_authorization, runtime, value.metadata)
    )
    if isinstance(context, Response):
        return context
    bind_session(context)
    trial = runtime._trial
    if (
        trial is None
        or trial.artwork is None
        or trial.configuration.version != "private-research-v2"
    ):
        return safe_research_error(404, "source_unavailable")
    with runtime.admission.admit("control"), delivery.receiving() as reply:
        manifest = await common.await_worker(
            partial(trial.admission.manifest_selection, context.user_id, selected)
        )
        manifest.require_current(trial.clock())
        artwork = trial.artwork
        receipt = ArtworkReceipt(
            lambda: deadline - monotonic(), selected, manifest, artwork.synthetic
        )
        item = await common.await_worker(
            partial(
                artwork.prepare,
                context.user_id,
                manifest,
                cancelled,
                stage=receipt.stage,
            )
        )
        completed = await completion_authorization(runtime, value.metadata, context)
        if isinstance(completed, Response):
            return completed
        bind_session(completed)
        if cancelled.is_set() or item is None:
            return safe_research_error(404, "source_unavailable")
        image = await common.await_worker(
            partial(artwork.release, item, completed.user_id)
        )
        if cancelled.is_set() or image is None:
            return safe_research_error(404, "source_unavailable")
        response = Response(
            image.data,
            headers={
                **common.SECURITY_HEADERS,
                "Content-Type": "image/jpeg",
                "Content-Length": str(len(image.data)),
                "X-GML-Image-Kind": image.kind,
                "X-GML-Image-Expires": item.presentation.expires_at(),
                "X-GML-Image-Synthetic": "true" if image.synthetic else "false",
            },
        )
        if receipt.handoff is not None:
            # Acknowledge the actual product encoding, never browser display.
            await common.await_worker(
                partial(receipt.deliver, item, image, artwork.clock)
            )
            if reply.challenge is not None:
                challenge = await common.await_worker(reply.header)
                if (
                    cancelled.is_set()
                    or not artwork.await_confirmation(item, challenge)
                    or not reply.in_time()
                ):
                    return safe_research_error(404, "source_unavailable")
                response.headers[delivery.HEADER] = challenge
            elif item.published is None or not item.published.is_set():
                return safe_research_error(404, "source_unavailable")
        # The return to the event loop can outlive the original request or
        # presentation, including on a later read of a published cache entry.
        if (
            cancelled.is_set()
            or monotonic() >= deadline
            or artwork.clock() >= item.ends_at
        ):
            return safe_research_error(404, "source_unavailable")
        return response


async def _owned(
    request: Request,
    runtime: BffDirectResearchRuntime,
    value: _Input,
    selected: JointSelection,
    deadline: float,
) -> Response:
    cancelled = threading.Event()
    task = asyncio.create_task(
        _operation(runtime, value, selected, cancelled, deadline)
    )

    async def observe_disconnect() -> None:
        while not task.done():
            if await request.is_disconnected():
                cancelled.set()
                return
            await asyncio.sleep(0.05)

    watcher = asyncio.create_task(observe_disconnect())
    try:
        return await asyncio.shield(task)
    except asyncio.CancelledError:
        cancelled.set()
        await common.await_owned(lambda: task, check_cancelled=False)
        raise
    finally:
        cancelled.set()
        watcher.cancel()
        await asyncio.gather(watcher, return_exceptions=True)


def build_preparation_presentation_router(
    *,
    expected_origin: str,
    borrow_runtime: BorrowRuntime,
) -> APIRouter:
    router = APIRouter(redirect_slashes=False)

    @router.post(PATH, response_model=None)
    async def handle(request: Request) -> Response:
        deadline = monotonic() + _IMAGE_EXCHANGE_SECONDS
        try:
            async with borrow_runtime() as runtime:
                if (
                    type(runtime) is not BffDirectResearchRuntime
                    or runtime.history.config.expected_origin != expected_origin
                ):
                    return safe_research_error(503, "service_unavailable")
                runtime.require_available()
                value = _metadata(request, runtime, PATH)
                body = await read_body(request, value.content_length)
                validate_json_object(body)
                try:
                    selected = _SELECTION.validate_json(body, strict=True)
                except ValidationError:
                    raise common.RejectedRequest() from None
                return await _owned(request, runtime, value, selected, deadline)
        except common.RejectedRequest as error:
            return safe_research_error(
                error.status, "forbidden" if error.status == 403 else "invalid_request"
            )
        except ClientDisconnect:
            return safe_research_error(400, "invalid_request")
        except ResearchAdmissionRejected as error:
            return safe_research_error(
                error.status,
                "research_rate_limited"
                if error.status == 429
                else "service_unavailable",
            )
        except JointStop:
            return safe_research_error(404, "source_unavailable")
        except Exception:
            return safe_research_error(503, "service_unavailable")

    return router
