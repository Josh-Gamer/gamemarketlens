"""Time-limited access to C's receipt-backed Stardew Valley comparison."""

from collections.abc import Callable
from contextlib import nullcontext
from datetime import UTC, datetime
from hashlib import sha256
from threading import Event
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator
from starlette.responses import JSONResponse, Response

from game_market_intel.api import bff_http_common as common
from game_market_intel.api.bff_report_history_http import safe_report_error
from game_market_intel.api.bff_report_history_runtime import BffReportHistoryRuntime
from game_market_intel.publication.assets import AssetBundle
from game_market_intel.publication.download_name import pdf_disposition
from game_market_intel.publication.engine import PdfBusy, PdfCancelled
from game_market_intel.publication.model import PublicationLimit
from game_market_intel.publication.study_reading import (
    StudyArm,
    as_publication,
    project_reading,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.quality_pair import (
    saved_manifest,
    valley_review_manifest,
)
from game_market_intel.research_reports.report_language import ReportLanguage
from game_market_intel.services.paired_followup_study import PairedFollowupStudy

REPORT_ID = "report-1416c415a7e5"


class ReadingCommand(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    view: Literal["reading", "pdf"]
    arm: StudyArm
    language: ReportLanguage
    redelivery: bool = False
    edition_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")

    @model_validator(mode="after")
    def bound_publication(self) -> "ReadingCommand":
        if (
            self.view == "pdf"
            and not self.edition_sha256
            or self.view == "reading"
            and "edition_sha256" in self.model_fields_set
        ):
            raise ValueError("Unexpected or absent edition binding.")
        if self.redelivery and (
            self.arm != "baseline"
            or self.language != "zh-CN"
            or self.view == "pdf"
            and self.edition_sha256 != valley_review_manifest.REDELIVERY_EDITION
        ):
            raise ValueError(
                "This delivery is limited to the approved baseline edition."
            )
        return self


def study_reading(
    runtime: BffReportHistoryRuntime,
    service: PairedFollowupStudy,
    owner: UUID,
    command: ReadingCommand,
    authorize: Callable[[], None],
    cancelled: Event,
    *,
    session_deadline: datetime,
) -> Response:
    # Reserve PDF capacity before the separate one-use entitlement is consumed.
    redelivery_pdf = command.redelivery and command.view == "pdf"
    try:
        with runtime.pdf.lease(cancelled) if redelivery_pdf else nullcontext():
            return _deliver(
                runtime, service, owner, command, authorize, cancelled, session_deadline
            )
    except PdfBusy:
        return safe_report_error(409, "pdf_busy")


def _deliver(
    runtime: BffReportHistoryRuntime,
    service: PairedFollowupStudy,
    owner: UUID,
    command: ReadingCommand,
    authorize: Callable[[], None],
    cancelled: Event,
    session_deadline: datetime,
) -> Response:
    def check() -> None:
        if cancelled.is_set() or session_deadline <= datetime.now(UTC):
            raise PdfCancelled()
        authorize()

    result = (
        service.valley_reader.redeliver(
            owner, REPORT_ID, check, pdf=command.view == "pdf"
        )
        if command.redelivery
        else service.read_valley_editions(owner, REPORT_ID, check)
    )
    digest = sha256(result.canonical).hexdigest()
    original = JointReportExport.model_validate_json(result.canonical)
    if digest != saved_manifest.ORIGINAL or original.report.report_id != REPORT_ID:
        raise ValueError("Trial original differs from the approved report.")
    reading = project_reading(
        original,
        digest,
        command.arm,
        command.language,
        result.editions,
        result.proof,
        result.units,
        result.evidence,
    )
    if (
        command.redelivery
        and reading.edition_sha256 != valley_review_manifest.REDELIVERY_EDITION
    ):
        raise ValueError("Reconstructed reading differs from the original PDF claim.")
    headers = {
        **common.SECURITY_HEADERS,
        "X-GML-Reviewed-Edition": reading.edition_sha256,
    }

    def authorize_release() -> datetime:
        permitted = (
            service.valley_reader.redelivery_deadline(owner, REPORT_ID, check)
            if command.redelivery
            else service.authorize_valley_reading(owner, REPORT_ID, check)
        )
        expires = min(session_deadline, permitted, result.retain_until or permitted)
        if expires <= datetime.now(UTC):
            raise ValueError("Study reading has expired.")
        return expires

    if command.view == "reading":
        body = reading.model_dump(mode="json")
        expires = authorize_release()
        return JSONResponse(
            {
                "data": body,
                "expires_at": expires.isoformat(),
                "errors": [],
                "warnings": [],
            },
            headers=headers,
        )
    if command.edition_sha256 != reading.edition_sha256:
        return safe_report_error(409, "pdf_unavailable")
    try:
        with nullcontext() if command.redelivery else runtime.pdf.lease(cancelled):
            publication = as_publication(
                result.canonical, original, reading, runtime.pdf_clock()
            )
            if not command.redelivery:
                service.claim_valley_pdf(
                    owner, command.arm, command.language, reading.edition_sha256, check
                )
            data = runtime.pdf.render(
                publication, cancelled, owner_user_id=owner, prepare_assets=AssetBundle
            )
            authorize_release()
            check()
    except PublicationLimit:
        return safe_report_error(422, "pdf_limit")

    return Response(
        data,
        media_type="application/pdf",
        headers={
            **headers,
            "Content-Length": str(len(data)),
            "Content-Disposition": pdf_disposition(
                publication.title + " - " + publication.scope,
                REPORT_ID,
                publication.generated_at,
                command.language,
            ),
        },
    )
