"""Statement context preserves source semantics and immutable historical reports."""

from __future__ import annotations

import copy
import json
from dataclasses import replace
from typing import TYPE_CHECKING, Any, cast

import httpx
import pytest
from pydantic import TypeAdapter

from game_market_intel.research_reports.joint_contract import Stream
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.joint_wikidata_context import (
    contextual_statement,
)
from game_market_intel.services.selected_wikidata_research_report import (
    build_wikidata_validated_material,
)
from game_market_intel.sources import wikidata_game_profile as wd
from game_market_intel.sources.wikidata_statement_context import label_contexts
from tools.verification.joint_fixtures import JointFixtures

if TYPE_CHECKING:
    import test_private_source_failures as service
    import test_wikidata_game_profile_source as fixture
else:
    from tests.unit import test_private_source_failures as service
    from tests.unit import test_wikidata_game_profile_source as fixture


def payload() -> dict[str, Any]:
    value = cast(dict[str, Any], fixture._entity())
    claims = value["entities"]["Q42"]["claims"]
    date = claims["P577"][0]
    date["id"] = "Q42$synthetic-early"
    date["qualifiers"] = {
        "P400": [fixture._qualifier("P400", "wikibase-item", fixture._item("Q102"))],
        "P3831": [fixture._qualifier("P3831", "wikibase-item", fixture._item("Q900"))],
    }
    date["references"] = [
        {
            "hash": "synthetic-reference",
            "snaks": {
                "P854": [
                    fixture._qualifier(
                        "P854",
                        "url",
                        {"type": "string", "value": "https://example.test/release"},
                    )
                ],
                "P813": [
                    fixture._qualifier("P813", "time", date["mainsnak"]["datavalue"])
                ],
            },
        }
    ]
    later = copy.deepcopy(date)
    later["id"] = "Q42$synthetic-full"
    later["mainsnak"]["datavalue"]["value"]["time"] = "+2025-04-00T00:00:00Z"
    later["qualifiers"]["P3831"][0]["datavalue"] = fixture._item("Q901")
    claims["P577"].append(later)
    return value


def project(
    value: dict[str, Any], *, enabled: bool = True
) -> wd.ProjectedWikidataGameProfile:
    return wd.project_wikidata_game_profile(
        value,
        "Q42",
        "en",
        retrieved_at=fixture._NOW,
        include_statement_contexts=enabled,
    )


def test_statement_dates_keep_own_conditions_references_and_precision() -> None:
    result = project(payload())
    projection = result.structured_projection
    contexts = projection.statement_contexts
    assert contexts is not None and len(contexts) >= 2
    early, full = contexts[:2]
    assert early.statement_id == "Q42$synthetic-early"
    assert full.statement_id == "Q42$synthetic-full"
    assert isinstance(early.mainsnak.value, wd.WikidataTimeValue)
    assert early.mainsnak.value.display == "2024-03"
    assert early.mainsnak.value.precision == 10
    assert early.qualifiers[1].value == wd.WikidataItemValue(
        "Q900", "https://www.wikidata.org/wiki/Q900"
    )
    assert full.qualifiers[1].value == wd.WikidataItemValue(
        "Q901", "https://www.wikidata.org/wiki/Q901"
    )
    assert early.references[0].snaks[0].value == "https://example.test/release"
    assert not any(
        e.code == "qualifiers_references_not_interpreted"
        for e in result.limitation_events
    )
    qids = wd.collect_wikidata_linked_item_qids(projection)
    assert qids.index("Q900") > qids.index("Q102")
    labelled = label_contexts(contexts, {"Q900": ("Early access", "en")})
    assert labelled is not None
    assert isinstance(labelled[0].qualifiers[1].value, wd.WikidataItemValue)
    assert labelled[0].qualifiers[1].value.label == "Early access"
    assert isinstance(labelled[1].qualifiers[1].value, wd.WikidataItemValue)
    assert labelled[1].qualifiers[1].value.label is None


def test_legacy_absent_field_preserves_canonical_serialization() -> None:
    old = project(payload(), enabled=False).structured_projection
    adapter = TypeAdapter(wd.WikidataGameProfileProjectionV1)
    original = old.canonical_dict()
    assert "statement_contexts" not in original
    restored = adapter.validate_python(original)
    assert adapter.dump_python(restored, mode="json") == original
    current = project(payload()).structured_projection
    current_restored = adapter.validate_python(current.canonical_dict())
    assert (
        adapter.dump_python(current_restored, mode="json") == current.canonical_dict()
    )


@pytest.mark.parametrize("kind", ["somevalue", "novalue"])
def test_unknown_and_no_value_are_retained_without_inference(kind: str) -> None:
    value = payload()
    value["entities"]["Q42"]["claims"]["P577"][0]["qualifiers"]["P156"] = [
        fixture._qualifier("P156", "wikibase-item", None, snaktype=kind)
    ]
    projection = project(value).structured_projection
    assert projection.statement_contexts is not None
    assert projection.statement_contexts[0].qualifiers[-1].snaktype == kind
    assert kind in contextual_statement("wikidata.publication", "Dates.", projection)


@pytest.mark.parametrize(
    "case", ["unsupported", "malformed", "malformed_time", "groups", "references"]
)
def test_partial_context_has_explicit_omission_reason(case: str) -> None:
    value = payload()
    row = value["entities"]["Q42"]["claims"]["P577"][0]
    if case == "unsupported":
        row["qualifiers"]["P999999"] = []
        expected = "statement_context_unsupported_property"
    elif case == "malformed":
        row["qualifiers"]["P400"][0]["datavalue"]["value"]["id"] = "Q999"
        expected = "statement_context_value_invalid"
    elif case == "malformed_time":
        row["references"][0]["snaks"]["P813"][0]["datavalue"] = {
            "type": "time",
            "value": {
                "time": [],
                "timezone": 0,
                "before": 0,
                "after": 0,
                "precision": 11,
                "calendarmodel": "https://example.test/calendar",
            },
        }
        expected = "statement_context_value_invalid"
    elif case == "groups":
        row["qualifiers"]["P400"] *= 13
        expected = "statement_context_group_bound"
    else:
        row["references"] *= 5
        expected = "statement_context_reference_bound"
    result = project(value)
    assert expected in {event.code for event in result.limitation_events}
    assert len(result.content_text.encode("utf-8")) <= 32_000


def test_rank_and_context_byte_bounds_preserve_valid_primary_values() -> None:
    value = payload()
    dates = value["entities"]["Q42"]["claims"]["P577"]
    dates[1]["rank"] = "preferred"
    result = project(value)
    assert result.structured_projection.statement_contexts is not None
    retained_id = result.structured_projection.statement_contexts[0].statement_id
    assert retained_id == "Q42$synthetic-full"
    assert "normal_rank_omitted" in {event.code for event in result.limitation_events}
    dates[1]["rank"] = "normal"
    dates[:] = [copy.deepcopy(dates[0]) for _ in range(12)]
    for index, row in enumerate(dates):
        row["id"] = f"Q42$synthetic-{index}"
        row["references"] *= 4
    bounded = project(value)
    assert "statement_context_content_bound" in {
        event.code for event in bounded.limitation_events
    }
    assert len(bounded.structured_projection.publication_dates) == 12
    assert len(bounded.content_text.encode("utf-8")) <= 32_000


def test_joint_material_limit_keeps_legacy_and_byte_limits() -> None:
    value = payload()
    dates = value["entities"]["Q42"]["claims"]["P577"]
    dates[:] = [copy.deepcopy(dates[index % 2]) for index in range(12)]
    profile = project(value)
    assert len(profile.content_text) > 8000
    with pytest.raises(ValueError):
        build_wikidata_validated_material(profile, revision=1)
    _, material = build_wikidata_validated_material(
        profile, revision=1, joint_context=True
    )
    assert material.material.content_text == profile.content_text
    for content in ("x" * 32001, "\u4e2d" * 11000):
        with pytest.raises(ValueError):
            build_wikidata_validated_material(
                replace(profile, content_text=content), revision=1, joint_context=True
            )
    legacy = replace(
        profile,
        structured_projection=replace(
            profile.structured_projection, statement_contexts=None
        ),
    )
    with pytest.raises(ValueError):
        build_wikidata_validated_material(legacy, revision=1, joint_context=True)


class ContextFixtures(JointFixtures):
    def __init__(self, *, large_context: bool = False) -> None:
        super().__init__()
        self.large_context = large_context

    def transport(self, stream: Stream) -> httpx.MockTransport:
        original = super().transport(stream)

        async def wire(request: httpx.Request) -> httpx.Response:
            response = await original.handle_async_request(request)
            if stream == "wikidata" and request.url.params["props"] != "labels":
                value = response.json()
                dates = payload()["entities"]["Q42"]["claims"]["P577"]
                if self.large_context:
                    dates = [copy.deepcopy(dates[index % 2]) for index in range(12)]
                value["entities"]["Q42"]["claims"]["P577"] = dates
                return httpx.Response(200, json=value)
            return response

        return httpx.MockTransport(wire)


@pytest.mark.parametrize("large_context", [False, True])
def test_new_context_survives_real_collectors_model_graph_and_saved_roundtrip(
    large_context: bool,
) -> None:
    fixtures = ContextFixtures(large_context=large_context)
    result, _, _ = service.run(fixtures)
    assert isinstance(result, JointReportExport)
    assert result.wikidata_projection is not None
    contexts = result.wikidata_projection.statement_contexts
    assert contexts is not None and len(contexts) >= 2
    if large_context:
        content = json.dumps(result.wikidata_projection.canonical_dict())
        assert 8000 < len(content) < wd.WIKIDATA_GAME_PROFILE_CONTENT_BYTES
    dates = [
        fact
        for fact in result.report.structured_facts
        if fact.stream == "wikidata" and "2024-03" in fact.statement
    ]
    assert len(dates) == 1
    assert "Q900" in dates[0].statement and "Q901" in dates[0].statement
    assert "https://example.test/release" in dates[0].statement
    assert dates[0].locator.endswith("#/statement_contexts")
    assert "Wikidata statement context" in result.markdown
    assert len([r for r in fixtures.requests if r[0] == "wikidata"]) == 2
    saved = result.model_dump_json()
    assert JointReportExport.model_validate_json(saved).model_dump_json() == saved
    altered = json.loads(saved)
    changed_context = altered["wikidata_projection"]["statement_contexts"][0]
    changed_context["qualifiers"][0]["value"]["qid"] = "Q99999"
    with pytest.raises(ValueError):
        JointReportExport.model_validate(altered)
