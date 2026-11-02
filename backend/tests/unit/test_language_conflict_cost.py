"""Bound conflict work without changing all-sides refusal or gap precedence."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import pytest

from game_market_intel.sources.igdb_language_support import (
    IgdbLanguage,
    IgdbLanguageSupportType,
    _conflicts,
)

if TYPE_CHECKING:
    from test_igdb_language_support import project, row
else:
    from tests.unit.test_igdb_language_support import project, row


def test_full_language_inventory_uses_linear_identity_comparisons(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    saved = project([row(index) for index in range(192)])
    counts = {"language": 0, "type": 0}
    language_equal = IgdbLanguage.__eq__
    type_equal = IgdbLanguageSupportType.__eq__

    def compare_language(self: Any, other: Any) -> bool:
        counts["language"] += 1
        return bool(language_equal(self, other))

    def compare_type(self: Any, other: Any) -> bool:
        counts["type"] += 1
        return bool(type_equal(self, other))

    monkeypatch.setattr(IgdbLanguage, "__eq__", compare_language)
    monkeypatch.setattr(IgdbLanguageSupportType, "__eq__", compare_type)
    assert _conflicts(saved.rows) == {}
    # Count actual rich comparisons, not wall-clock speed or machine capacity.
    assert counts["language"] + counts["type"] <= 2 * len(saved.rows)


@pytest.mark.parametrize("order", [(0, 1, 2, 3, 4, 5), (5, 3, 1, 4, 2, 0)])
def test_combined_conflicts_preserve_precedence_and_all_sides(
    order: tuple[int, ...],
) -> None:
    rows = [row(index) for index in range(6)]
    rows[1]["id"] = rows[0]["id"]
    rows[3]["language"]["id"] = rows[2]["language"]["id"]
    rows[3]["language_support_type"] = {"id": 80, "name": "Audio"}
    rows[4]["language_support_type"]["name"] = "Subtitles"
    rows[5]["language_support_type"] = {"id": 81, "name": "Audio"}
    source = [rows[index] for index in order]
    result = project(source)
    assert result.state == "partial"
    assert [item.id for item in result.rows] == [rows[5]["id"]]
    expected = {
        0: "duplicate_id",
        1: "duplicate_id",
        2: "conflicting_language",
        3: "conflicting_language",
        4: "conflicting_support_type",
    }
    assert {
        order[item.source_index]: item.reason for item in result.omissions
    } == expected
