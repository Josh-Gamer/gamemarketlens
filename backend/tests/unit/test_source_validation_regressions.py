"""Source-language and optional-alias regressions using synthetic transports."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Any

import httpx
import pytest

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.identity.igdb import project_igdb_candidates
from game_market_intel.identity.models import NameIdentityRequest
from game_market_intel.research_reports.joint_contract import (
    JointScope,
    JointStop,
    Stream,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.services.joint_game_evidence import (
    JointCollectorResources,
    JointGameEvidenceService,
)
from game_market_intel.sources.joint_request_boundary import request_boundary
from game_market_intel.storage.postgresql.joint_sources import JointRun
from tools.verification.joint_fixtures import JointFixtures

if TYPE_CHECKING:
    from test_joint_game_evidence import (
        GRANT,
        MANIFEST,
        NOW,
        OWNER,
        RUN,
        Model,
        SyntheticAdmission,
        manifest,
        proof,
        scope,
    )
else:
    from tests.unit.test_joint_game_evidence import (
        GRANT,
        MANIFEST,
        NOW,
        OWNER,
        RUN,
        Model,
        SyntheticAdmission,
        manifest,
        proof,
        scope,
    )


def _localized_scope(locale: str) -> JointScope:
    return JointScope.model_validate(
        {**scope(("wikidata",)).model_dump(), "locale": locale}
    )


@pytest.mark.parametrize(
    ("locale", "wire_language"),
    [("en", "en"), ("zh-CN", "zh-cn|en"), ("zh-TW", "zh-tw|en")],
)
def test_joint_wikidata_generation_uses_scoped_wire_language(
    locale: str, wire_language: str
) -> None:
    selected = _localized_scope(locale)
    admission = SyntheticAdmission(selected)
    fixture = JointFixtures()
    model = Model()
    requests: list[httpx.Request] = []

    def transport(stream: Stream) -> httpx.AsyncBaseTransport:
        inner = fixture.transport(stream)

        async def wire(request: httpx.Request) -> httpx.Response:
            assert stream == "wikidata"
            assert request.url.params["languages"] == wire_language
            requests.append(request)
            response = await inner.handle_async_request(request)
            if request.url.params["props"] != "labels":
                value = response.json()
                value["entities"]["Q42"]["claims"]["P400"] = [
                    {
                        "type": "statement",
                        "rank": "normal",
                        "mainsnak": {
                            "snaktype": "value",
                            "property": "P400",
                            "datatype": "wikibase-item",
                            "datavalue": {
                                "type": "wikibase-entityid",
                                "value": {
                                    "entity-type": "item",
                                    "numeric-id": 102,
                                    "id": "Q102",
                                },
                            },
                        },
                    }
                ]
                return httpx.Response(200, json=value)
            return response

        return httpx.MockTransport(wire)

    service = JointGameEvidenceService(
        admission,
        JointCollectorResources(
            ("wikidata",), synthetic=True, transport_factory=transport
        ),
        clock=lambda: NOW,
    )
    with authorization_scope(proof()):
        result = asyncio.run(
            service.generate(
                JointRun(OWNER, RUN, MANIFEST, selected.sha256),
                manifest(selected),
                {"wikidata": GRANT},
                model,
                "synthetic-model",
            )
        )
    assert isinstance(result, JointReportExport)
    assert result.descriptor.scope.locale == locale
    assert result.descriptor.scope.sha256 == selected.sha256
    assert {row.stream for row in result.report.source_records} == {"wikidata"}
    assert len(result.report.sections) == 14
    assert len(model.calls) == 2
    assert admission.actions[-1] == "close"
    assert [request.url.params["props"] for request in requests] == [
        "labels|descriptions|aliases|claims",
        "labels",
    ]


@pytest.mark.parametrize("locale", ["en", "zh-CN", "zh-TW"])
@pytest.mark.parametrize("props", ["labels", "labels|descriptions|aliases|claims"])
@pytest.mark.parametrize(
    "mutation", ["wrong_language", "extra_language", "extra_key", "wrong_id"]
)
def test_wikidata_language_fix_preserves_exact_request_scope(
    locale: str, props: str, mutation: str
) -> None:
    selected = _localized_scope(locale)
    languages = "en" if locale == "en" else locale.lower() + "|en"
    params = {
        "action": "wbgetentities",
        "format": "json",
        "formatversion": "2",
        "ids": "Q42",
        "props": props,
        "languages": languages,
        "languagefallback": "1",
        "uselang": "en",
        "maxlag": "5",
    }
    if mutation == "wrong_language":
        params["languages"] = "zh-tw|en" if locale != "zh-TW" else "zh-cn|en"
    elif mutation == "extra_language":
        params["languages"] += "|fr"
    elif mutation == "extra_key":
        params["redirects"] = "yes"
    else:
        params["ids"] = "Q42|Q42" if props == "labels" else "Q43"
    request = httpx.Request("GET", "https://www.wikidata.org/w/api.php", params=params)
    with pytest.raises(JointStop):
        request_boundary("wikidata", selected, request)


@pytest.mark.parametrize(
    "invalid_name",
    [
        "",
        "  ",
        None,
        17,
        [],
        {},
        "unsafe\x00alias",
        "unsafe\x7falias",
        "\ud800",
        "A" * 301,
    ],
    ids=[
        "empty",
        "blank",
        "null",
        "number",
        "array",
        "object",
        "control",
        "delete",
        "surrogate",
        "long",
    ],
)
@pytest.mark.parametrize("include_valid", [False, True])
def test_invalid_optional_alias_does_not_discard_valid_identity(
    invalid_name: Any, include_valid: bool
) -> None:
    aliases = [{"id": 1, "name": invalid_name}]
    if include_valid:
        aliases.extend(
            [{"id": 2, "name": "Synthetic Alias"}, {"id": 3, "name": "SYNTHETIC ALIAS"}]
        )
    candidates = project_igdb_candidates(
        [
            {"id": 1950, "name": "Synthetic Game", "alternative_names": aliases},
            {
                "id": 1951,
                "name": "Another Game",
                "alternative_names": [{"name": "Another Alias"}],
            },
        ],
        NameIdentityRequest(mode="name", game_name="Synthetic Game"),
        evaluation_instant=1_800_000_000.0,
    )
    assert len(candidates) == 2
    candidate = next(item for item in candidates if item.source_game_id == 1950)
    other = next(item for item in candidates if item.source_game_id == 1951)
    assert candidate.canonical_title == "Synthetic Game"
    assert candidate.alternative_titles == (
        ("Synthetic Alias",) if include_valid else ()
    )
    assert other.alternative_titles == ("Another Alias",)
    assert any(
        "alternative names were omitted" in note for note in candidate.ambiguity_notes
    )
    assert not any(
        "alternative names were omitted" in note for note in other.ambiguity_notes
    )
    assert "unsafe" not in candidate.model_dump_json()
