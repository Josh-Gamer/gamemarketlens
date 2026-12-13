"""Private experiment projections for a separately authorized reader.

No HTTP route, admission or new permission. A trusted server-side caller must
supply the authenticated owner's replay from custody, never client artifacts.
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from hashlib import sha256
from threading import Event
from uuid import UUID

from starlette.responses import JSONResponse, Response

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.publication.assets import AssetBundle
from game_market_intel.publication.download_name import pdf_disposition
from game_market_intel.publication.engine import PdfEngine
from game_market_intel.publication.study_reading import StudyReading, as_publication
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_protocol import (
    Closure,
    Run,
)
from game_market_intel.research_reports.quality_pair.experiment_replay import Replay

from .bff_http_common import SECURITY_HEADERS
from .bff_study_reading import ReadingCommand


@dataclass(frozen=True)
class SavedPair:
    canonical: bytes
    baseline: tuple[StudyReading, ...]
    result: Replay
    run: Run
    closure: Closure

    def reading(self, owner: UUID, cmd: ReadingCommand) -> StudyReading:
        grant = self.run.grant
        delivery = self.result.delivery.first_visible
        if (
            owner != grant.owner
            or grant.revoked is not None
            or cmd.view not in ("reading", "pdf")
            or cmd.model_fields_set - {"arm", "language", "view", "edition_sha256"}
            or delivery is None
            or delivery.state not in ("complete", "partial")
            or sha256(self.canonical).hexdigest() != self.run.spec.original_sha256
        ):
            raise ValueError("No such retained pair.")
        self.result.verify(self.run)
        self.closure.verify(
            self.run,
            self.result.editions,
            disposition="completed" if delivery.state == "complete" else "partial",
        )
        readings = (*self.baseline, *delivery.readings)
        for edition, reading in zip(self.closure.readings, readings, strict=True):
            if (
                (reading.arm, reading.language) != (edition.arm, edition.language)
                or reading.report_id != self.run.spec.report_id
                or digest(reading.model_dump(mode="json")) != edition.digest
            ):
                raise ValueError("Retained edition differs.")
        (chosen,) = (
            r for r in readings if (r.arm, r.language) == (cmd.arm, cmd.language)
        )
        if cmd.view == "pdf" and cmd.edition_sha256 != chosen.edition_sha256:
            raise ValueError("Different PDF edition.")
        return chosen


def deliver(
    pair: SavedPair,
    owner: UUID,
    command: ReadingCommand,
    *,
    authorize: Callable[[UUID, UUID, str], datetime],
    claim_pdf: Callable[[UUID, UUID, str], None],
    cancelled: Event,
    pdf: PdfEngine,
) -> Response:
    """Reauthorize at release. A PDF claim is single-use even after render failure."""
    grant_id = pair.run.grant.grant_id

    def deadline() -> datetime:
        until = authorize(owner, grant_id, pair.run.head)
        require_utc(until)
        if cancelled.is_set() or datetime.now(UTC) >= until:
            raise ValueError("Reading window closed.")
        return until

    end = deadline()
    reading = pair.reading(owner, command)
    headers = {**SECURITY_HEADERS, "X-GML-Reviewed-Edition": reading.edition_sha256}
    if command.view == "reading":
        data = reading.model_dump(mode="json")
        expires = min(end, deadline())
        if expires <= datetime.now(UTC):
            raise ValueError("Reading expired.")
        return JSONResponse(
            dict(data=data, expires_at=expires.isoformat(), errors=[], warnings=[]),
            headers=headers,
        )
    with pdf.lease(cancelled):
        original = JointReportExport.model_validate_json(pair.canonical)
        publication = as_publication(
            pair.canonical, original, reading, datetime.now(UTC)
        )
        if min(end, deadline()) <= datetime.now(UTC):
            raise ValueError("Reading expired.")
        claim_pdf(owner, grant_id, reading.edition_sha256)
        body = pdf.render(
            publication, cancelled, owner_user_id=owner, prepare_assets=AssetBundle
        )
        if min(end, deadline()) <= datetime.now(UTC):
            raise ValueError("Reading expired.")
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
