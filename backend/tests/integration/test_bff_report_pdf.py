"""Actual protected HTTP/auth/history/isolated-render path with synthetic custody."""

from __future__ import annotations

import asyncio
import hashlib
import io
import threading
from dataclasses import replace
from typing import TYPE_CHECKING, Any
from urllib.parse import quote
from uuid import UUID

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from pypdf import PdfReader

from game_market_intel.publication.engine import PdfEngine
from game_market_intel.publication.model import Publication
from game_market_intel.research_reports.joint_publication import (
    joint_run_metadata,
    normalize_joint_publication,
)
from game_market_intel.research_reports.joint_report import (
    JointOperationMetadata,
    JointReportExport,
)
from game_market_intel.research_reports.published_results import (
    AutomaticReportHistorySaveRequest,
)
from game_market_intel.research_reports.report_history_validation import (
    validate_active_report,
)
from game_market_intel.storage.report_history_records import OwnedAutomaticReportDetail
from tools.verification.postgresql_foundation import _report_projection
from tools.verification.publication_fixtures import NOW, canonical

if TYPE_CHECKING:
    from test_bff_auth_api import ProtocolTransport
    from test_bff_report_history_api import (
        BASE,
        SAME_ORIGIN,
        ReportMemory,
        report_client,
        signed_in,
    )
    from test_bff_report_history_api import key as key
else:
    from tests.integration.test_bff_auth_api import ProtocolTransport
    from tests.integration.test_bff_report_history_api import (
        BASE,
        SAME_ORIGIN,
        ReportMemory,
        report_client,
        signed_in,
    )
    from tests.integration.test_bff_report_history_api import key as key


@pytest.fixture(scope="module")
def joint_original() -> JointReportExport:
    return JointReportExport.model_validate_json(canonical("rich-artwork"))


def saved_joint(owner: UUID, value: JointReportExport) -> OwnedAutomaticReportDetail:
    request = AutomaticReportHistorySaveRequest(
        operation=value.descriptor.operation,
        rendered_markdown=value.markdown,
        json_export=value,
        run_metadata=joint_run_metadata(value),
        operation_metadata=JointOperationMetadata(
            run_id=UUID(int=173),
            manifest_id=UUID(int=171),
            scope_sha256=value.descriptor.scope.sha256,
        ),
        regeneration_descriptor=value.descriptor,
    )
    candidate = normalize_joint_publication(request)
    row = _report_projection(candidate, owner, NOW)
    artifacts = tuple(
        {
            "owner_user_id": owner,
            "report_id": candidate.report_id,
            "artifact_kind": kind,
            "media_type": media,
            "content": data,
            "byte_count": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
            "created_at": NOW,
        }
        for kind, media, data in (
            ("json", "application/json", candidate.report_json_bytes),
            (
                "markdown",
                "text/markdown; charset=utf-8",
                candidate.report_markdown_bytes,
            ),
        )
    )
    return validate_active_report(row, artifacts, owner)


@pytest.mark.parametrize("case", ["rich-artwork", "partial-cover"])
def test_http_pdf_and_original_bytes_remain_owned_and_uncached(
    key: rsa.RSAPrivateKey,
    case: str,
) -> None:
    # Default runtime has no image capability. Both coverage states must export.
    joint_original = JointReportExport.model_validate_json(canonical(case))

    async def run() -> None:
        memory = ReportMemory()
        provider = ProtocolTransport(key, memory)
        async with report_client(memory, provider) as client:
            owner, csrf = await signed_in(client, provider)
            original = memory.add(owner, saved_joint(owner, joint_original))
            report_id = original.report.report_id
            path = f"{BASE}/{report_id}"
            reopened = await client.get(path, headers=SAME_ORIGIN)
            assert reopened.status_code == 200
            response = await client.post(
                path + "/pdf",
                headers={
                    **SAME_ORIGIN,
                    "X-GMI-CSRF": csrf,
                    "X-GML-News-SHA256": "none",
                },
                json={},
            )
            assert response.status_code == 200, response.text[:200]
            assert response.headers["content-type"] == "application/pdf"
            assert response.headers["x-gml-news-sha256"] == "none"
            assert response.headers["content-length"] == str(len(response.content))
            title = joint_original.report.research_object.title
            date = joint_original.report.generated_at.date().isoformat()
            named = quote(f"GameMarketLens-{title}-English-{date}.pdf", safe="")
            assert response.headers["content-disposition"] == (
                f'attachment; filename="GameMarketLens-{report_id}.pdf"; '
                f"filename*=UTF-8''{named}"
            )
            for name in (
                "cache-control",
                "cdn-cache-control",
                "cloudflare-cdn-cache-control",
            ):
                assert response.headers[name] == "no-store"
            pdf = PdfReader(io.BytesIO(response.content))
            assert len(pdf.pages) > 10
            assert pdf.metadata is not None
            assert "gamemarketlens-joint-a4-v40" in (pdf.metadata.creator or "")
            finding_rows: list[float] = []

            def finding_position(
                text: str, cm: Any, tm: Any, font: Any, size: float
            ) -> None:
                label = text.strip()
                if label == "Read complete finding" or (
                    case == "partial-cover"
                    and label.startswith("Read the complete Executive summary")
                ):
                    finding_rows.append(float(tm[5]))

            pdf.pages[0].extract_text(visitor_text=finding_position)
            actions = [
                ref.get_object()
                for ref in pdf.pages[0].get("/Annots", [])
                if "/Dest" in ref.get_object()
                and any(
                    abs(float(ref.get_object()["/Rect"][1]) - (y - 2)) < 0.1
                    for y in finding_rows
                )
            ]
            assert actions
            for action in actions:
                destination = action["/Dest"]
                page = next(
                    p for p in pdf.pages if p.indirect_reference == destination[0]
                )
                assert "Executive summary" in page.extract_text()
                assert "Owned chapter:" not in page.extract_text()
            assert all(len(page.images) == 0 for page in pdf.pages)
            text = "".join("".join(page.extract_text().split()) for page in pdf.pages)
            image_notice = (
                "No game images are available for this report. "
                "The complete text report is retained."
            )
            assert "".join(image_notice.split()) in text
            assert "presentationaccessisnotactive" not in text
            for section in joint_original.report.sections:
                assert "".join(section.title.split()) in text
                if section.limitation:
                    assert "".join(section.limitation.split()) in text
            for outcome in joint_original.outcomes:
                assert outcome.stream in text
                for limitation in outcome.limitations:
                    assert "".join(limitation.split()) in text
            if case == "partial-cover":
                assert joint_original.coverage == "partial"
                assert "partialcoverage" in text
            assert memory.saved[(owner, report_id)] == original
            for kind, expected in (
                ("json", original.report_json_bytes),
                ("markdown", original.report_markdown_bytes),
            ):
                result = await client.get(
                    path + "/artifacts/" + kind, headers=SAME_ORIGIN
                )
                assert result.status_code == 200 and result.content == expected
            assert memory.active == 0
            assert all(call[0] == "report_read" for call in memory.report_calls)
            assert len(memory.saved) == 1
            other, other_csrf = await signed_in(client, provider, "synthetic-b")
            assert other != owner
            response = await client.post(
                path + "/pdf",
                headers={**SAME_ORIGIN, "X-GMI-CSRF": other_csrf},
                json={},
            )
            assert response.status_code == 404 and b"%PDF-" not in response.content

    asyncio.run(run())


@pytest.mark.parametrize("original", [False, True])
@pytest.mark.parametrize("action", ["revoke", "delete", "credential"])
def test_rendered_bytes_are_discarded_after_authorization_changes(
    key: rsa.RSAPrivateKey,
    joint_original: JointReportExport,
    monkeypatch: pytest.MonkeyPatch,
    action: str,
    original: bool,
) -> None:
    async def run() -> None:
        memory = ReportMemory()
        provider = ProtocolTransport(key, memory)
        async with report_client(memory, provider) as client:
            owner, csrf = await signed_in(client, provider)
            detail = memory.add(owner, saved_joint(owner, joint_original))
            calls = 0
            original_render = PdfEngine.render

            def render_then_invalidate(
                self: PdfEngine,
                publication: Publication,
                cancelled: threading.Event,
                *,
                owner_user_id: UUID,
            ) -> bytes:
                nonlocal calls
                assert memory.active == 0
                data = original_render(
                    self,
                    publication,
                    cancelled,
                    owner_user_id=owner_user_id,
                )
                calls += 1
                if action == "delete":
                    memory.retired.add((owner, detail.report.report_id))
                else:
                    for record in memory.rows.values():
                        if action == "revoke":
                            record.projection = replace(
                                record.projection,
                                revoked_at=memory.now,
                            )
                        else:
                            record.digest = b"n" * 32
                return data

            monkeypatch.setattr(PdfEngine, "render", render_then_invalidate)
            response = await client.post(
                f"{BASE}/{detail.report.report_id}/pdf"
                + ("?view=original" if original else ""),
                headers={**SAME_ORIGIN, "X-GMI-CSRF": csrf},
                json={},
            )
            assert calls == 1
            assert response.status_code in (401, 404)
            assert b"%PDF-" not in response.content
            assert memory.active == 0 and len(memory.saved) == 1

    asyncio.run(run())
