"""Same-scope reconstruction retains the actual verified identity source."""

from __future__ import annotations

from typing import TYPE_CHECKING, Literal

import pytest

from game_market_intel.research_reports.joint_contract import JointDescriptor
from game_market_intel.research_reports.joint_selection import (
    SelectedNeutralResearchRequest,
    selection_matches_scope,
)
from game_market_intel.services.report_regeneration_requests import (
    request_from_regeneration_descriptor,
)
from game_market_intel.services.selected_igdb_research_report import (
    SelectedIgdbResearchReportRequest,
)

if TYPE_CHECKING:
    from test_joint_game_evidence import scope
    from test_joint_neutral_identity import neutral_scope
else:
    from tests.unit.test_joint_game_evidence import scope
    from tests.unit.test_joint_neutral_identity import neutral_scope


@pytest.mark.parametrize("source", ["IGDB", "Wikidata", "Steam"])
def test_joint_regeneration_preserves_source_and_revision(
    source: Literal["IGDB", "Wikidata", "Steam"],
) -> None:
    selected = scope() if source == "IGDB" else neutral_scope(source)
    descriptor = JointDescriptor(scope=selected)
    original = descriptor.model_dump_json()
    request = request_from_regeneration_descriptor(descriptor)
    assert selection_matches_scope(request, selected)
    assert isinstance(
        request, (SelectedIgdbResearchReportRequest, SelectedNeutralResearchRequest)
    )
    assert request.research_object_revision == selected.research_object.revision
    assert request.selected_title == selected.research_object.title
    if source == "IGDB":
        assert isinstance(request, SelectedIgdbResearchReportRequest)
    else:
        assert isinstance(request, SelectedNeutralResearchRequest)
        assert request.canonical_source == source
        assert (
            request.canonical_source_id == selected.research_object.canonical_source_id
        )
        assert not hasattr(request, "igdb_id")
    assert descriptor.model_dump_json() == original
