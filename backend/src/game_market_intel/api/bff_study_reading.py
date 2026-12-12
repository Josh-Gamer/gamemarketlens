"""Time-limited access to C's receipt-backed Stardew Valley comparison."""

from collections.abc import Callable
from contextlib import nullcontext
from datetime import UTC, datetime, timedelta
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
    StudyReading,
    as_publication,
    project_reading,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.quality_pair import (
    saved_manifest,
    valley_review_manifest,
)
from game_market_intel.research_reports.report_language import ReportLanguage
from game_market_intel.services.cohort_study import ValleyReadings
from game_market_intel.services.paired_followup_study import PairedFollowupStudy
from game_market_intel.services.single_pdf_delivery import (
    REPLAY_SECONDS,
    DeliveryFile,
    PdfDeliveryUnavailable,
)

REPORT_ID = "report-1416c415a7e5"


class ReadingCommand(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    view: Literal["reading", "pdf", "redelivery_pdf_only"]
    arm: StudyArm
    language: ReportLanguage
    redelivery: bool = False
    ordinal: (
        Literal[
            "111",
            "112",
            "113",
            "114",
            "119",
            "120",
            "121",
            "122",
            "130",
            "131",
            "132",
            "136",
            "137",
            "138",
            "142",
            "143",
            "144",
            "148",
            "149",
            "150",
            "154",
            "160",
            "161",
            "162",
            "166",
            "167",
            "168",
            "173",
            "174",
            "175",
            "198",
            "199",
            "200",
            "206",
            "207",
            "208",
            "212",
            "214",
            "216",
            "218",
            "224",
            "226",
            "229",
            "230",
            "231",
            "238",
            "239",
            "240",
            "249",
            "250",
            "252",
            "253",
            "255",
            "256",
            "258",
            "259",
            "265",
            "266",
            "267",
            "277",
            "278",
            "279",
        ]
        | None
    ) = None
    wording: str | None = Field(default=None, min_length=1, max_length=512)
    edition_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    confirmation: str | None = Field(
        default=None,
        pattern=r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$",
    )

    @model_validator(mode="after")
    def bound_publication(self) -> "ReadingCommand":
        if (
            self.view == "pdf"
            and not self.edition_sha256
            or self.view == "reading"
            and "edition_sha256" in self.model_fields_set
        ):
            raise ValueError("Unexpected or absent edition binding.")
        if self.ordinal is not None:
            if (
                self.view not in ("reading", "pdf")
                or (
                    (
                        119 <= int(self.ordinal) <= 122
                        or 148 <= int(self.ordinal) <= 175
                        or 212 <= int(self.ordinal) <= 259
                    )
                    and self.arm != "candidate"
                )
                or self.confirmation is None
                or "redelivery" in self.model_fields_set
            ):
                raise ValueError("A comparison requires its own bound delivery.")
        elif {"ordinal", "confirmation"} & self.model_fields_set:
            raise ValueError("Unexpected comparison binding.")
        if "redelivery" in self.model_fields_set and self.view == "redelivery_pdf_only":
            raise ValueError("Conflicting delivery operations.")
        if (self.redelivery or self.view == "redelivery_pdf_only") and (
            self.arm != "baseline"
            or self.language != "zh-CN"
            or self.view != "reading"
            and self.edition_sha256 != valley_review_manifest.REDELIVERY_EDITION
        ):
            raise ValueError(
                "This delivery is limited to the approved baseline edition."
            )
        return self


def _project(
    material: ValleyReadings, command: ReadingCommand
) -> tuple[JointReportExport, StudyReading]:
    digest = sha256(material.canonical).hexdigest()
    original = JointReportExport.model_validate_json(material.canonical)
    if digest != saved_manifest.ORIGINAL or original.report.report_id != REPORT_ID:
        raise ValueError("Trial original differs from the approved report.")
    reading = project_reading(
        original,
        digest,
        command.arm,
        command.language,
        material.editions,
        material.proof,
        material.units,
        material.evidence,
    )
    if (command.redelivery or command.view == "redelivery_pdf_only") and (
        reading.edition_sha256 != valley_review_manifest.REDELIVERY_EDITION
    ):
        raise ValueError("Reconstructed reading differs from the original PDF claim.")
    return original, reading


def deliver_single_pdf(
    runtime: BffReportHistoryRuntime,
    service: PairedFollowupStudy,
    owner: UUID,
    session: UUID,
    request_id: str,
    command: ReadingCommand,
    authorize: Callable[[], None],
    session_deadline: datetime,
) -> Response:
    reader = service.valley_reader

    def current_deadline() -> datetime:
        return min(
            reader.pdf_release_deadline(owner, REPORT_ID, request_id, authorize),
            session_deadline,
        )

    def prepare() -> DeliveryFile:
        # A disconnected first transport does not cancel a committed delivery.
        # Shutdown, session/source expiry and operator stop still prevent release.
        cancelled = Event()
        with runtime.pdf.lease(cancelled):
            result = reader.redeliver(
                owner,
                REPORT_ID,
                authorize,
                pdf=True,
                pdf_request=request_id,
                session_deadline=session_deadline,
            )
            original, reading = _project(result, command)
            publication = as_publication(
                result.canonical, original, reading, runtime.pdf_clock()
            )
            data = runtime.pdf.render(
                publication, cancelled, owner_user_id=owner, prepare_assets=AssetBundle
            )
        expires = current_deadline()
        if expires <= datetime.now(UTC):
            raise PdfDeliveryUnavailable()
        digest = sha256(data).hexdigest()
        replay_until = datetime.now(UTC) + timedelta(seconds=REPLAY_SECONDS)
        grant_until = reader.pdf_permit(
            owner, "finalize", request_id, authorize, file_sha256=digest, size=len(data)
        )
        return DeliveryFile(
            data,
            digest,
            pdf_disposition(
                publication.title + " - " + publication.scope,
                REPORT_ID,
                publication.generated_at,
                command.language,
            ),
            min(replay_until, expires, grant_until, result.retain_until or expires),
        )

    try:
        artifact = reader.pdf_delivery.obtain(
            (owner, session, request_id), prepare, current_deadline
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
            **common.SECURITY_HEADERS,
            "X-GML-Reviewed-Edition": valley_review_manifest.REDELIVERY_EDITION,
            "X-GML-PDF-SHA256": artifact.sha256,
            "Content-Length": str(len(artifact.body)),
            "Content-Disposition": artifact.disposition,
        },
    )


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
    original, reading = _project(result, command)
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
