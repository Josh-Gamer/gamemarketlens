"""Private presentation release after independent session and original rechecks."""

from __future__ import annotations

import asyncio
import hashlib
import threading
from contextlib import ExitStack
from typing import TYPE_CHECKING

from fastapi import Request
from starlette.responses import Response

from game_market_intel.api import bff_http_common as common
from game_market_intel.api.bff_report_history_models import report_detail
from game_market_intel.api.bff_report_history_runtime import BffReportHistoryRuntime
from game_market_intel.api.bff_visual_receipt import saved_image_headers, visual_headers
from game_market_intel.api.request_diagnostics import diagnostic_stage
from game_market_intel.authentication.business_session import bind_session
from game_market_intel.authentication.current_session import (
    SafeAuthenticatedSessionContext,
)
from game_market_intel.authentication.mutation_guard import (
    SessionMutationAuthorizationResult,
    SessionMutationRequestMetadata,
)
from game_market_intel.publication.image_layout import BodyImageSlot
from game_market_intel.publication.saved_image_read import (
    SavedImageInvalid,
    SavedImageRead,
    SavedImageState,
)
from game_market_intel.publication.saved_visual import VisualPreparation
from game_market_intel.publication.visual_diagnostics import visual_event, visual_step
from game_market_intel.publication.visual_identity import bound_visual_game_id
from game_market_intel.publication.web_images import WebPresentation
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.storage.report_history_records import OwnedAutomaticReportDetail
from game_market_intel.storage.report_history_snapshot import validated_originals

if TYPE_CHECKING:
    from game_market_intel.api.bff_report_history_http import _Input


async def prepare_presentation(
    request: Request,
    runtime: BffReportHistoryRuntime,
    value: _Input,
) -> Response:
    from game_market_intel.api.bff_report_history_http import _operation

    cancelled = threading.Event()

    def render() -> Response:
        with validated_originals():
            return _operation(runtime, value, "presentation", cancelled)

    task = asyncio.create_task(common.await_worker(render))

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


def private_presentation(
    runtime: BffReportHistoryRuntime,
    metadata: SessionMutationRequestMetadata,
    context: SafeAuthenticatedSessionContext,
    detail: OwnedAutomaticReportDetail,
    report: JointReportExport,
    cancelled: threading.Event | None = None,
    *,
    thumbnail: bool = False,
    saved_only: bool = False,
    section: BodyImageSlot | None = None,
) -> Response:
    from game_market_intel.api.bff_report_history_http import safe_report_error
    from game_market_intel.publication.private_saved_visual import (
        PrivateSavedVisualDelivery,
    )

    # SC42 owns first preparation in the task or explicit recovery endpoint.
    # Older browser initial-result flags cannot dispatch a second acquisition.
    saved_only = (
        saved_only
        or section is not None
        or (
            isinstance(runtime.saved_visual, PrivateSavedVisualDelivery)
            and runtime.saved_visual.durable_artwork
        )
    )
    # Artwork follows an admitted IGDB binding, never a native numeric lookalike.
    game_id = bound_visual_game_id(report)
    if game_id is None:
        visual_event("configuration", "identity_unbound")
        return safe_report_error(
            404, "image_not_saved" if saved_only else "report_not_found"
        )
    cancel = cancelled if cancelled is not None else threading.Event()
    with ExitStack() as scope:
        visual = None
        saved_read = None
        presentation = runtime.web_presentation
        if saved_only:
            if runtime.saved_visual is None:
                return safe_report_error(404, "image_not_saved")
            diagnostic_stage("visual_configuration")
            saved_read = runtime.saved_visual.read_saved(
                "web",
                detail.report.report_id,
                hashlib.sha256(detail.report_json_bytes).hexdigest(),
                game_id,
                context.user_id,
            )
            scope.callback(saved_read.close)
            try:
                state = saved_read.load()
            except SavedImageInvalid:
                return safe_report_error(502, "image_invalid")
            if state != "available":
                return _saved_error(state)
            presentation = saved_read.presentation()
            scope.callback(presentation.close)
        elif runtime.saved_visual is not None:
            diagnostic_stage("visual_configuration")
            with visual_step("configuration"):
                visual = scope.enter_context(
                    runtime.saved_visual.lease(
                        "web",
                        detail.report.report_id,
                        hashlib.sha256(detail.report_json_bytes).hexdigest(),
                        game_id,
                        context.user_id,
                        cancel,
                    )
                )
            diagnostic_stage("visual_preparation")
            bundle = visual.prepare()
            presentation = WebPresentation(visual.web_release(), bundle)
            scope.callback(presentation.close)
        if presentation is None:
            visual_event("configuration", "presentation_absent")
            return safe_report_error(404, "report_not_found")
        diagnostic_stage("visual_release")
        response = _release_presentation(
            runtime,
            metadata,
            context,
            detail,
            report,
            presentation,
            visual,
            cancel,
            thumbnail=thumbnail,
            section=section,
            saved_read=saved_read,
        )
        return response


def _saved_error(state: SavedImageState) -> Response:
    from game_market_intel.api.bff_report_history_http import safe_report_error

    if state == "not_saved":
        return safe_report_error(404, "image_not_saved")
    if state == "expired":
        return safe_report_error(410, "image_expired")
    if state == "denied":
        # Image permission is local to this resource; session denial remains 401/403.
        return safe_report_error(409, "image_denied")
    if state == "changed":
        return safe_report_error(409, "image_changed")
    return safe_report_error(503, "image_read_unavailable")


@visual_step("release")
def _release_presentation(
    runtime: BffReportHistoryRuntime,
    metadata: SessionMutationRequestMetadata,
    context: SafeAuthenticatedSessionContext,
    detail: OwnedAutomaticReportDetail,
    report: JointReportExport,
    presentation: WebPresentation,
    visual: VisualPreparation | None,
    cancelled: threading.Event,
    *,
    thumbnail: bool = False,
    section: BodyImageSlot | None = None,
    saved_read: SavedImageRead | None = None,
) -> Response:
    from game_market_intel.api.bff_report_history_http import (
        _failure,
        safe_report_error,
    )

    game_id = bound_visual_game_id(report)
    if game_id is None:
        return safe_report_error(404, "report_not_found")
    digest = hashlib.sha256(detail.report_json_bytes).hexdigest()
    image = presentation.select(
        game_id,
        digest,
        runtime.pdf_clock(),
        context.user_id,
        thumbnail=thumbnail,
        section=section,
    )
    release = runtime.authentication.session.mutation_guard.authorize(
        metadata,
        business_activity=False,
    )
    if type(release) is not SessionMutationAuthorizationResult:
        raise ValueError("Presentation authorization is unavailable.")
    if release.outcome != "authorized":
        return _failure(release.outcome, release.cookie_disposition)
    current = release.context
    if type(current) is not SafeAuthenticatedSessionContext or (
        current.user_id != context.user_id
        or current.session_id != context.session_id
        or current.credential_digest != context.credential_digest
        or current.policy_version != context.policy_version
    ):
        return safe_report_error(401, "authentication_required", clear=True)
    bind_session(current)
    final = runtime.reports.read(current.user_id, detail.report.report_id)
    report_detail(final, current.user_id, detail.report.report_id)
    denial = None
    if (
        final.report_json_bytes != detail.report_json_bytes
        or final.report_markdown_bytes != detail.report_markdown_bytes
    ):
        denial = "original_changed"
    elif cancelled.is_set():
        denial = "cancelled"
    elif visual is not None and not visual.release_permitted():
        denial = "release_denied"
    elif not presentation.permits(
        game_id, digest, runtime.pdf_clock(), current.user_id
    ):
        denial = "inactive"
    if denial is not None:
        visual_event("release", denial)
        if saved_read is not None:
            if denial == "cancelled":
                return safe_report_error(409, "image_cancelled")
            if denial == "original_changed":
                return safe_report_error(409, "image_changed")
            state = saved_read.recheck()
            return (
                _saved_error(state)
                if state != "available"
                else safe_report_error(409, "image_denied")
            )
        return safe_report_error(404, "report_not_found")
    if saved_read is not None:
        state = saved_read.recheck()
        if state != "available":
            return _saved_error(state)
        if image is None:
            visual_event("release", "no_image")
            if section is not None:
                return safe_report_error(404, "image_not_saved")
            return safe_report_error(502, "image_invalid")
    if image is None:
        visual_event("release", "no_image")
        response = safe_report_error(404, "report_not_found")
        if visual is not None:
            response.headers.update(visual_headers(visual, bytes(response.body)))
        return response
    visual_event("release", "image_ready", byte_count=len(image.data))
    headers = dict(common.SECURITY_HEADERS)
    if visual is not None:
        headers.update(visual_headers(visual, image.data))
    if saved_read is not None:
        headers.update(
            saved_image_headers(
                saved_read, image.data, expires=presentation.expires_at()
            )
        )
    headers["X-GML-Image-Report-SHA256"] = digest
    headers.update(
        {
            "Content-Type": "image/jpeg",
            "Content-Length": str(len(image.data)),
            "X-GML-Image-Kind": image.kind,
            "X-GML-Image-Expires": presentation.expires_at(),
            "X-GML-Image-Synthetic": "true" if image.synthetic else "false",
        }
    )
    return Response(image.data, headers=headers)
