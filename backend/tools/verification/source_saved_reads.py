"""Read saved body/evidence/artwork/PDF while native source turns remain occupied."""

from __future__ import annotations

import asyncio
import hashlib
import io
import json
import time
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from pypdf import PdfReader
from sqlalchemy import select, text

from game_market_intel.publication.visual_configuration import (
    SavedReportVisualConfiguration,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.storage.postgresql.report_history_models import (
    AutomaticReportArtifactRow,
)
from tools.verification.saved_visual_cases import adopt
from tools.verification.saved_visual_pg import receipt


class SavedReads:
    def __init__(self, admin, runtime, owner, visual, output):
        self.admin, self.owner, self.visual, self.output = admin, owner, visual, output
        table = AutomaticReportArtifactRow.__table__
        with admin.connect() as connection:
            candidates = connection.scalars(
                select(table.c.content).where(
                    table.c.owner_user_id == owner, table.c.artifact_kind == "json"
                )
            ).all()
        originals = [
            JointReportExport.model_validate_json(bytes(raw))
            for raw in candidates
            if json.loads(bytes(raw))["schema_version"]
            == "selected_joint_game_evidence_v1"
        ]
        self.original = next(
            item
            for item in originals
            if item.descriptor.scope.research_object.canonical_source_id == "100"
        )
        self.path = "/api/v1/reports/" + self.original.report.report_id
        # This seeded historical original has no current discovery manifest.
        # Adopt an exact finite synthetic saved-image grant before any acquisition.
        raw = next(
            bytes(raw)
            for raw in candidates
            if json.loads(bytes(raw)).get("report", {}).get("report_id")
            == self.original.report.report_id
        )
        now = datetime.now(UTC).replace(microsecond=0)
        adopt(
            runtime,
            SavedReportVisualConfiguration(
                "saved-report-visual-v2",
                uuid4(),
                owner,
                self.original.report.report_id,
                hashlib.sha256(raw).hexdigest(),
                100,
                now - timedelta(seconds=1),
                now + timedelta(minutes=45),
                1,
                1,
                8_388_608,
                "private-owner",
                "synthetic:source-busy-saved-read",
                now + timedelta(hours=1),
            ),
        )
        self.timings = []

    def image_state(self):
        with self.admin.connect() as connection:
            return connection.execute(
                text(
                    "SELECT configuration,claims,closed,md5(web_cache),md5(pdf_cache) "
                    "FROM gmi.saved_report_visual_admissions WHERE report_id=:r"
                ),
                {"r": self.original.report.report_id},
            ).all()

    async def prepare(self, client, headers):
        # Populate both independent finite image grants before the slow-source load.
        for suffix in ("/presentation", "/pdf"):
            response = await client.post(self.path + suffix, headers=headers, json={})
            assert response.status_code == 200, (suffix, response.text[:300])
            assert receipt(response)["consumed"]
            assert len(receipt(response)["images"]) == 3
        response = await client.get(self.path, headers=headers)
        assert response.status_code == 200, response.text
        self.detail = response.json()
        self.image_snapshot = self.image_state()
        self.image_calls = tuple(self.visual.calls)

    async def during(self, client, headers, other_headers):
        async def read(suffix, method):
            started = time.monotonic()
            response = await (
                client.get(self.path + suffix, headers=headers)
                if method == "get"
                else client.post(self.path + suffix, headers=headers, json={})
            )
            elapsed = time.monotonic() - started
            self.timings.append(
                {
                    "kind": suffix or "body_evidence",
                    "seconds": elapsed,
                    "status": response.status_code,
                }
            )
            (self.output / "saved-read-attempts.json").write_text(
                json.dumps(self.timings, indent=2) + "\n", encoding="utf-8"
            )
            assert response.status_code == 200, (suffix, response.text[:300])
            assert response.headers["cache-control"] == "no-store"
            assert elapsed < 2, (suffix, elapsed)
            if method == "get":
                assert response.json() == self.detail
            else:
                proof = receipt(response)
                assert proof["cache_reused"] and not proof["consumed"]
                assert not proof["requests"]

        async def read_pdf():
            started = time.monotonic()
            response = await client.post(self.path + "/pdf", headers=headers, json={})
            return response, time.monotonic() - started

        tick = time.monotonic()
        pdf_task = asyncio.create_task(read_pdf())
        try:
            for _ in range(3):
                await asyncio.gather(
                    read("", "get"),
                    read("/presentation?read=saved", "post"),
                    read("/presentation?read=saved&view=thumbnail", "post"),
                )
        finally:
            pdf, pdf_elapsed = await pdf_task
        elapsed = time.monotonic() - tick
        assert pdf.status_code == 200, pdf.text[:300]
        assert pdf_elapsed < 10, pdf_elapsed
        assert elapsed < 10, elapsed  # Retain the independent whole-read-group bound.
        proof = receipt(pdf)
        assert proof["cache_reused"] and not proof["consumed"] and not proof["requests"]
        assert len(proof["images"]) == 3
        reader = PdfReader(io.BytesIO(pdf.content))
        assert reader.pages and reader.pages[0].images
        assert reader.pages[0].extract_text()
        self.timings.append(
            {
                "kind": "pdf",
                "seconds": pdf_elapsed,
                "combined_read_seconds": elapsed,
            }
        )
        (self.output / "saved-during-slow-source.pdf").write_bytes(pdf.content)
        foreign = await client.post(
            self.path + "/presentation?read=saved", headers=other_headers, json={}
        )
        assert foreign.status_code == 404, foreign.text
        assert self.image_state() == self.image_snapshot
        assert tuple(self.visual.calls) == self.image_calls
        result = {
            "scope": "native SC23 protected ASGI, synthetic providers, uncapped host",
            "body_and_evidence_exact": True,
            "image_cache_claims_unchanged": True,
            "additional_image_requests": 0,
            "cross_owner_denied": True,
            "timings": self.timings,
            "pdf_sha256": hashlib.sha256(pdf.content).hexdigest(),
            "pdf_bytes": len(pdf.content),
        }
        (self.output / "saved-during-slow-source.json").write_text(
            json.dumps(result, indent=2) + "\n", encoding="utf-8"
        )
        return result
