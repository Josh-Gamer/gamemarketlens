"""Edition generation keeps base metadata, reviews and prices on their own subject."""

from __future__ import annotations

from typing import TYPE_CHECKING

import httpx
import pytest

from game_market_intel.research_reports.edition_base import BASE_STREAMS, EditionBase
from game_market_intel.research_reports.edition_bindings import label_base
from game_market_intel.research_reports.joint_contract import (
    STREAMS,
    JointScope,
    Stream,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from tools.verification.joint_fixtures import JointFixtures

if TYPE_CHECKING:
    import test_edition_base as edition
    import test_edition_base_report as selected
    import test_private_source_failures as base
else:
    from tests.unit import test_edition_base as edition
    from tests.unit import test_edition_base_report as selected
    from tests.unit import test_private_source_failures as base


class Fixtures(JointFixtures):
    def transport(self, stream: Stream) -> httpx.MockTransport:
        inner = super().transport(stream)

        async def wire(request: httpx.Request) -> httpx.Response:
            if (
                stream == "igdb"
                and request.url.host == "api.igdb.com"
                and stream not in self.failures
            ):
                assert "version_parent.summary" in request.content.decode("utf-8")
                assert "where id = 200" in request.content.decode("utf-8")
                row = edition.profile_row()
                row["version_parent"] = self.itad.bound_payload()[0]
                return httpx.Response(200, json=[row])
            return await inner.handle_async_request(request)

        return httpx.MockTransport(wire)


def admission() -> base.Admission:
    full = base.Admission()
    selection = selected.admission()
    parent = Fixtures().itad.bound_payload()[0]
    proof = EditionBase(
        selected_igdb_id=200,
        igdb_id=1950,
        title=parent["name"],
        canonical_url=parent["url"],
        game_type="base_game",
        inherited_streams=BASE_STREAMS,
    )
    full.scope = JointScope.model_validate(
        {
            **full.scope.model_dump(),
            "research_object": selection.scope.research_object,
            "edition_base": proof,
            "bindings": (
                selection.scope.bindings[0],
                *(label_base(b, proof) for b in full.scope.bindings[1:]),
            ),
        }
    )
    return full


@pytest.mark.parametrize("igdb_available", [True, False])
def test_base_sources_are_reusable_without_becoming_deluxe_evidence(
    igdb_available: bool,
) -> None:
    fixtures = Fixtures()
    if not igdb_available:
        fixtures.failures["igdb"] = 503
    result, settled, model = base.run(fixtures, admission())
    assert isinstance(result, JointReportExport)
    assert result.report.research_object.canonical_source_id == "200"
    assert result.report.research_object.title.endswith("Deluxe Edition")
    expected = set(STREAMS) - (set() if igdb_available else {"igdb"})
    assert {s.stream for s in result.report.source_records} == expected
    for source in result.report.source_records:
        if source.stream != "igdb":
            assert source.attribution.endswith("base game: Clockwork Orchard")
    assert result.pricing and result.pricing.binding.igdb_id == 1950
    assert result.critic_evidence
    critic = result.critic_evidence.projection
    assert critic.binding.igdb_id == 1950
    assert result.pricing.title == critic.title == "Clockwork Orchard"
    assert bool(result.edition_base_projection) is igdb_available
    assert len(model.calls) == 2 and settled.actions[-1] == "close"
    assert JointReportExport.model_validate_json(result.model_dump_json()) == result
