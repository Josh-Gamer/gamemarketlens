"""IGDB date presentation retains the saved row boundary and exact evidence."""

from __future__ import annotations

import io
import json
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING

import httpx
import pytest
import research_report_g8a_projection_legacy as legacy
from pypdf import PdfReader

from game_market_intel.publication.assets import AssetBundle
from game_market_intel.publication.igdb import release_dates
from game_market_intel.publication.model import from_joint
from game_market_intel.publication.reader import reader_text
from game_market_intel.publication.renderer import render_pdf
from game_market_intel.research_reports.igdb_fact_projector import (
    IgdbStructuredFactProjector,
)
from game_market_intel.research_reports.joint_contract import JointFact, Stream
from game_market_intel.research_reports.joint_report import JointReportExport
from tools.verification.joint_fixtures import JointFixtures
from tools.verification.publication_fixtures import NOW

if TYPE_CHECKING:
    import test_private_source_failures as service
else:
    from tests.unit import test_private_source_failures as service


class ReleaseFixtures(JointFixtures):
    def transport(self, stream: Stream) -> httpx.MockTransport:
        original = super().transport(stream)

        async def wire(request: httpx.Request) -> httpx.Response:
            response = await original.handle_async_request(request)
            if stream == "igdb" and request.url.host == "api.igdb.com":
                payload = response.json()
                payload[0]["release_dates"] = [
                    {
                        "date": 1_600_128_000,
                        "human": "Sep 15, 2020",
                        "platform": {"name": "Synthetic PC"},
                        "release_region": {"region": "Worldwide"},
                        "status": {"name": "Full Release"},
                    },
                    {
                        "date": 1_700_000_000,
                        "platform": {"name": "Synthetic Console"},
                    },
                    {"human": "Third row must stay out of the observation"},
                ]
                return httpx.Response(200, json=payload)
            return response

        return httpx.MockTransport(wire)


@pytest.fixture(scope="module")
def saved() -> JointReportExport:
    result, _, _ = service.run(ReleaseFixtures())
    assert isinstance(result, JointReportExport)
    return result


def release_fact(saved: JointReportExport) -> JointFact:
    return next(
        f
        for f in saved.report.structured_facts
        if f.locator == "json:igdb_game_profile_source_v1#/release_dates"
    )


def test_saved_report_rows_keep_conditions_and_exact_original(
    saved: JointReportExport,
) -> None:
    original = saved.model_dump_json()
    fact = release_fact(saved)
    text = release_dates(saved, fact)
    assert text is not None
    lines = text.splitlines()
    assert "2020-09-15 UTC" in lines[1]
    assert "Platform: Synthetic PC" in lines[1]
    assert "Worldwide" in lines[1] and "Full Release" in lines[1]
    assert "2023-11-14 UTC" in lines[2]
    assert "Platform: Synthetic Console" in lines[2]
    assert "Worldwide" not in lines[2] and "Full Release" not in lines[2]
    assert "Third row" not in text and "row 1" not in text
    assert "not independently verified" in text
    assert reader_text(saved, fact, exact=True) == fact.statement
    assert saved.model_dump_json() == original
    wire = json.loads(original)
    assert wire["igdb_projection"]["release_dates"][0][0] == 1_600_128_000
    assert JointReportExport.model_validate_json(original) == saved


@pytest.mark.parametrize(
    "change",
    [
        {"locator": "/other"},
        {"stream": "wikidata"},
        {"kind": "player_text"},
        {"statement": "IGDB reports release context: an unrelated saved statement."},
    ],
)
def test_unowned_statement_falls_back_unchanged(
    saved: JointReportExport, change: dict[str, str]
) -> None:
    fact = release_fact(saved).model_copy(update=change)
    assert release_dates(saved, fact) is None
    assert reader_text(saved, fact) == fact.statement


@pytest.mark.parametrize("row_count", [1, 2, 3])
def test_projector_display_bounds_and_unicode_are_preserved(
    saved: JointReportExport, row_count: int
) -> None:
    _, _, material = legacy._selected_material()
    assert material.structured_projection is not None
    projection = replace(
        material.structured_projection,
        release_dates=(
            (1_700_000_000, "界" * 81, "🎮" * 81, "R" * 80, "S" * 81),
            (None, None, None, None, None),
            (None, "Third row excluded", None, None, None),
        )[:row_count],
    )
    drafted = IgdbStructuredFactProjector().project(
        replace(material, structured_projection=projection)
    )
    draft = next(d.draft for d in drafted if d.owner_key == "igdb.release_context")
    fact = release_fact(saved).model_copy(update={"statement": draft.statement})
    boundary = saved.model_copy(update={"igdb_projection": projection})
    text = release_dates(boundary, fact)
    assert text is not None
    assert "界" * 79 + "…" in text and "🎮" * 79 + "…" in text
    assert "🎮" * 80 not in text and "Third row excluded" not in text
    if row_count == 1:
        assert "Release status: " + "S" * 79 + "…" in text
    else:
        assert "Release status" not in text
        assert "Release date and conditions were not retained." in text


def test_pdf_body_is_readable_but_appendix_and_citations_remain_exact(
    saved: JointReportExport, tmp_path: Path
) -> None:
    original = saved.model_dump_json().encode()
    publication = from_joint(original, exported_at=NOW)
    fact = release_fact(saved)
    assert (
        next(f.text for f in publication.facts if f.key == fact.fact_id)
        == fact.statement
    )
    blocks = [
        b
        for s in publication.sections
        for b in s.blocks
        if b.text.startswith("Release dates recorded by IGDB")
    ]
    assert blocks and all(b.references for b in blocks)
    data = render_pdf(publication, AssetBundle(status="Synthetic zero-image case."))
    text = "".join(
        "".join(page.extract_text().split())
        for page in PdfReader(io.BytesIO(data)).pages
    )
    assert "ReleasedatesrecordedbyIGDB" in text
    assert "".join(fact.statement.split()) in text
    assert saved.model_dump_json().encode("utf-8") == original
    (tmp_path / "synthetic-release-dates.json").write_bytes(original)
    (tmp_path / "synthetic-release-dates.pdf").write_bytes(data)
