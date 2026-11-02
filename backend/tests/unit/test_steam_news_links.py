"""Offline regression for Steam's space-bearing external-post links."""

from __future__ import annotations

import hashlib
import io
from typing import TYPE_CHECKING

import pytest
from pypdf import PdfReader

from game_market_intel.public_links import public_link
from game_market_intel.publication.assets import AssetBundle
from game_market_intel.publication.renderer import render_pdf
from game_market_intel.research_reports.news_evidence import (
    RetainedNewsExcerpt,
    retain_news_excerpts,
)
from game_market_intel.research_reports.news_plan import PlannedNewsSource
from game_market_intel.sources.steam_news import (
    SteamNewsInvalid,
    SteamNewsSnapshot,
    project_steam_news,
)

if TYPE_CHECKING:
    import test_saved_news as saved_fixture
    from test_news_collection_completion import snapshot as original_snapshot
    from test_news_evidence import OWNER, REQUEST, allow, grant
    from test_news_pdf import publication
    from test_news_presentation import read
    from test_steam_news_projection import NOW, request, response, row
else:
    from tests.unit import test_saved_news as saved_fixture
    from tests.unit.test_news_collection_completion import snapshot as original_snapshot
    from tests.unit.test_news_evidence import OWNER, REQUEST, allow, grant
    from tests.unit.test_news_pdf import publication
    from tests.unit.test_news_presentation import read
    from tests.unit.test_steam_news_projection import NOW, request, response, row

PREFIX = "https://steamstore-a.akamaihd.net/news/externalpost/"


@pytest.mark.parametrize("feed", ["Synthetic Feed", "Synthetic,%20Example%20Feed"])
def test_source_url_stays_exact_through_save_and_clickable_evidence(feed: str) -> None:
    original = PREFIX + feed + "/99001"
    body = response(row(url=original))
    saved = project_steam_news(body, request(), NOW)
    item = saved.items[0]
    assert item.url == original
    assert item.reading_url == original.replace(" ", "%20")
    assert public_link(item.reading_url) == item.reading_url
    assert saved.response_sha256 == hashlib.sha256(body).hexdigest()
    assert "reading_url" not in item.model_dump()
    assert SteamNewsSnapshot.model_validate_json(saved.model_dump_json()) == saved
    record = retain_news_excerpts(
        saved,
        (grant(saved, display=True),),
        owner_user_id=OWNER,
        product_request_id=REQUEST,
        synthetic=True,
        now=NOW,
        check=allow,
    )[0]
    reopened = RetainedNewsExcerpt.model_validate_json(record.model_dump_json())
    assert reopened.item.url == original
    evidence = reopened.evidence(OWNER, NOW)
    assert evidence.source_url == item.reading_url
    assert evidence.original_sha256 == record.sha256
    assert evidence.web_allowed and evidence.pdf_allowed
    assert evidence.statement == item.excerpt
    assert not item.publisher_verified


def test_saved_web_and_pdf_use_same_encoded_link_after_source_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def linked_snapshot(
        source: PlannedNewsSource, *, feed: str | None = None
    ) -> SteamNewsSnapshot:
        original = original_snapshot(source, feed=feed)
        rows = tuple(
            row(
                appid=source.request.steam_app_id,
                gid=item.gid,
                url=PREFIX + "Synthetic Feed/" + item.gid,
                contents=item.excerpt,
                title=item.title,
                feedname=item.feed_name,
                feedlabel=item.feed_label,
                date=int(item.published_at.timestamp()),
            )
            for item in original.items
        )
        return project_steam_news(
            response(*rows, appid=source.request.steam_app_id),
            source.request,
            original.retrieved_at,
        )

    monkeypatch.setattr(saved_fixture, "snapshot", linked_snapshot)
    case = saved_fixture.fixture(source_failure=True)
    reader = read(case)
    assert reader.collection[0].state == "failed"
    assert len(reader.events) == 1
    expected = PREFIX + "Synthetic%20Feed/123"
    assert reader.evidence[0].evidence.source_url == expected
    saved_bytes = case.value.to_bytes()
    pdf = PdfReader(io.BytesIO(render_pdf(publication(case), AssetBundle())))
    targets = [
        str(action["/URI"])
        for page in pdf.pages
        for annotation in page.get("/Annots", [])
        if (action := annotation.get_object().get("/A")) and "/URI" in action
    ]
    assert expected in targets
    assert PREFIX + "Synthetic Feed/123" not in targets
    assert case.value.to_bytes() == saved_bytes


@pytest.mark.parametrize(
    "url",
    [
        PREFIX + "Synthetic%09Feed/99001",
        PREFIX + "Synthetic%0aFeed/99001",
        PREFIX + "Synthetic%00Feed/99001",
        PREFIX + "Synthetic%20Feed%5c/99001",
        PREFIX + "Synthetic%20Feed%2fprivate/99001",
        PREFIX + "Synthetic%20Feed/99001?api_key=synthetic-secret",
        PREFIX + "Synthetic%20Feed/99001#private",
        PREFIX + "Synthetic%20Feed/not-a-gid",
        PREFIX + "Synthetic%20Feed/" + "9" * 21,
        PREFIX + "x" * 161 + "%20/99001",
        "https://steamstore-a.akamaihd.net/private/Synthetic%20Feed/99001",
        "https://steamstore-a.akamaihd.net.evil.test/news/externalpost/A%20B/1",
        "https://user@steamstore-a.akamaihd.net/news/externalpost/A%20B/1",
        "https://steamstore-a.akamaihd.net:444/news/externalpost/A%20B/1",
        "https://127.0.0.1/news/externalpost/A%20B/1",
        "https://example.com/news/externalpost/A%20B/1",
        "http://steamstore-a.akamaihd.net/news/externalpost/A%20B/1",
    ],
)
def test_space_exception_does_not_relax_other_link_guards(url: str) -> None:
    with pytest.raises(ValueError):
        public_link(url)
    with pytest.raises(SteamNewsInvalid):
        project_steam_news(response(row(url=url)), request(), NOW)


def test_only_source_boundary_accepts_literal_path_spaces() -> None:
    with pytest.raises(ValueError):
        public_link(PREFIX + "Synthetic Feed/99001")
    with pytest.raises(SteamNewsInvalid):
        project_steam_news(
            response(row(url="https://example.com/Synthetic Feed")), request(), NOW
        )
