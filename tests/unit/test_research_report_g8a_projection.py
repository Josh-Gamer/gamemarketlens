"""Phase 6G-G8A and G8A.1 projection, locator, owner, and budget contracts."""

from __future__ import annotations

from dataclasses import replace

import research_report_g8a_projection_legacy as legacy

from game_market_intel.research_reports.igdb_fact_projector import (
    IgdbStructuredFactProjector,
)

_REPLACED_TEST = (
    "test_projector_uses_whole_values_and_explicit_pre_fact_statement_budgets"
)
for _name, _value in vars(legacy).items():
    if _name.startswith("test_") and _name != _REPLACED_TEST:
        globals()[_name] = _value


def test_projector_enforces_exact_component_bounds_and_discloses_shortening() -> None:
    _, _, material = legacy._selected_material()
    assert material.structured_projection is not None
    values = ("A" * 80, "B" * 81, "C" * 200)
    projection = replace(
        material.structured_projection,
        canonical_title="T" * 200,
        developers=values,
        publishers=values,
        platforms=values,
        genres=values,
        game_modes=values,
        themes=values,
        player_perspectives=values,
        game_type="Y" * 81,
        game_status="Z" * 200,
        version_title="V" * 81,
        version_parent=(12, "P" * 200),
        parent_game=(13, "G" * 80),
        release_dates=(
            (
                1_700_000_000,
                "H" * 81,
                "L" * 200,
                "R" * 80,
                "S" * 81,
            ),
        ),
    )

    facts = IgdbStructuredFactProjector().project(
        replace(material, structured_projection=projection)
    )
    by_owner = {item.owner_key: item.draft for item in facts}

    identity = by_owner["igdb.identity"]
    assert "T" * 79 + "…" in identity.statement
    assert "T" * 80 not in identity.statement
    assert identity.limitation == (
        "Statement represents 1 of 1 available projected identity fields. "
        "1 displayed component was shortened to the 80-Unicode-scalar bound."
    )

    platforms = by_owner["igdb.platforms"]
    assert "A" * 80 in platforms.statement
    assert "B" * 79 + "…" in platforms.statement
    assert "C" * 79 + "…" in platforms.statement
    assert "B" * 80 not in platforms.statement
    assert "C" * 80 not in platforms.statement
    assert platforms.limitation == (
        "Statement represents 3 of 3 available projected values for platforms. "
        "2 displayed components were shortened to the 80-Unicode-scalar bound."
    )

    relationship = by_owner["igdb.version_relationship"]
    assert "V" * 79 + "…" in relationship.statement
    assert "P" * 79 + "…" in relationship.statement
    assert "G" * 80 in relationship.statement
    assert relationship.limitation == (
        "Statement represents 3 of 3 available projected fields. "
        "2 displayed components were shortened to the 80-Unicode-scalar bound."
    )

    release = by_owner["igdb.release_context"]
    assert "H" * 79 + "…" in release.statement
    assert "L" * 79 + "…" in release.statement
    assert "R" * 80 in release.statement
    assert "S" * 79 + "…" in release.statement
    assert "H" * 80 not in release.statement
    assert "L" * 80 not in release.statement
    assert "S" * 80 not in release.statement
    assert release.limitation == (
        "Statement represents 4 of 4 available projected release text components. "
        "3 displayed components were shortened to the 80-Unicode-scalar bound."
    )

    taxonomy = by_owner["igdb.taxonomy"]
    assert "Y" * 79 + "…" in taxonomy.statement
    assert "Z" * 79 + "…" in taxonomy.statement
    assert taxonomy.limitation is not None
    assert "2 displayed components were shortened" in taxonomy.limitation

    assert all(len(item.draft.statement) <= 800 for item in facts)
    assert all(
        item.draft.limitation is None or len(item.draft.limitation) <= 500
        for item in facts
    )


def test_release_context_uses_only_first_two_sparse_rows_and_discloses_row_bound() -> (
    None
):
    _, _, material = legacy._selected_material()
    assert material.structured_projection is not None
    projection = replace(
        material.structured_projection,
        release_dates=(
            (1_700_000_000, None, None, None, None),
            (None, "Second row", None, None, None),
            (None, "ROW3 MUST NOT APPEAR", None, None, None),
            (None, None, "ROW4 MUST NOT APPEAR", None, None),
        ),
    )

    facts = IgdbStructuredFactProjector().project(
        replace(material, structured_projection=projection)
    )
    release = next(
        item.draft for item in facts if item.owner_key == "igdb.release_context"
    )

    assert "row 1 date 2023-11-14 UTC" in release.statement
    assert "row 2 label Second row" in release.statement
    assert "row 3" not in release.statement
    assert "row 4" not in release.statement
    assert "ROW3 MUST NOT APPEAR" not in release.statement
    assert "ROW4 MUST NOT APPEAR" not in release.statement
    assert release.limitation == (
        "Statement represents 2 of 4 available projected release rows."
    )
