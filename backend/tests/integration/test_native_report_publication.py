"""Native report PDFs never treat a Steam AppID or Wikidata QID as an IGDB ID."""

from __future__ import annotations

import asyncio
import hashlib
import io
import threading
from pathlib import Path
from typing import TYPE_CHECKING, Literal
from uuid import UUID

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from pypdf import PdfReader

from game_market_intel.publication.assets import IgdbPresentationAssets
from game_market_intel.publication.engine import PdfEngine
from game_market_intel.publication.model import from_joint
from game_market_intel.research_reports.joint_report import JointReportExport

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
    from test_bff_report_pdf import saved_joint
    from test_joint_game_evidence import NOW
    from test_joint_neutral_identity import (
        JointFixtures,
        neutral_scope,
        run_neutral,
    )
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
    from tests.integration.test_bff_report_pdf import saved_joint
    from tests.unit.test_joint_game_evidence import NOW
    from tests.unit.test_joint_neutral_identity import (
        JointFixtures,
        neutral_scope,
        run_neutral,
    )


@pytest.mark.parametrize("source", ["Wikidata", "Steam"])
def test_native_pdf_and_web_visual_have_no_implicit_igdb_identity(
    source: Literal["Wikidata", "Steam"],
    key: rsa.RSAPrivateKey,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    result, _, _ = run_neutral(neutral_scope(source), JointFixtures())
    assert isinstance(result, JointReportExport)
    raw = result.model_dump_json().encode("utf-8")
    publication = from_joint(raw, exported_at=NOW)
    assert publication.igdb_id is None
    assert publication.canonical_sha256 == hashlib.sha256(raw).hexdigest()

    def no_assets(*args: object, **kwargs: object) -> None:
        raise AssertionError("Native identifiers must not enter IGDB image admission")

    monkeypatch.setattr(IgdbPresentationAssets, "prepare", no_assets)
    engine = PdfEngine(
        assets=IgdbPresentationAssets(None, lambda: ("synthetic", "synthetic"))
    )
    try:
        data = engine.render(publication, threading.Event(), owner_user_id=UUID(int=1))
        assert data.startswith(b"%PDF-")
        standalone = "".join(
            "".join(page.extract_text().split())
            for page in PdfReader(io.BytesIO(data)).pages
        )
        for fact in result.report.structured_facts:
            assert fact.fact_id in standalone and fact.source_id in standalone
    finally:
        engine.close()

    class NoIgdbVisual:
        lease = staticmethod(no_assets)
        closed = False

        def close(self) -> None:
            self.closed = True

    async def run() -> None:
        memory = ReportMemory()
        provider = ProtocolTransport(key, memory)
        async with report_client(memory, provider) as client:
            owner, csrf = await signed_in(client, provider)
            original = memory.add(owner, saved_joint(owner, result))
            assert memory.report_runtime is not None
            object.__setattr__(memory.report_runtime, "saved_visual", NoIgdbVisual())
            path = f"{BASE}/{original.report.report_id}"
            headers = {**SAME_ORIGIN, "X-GMI-CSRF": csrf}
            reopened = await client.get(path, headers=SAME_ORIGIN)
            assert reopened.status_code == 200
            response = await client.post(path + "/pdf", headers=headers, json={})
            assert response.status_code == 200, response.text[:200]
            assert response.headers["content-type"] == "application/pdf"
            assert response.headers["cache-control"] == "no-store"
            (tmp_path / f"synthetic-{source}.pdf").write_bytes(response.content)
            pdf = PdfReader(io.BytesIO(response.content))
            assert pdf.pages and all(not page.images for page in pdf.pages)
            text = "".join("".join(page.extract_text().split()) for page in pdf.pages)
            for section in result.report.sections:
                assert "".join(section.title.split()) in text
            # Hosted concise PDFs use readable citations; exact identifiers remain
            # in the protected saved Evidence view and unchanged original exports.
            for index, fact in enumerate(publication.facts, 1):
                source_row = next(
                    s for s in publication.sources if s.key == fact.source
                )
                heading = (
                    f"[F{index:02d}] {source_row.attribution} · {fact.qualifications}"
                )
                assert "".join(heading.split()) in text
                assert "".join(fact.text.split()) in text
            links = {
                annotation["/A"]["/URI"]
                for page in pdf.pages
                for reference in page.get("/Annots", [])
                if "/A" in (annotation := reference.get_object())
                and "/URI" in annotation["/A"]
            }
            assert all(source_row.url in links for source_row in publication.sources)
            origin = memory.report_runtime.config.expected_origin
            assert f"{origin}/reports/{original.report.report_id}#evidence" in links
            image = await client.post(path + "/presentation", headers=headers, json={})
            assert image.status_code == 404
            assert image.headers["cache-control"] == "no-store"
            assert memory.saved[(owner, original.report.report_id)] == original
            for kind, expected in (
                ("json", original.report_json_bytes),
                ("markdown", original.report_markdown_bytes),
            ):
                artifact = await client.get(
                    path + "/artifacts/" + kind, headers=SAME_ORIGIN
                )
                assert artifact.status_code == 200 and artifact.content == expected
            other, other_csrf = await signed_in(client, provider, "synthetic-b")
            assert other != owner
            denied = await client.post(
                path + "/pdf",
                headers={**SAME_ORIGIN, "X-GMI-CSRF": other_csrf},
                json={},
            )
            assert denied.status_code == 404 and not denied.content.startswith(b"%PDF-")
            assert memory.active == 0 and len(memory.saved) == 1

    asyncio.run(run())
