"""Edition/base originals survive generation and reject relabelled saved evidence."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import httpx
import pytest
from pydantic import AnyHttpUrl

from game_market_intel.research_reports.ids import create_research_object_id
from game_market_intel.research_reports.joint_contract import (
    JointScope,
    JointStop,
    Stream,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.models import (
    ResearchObject,
    ResearchObjectInput,
)
from tools.verification.joint_fixtures import JointFixtures

if TYPE_CHECKING:
    import test_edition_base as edition
    import test_private_source_failures as base
else:
    from tests.unit import test_edition_base as edition
    from tests.unit import test_private_source_failures as base


def admission() -> base.Admission:
    result = base.Admission()
    selected = ResearchObjectInput(
        title=edition.identity_row()["name"],
        canonical_source="IGDB",
        canonical_source_id="200",
        canonical_url=AnyHttpUrl(
            "https://www.igdb.com/games/clockwork-orchard-deluxe-edition"
        ),
        revision=1,
    )
    original = result.scope.model_dump()
    original.update(
        research_object=ResearchObject(
            **selected.model_dump(),
            research_object_id=create_research_object_id(selected),
        ),
        requested_streams=("igdb",),
        bindings=(
            result.scope.bindings[0].model_copy(
                update={
                    "provider_id": "200",
                    "game_type": "version",
                    "edition": "selected_edition",
                }
            ),
        ),
        use_versions=(result.scope.use_versions[0],),
        edition_base=edition.proof(),
    )
    result.scope = JointScope.model_validate(original)
    return result


class Fixtures(JointFixtures):
    def transport(self, stream: Stream) -> httpx.MockTransport:
        inner = super().transport(stream)

        async def wire(request: httpx.Request) -> httpx.Response:
            if stream == "igdb" and request.url.host == "api.igdb.com":
                query = request.content.decode("utf-8")
                assert "version_parent.summary" in query
                assert "where id = 200" in query
                return httpx.Response(200, json=[edition.profile_row()])
            return await inner.handle_async_request(request)

        return httpx.MockTransport(wire)


def generated() -> JointReportExport:
    result, settled, model = base.run(Fixtures(), admission())
    assert isinstance(result, JointReportExport)
    assert len(model.calls) == 2 and settled.actions[-1] == "close"
    return result


def test_selected_edition_and_base_have_distinct_retained_facts() -> None:
    result = generated()
    assert result.report.research_object.canonical_source_id == "200"
    assert result.report.research_object.title.endswith("Deluxe Edition")
    assert result.igdb_projection and result.igdb_projection.source_game_id == 200
    assert result.edition_base_projection
    assert result.edition_base_projection.source_game_id == 100
    facts = result.report.structured_facts
    assert any(f.statement == edition.profile_row()["summary"] for f in facts)
    assert any(
        f.locator.startswith("/edition_base/")
        and f.statement.startswith("Base game — Clockwork Orchard: ")
        and "restore its machines" in f.statement
        for f in facts
    )
    assert len(facts) <= 12
    assert result.pricing is None
    assert JointReportExport.model_validate_json(result.model_dump_json()) == result


@pytest.mark.parametrize(
    "change",
    [
        "missing_original",
        "missing_relation",
        "wrong_title",
        "changed_fact",
        "wrong_parent",
    ],
)
def test_original_readback_rejects_changed_or_orphaned_base(change: str) -> None:
    value: dict[str, Any] = generated().model_dump(mode="json")
    if change == "missing_original":
        value.pop("edition_base_projection")
    elif change == "missing_relation":
        value["descriptor"]["scope"].pop("edition_base")
    elif change == "wrong_title":
        value["edition_base_projection"]["canonical_title"] = "Unrelated Game"
    elif change == "changed_fact":
        value["edition_base_projection"]["summary"] = "A different saved assertion."
    else:
        value["igdb_projection"]["version_parent"] = [999, "Unrelated Game"]
    with pytest.raises((ValueError, JointStop)):
        JointReportExport.model_validate(value)
