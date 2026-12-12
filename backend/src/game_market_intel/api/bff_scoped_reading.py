"""Deliver only the two checked editions of a closed, owner-bound ballot."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from threading import Event
from typing import TYPE_CHECKING, cast
from uuid import UUID

from openai import OpenAI
from starlette.responses import JSONResponse, Response

from game_market_intel.publication.assets import AssetBundle
from game_market_intel.publication.download_name import pdf_disposition
from game_market_intel.publication.engine import PdfBusy
from game_market_intel.publication.model import PublicationLimit
from game_market_intel.publication.study_reading import StudyArm, as_publication
from game_market_intel.research_reports.automatic_model_lookup import (
    OpenAIResponseLookup,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.quality_pair import (
    scoped_passage_finals as scope,
)
from game_market_intel.services.scoped_reading_cache import Pair
from game_market_intel.services.scoped_report_reading import rebuild_pair
from game_market_intel.services.single_pdf_delivery import (
    DeliveryFile,
    PdfDeliveryUnavailable,
)
from game_market_intel.storage.postgresql.paired_report_ledger import FollowupLedger

from . import bff_http_common as common
from .bff_report_history_http import safe_report_error

if TYPE_CHECKING:
    from game_market_intel.services.paired_followup_study import PairedFollowupStudy

    from .bff_report_history_runtime import BffReportHistoryRuntime


def deliver(
    runtime: "BffReportHistoryRuntime",
    study: "PairedFollowupStudy",
    owner: UUID,
    session: UUID,
    delivery: UUID,
    ordinal: int,
    arm: StudyArm,
    language: str,
    is_pdf: bool,
    digest: str | None,
    authorize: Callable[[], None],
    session_deadline: datetime,
    wording: dict[str, str] | None = None,
) -> Response:
    from game_market_intel.research_reports.quality_pair import (
        after_final_manifest,
        attribution_finals,
        blind_manifest,
        coverage_manifest,
        edition_scope_manifest,
        first_edition_manifest,
        hike_reading_repair,
        prepublication_manifest,
        remaining_editions,
        remaining_passages,
        save_feedback_final,
    )
    from game_market_intel.research_reports.quality_pair import (
        valley_passage_repair as farm,
    )
    from game_market_intel.services import first_edition_reading

    narrowed = ordinal == save_feedback_final.FINAL.node.ordinal
    successor = (
        ordinal in remaining_editions.FINALS
        or ordinal in after_final_manifest.FINALS
        or ordinal in edition_scope_manifest.FINALS
        or ordinal in prepublication_manifest.FINALS
        or ordinal in hike_reading_repair.READINGS
    )
    fresh = (
        ordinal in first_edition_manifest.FINALS
        or ordinal in blind_manifest.FINALS
        or ordinal in coverage_manifest.FINALS
        or successor
    )
    repaired = ordinal in farm.READINGS
    if repaired:
        node = farm.FINAL.node
    elif fresh:
        node = study.node_for(ordinal)
    else:
        final = (
            save_feedback_final.FINAL
            if narrowed
            else attribution_finals.FINALS.get(ordinal)
            or remaining_passages.FINALS.get(ordinal)
            or scope.BY_ORDINAL[ordinal]
        )
        node = final.node
    registered_language = (
        farm.READINGS[ordinal]
        if repaired
        else hike_reading_repair.READINGS.get(ordinal, node.language)
    )
    if (
        registered_language != language
        or (
            repaired
            or narrowed
            or successor
            or ordinal in remaining_passages.FINALS
            or ordinal in attribution_finals.FINALS
        )
        and arm != "candidate"
    ):
        raise ValueError("Different registered language.")

    def permit(
        action: str = "check",
        edition: str | None = None,
        receipt: tuple[str, int] | None = None,
    ) -> datetime:
        authorize()
        with study.factory(owner) as tx:
            ledger = cast(FollowupLedger, tx.paired_followup)
            permission = ledger.scoped_reading_permit(
                node,
                arm,
                action,
                edition,
                None if action == "check" else delivery,
                receipt,
                **({"repair_language": language} if repaired else {}),
            )
            end = min(permission.deadline, session_deadline)
            if not permission.allowed or datetime.now(UTC) >= end:
                raise ValueError("Reading window is closed.")
            if action != "check":
                tx.commit()
        return end

    deadline = permit()

    def load() -> Pair:
        with cast(OpenAI, study.client_factory()) as client:
            if repaired:
                from game_market_intel.services.valley_passage_repair import rebuild

                return rebuild(
                    study,
                    owner,
                    ordinal,
                    deadline,
                    OpenAIResponseLookup(client),
                    authorize,
                )
            elif narrowed or ordinal in attribution_finals.FINALS:
                return rebuild_pair(
                    study,
                    owner,
                    ordinal,
                    deadline,
                    OpenAIResponseLookup(client),
                    authorize,
                    wording,
                )
            if fresh:
                return first_edition_reading.rebuild_pair(
                    study,
                    owner,
                    ordinal,
                    deadline,
                    OpenAIResponseLookup(client),
                    authorize,
                    check_delivery=permit,
                )
            return rebuild_pair(
                study, owner, ordinal, deadline, OpenAIResponseLookup(client), authorize
            )

    raw, baseline, candidate, keep_until = study.comparison_cache.pair(ordinal, load)
    reading = baseline if arm == "baseline" else candidate
    if reading.language != language or reading.arm != arm:
        raise ValueError("Cached reading differs from the permitted edition.")
    if (
        ordinal in hike_reading_repair.READINGS
        and reading.report_id != hike_reading_repair.HIKE.report
    ):
        raise ValueError("Cached reading belongs to another original.")

    def release() -> datetime:
        end = min(permit(), keep_until)
        if datetime.now(UTC) >= end:
            raise ValueError("Source permission expired.")
        return end

    headers = {
        **common.SECURITY_HEADERS,
        "X-GML-Reviewed-Edition": reading.edition_sha256,
    }
    if not is_pdf:
        release()
        permit("web", reading.edition_sha256)
        return JSONResponse(
            {
                "data": reading.model_dump(mode="json"),
                "expires_at": release().isoformat(),
                "errors": [],
                "warnings": [],
            },
            headers=headers,
        )
    if digest != reading.edition_sha256:
        return safe_report_error(409, "pdf_unavailable")

    def render() -> DeliveryFile:
        cancelled = Event()
        with runtime.pdf.lease(cancelled):
            release()
            permit("pdf", reading.edition_sha256)
            original = JointReportExport.model_validate_json(raw)
            pub = as_publication(raw, original, reading, original.report.generated_at)
            data = runtime.pdf.render(
                pub, cancelled, owner_user_id=owner, prepare_assets=AssetBundle
            )
        file_hash = sha256(data).hexdigest()
        end = release()
        permit("finish", reading.edition_sha256, (file_hash, len(data)))
        filename = pdf_disposition(
            pub.title + " - " + pub.scope,
            reading.report_id,
            pub.generated_at,
            reading.language,
        )
        return DeliveryFile(
            data,
            file_hash,
            filename,
            min(end, datetime.now(UTC) + timedelta(seconds=30)),
        )

    try:
        artifact = study.comparison_cache.pdfs[ordinal, arm].obtain(
            (owner, session, str(delivery)), render, release
        )
    except PdfBusy:
        return safe_report_error(409, "pdf_busy")
    except PdfDeliveryUnavailable:
        return safe_report_error(409, "pdf_unavailable")
    except PublicationLimit:
        return safe_report_error(422, "pdf_limit")
    return Response(
        artifact.body,
        media_type="application/pdf",
        headers={
            **headers,
            "Content-Length": str(len(artifact.body)),
            "Content-Disposition": artifact.disposition,
            "X-GML-PDF-SHA256": artifact.sha256,
        },
    )
