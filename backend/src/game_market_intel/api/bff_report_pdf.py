"""Owner-authorized derived PDF, rechecked immediately before private delivery."""

from __future__ import annotations

import asyncio
import hashlib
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
from game_market_intel.publication.appendix import saved_evidence_url
from game_market_intel.publication.commercial import (
    PublicationCommercial,
    valid_selection,
)
from game_market_intel.publication.commercial import selection as commercial_selection
from game_market_intel.publication.download_name import pdf_disposition
from game_market_intel.publication.durable_artwork_pdf import DurablePdfArtwork
from game_market_intel.publication.engine import PdfBusy, PdfCancelled
from game_market_intel.publication.model import PublicationLimit, from_joint
from game_market_intel.publication.news import PublicationNews
from game_market_intel.publication.private_saved_visual import (
    PrivateSavedVisualDelivery,
)
from game_market_intel.research_reports.competition_artifact import SavedCompetition
from game_market_intel.research_reports.event_presentation import present_events
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.original_report_language import (
    original_has_language,
)
from game_market_intel.research_reports.report_language import ReportLanguage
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
    news_hash: str | None = None,
    commercial_revision: str | None = None,
    original: bool = False,
    reviewed_language: ReportLanguage | None = None,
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
        if original and selection is not None:
            raise ValueError("Original PDF cannot select a translation.")
        reviewed = None
        if reviewed_language is not None:
            if (
                original
                or selection is not None
                or runtime.strategy is None
                or not runtime.strategy.reviewed_reading
            ):
                return safe_report_error(404, "report_not_found")
            reviewed = runtime.reports.reviewed_reading(
                context.user_id, report_id, reviewed_language, detail.report_json_bytes
            )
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
            not original
            and reviewed is None
            and runtime.translation is not None
            and projected.json_export.descriptor.report_language is not None
        ):
            translated = runtime.translation.read(context.user_id, report_id)
        if translated is not None:
            if translated.original != detail.report_json_bytes:
                raise ValueError("PDF translation original is unavailable.")
            presentation = translated.report.presentation
        strategic = (
            runtime.strategy.service.read(context.user_id, report_id)
            if runtime.strategy is not None and reviewed is None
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
        news_service = (
            runtime.strategy.news
            if runtime.strategy is not None and reviewed is None
            else None
        )
        news_view = (
            news_service.read(context.user_id, report_id)
            if news_service is not None
            else None
        )
        saved_news = news_view.saved if news_view is not None else None
        current_news_hash = saved_news.sha256 if saved_news is not None else "none"
        if (
            news_hash is not None
            and news_hash != current_news_hash
            or news_view is not None
            and news_view.original != detail.report_json_bytes
        ):
            raise PdfCancelled()

        def check_news() -> None:
            if cancelled.is_set():
                raise PdfCancelled()
            checked = guard.authorize(metadata, business_activity=False)
            if (
                type(checked) is not SessionMutationAuthorizationResult
                or checked.outcome != "authorized"
                or type(checked.context) is not SafeAuthenticatedSessionContext
                or checked.context.user_id != context.user_id
                or checked.context.session_id != context.session_id
                or checked.context.credential_digest != context.credential_digest
                or checked.context.policy_version != context.policy_version
            ):
                raise SessionAuthorizationRequired()

        news_projection = (
            present_events(
                saved_news,
                owner_user_id=context.user_id,
                channel="pdf",
                now=runtime.pdf_clock(),
                check=check_news,
            )
            if saved_news is not None
            else None
        )
        commercial_service = (
            runtime.strategy.commercial
            if runtime.strategy is not None and reviewed is None
            else None
        )
        commercial_view = (
            commercial_service.read(
                context.user_id, report_id, channel="pdf", check=check_news
            )
            if commercial_service is not None
            else None
        )
        saved_commercial = (
            commercial_view.saved if commercial_view is not None else None
        )
        current_commercial = commercial_selection(saved_commercial)
        if (
            commercial_revision is not None
            and commercial_revision != current_commercial
            or commercial_view is not None
            and commercial_view.original != detail.report_json_bytes
        ):
            raise PdfCancelled()
        with runtime.pdf.lease(cancelled), ExitStack() as visual_scope:
            publication = from_joint(
                detail.report_json_bytes,
                exported_at=runtime.pdf_clock(),
                presentation=presentation,
                reader_language=selection.language if selection else None,
                reviewed=reviewed,
                saved_evidence_url=saved_evidence_url(
                    runtime.config.expected_origin,
                    report_id,
                    selection.language
                    if selection
                    else None
                    if original
                    else projected.json_export.descriptor.report_language,
                    translated.saved.attempt_id
                    if translated is not None and translated.saved is not None
                    else None,
                ),
                commercial=(
                    PublicationCommercial(
                        report_id=report_id, presentation=saved_commercial
                    )
                    if saved_commercial is not None
                    else None
                ),
                event_review_not_run=news_view is not None
                and news_view.review_status == "not_run",
                news=(
                    PublicationNews(
                        report_id=report_id,
                        original_sha256=hashlib.sha256(
                            detail.report_json_bytes
                        ).hexdigest(),
                        presentation=news_projection,
                    )
                    if news_projection is not None
                    else None
                ),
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
            elif reviewed is not None:
                from game_market_intel.publication.assets import AssetBundle

                data = runtime.pdf.render(
                    publication,
                    cancelled,
                    owner_user_id=context.user_id,
                    prepare_assets=AssetBundle,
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
            if (
                reviewed is not None
                and runtime.reports.reviewed_reading(
                    current.user_id,
                    report_id,
                    reviewed.language,
                    final.report_json_bytes,
                )
                != reviewed
            ):
                raise PdfCancelled()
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
            if news_service is not None:
                latest_news = news_service.read(current.user_id, report_id)
                if latest_news != news_view:
                    raise PdfCancelled()
                if (
                    latest_news.saved is not None
                    and present_events(
                        latest_news.saved,
                        owner_user_id=current.user_id,
                        channel="pdf",
                        now=runtime.pdf_clock(),
                        check=check_news,
                    )
                    != news_projection
                ):
                    raise PdfCancelled()
            if commercial_service is not None:
                latest_commercial = commercial_service.read(
                    current.user_id, report_id, channel="pdf", check=check_news
                )
                if latest_commercial != commercial_view:
                    raise PdfCancelled()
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
                    "X-GML-News-SHA256": current_news_hash,
                    "X-GML-Commercial-Selection": current_commercial,
                    "Content-Length": str(len(data)),
                    "Content-Disposition": pdf_disposition(
                        publication.title,
                        report_id,
                        publication.generated_at,
                        "original" if original else publication.report_language or "en",
                    ),
                }
            )
            if reviewed is not None:
                headers["X-GML-Reviewed-Edition"] = reviewed.edition_sha256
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
    original: bool = False,
    reviewed_language: ReportLanguage | None = None,
) -> Response:
    commercial_revisions = request.headers.getlist("x-gml-commercial-selection")
    if len(commercial_revisions) > 1 or (
        commercial_revisions and not valid_selection(commercial_revisions[0])
    ):
        raise common.RejectedRequest()
    news_hashes = request.headers.getlist("x-gml-news-sha256")
    if (
        len(news_hashes) > 1
        or news_hashes
        and (
            news_hashes[0] != "none"
            and (
                len(news_hashes[0]) != 64
                or any(c not in "0123456789abcdef" for c in news_hashes[0])
            )
        )
    ):
        raise common.RejectedRequest()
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
                news_hashes[0] if news_hashes else None,
                commercial_revisions[0] if commercial_revisions else None,
                original,
                reviewed_language,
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
