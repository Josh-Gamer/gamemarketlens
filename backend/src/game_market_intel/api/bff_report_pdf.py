"""Owner-authorized derived PDF, rechecked immediately before private delivery."""

from __future__ import annotations

import asyncio
import threading
from functools import partial

from fastapi import Request
from starlette.responses import Response

from game_market_intel.api import bff_http_common as common
from game_market_intel.api.bff_report_history_models import report_detail
from game_market_intel.api.bff_report_history_runtime import BffReportHistoryRuntime
from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
    bind_session,
)
from game_market_intel.authentication.current_session import (
    SafeAuthenticatedSessionContext,
)
from game_market_intel.authentication.mutation_guard import (
    SessionMutationAuthorizationResult,
    SessionMutationRequestMetadata,
)
from game_market_intel.publication.engine import PdfBusy, PdfCancelled
from game_market_intel.publication.model import PublicationLimit, from_joint
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.storage.persistence_errors import PersistenceNotFoundError


def _pdf(
    runtime: BffReportHistoryRuntime,
    metadata: SessionMutationRequestMetadata,
    report_id: str,
    cancelled: threading.Event,
) -> Response:
    from game_market_intel.api.bff_report_history_http import (
        _failure,
        safe_report_error,
    )

    guard = runtime.authentication.session.mutation_guard
    try:
        authorization = guard.authorize(metadata, business_activity=True)
        if type(authorization) is not SessionMutationAuthorizationResult:
            raise ValueError("PDF authorization is unavailable.")
        if authorization.outcome != "authorized":
            return _failure(authorization.outcome, authorization.cookie_disposition)
        context = authorization.context
        if type(context) is not SafeAuthenticatedSessionContext:
            raise ValueError("PDF authorization is unavailable.")
        bind_session(context)
        detail = runtime.reports.read(context.user_id, report_id)
        projected = report_detail(detail, context.user_id, report_id)
        if type(projected.json_export) is not JointReportExport:
            return safe_report_error(422, "pdf_unsupported")
        with runtime.pdf.lease(cancelled):
            publication = from_joint(
                detail.report_json_bytes,
                exported_at=runtime.pdf_clock(),
            )
            data = runtime.pdf.render(
                publication,
                cancelled,
                owner_user_id=context.user_id,
            )
            if cancelled.is_set():
                raise PdfCancelled()
            # This independent check includes required provider observation,
            # account/deletion/cutoff and current credential-generation semantics.
            release = guard.authorize(metadata, business_activity=False)
            if type(release) is not SessionMutationAuthorizationResult:
                raise ValueError("PDF release authorization is unavailable.")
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
            final = runtime.reports.read(current.user_id, report_id)
            report_detail(final, current.user_id, report_id)
            if (
                final.report_json_bytes != detail.report_json_bytes
                or final.report_markdown_bytes != detail.report_markdown_bytes
                or cancelled.is_set()
            ):
                raise PdfCancelled()
            headers = dict(common.SECURITY_HEADERS)
            headers.update(
                {
                    "Content-Type": "application/pdf",
                    "Content-Length": str(len(data)),
                    "Content-Disposition": (
                        f'attachment; filename="GameMarketLens-{report_id}.pdf"'
                    ),
                }
            )
            return Response(data, headers=headers)
    except PdfBusy:
        return safe_report_error(409, "pdf_busy")
    except PublicationLimit:
        return safe_report_error(422, "pdf_limit")
    except SessionAuthorizationRequired:
        return safe_report_error(401, "authentication_required", clear=True)
    except PersistenceNotFoundError:
        return safe_report_error(404, "report_not_found")
    except Exception:
        return safe_report_error(503, "pdf_unavailable")


async def download_pdf(
    request: Request,
    runtime: BffReportHistoryRuntime,
    metadata: SessionMutationRequestMetadata,
    report_id: str,
) -> Response:
    cancelled = threading.Event()
    task = asyncio.create_task(
        common.await_worker(
            partial(_pdf, runtime, metadata, report_id, cancelled),
        )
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
