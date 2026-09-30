"""Private selected products survive real collector and immutable-export boundaries."""

from __future__ import annotations

from typing import TYPE_CHECKING

import httpx
import pytest

from game_market_intel.research_reports.joint_contract import Stream
from game_market_intel.research_reports.joint_report import JointReportExport
from tools.verification.joint_fixtures import JointFixtures

if TYPE_CHECKING:
    import test_private_source_failures as base
else:
    from tests.unit import test_private_source_failures as base


class ProductFixtures(JointFixtures):
    def __init__(self, kind: str, *, edition: bool = False) -> None:
        super().__init__()
        self.kind, self.edition = kind, edition
        self.critic.detail["type"] = {
            "DLC Addon": "DLC",
            "Expansion": "EXPANSION",
            "Episode": "EPISODE",
        }.get(kind, "BASE")

    def transport(self, stream: Stream) -> httpx.MockTransport:
        inner = super().transport(stream)

        async def wire(request: httpx.Request) -> httpx.Response:
            response = await inner.handle_async_request(request)
            if stream == "igdb" and request.url.host == "api.igdb.com":
                await response.aread()
                rows = response.json()
                rows[0]["game_type"] = {"type": self.kind}
                if self.edition:
                    rows[0]["version_title"] = "Deluxe"
                    rows[0]["version_parent"] = {"id": 99, "name": "Original Game"}
                else:
                    rows[0]["parent_game"] = {"id": 99, "name": "Original Game"}
                return httpx.Response(200, json=rows)
            return response

        return httpx.MockTransport(wire)


@pytest.mark.parametrize(
    "kind,binding",
    [
        ("Remake", "remake"),
        ("Remaster", "remaster"),
        ("Port", "port"),
        ("Expanded Game", "expanded_game"),
        ("Standalone Expansion", "standalone_expansion"),
        ("DLC Addon", "dlc"),
        ("Expansion", "expansion"),
        ("Episode", "episode"),
        ("Main Game", "version"),
    ],
)
@pytest.mark.parametrize("store_conflict", [False, True])
def test_selected_product_does_not_inherit_original_evidence(
    kind: str,
    binding: str,
    store_conflict: bool,
) -> None:
    fixture = ProductFixtures(kind, edition=binding == "version")
    if store_conflict:
        fixture.store.html = fixture.store.html.replace(
            fixture.critic.title, "Original Game"
        )
    admission = base.Admission()
    canonical, *others = admission.scope.bindings
    admission.scope = admission.scope.model_copy(
        update={
            "bindings": (
                canonical.model_copy(
                    update={
                        "game_type": binding,
                        "edition": "selected_edition"
                        if binding == "version"
                        else "base_game",
                    }
                ),
                *others,
            )
        }
    )
    result, settled, model = base.run(fixture, admission)
    assert isinstance(result, JointReportExport)
    assert result.igdb_projection and result.igdb_projection.game_type == kind
    assert result.report.research_object.canonical_source_id == "1950"
    assert len(model.calls) == 2 and settled.actions[-1] == "close"
    assert JointReportExport.model_validate_json(result.model_dump_json()) == result
    if store_conflict:
        for stream in ("steam_store", "steam_reviews", "itad", "opencritic"):
            outcome = next(o for o in result.outcomes if o.stream == stream)
            assert outcome.reason == "identity_conflict"
            assert all(f.stream != stream for f in result.report.structured_facts)
            if stream != "steam_store":
                assert outcome.authorized_dispatch_count == 0
        assert fixture.store.review_arrivals == []
        assert "Original Game" not in result.markdown
    else:
        assert {
            o.stream for o in result.outcomes if o.disposition == "acquired"
        } == set(admission.scope.requested_streams)


def test_disputed_steam_binding_cannot_bootstrap_wikidata() -> None:
    fixture = ProductFixtures("DLC Addon")
    fixture.store.html = fixture.store.html.replace(
        fixture.critic.title, "Original Game"
    )
    admission = base.Admission()
    admission.scope = admission.scope.model_copy(
        update={
            "bindings": tuple(
                b.model_copy(update={"game_type": "dlc"})
                if b.stream == "igdb"
                else b.model_copy(update={"evidence_references": ("steam:synthetic",)})
                if b.stream == "wikidata"
                else b
                for b in admission.scope.bindings
            )
        }
    )
    result, _, _ = base.run(fixture, admission)
    assert isinstance(result, JointReportExport)
    assert {s.stream for s in result.report.source_records} == {"igdb"}
    for outcome in result.outcomes:
        if outcome.stream not in {"igdb", "steam_store"}:
            assert outcome.reason == "identity_conflict"
            assert outcome.authorized_dispatch_count == 0
