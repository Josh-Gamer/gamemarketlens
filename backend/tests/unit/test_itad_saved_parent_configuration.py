"""Closed four-field saved-root configuration with the existing parser budgets."""

from __future__ import annotations

import json
from dataclasses import replace
from typing import TYPE_CHECKING, Any, cast

import pytest

from game_market_intel.api.bff_application_config import load_controlled_research
from game_market_intel.api.bff_itad_config import ITAD_CONFIGURATION_KEY
from game_market_intel.research_reports.controlled_research import (
    ControlledResearchAdmission,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from tools.verification.itad_fixtures import NOW

if TYPE_CHECKING:
    from test_itad_report import profile_inputs
else:
    from tests.unit.test_itad_report import profile_inputs

SAVED = {
    "report_id": "report-000000000061",
    "scope_sha256": "a" * 64,
    "json_sha256": "b" * 64,
    "markdown_sha256": "c" * 64,
}


def values(parent: Any) -> dict[str, str]:
    source = profile_inputs()
    profile = json.loads(source[ITAD_CONFIGURATION_KEY])
    profile["saved_parent"] = parent
    source[ITAD_CONFIGURATION_KEY] = json.dumps(profile)
    return source


def test_optional_config_is_private_and_does_not_reconstruct_a_receipt() -> None:
    old = load_controlled_research(profile_inputs())
    current = load_controlled_research(values(SAVED))
    assert old is not None and old.saved_parent is None
    assert current is not None and current.saved_parent is not None
    assert replace(current, saved_parent=None) == old
    assert current.saved_parent.report_id == SAVED["report_id"]
    assert SAVED["report_id"] not in repr(current.saved_parent)
    assert not ControlledResearchAdmission(current, lambda: NOW)._parents


@pytest.mark.parametrize(
    "parent",
    [
        None,
        [],
        [SAVED],
        "root",
        1,
        True,
        {},
        *({k: v for k, v in SAVED.items() if k != field} for field in SAVED),
        dict(SAVED, extra="bad"),
        *(
            {**SAVED, "report_id": value}
            for value in (
                "report-*",
                "report-000000000061x",
                "REPORT-000000000061",
                61,
                None,
            )
        ),
        *(
            {**SAVED, field: value}
            for field in ("scope_sha256", "json_sha256", "markdown_sha256")
            for value in cast(
                tuple[Any, ...],
                ("a" * 63, "a" * 65, "g" * 64, "A" * 64, None, 64, []),
            )
        ),
    ],
)
def test_invalid_saved_parent_is_finitely_rejected(parent: Any) -> None:
    with pytest.raises(ValueError, match=ITAD_CONFIGURATION_KEY):
        load_controlled_research(values(parent))


@pytest.mark.parametrize("field", tuple(SAVED))
def test_duplicate_fields_are_rejected_by_original_parser(field: str) -> None:
    source = values(SAVED)
    needle = json.dumps(field) + ": " + json.dumps(SAVED[field])
    assert source[ITAD_CONFIGURATION_KEY].count(needle) == 1
    source[ITAD_CONFIGURATION_KEY] = source[ITAD_CONFIGURATION_KEY].replace(
        needle, needle + ", " + needle
    )
    with pytest.raises(ValueError, match=ITAD_CONFIGURATION_KEY):
        load_controlled_research(source)


def test_closed_wins_and_other_modes_cannot_use_saved_parent() -> None:
    source = values(SAVED)
    for mode in (
        "igdb_only",
        "search_only",
        "metadata_search",
        "metadata_selected",
        "steam_store_selected",
        "steam_feedback_selected",
    ):
        with pytest.raises(ValueError):
            load_controlled_research({**source, "GMI_BFF_RESEARCH_MODE": mode})
    closed = load_controlled_research(
        {
            **source,
            "GMI_BFF_RESEARCH_MODE": "closed",
            ITAD_CONFIGURATION_KEY: "invalid",
        }
    )
    assert (
        closed is not None and closed.mode == "closed" and closed.saved_parent is None
    )
    with pytest.raises(ResearchCostUnavailable):
        ControlledResearchAdmission(closed, lambda: NOW).check_window(None)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "fault", ["bytes", "depth", "nodes", "owner", "window", "mixed"]
)
def test_existing_budgets_and_profile_authority_are_not_relaxed(fault: str) -> None:
    source = values(SAVED)
    profile = json.loads(source[ITAD_CONFIGURATION_KEY])
    if fault == "bytes":
        profile["query"] = "x" * 4096
    elif fault == "depth":
        profile["saved_parent"] = [[[[[SAVED]]]]]
    elif fault == "nodes":
        profile["saved_parent"] = ["a"] * 129
    elif fault == "owner":
        profile["owner"] = "00000000-0000-0000-0000-000000000000"
    elif fault == "window":
        profile["end"] = "2026-09-20T06:00:00Z"
    else:
        source["GMI_BFF_RESEARCH_STEAM_STORE"] = "{}"
    source[ITAD_CONFIGURATION_KEY] = json.dumps(profile)
    with pytest.raises(ValueError):
        load_controlled_research(source)
