"""The selected game's own critic cross-ID works with or without Steam."""

from __future__ import annotations

import asyncio
import json
from typing import TYPE_CHECKING, Any, cast

import pytest

from game_market_intel.api.bff_private_identity import selected_wikidata_binding
from game_market_intel.api.bff_trial_identity import TrialIdentityTransport
from game_market_intel.api.bff_wikidata_critic import opencritic_id
from game_market_intel.identity.wikidata_transport import WikidataHttpResponse
from game_market_intel.research_reports.critic_cross_id import wikidata_critic_cross_id
from game_market_intel.research_reports.joint_contract import JointBinding, JointStop
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.trial_policy import TrialSelection, trial_scope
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


def claim(value: str = "42", rank: str = "normal") -> dict[str, Any]:
    return {
        "type": "statement",
        "rank": rank,
        "mainsnak": {
            "snaktype": "value",
            "property": "P2864",
            "datatype": "external-id",
            "datavalue": {"value": value, "type": "string"},
        },
    }


def payload(rows: Any) -> dict[str, Any]:
    return {"entities": {"Q42": {"claims": {"P2864": rows}}}}


@pytest.mark.parametrize(
    "rows,expected",
    [
        ([claim()], "42"),
        ([claim(), claim()], "42"),
        ([claim(), claim("99", "deprecated")], "42"),
        ([claim(), claim("99", "preferred")], "99"),
        ([claim(), claim("99")], None),
        ([claim("42", "preferred"), claim("99", "preferred")], None),
        ([claim("42", "deprecated")], None),
        ([dict(claim(), qualifiers={"P400": []})], None),
        ([dict(claim(), rank=[])], None),
        ([claim("０４２")], None),
        ([claim("042")], None),
        ([claim("0")], None),
        ([claim("2147483648")], None),
        ([claim()] * 65, None),
        (None, None),
    ],
)
def test_only_unique_unqualified_best_rank_critic_id(
    rows: Any, expected: str | None
) -> None:
    assert opencritic_id(payload(rows), "Q42") == expected
    assert opencritic_id({"entities": []}, "Q42") is None


class Wiki(identity.Wiki):
    async def get_match_entities(
        self, qids: tuple[str, ...], language: str, *, timeout_seconds: float
    ) -> WikidataHttpResponse:
        response = await super().get_match_entities(
            qids, language, timeout_seconds=timeout_seconds
        )
        raw = json.loads(response.body)
        raw["entities"]["Q42"]["claims"]["P2864"] = [claim()]
        body = json.dumps(raw).encode("utf-8")
        return WikidataHttpResponse(
            200, "application/json", str(len(body)), False, body
        )


def bind(
    *, existing: bool = False, kind: str = "igdb", steam: bool = False
) -> tuple[JointBinding, ...]:
    external: tuple[tuple[str, str], ...] = (("Wikidata", "Q42"),) if existing else ()
    if steam:
        external += (("Steam", "123456"),)
    current = identity.scope(external)
    admission, wiki = Admission(), Wiki(kind)

    async def run() -> tuple[JointBinding, ...]:
        transport = TrialIdentityTransport(
            cast(ResearchTrialAdmission, admission), policy.OWNER, wiki
        )
        await transport.begin()
        try:
            return await selected_wikidata_binding(
                transport, wiki, current, "Q42", discover_critic=True
            )
        finally:
            await transport.close()

    result = asyncio.run(run())
    assert [action for action, _ in admission.calls] == [
        "begin",
        "permit",
        "observe",
        "close",
    ]
    bindings = (*current.bindings, *result)
    assert wikidata_critic_cross_id(bindings, "1950")
    return result


@pytest.mark.parametrize("existing", [False, True])
@pytest.mark.parametrize("steam", [False, True])
def test_fresh_exact_binding_with_or_without_steam(existing: bool, steam: bool) -> None:
    result = bind(existing=existing, steam=steam)
    assert result[-1].provider_id == "42"
    assert result[-1].evidence_references == (
        "wikidata:Q42/igdb:1950",
        "wikidata:Q42/opencritic:42",
    )
    window = policy.window().model_copy(
        update={"version": "private-research-v2", "retention_until": None}
    )
    scope = trial_scope(
        TrialSelection(igdb_id=1950, selected_title="Clockwork Orchard", language="en"),
        policy.candidate(
            external=((("Wikidata", "Q42"),) if existing else ())
            + ((("Steam", "123456"),) if steam else ())
        ),
        revision=1,
        window=window,
        now=policy.NOW,
        use_versions=(),
        additional_bindings=result,
    )
    assert [b.stream for b in scope.bindings] == (
        ["igdb", "wikidata", "steam_store", "steam_reviews", "opencritic"]
        if steam
        else ["igdb", "wikidata", "opencritic"]
    )
    forged = result[-1].model_copy(update={"provider_id": "99"})
    with pytest.raises(JointStop, match="identity_conflict"):
        trial_scope(
            TrialSelection(
                igdb_id=1950, selected_title="Clockwork Orchard", language="en"
            ),
            policy.candidate(),
            revision=1,
            window=window,
            now=policy.NOW,
            use_versions=(),
            additional_bindings=(scope.bindings[1], forged),
        )


@pytest.mark.parametrize("kind", ["name_only", "non_game", "igdb_conflict"])
def test_critic_id_cannot_bypass_selected_game_verification(kind: str) -> None:
    with pytest.raises(JointStop, match="identity_conflict"):
        bind(kind=kind)


@pytest.mark.parametrize("changed", ["none", "id", "title", "type", "steamId"])
@pytest.mark.parametrize("steam", [False, True])
def test_report_collects_only_own_critic_and_roundtrips(
    changed: str, steam: bool
) -> None:
    fixture, admission = JointFixtures(), service.Admission()
    fixture.critic.detail.pop("steamId", None)
    fixture.critic.detail.pop("type", None)
    if changed == "id":
        fixture.critic.detail["id"] = 99
    elif changed == "title":
        fixture.critic.detail["name"] = "Related Enhanced Edition"
    elif changed == "type":
        fixture.critic.detail["type"] = "DLC"
    elif changed == "steamId":
        fixture.critic.detail["steamId"] = "999999"
    wiki, critic = bind(steam=steam)
    bindings = tuple(
        wiki if b.stream == "wikidata" else critic if b.stream == "opencritic" else b
        for b in admission.scope.bindings
        if steam or b.stream in {"igdb", "wikidata", "opencritic"}
    )
    admission.scope = admission.scope.model_copy(update={"bindings": bindings})
    result, _, model = service.run(fixture, admission)
    assert isinstance(result, JointReportExport)
    assert JointReportExport.model_validate_json(result.model_dump_json()) == result
    assert len(model.calls) == 2
    if not steam:
        assert not any(
            stream in {"steam_store", "steam_reviews", "itad"}
            for stream, _, _ in fixture.requests
        )
    else:
        assert {"steam_store", "steam_reviews", "itad"}.issubset(
            stream for stream, _, _ in fixture.requests
        )
    if changed == "none" or changed == "steamId" and not steam:
        evidence = result.critic_evidence
        assert evidence is not None
        assert evidence.projection.binding.selection_method == "wikidata_cross_id"
        assert evidence.projection.binding.opencritic_game_id == 42
        assert evidence.projection.binding.steam_app_id == (123456 if steam else None)
        assert evidence.projection.coverage == "partial"
    else:
        assert result.critic_evidence is None
        outcome = next(o for o in result.outcomes if o.stream == "opencritic")
        assert outcome.reason == "identity_conflict"
