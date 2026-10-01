"""Native report image selection never aliases QIDs or Steam AppIDs to IGDB."""

from __future__ import annotations

import hashlib
from typing import TYPE_CHECKING, Literal

import pytest

from game_market_intel.publication.model import from_joint
from game_market_intel.publication.visual_identity import bound_visual_game_id
from game_market_intel.research_reports.joint_report import JointReportExport
from tools.verification.publication_fixtures import NOW, canonical

if TYPE_CHECKING:
    from test_joint_neutral_identity import JointFixtures, neutral_scope, run_neutral
else:
    from tests.unit.test_joint_neutral_identity import (
        JointFixtures,
        neutral_scope,
        run_neutral,
    )


@pytest.mark.parametrize("source", ["Wikidata", "Steam"])
@pytest.mark.parametrize("associated", [False, True])
def test_saved_native_artwork_requires_validated_cross_id(
    source: Literal["Wikidata", "Steam"],
    associated: bool,
) -> None:
    selected = neutral_scope(source, auxiliary_igdb=associated)
    value, _, _ = run_neutral(selected, JointFixtures())
    assert isinstance(value, JointReportExport)
    raw = value.model_dump_json().encode()
    validated = JointReportExport.model_validate_json(raw, strict=True)
    expected = 1950 if associated else None
    assert bound_visual_game_id(validated) == expected
    publication = from_joint(raw, exported_at=NOW)
    assert publication.igdb_id == expected
    assert publication.canonical_sha256 == hashlib.sha256(raw).hexdigest()
    assert validated.report.research_object.canonical_source == source
    assert validated.model_dump_json().encode() == raw


def test_existing_igdb_report_keeps_its_canonical_artwork() -> None:
    raw = canonical("complete")
    value = JointReportExport.model_validate_json(raw, strict=True)
    expected = int(value.report.research_object.canonical_source_id)
    assert bound_visual_game_id(value) == expected
    assert from_joint(raw, exported_at=NOW).igdb_id == expected
