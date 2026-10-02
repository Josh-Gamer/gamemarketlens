"""Late IGDB IDs and independently verified Wiki Steam links remain usable."""

from __future__ import annotations

import asyncio
import json
from typing import TYPE_CHECKING, cast

import httpx
import pytest

from game_market_intel.api.bff_private_identity import selected_wikidata_binding
from game_market_intel.api.bff_trial_identity import TrialIdentityTransport
from game_market_intel.identity.igdb import IgdbProjectionError
from game_market_intel.identity.wikidata_transport import WikidataHttpResponse
from game_market_intel.research_reports.joint_contract import (
    JointBinding,
    JointStop,
    Stream,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.steam_cross_id import wikidata_steam_cross_id
from game_market_intel.research_reports.trial_policy import (
    ResearchTrialWindow,
    TrialSelection,
    trial_scope,
)
from game_market_intel.storage.postgresql.research_trial import ResearchTrialAdmission
from tools.verification.joint_fixtures import JointFixtures

if TYPE_CHECKING:
    import test_private_research_identity as identity
    import test_private_source_failures as service
    import test_research_trial_policy as policy
    from test_research_trial_transport import Admission
else:
    from tests.unit import test_private_research_identity as identity
    from tests.unit import test_private_source_failures as service
    from tests.unit import test_research_trial_policy as policy
    from tests.unit.test_research_trial_transport import Admission


class Wiki(identity.Wiki):
    def __init__(self, ids: tuple[str, ...], kind: str = "igdb") -> None:
        super().__init__(kind)
        self.ids = ids

    async def get_match_entities(
        self, qids: tuple[str, ...], language: str, *, timeout_seconds: float
    ) -> WikidataHttpResponse:
        response = await super().get_match_entities(
            qids, language, timeout_seconds=timeout_seconds
        )
        raw = json.loads(response.body)
        raw["entities"]["Q42"]["claims"]["P1733"] = [
            {
                "type": "statement",
                "rank": "normal",
                "mainsnak": {
                    "snaktype": "value",
                    "property": "P1733",
                    "datatype": "external-id",
                    "datavalue": {"type": "string", "value": value},
                },
            }
            for value in self.ids
        ]
        body = json.dumps(raw).encode("utf-8")
        return WikidataHttpResponse(
            200, "application/json", str(len(body)), False, body
        )


def bind(
    *, existing: bool = False, ids: tuple[str, ...] = ("123456",), kind: str = "igdb"
) -> tuple[JointBinding, ...]:
    current = identity.scope((("Wikidata", "Q42"),) if existing else ())
    wiki, admission = Wiki(ids, kind), Admission()

    async def run() -> tuple[JointBinding, ...]:
        transport = TrialIdentityTransport(
            cast(ResearchTrialAdmission, admission), policy.OWNER, wiki
        )
        await transport.begin()
        try:
            return await selected_wikidata_binding(
                transport, wiki, current, "Q42", auxiliary_conflicts=True
            )
        finally:
            await transport.close()

    return asyncio.run(run())


@pytest.mark.parametrize("existing", [False, True])
def test_missing_steam_uses_fresh_wikidata_igdb_chain(existing: bool) -> None:
    result = bind(existing=existing)
    assert [b.stream for b in result] == (
        ["steam_store", "steam_reviews"]
        if existing
        else ["wikidata", "steam_store", "steam_reviews"]
    )
    current = identity.scope((("Wikidata", "Q42"),) if existing else ())
    assert wikidata_steam_cross_id((*current.bindings, *result), "1950")
    window = ResearchTrialWindow.model_validate(
        {
            **policy.window().model_dump(),
            "version": "private-research-v2",
            "retention_until": None,
        }
    )
    accepted = trial_scope(
        TrialSelection(igdb_id=1950, selected_title="Clockwork Orchard", language="en"),
        policy.candidate(external=(("Wikidata", "Q42"),) if existing else ()),
        revision=1,
        window=window,
        now=policy.NOW,
        use_versions=(),
        additional_bindings=result,
    )
    assert [b.stream for b in accepted.bindings] == [
        "igdb",
        "wikidata",
        "steam_store",
        "steam_reviews",
    ]
    forged = result[-1].model_copy(update={"provider_id": "999"})
    with pytest.raises(JointStop, match="identity_conflict"):
        trial_scope(
            TrialSelection(
                igdb_id=1950, selected_title="Clockwork Orchard", language="en"
            ),
            policy.candidate(external=(("Wikidata", "Q42"),) if existing else ()),
            revision=1,
            window=window,
            now=policy.NOW,
            use_versions=(),
            additional_bindings=(*result[:-1], forged),
        )


@pytest.mark.parametrize("ids", [(), ("123456", "999")])
def test_absent_or_ambiguous_wiki_ids_do_not_invent_a_steam_binding(
    ids: tuple[str, ...],
) -> None:
    assert [b.stream for b in bind(ids=ids)] == ["wikidata"]


def test_late_identity_edges_survive_display_cap_and_keep_conflicts() -> None:
    external = tuple(("Other source", str(n)) for n in range(20))
    external += (("Steam", "123456"), ("Wikidata", "Q42"), ("Steam", "999"))
    projected = policy.candidate(external=external)
    assert len(projected.external_ids) == 12
    assert [(item.source, item.uid) for item in projected.external_ids[:3]] == [
        ("Steam", "123456"),
        ("Wikidata", "Q42"),
        ("Steam", "999"),
    ]
    with pytest.raises(JointStop, match="identity_conflict"):
        identity.scope(external)
    with pytest.raises(IgdbProjectionError):
        policy.candidate(external=tuple(("Steam", str(n)) for n in range(1, 14)))


class Collection(JointFixtures):
    def __init__(self, conflict: bool = False) -> None:
        super().__init__()
        self.conflict = conflict

    def transport(self, stream: Stream) -> httpx.MockTransport:
        inner = super().transport(stream)

        async def wire(request: httpx.Request) -> httpx.Response:
            response = await inner.handle_async_request(request)
            if stream == "igdb" and request.url.path == "/v4/games":
                rows = response.json()
                rows[0]["external_games"] = (
                    [
                        {
                            "uid": "999",
                            "external_game_source": {"name": "Steam"},
                        }
                    ]
                    if self.conflict
                    else []
                )
                return httpx.Response(200, json=rows)
            return response

        return httpx.MockTransport(wire)


@pytest.mark.parametrize("conflict", [False, True])
def test_collection_distinguishes_missing_igdb_edge_from_actual_conflict(
    conflict: bool,
) -> None:
    fixture, admission = Collection(conflict), service.Admission()
    wiki, store, reviews = bind()
    replacements = {b.stream: b for b in (wiki, store, reviews)}
    admission.scope = admission.scope.model_copy(
        update={
            "bindings": tuple(
                replacements.get(b.stream, b) for b in admission.scope.bindings
            )
        }
    )
    report, admission, _ = service.run(fixture, admission)
    assert isinstance(report, JointReportExport)
    assert JointReportExport.model_validate_json(report.model_dump_json()) == report
    if conflict:
        assert admission.excluded["steam_store"] == "identity_conflict"
        assert not any(stream == "steam_store" for stream, _, _ in fixture.requests)
    else:
        assert "steam_store" not in admission.excluded
        assert {"steam_store", "steam_reviews", "itad"} <= {
            row.stream for row in report.report.source_records
        }
