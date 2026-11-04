"""C reader custody remains distinct from original/B snapshot custody."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from game_market_intel.research_reports.strategy_reader_bindings import (
    reader_source_bindings,
)
from game_market_intel.research_reports.strategy_semantic_presentation import (
    present_semantic,
)

if TYPE_CHECKING:
    from test_strategy_commercial_bundle import commercial_bundle
    from test_strategy_core import NOW
    from test_strategy_mixed_events import composed
    from test_strategy_news_presentation import generate, source_with_history
    from test_strategy_semantic_artifact import saved
else:
    from tests.unit.test_strategy_commercial_bundle import commercial_bundle
    from tests.unit.test_strategy_core import NOW
    from tests.unit.test_strategy_mixed_events import composed
    from tests.unit.test_strategy_news_presentation import generate, source_with_history
    from tests.unit.test_strategy_semantic_artifact import saved


def test_c_projection_binds_only_visible_c_evidence_and_keeps_saved_bytes() -> None:
    bundle = source_with_history()
    value, responses = generate(bundle)
    before = value.model_dump_json()
    reader = present_semantic(value, now=bundle.news.completed_at)
    assert reader.version == "strategy-reader-v5"
    assert reader.source_bindings
    base_ids = {row.evidence_id for row in bundle.base.evidence}
    assert {row.evidence_id for row in reader.source_bindings} == {
        row.evidence_id for row in reader.evidence if row.evidence_id not in base_ids
    }
    assert {row.family for row in reader.source_bindings} == {"steam_news"}
    assert reader.history_figures and reader.discovery
    assert value.model_dump_json() == before and len(responses.inputs) == 2


def test_commercial_bindings_cover_target_and_collected_competitors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bundle = commercial_bundle(monkeypatch, competition=True)
    evidence = tuple(
        row for row in bundle.evidence if row.web_allowed and row.pdf_allowed
    )
    bindings = reader_source_bindings(bundle, evidence)
    assert {row.family for row in bindings} == {"steam_news", "gamalytic"}
    assert {row.subject_id for row in bindings if row.family == "gamalytic"} == {
        row.subject_id for row in bundle.scope.subjects
    }
    for binding in bindings:
        row = next(row for row in evidence if row.evidence_id == binding.evidence_id)
        assert binding.model_dump(exclude={"family"}) == row.model_dump(
            include=set(type(binding).model_fields) - {"family"}
        )


def test_mixed_retained_news_and_official_pages_have_distinct_families() -> None:
    _, _, bundle = composed()
    bindings = reader_source_bindings(bundle, bundle.evidence)
    assert {row.family for row in bindings} == {"steam_news", "official_web"}


@pytest.mark.parametrize(
    "field",
    ["subject_id", "source_id", "locator", "original_sha256", "pdf_allowed"],
)
def test_changed_c_reader_binding_or_permission_is_rejected(field: str) -> None:
    bundle = source_with_history()
    row = next(row for row in bundle.evidence if row.evidence_id.startswith("e-news-"))
    changed = row.model_copy(
        update={field: False if field == "pdf_allowed" else "wrong"}
    )
    with pytest.raises(ValueError, match="custody or permission mismatch"):
        reader_source_bindings(bundle, (changed,))


def test_original_reader_retains_v4_without_new_fields() -> None:
    reader = present_semantic(saved(), now=NOW)
    assert reader.version == "strategy-reader-v4"
    assert "source_bindings" not in reader.model_dump()
