"""Serve the reviewed pair through the private Web, Evidence and PDF reader."""

from collections.abc import Callable
from datetime import UTC, datetime
from hashlib import sha256
from threading import Event

from starlette.responses import JSONResponse, Response

from game_market_intel.api.bff_http_common import SECURITY_HEADERS
from game_market_intel.api.bff_report_history_http import safe_report_error
from game_market_intel.api.bff_report_history_runtime import BffReportHistoryRuntime
from game_market_intel.publication.assets import AssetBundle
from game_market_intel.publication.download_name import pdf_disposition
from game_market_intel.publication.engine import PdfBusy, PdfCancelled
from game_market_intel.publication.model import PublicationLimit
from game_market_intel.publication.study_reading import as_publication
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.services.experiment_deployment import Study
from game_market_intel.services.experiment_publication import Selection, select


def deliver(
    runtime: BffReportHistoryRuntime,
    study: Study,
    request: Selection,
    authorize: Callable[[], None],
    cancelled: Event,
    session_deadline: datetime,
) -> Response:
    def guard(until: datetime) -> datetime:
        authorize()
        expires = min(session_deadline, until)
        if cancelled.is_set() or datetime.now(UTC) >= expires:
            raise PermissionError("Closed reading session.")
        return expires

    guard(session_deadline)
    item = select(study, request)
    reading = item.reading
    owner = item.bridge.approval.scope.owner
    headers = {
        **SECURITY_HEADERS,
        "X-GML-Reviewed-Edition": reading.edition_sha256,
        "X-GML-Study-Position": request.expected,
        "X-GML-Study-Lane": request.lane,
    }
    if request.view == "reading":
        data = reading.model_dump(mode="json")
        expires = guard(item.check("view"))
        return JSONResponse(
            dict(data=data, expires_at=expires.isoformat(), errors=[], warnings=[]),
            headers=headers,
        )
    try:
        with runtime.pdf.lease(cancelled):
            original = JointReportExport.model_validate_json(item.canonical)
            publication = as_publication(
                item.canonical, original, reading, runtime.pdf_clock()
            )
            guard(item.closes)
            # Consume once before rendering, even if the reply is lost.
            guard(item.check("claim"))
            body = runtime.pdf.render(
                publication, cancelled, owner_user_id=owner, prepare_assets=AssetBundle
            )
            guard(item.check("confirm"))
    except PdfBusy:
        return safe_report_error(409, "pdf_busy")
    except PdfCancelled:
        return safe_report_error(409, "pdf_unavailable")
    except PublicationLimit:
        return safe_report_error(422, "pdf_limit")
    return Response(
        body,
        media_type="application/pdf",
        headers={
            **headers,
            "Content-Length": str(len(body)),
            "Content-Disposition": pdf_disposition(
                publication.title + " - " + publication.scope,
                reading.report_id,
                publication.generated_at,
                reading.language,
            ),
            "X-GML-PDF-SHA256": sha256(body).hexdigest(),
        },
    )
