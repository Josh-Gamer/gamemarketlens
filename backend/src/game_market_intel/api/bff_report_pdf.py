"""Owner-authorized derived PDF, rechecked immediately before private delivery."""

from __future__ import annotations

import asyncio
import threading
from contextlib import ExitStack
from functools import partial

from fastapi import Request
from starlette.responses import Response

from game_market_intel.api import bff_http_common as common
from game_market_intel.api.bff_report_history_models import report_detail
from game_market_intel.api.bff_report_history_runtime import BffReportHistoryRuntime
from game_market_intel.api.bff_report_languages import LanguageSelection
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
from game_market_intel.publication.download_name import pdf_disposition
from game_market_intel.publication.durable_artwork_pdf import DurablePdfArtwork
from game_market_intel.publication.engine import PdfBusy, PdfCancelled
from game_market_intel.publication.model import PublicationLimit, from_joint
from game_market_intel.publication.private_saved_visual import (
    PrivateSavedVisualDelivery,
)
from game_market_intel.research_reports.competition_artifact import SavedCompetition
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.original_report_language import (
    original_has_language,
)
from game_market_intel.research_reports.strategy_presentation import present_strategy
from game_market_intel.research_reports.strategy_semantic_artifact import (
    SavedSemanticResearch,
)
from game_market_intel.storage.persistence_errors import PersistenceNotFoundError
from game_market_intel.storage.report_history_snapshot import validated_originals


@validated_originals()
def _pdf(
    runtime: BffReportHistoryRuntime,
    metadata: SessionMutationRequestMetadata,
    report_id: str,
    cancelled: threading.Event,
    selection: LanguageSelection | None = None,
    strategy_hash: str | None = None,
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
        presentation = None
        translated = None
        if selection is not None:
            if runtime.translation is None or selection.before is not None:
                raise ValueError("PDF language is unavailable.")
            translated = runtime.translation.read(
                context.user_id,
                report_id,
                language=selection.language,
                revision=selection.revision,
            )
            if translated.saved is None and not original_has_language(
                projected.json_export, selection.language
            ):
                raise ValueError("PDF language has no saved reader version.")
        elif (
            runtime.translation is not None
            and projected.json_export.descriptor.report_language is not None
        ):
            translated = runtime.translation.read(context.user_id, report_id)
        if translated is not None:
            if translated.original != detail.report_json_bytes:
                raise ValueError("PDF translation original is unavailable.")
            presentation = translated.report.presentation
        strategic = (
            runtime.strategy.service.read(context.user_id, report_id)
            if runtime.strategy is not None
            else None
        )
        # Bind the complete versioned projection, including B source/history data.
        saved_strategy = strategic.saved if strategic is not None else None
        current_hash = (
            saved_strategy.analysis_sha256 if saved_strategy is not None else "none"
        )
        if (
            strategy_hash is not None
            and strategy_hash != current_hash
            or strategic is not None
            and strategic.original != detail.report_json_bytes
        ):
            raise PdfCancelled()
        with runtime.pdf.lease(cancelled), ExitStack() as visual_scope:
            publication = from_joint(
                detail.report_json_bytes,
                exported_at=runtime.pdf_clock(),
                presentation=presentation,
                reader_language=selection.language if selection else None,
                strategy=(
                    present_strategy(saved_strategy, now=runtime.pdf_clock())
                    if saved_strategy is not None
                    else None
                ),
            )
            visual = None
            saved_artwork = None
            if (
                isinstance(runtime.saved_visual, PrivateSavedVisualDelivery)
                and runtime.saved_visual.durable_artwork
                and publication.igdb_id is not None
            ):
                saved_artwork = DurablePdfArtwork(
                    runtime.saved_visual,
                    report_id,
                    publication.canonical_sha256,
                    publication.igdb_id,
                    context.user_id,
                )
                visual_scope.callback(saved_artwork.close)
                data = runtime.pdf.render(
                    publication,
                    cancelled,
                    owner_user_id=context.user_id,
                    prepare_assets=saved_artwork.prepare,
                )
            elif runtime.saved_visual is not None and publication.igdb_id is not None:
                visual = visual_scope.enter_context(
                    runtime.saved_visual.lease(
                        "pdf",
                        report_id,
                        publication.canonical_sha256,
                        publication.igdb_id,
                        context.user_id,
                        cancelled,
                    )
                )
                data = runtime.pdf.render(
                    publication,
                    cancelled,
                    owner_user_id=context.user_id,
                    prepare_assets=visual.prepare,
                )
            else:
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
            if strategic is not None:
                assert runtime.strategy is not None
                current_strategy = runtime.strategy.service.read(
                    current.user_id, report_id
                )
                if (
                    current_strategy.original != strategic.original
                    or current_strategy.saved != strategic.saved
                    or current_strategy.saved_receipt != strategic.saved_receipt
                ):
                    raise PdfCancelled()
                if isinstance(current_strategy.saved, SavedSemanticResearch):
                    current_strategy.saved.require_readable(runtime.pdf_clock())
                elif isinstance(current_strategy.saved, SavedCompetition):
                    # Source custody must remain valid when bytes are released.
                    current_strategy.saved.artifact.bundle.require_retained(
                        runtime.pdf_clock()
                    )
            if translated is not None and selection is not None:
                assert runtime.translation is not None
                selected = runtime.translation.read(
                    current.user_id,
                    report_id,
                    language=selection.language,
                    revision=translated.saved.attempt_id if translated.saved else None,
                )
                if (
                    selected.original != translated.original
                    or selected.saved != translated.saved
                ):
                    raise PdfCancelled()
            if (
                final.report_json_bytes != detail.report_json_bytes
                or final.report_markdown_bytes != detail.report_markdown_bytes
                or cancelled.is_set()
                or (
                    visual is not None
                    and visual.bundle.images
                    and not visual.release_permitted()
                )
                or (saved_artwork is not None and not saved_artwork.release_permitted())
            ):
                raise PdfCancelled()
            headers = dict(common.SECURITY_HEADERS)
            headers.update(
                {
                    "Content-Type": "application/pdf",
                    "X-GML-Strategy-SHA256": current_hash,
                    "Content-Length": str(len(data)),
                    "Content-Disposition": pdf_disposition(
                        publication.title,
                        report_id,
                        publication.generated_at,
                        publication.report_language or "en",
                    ),
                }
            )
            if visual is not None:
                from game_market_intel.api.bff_visual_receipt import visual_headers

                headers.update(visual_headers(visual, data))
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
    *,
    selection: LanguageSelection | None = None,
) -> Response:
    hashes = request.headers.getlist("x-gml-strategy-sha256")
    if (
        len(hashes) > 1
        or hashes
        and (
            hashes[0] != "none"
            and (
                len(hashes[0]) != 64
                or any(c not in "0123456789abcdef" for c in hashes[0])
            )
        )
    ):
        raise common.RejectedRequest()
    cancelled = threading.Event()
    task = asyncio.create_task(
        common.await_worker(
            partial(
                _pdf,
                runtime,
                metadata,
                report_id,
                cancelled,
                selection,
                hashes[0] if hashes else None,
            ),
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
