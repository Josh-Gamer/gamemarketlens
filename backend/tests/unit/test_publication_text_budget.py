"""PDF limits follow rendered language without ignoring retained text."""

from __future__ import annotations

import pytest

from game_market_intel.publication.model import (
    MAX_PUBLICATION_CHARACTERS,
    Publication,
    PublicationLimit,
    from_joint,
)
from game_market_intel.publication.text_budget import text_characters
from game_market_intel.research_reports.strategy_contract import Wording
from game_market_intel.research_reports.strategy_presentation import present_strategy
from game_market_intel.research_reports.strategy_semantic_presentation import (
    ReaderWording,
)
from tools.verification.competition_reader_fixture import reader_fixture


@pytest.mark.parametrize("wording_type", [Wording, ReaderWording])
def test_only_typed_wording_selects_a_language(wording_type: type[Wording]) -> None:
    wording = wording_type(en="Alpha", zh_cn="简体资料", zh_tw="繁體資料說明")
    values = {"shared": "shared", "items": [wording]}
    assert text_characters(values) == 6 + 5 + 4 + 6
    assert text_characters(values, "en") == 6 + 5
    assert text_characters(values, "zh-CN") == 6 + 4
    assert text_characters(values, "zh-TW") == 6 + 6
    # Unvalidated dictionaries with similar keys never acquire a discount.
    assert text_characters(wording.model_dump(), "en") == 5 + 4 + 6


def test_pdf_budget_accepts_exact_reader_boundary_and_rejects_next_character() -> None:
    canonical, saved = reader_fixture()
    now = saved.artifact.generated_at
    publication = from_joint(
        canonical, exported_at=now, strategy=present_strategy(saved, now=now)
    )
    full = text_characters(publication)
    rendered = text_characters(publication, "en")
    assert full > rendered
    assert full == text_characters(publication.model_dump())
    data = publication.model_dump()
    data["scope"] += "x" * (MAX_PUBLICATION_CHARACTERS - rendered)
    accepted = Publication.model_validate(data, strict=True)
    assert text_characters(accepted, "en") == MAX_PUBLICATION_CHARACTERS
    assert text_characters(accepted) > MAX_PUBLICATION_CHARACTERS
    # Original multilingual reader data stays present and unchanged.
    assert accepted.strategy == publication.strategy
    assert Publication.model_validate_json(accepted.model_dump_json()) == accepted
    data["scope"] += "x"
    with pytest.raises(PublicationLimit):
        Publication.model_validate(data, strict=True)
