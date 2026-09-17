from __future__ import annotations

import asyncio
import hashlib
import json
from dataclasses import replace
from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel, ValidationError

from game_market_intel.api.app import create_app
from game_market_intel.api.igdb_wikidata_game_profile_report import (
    selected_igdb_wikidata_research_report_run_data,
)
from game_market_intel.config import AppSettings
from game_market_intel.services.selected_igdb_wikidata_research_report import (
    SelectedIgdbWikidataResearchReportRequest,
    SelectedIgdbWikidataResearchReportService,
)
from game_market_intel.sources.igdb_game_profile import (
    ProjectedIgdbGameProfile,
    project_igdb_game_profile,
)
from game_market_intel.sources.wikidata_game_profile import (
    ProjectedWikidataGameProfile,
    WikidataGameProfileSourceError,
    WikidataItemValue,
    project_wikidata_game_profile,
)

_NOW = datetime(2026, 8, 12, 0, 0, tzinfo=UTC)
_PATH = "/api/research-reports/igdb-wikidata-game-profile"


def _statement(
    property_id: str,
    datatype: str,
    value: object,
    *,
    qualifiers: dict[str, list[dict[str, object]]] | None = None,
) -> dict[str, object]:
    statement: dict[str, object] = {
        "type": "statement",
        "rank": "normal",
        "mainsnak": {
            "snaktype": "value",
            "property": property_id,
            "datatype": datatype,
            "datavalue": value,
        },
    }
    if qualifiers is not None:
        statement["qualifiers"] = qualifiers
        statement["qualifiers-order"] = list(qualifiers)
    return statement


def _qualifier(property_id: str, datatype: str, value: object) -> dict[str, object]:
    return {
        "snaktype": "value",
        "property": property_id,
        "datatype": datatype,
        "datavalue": value,
    }


def _time_value(value: str) -> dict[str, object]:
    return {
        "type": "time",
        "value": {
            "time": value,
            "timezone": 0,
            "before": 0,
            "after": 0,
            "precision": 11,
            "calendarmodel": "http://www.wikidata.org/entity/Q1985727",
        },
    }


def _external_id(value: str) -> dict[str, object]:
    return {"type": "string", "value": value}


def _item_value(qid: str) -> dict[str, object]:
    return {
        "type": "wikibase-entityid",
        "value": {
            "entity-type": "item",
            "numeric-id": int(qid[1:]),
            "id": qid,
        },
    }


def _igdb_profile() -> ProjectedIgdbGameProfile:
    return project_igdb_game_profile(
        [
            {
                "id": 1942,
                "name": "Synthetic Quest",
                "url": "https://www.igdb.com/games/synthetic-quest",
                "summary": (
                    "A bounded synthetic profile.\r\n"
                    "Its second paragraph remains source-backed."
                ),
                "storyline": (
                    "A bounded synthetic storyline.\r"
                    "Its second paragraph remains source-backed."
                ),
                "genres": [{"name": "Adventure"}],
                "game_modes": [{"name": "Single player"}],
                "themes": [{"name": "Fantasy"}],
                "player_perspectives": [{"name": "Third person"}],
                "game_type": {"type": "Main Game"},
                "game_status": {"status": "Released"},
                "version_parent": None,
                "version_title": None,
                "parent_game": None,
                "involved_companies": [],
                "platforms": [{"name": "PC"}],
                "first_release_date": 1_700_000_000,
                "release_dates": [],
            }
        ],
        1942,
        retrieved_at=_NOW,
    )


def _wikidata_profile(
    *, igdb_ids: tuple[str, ...] = ("1942",), title: str = "Synthetic Quest"
) -> ProjectedWikidataGameProfile:
    claims: dict[str, list[dict[str, object]]] = {
        "P577": [_statement("P577", "time", _time_value("+2024-01-01T00:00:00Z"))],
        "P400": [_statement("P400", "wikibase-item", _item_value("Q48263"))],
        "P404": [_statement("P404", "wikibase-item", _item_value("Q6895044"))],
    }
    if igdb_ids:
        claims["P5794"] = [
            _statement(
                "P5794",
                "external-id",
                _external_id("synthetic-quest"),
                qualifiers={
                    "P9043": [
                        _qualifier("P9043", "external-id", _external_id(value))
                        for value in igdb_ids
                    ]
                },
            )
        ]
    profile = project_wikidata_game_profile(
        {
            "entities": {
                "Q42": {
                    "type": "item",
                    "id": "Q42",
                    "labels": {"en": {"language": "en", "value": title}},
                    "descriptions": {
                        "en": {
                            "language": "en",
                            "value": "synthetic tactical adventure game",
                        }
                    },
                    "aliases": {"en": []},
                    "claims": claims,
                }
            }
        },
        "Q42",
        "en",
        retrieved_at=_NOW,
    )
    projection = replace(
        profile.structured_projection,
        platforms=(
            WikidataItemValue(
                qid="Q48263",
                entity_url="https://www.wikidata.org/wiki/Q48263",
                label="Xbox",
                label_language="en",
            ),
        ),
        game_modes=(
            WikidataItemValue(
                qid="Q6895044",
                entity_url="https://www.wikidata.org/wiki/Q6895044",
                label="Multiplayer",
                label_language="en",
            ),
        ),
    )
    content = json.dumps(
        projection.canonical_dict(),
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    return replace(profile, structured_projection=projection, content_text=content)


class FakeIgdbSource:
    def __init__(self, profile: ProjectedIgdbGameProfile | None = None) -> None:
        self.profile = profile or _igdb_profile()
        self.calls: list[int] = []

    async def acquire(self, igdb_id: int) -> ProjectedIgdbGameProfile:
        self.calls.append(igdb_id)
        return self.profile


class FakeWikidataSource:
    def __init__(
        self,
        profile: ProjectedWikidataGameProfile | None = None,
        *,
        fail: bool = False,
    ) -> None:
        self.profile = profile or _wikidata_profile()
        self.fail = fail
        self.calls: list[tuple[str, str]] = []

    async def acquire(self, qid: str, language: str) -> ProjectedWikidataGameProfile:
        self.calls.append((qid, language))
        if self.fail:
            raise WikidataGameProfileSourceError(
                "source_upstream", "Wikidata is temporarily unavailable.", 502
            )
        return self.profile


class ParsedResponse:
    def __init__(self, output: BaseModel) -> None:
        self._output = output

    @property
    def output_parsed(self) -> BaseModel:
        return self._output


class FakeResponses:
    def __init__(self) -> None:
        self.calls: list[dict[str, object]] = []

    def parse(
        self,
        *,
        model: str,
        instructions: str,
        input: str,
        text_format: type[BaseModel],
        store: bool,
    ) -> ParsedResponse:
        del model
        extraction = input.startswith("<untrusted_research_text_segments>\n")
        self.calls.append(
            {
                "stage": "extraction" if extraction else "selection",
                "instructions": instructions,
                "input": input,
                "store": store,
            }
        )
        if extraction:
            payload = _tagged(input, "untrusted_research_text_segments")
            assert payload["selected_preset_id"] == (
                "selected_igdb_wikidata_profile_v1"
            )
            output = text_format.model_validate(
                {
                    "fact_slots": {
                        "igdb_summary_product_positioning": [],
                        "igdb_summary_core_experience": [],
                        "igdb_storyline_core_experience": [],
                        "wikidata_description_product_positioning": [],
                    }
                }
            )
        else:
            payload = _tagged(input, "primary_fact_selection_input")
            output = text_format.model_validate(
                {"primary_fact_ids": (payload["primary_candidates"][0]["fact_id"],)}
            )
        return ParsedResponse(output)


class FakeOpenAIClient:
    def __init__(self) -> None:
        self._responses = FakeResponses()

    @property
    def responses(self) -> FakeResponses:
        return self._responses


def _tagged(value: str, tag: str) -> dict[str, Any]:
    prefix = f"<{tag}>\n"
    suffix = f"\n</{tag}>"
    assert value.startswith(prefix) and value.endswith(suffix)
    payload = json.loads(value[len(prefix) : -len(suffix)])
    assert isinstance(payload, dict)
    return payload


def _match_id(
    aggregation_revision: str,
    classification: str,
    member_record_ids: list[str],
) -> str:
    payload = {
        "schema": "g11a-match-v1",
        "aggregation_revision": aggregation_revision,
        "classification": classification,
        "member_record_ids": sorted(member_record_ids),
    }
    encoded = json.dumps(
        payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode()
    return f"gim-{hashlib.sha256(encoded).hexdigest()[:12]}"


def _request(*, classification: str = "strong_match") -> dict[str, object]:
    records = ["pir-111111111111", "pir-222222222222"]
    revision = "agr-0123456789ab"
    return {
        "selected_match_id": _match_id(revision, classification, records),
        "selected_title": "Synthetic Quest",
        "match_classification": classification,
        "aggregation_revision": revision,
        "selection_revision": 3,
        "member_source_references": [
            {
                "provider": "wikidata",
                "record_id": records[0],
                "provider_record_id": "Q42",
                "selected_record_title": "Synthetic Quest",
            },
            {
                "provider": "igdb",
                "record_id": records[1],
                "provider_record_id": 1942,
                "selected_record_title": "Synthetic Quest",
            },
        ],
        "requested_language": "en",
    }


def _settings() -> AppSettings:
    return AppSettings.model_validate(
        {
            "GMI_RESEARCH_REPORT_PROVIDER": "openai",
            "GMI_RESEARCH_REPORT_OPENAI_MODEL": "bounded-model",
            "OPENAI_API_KEY": "synthetic-key",
            "GMI_IGDB_CLIENT_ID": "synthetic-client",
            "GMI_IGDB_CLIENT_SECRET": "synthetic-secret",
        }
    )


def _client(
    *,
    igdb: FakeIgdbSource | None = None,
    wikidata: FakeWikidataSource | None = None,
) -> tuple[TestClient, FakeOpenAIClient]:
    openai = FakeOpenAIClient()
    service = SelectedIgdbWikidataResearchReportService(
        igdb or FakeIgdbSource(),
        wikidata or FakeWikidataSource(),
        _settings(),
        openai_client=openai,
    )
    return TestClient(
        create_app(_settings(), selected_igdb_wikidata_report_service=service)
    ), openai


@pytest.mark.parametrize("language", ["en", "en-US", "zh-Hans", "zh-Hant-TW"])
def test_request_accepts_only_exact_canonical_language_values(language: str) -> None:
    payload = _request()
    payload["requested_language"] = language

    request = SelectedIgdbWikidataResearchReportRequest.model_validate(payload)

    assert request.requested_language == language
    assert tuple(SelectedIgdbWikidataResearchReportRequest.model_fields) == (
        "selected_match_id",
        "selected_title",
        "match_classification",
        "aggregation_revision",
        "selection_revision",
        "member_source_references",
        "requested_language",
    )
    assert [member.provider for member in request.member_source_references] == [
        "wikidata",
        "igdb",
    ]
    assert request.match_classification == "strong_match"


@pytest.mark.parametrize(
    "language",
    [
        "EN",
        "en-us",
        "zh-hans",
        "zh-HANS",
        "zh-hant-tw",
        "sr-latn-rs",
        " zh-Hans",
        "zh-Hans ",
        "",
        "a",
        "zh--Hans",
        "zh_Hans",
        "中文",
        "zh-\x00Hans",
        "x" * 36,
        7,
    ],
)
def test_request_rejects_noncanonical_malformed_and_nonstrict_language(
    language: object,
) -> None:
    payload = _request()
    payload["requested_language"] = language
    with pytest.raises(ValidationError):
        SelectedIgdbWikidataResearchReportRequest.model_validate(payload)


def test_request_remains_strict_and_forbids_unknown_fields() -> None:
    strict_payload = _request()
    strict_payload["selection_revision"] = "3"
    with pytest.raises(ValidationError):
        SelectedIgdbWikidataResearchReportRequest.model_validate(strict_payload)

    extra_payload = _request()
    extra_payload["unknown"] = True
    with pytest.raises(ValidationError):
        SelectedIgdbWikidataResearchReportRequest.model_validate(extra_payload)


def test_combined_report_has_three_deterministic_groups_and_two_calls() -> None:
    client, openai = _client()
    response = client.post(_PATH, json=_request())
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["warnings"] == []
    data = payload["data"]
    assert data["operation"] == "research_report_igdb_wikidata_game_profile_run"
    assert data["history_capture"] == "not_configured"
    export = data["json_export"]
    assert export["schema_version"] == "selected_igdb_wikidata_research_report_v1"
    assert export["source_coverage"]["publication_mode"] == "combined"
    assert [item["provider"] for item in export["source_coverage"]["sources"]] == [
        "igdb",
        "wikidata",
    ]
    assert [group["comparison_field"] for group in export["conflict_groups"]] == [
        "release_date",
        "platform",
        "game_mode",
    ]
    assert all(len(group["observations"]) == 2 for group in export["conflict_groups"])
    assert data["rendered_markdown"] == export["markdown"]
    assert export["markdown"].endswith(export["report"]["markdown"])
    assert "| IGDB | collected | src-" in export["markdown"]
    assert "| WIKIDATA | collected | src-" in export["markdown"]
    assert "Synthetic Quest" in export["markdown"]
    assert len(openai.responses.calls) == 2
    assert [call["store"] for call in openai.responses.calls] == [False, False]
    assert data["run_metadata"]["provider_call_count"] == 2
    extraction_input = openai.responses.calls[0]["input"]
    assert isinstance(extraction_input, str)
    extraction_payload = _tagged(extraction_input, "untrusted_research_text_segments")
    igdb_extraction_source = next(
        source
        for source in extraction_payload["sources"]
        if source["source_type"] == "igdb_game_profile"
    )
    igdb_segments = {
        segment["segment_kind"]: segment["text"]
        for segment in igdb_extraction_source["segments"]
    }
    assert igdb_segments == {
        "summary": (
            "A bounded synthetic profile.\nIts second paragraph remains source-backed."
        ),
        "storyline": (
            "A bounded synthetic storyline.\n"
            "Its second paragraph remains source-backed."
        ),
    }
    sources = export["report"]["source_records"]
    expected_igdb_content = _igdb_profile().content_text
    assert "\r" not in expected_igdb_content
    assert "\\n" in expected_igdb_content
    assert sources[0]["source_type"] == "igdb_game_profile"
    assert [source["source_type"] for source in sources] == (
        ["igdb_game_profile", "wikidata_game_profile"]
    )
    assert sources[0]["time_scope"] == (
        "Current G11C exact-ID IGDB game-profile snapshot"
    )
    assert sources[1]["time_scope"] == (
        "Current G11C exact-QID Wikidata entity and bounded linked-label snapshot"
    )
    assert all("G11C" in source["reuse_note"] for source in sources)
    assert all("Steam" not in source["reuse_note"] for source in sources)
    forbidden_source_scope = (
        "no second source",
        "no second provider",
        "one live, exact-ID IGDB",
        "one exact-ID IGDB game-profile source was collected",
    )
    serialized_report = json.dumps(export["report"], ensure_ascii=False).casefold()
    assert all(value not in serialized_report for value in forbidden_source_scope)
    assert (
        "g11c selected-profile research report"
        in export["report"]["markdown"].casefold()
    )
    assert "separate Source Records" in export["report"]["markdown"]
    scope_facts = [
        fact
        for fact in export["report"]["structured_facts"]
        if fact["subject"] in {"Wikidata source scope", "IGDB G11C source scope"}
    ]
    assert len(scope_facts) == 2
    for fact in scope_facts:
        provider = "Wikidata" if fact["subject"] == "Wikidata source scope" else "IGDB"
        other = "IGDB" if provider == "Wikidata" else "Wikidata"
        assert fact["statement"].startswith(f"This source describes {provider} ")
        assert other not in fact["statement"]
        assert len({ref["source_id"] for ref in fact["source_references"]}) == 1


def test_outer_markdown_escapes_hostile_text_without_changing_json() -> None:
    hostile_explanation = (
        "pipe | creates column; backslash \\ value; **forged bold**; "
        "_forged emphasis_; [forged link](https://example.invalid); "
        "![forged image](https://example.invalid/image.png); "
        "<script>alert(1)</script>; <https://example.invalid>; "
        "ampersand & entity\r\n## forged subheading\r- forged list item"
        "\n> forged quote"
    )
    hostile_title = (
        "`single backtick` ``double backtick run`` ```triple fence``` "
        "````longest run`\r\n# forged heading\r1. forged ordered item"
        "\n> forged quote"
    )
    hostile_values = (
        "ordinary-safe",
        "`single backtick`",
        "``double backtick run``",
        "```triple fence```",
        "leading space ",
        "`edge backtick`",
    )
    hostile_locator = (
        "`loc````` | [brackets](https://example.invalid) "
        "<https://example.invalid>\n> forged quote"
    )
    request = SelectedIgdbWikidataResearchReportRequest.model_validate(_request())
    openai = FakeOpenAIClient()
    service = SelectedIgdbWikidataResearchReportService(
        FakeIgdbSource(),
        FakeWikidataSource(),
        _settings(),
        openai_client=openai,
    )
    baseline_result = asyncio.run(service.run(request))
    inner_markdown = baseline_result.report_result.markdown
    first_group = baseline_result.conflict_groups[0]
    first_observation = first_group.observations[0]
    hostile_observation = first_observation.model_copy(
        update={
            "canonical_values": hostile_values,
            "locator": hostile_locator,
        }
    )
    hostile_group = first_group.model_copy(
        update={
            "observations": (hostile_observation, first_group.observations[1]),
        }
    )
    hostile_groups = (hostile_group, *baseline_result.conflict_groups[1:])
    hostile_facts = tuple(
        fact.model_copy(
            update={
                "source_references": tuple(
                    reference.model_copy(update={"locator": hostile_locator})
                    if reference.source_id == first_observation.source_id
                    and reference.locator == first_observation.locator
                    else reference
                    for reference in fact.source_references
                )
            }
        )
        for fact in baseline_result.report_result.report.structured_facts
    )
    research_object = baseline_result.report_result.report.research_object.model_copy(
        update={"title": hostile_title}
    )
    hostile_report = baseline_result.report_result.report.model_copy(
        update={
            "research_object": research_object,
            "structured_facts": hostile_facts,
        }
    )
    hostile_result = replace(
        baseline_result,
        selection_binding=baseline_result.selection_binding.model_copy(
            update={"selected_title": hostile_title}
        ),
        source_coverage=baseline_result.source_coverage.model_copy(
            update={
                "sources": (
                    baseline_result.source_coverage.sources[0].model_copy(
                        update={"explanation": hostile_explanation}
                    ),
                    baseline_result.source_coverage.sources[1],
                )
            }
        ),
        conflict_groups=hostile_groups,
        report_result=baseline_result.report_result.model_copy(
            update={
                "report": hostile_report,
                "json_export": hostile_report.model_dump_json(),
            }
        ),
    )
    hostile_request = request.model_copy(update={"selected_title": hostile_title})

    data = selected_igdb_wikidata_research_report_run_data(
        hostile_request, hostile_result
    )
    export = data["json_export"]
    assert export["source_coverage"]["sources"][0]["explanation"] == (
        hostile_explanation
    )
    assert export["selection_binding"]["selected_title"] == hostile_title
    assert export["conflict_groups"][0]["observations"][0]["canonical_values"] == list(
        hostile_values
    )
    assert export["conflict_groups"][0]["observations"][0]["locator"] == (
        hostile_locator
    )

    markdown = data["rendered_markdown"]
    outer, rendered_inner = markdown.split("\n---\n\n", maxsplit=1)
    assert outer.count("## Source coverage and unresolved differences") == 1
    assert outer.count("### Requested-source coverage") == 1
    assert outer.count("### Unresolved material differences") == 1
    assert outer.count("### Selection binding") == 1
    assert (
        outer.count("| Source | Status | Source ID | Error code | Explanation |") == 1
    )
    assert outer.count("|---|---|---|---|---|") == 1
    assert len([line for line in outer.splitlines() if line.startswith("| ")]) == 3
    assert outer.count("#### Difference: ") == len(hostile_groups)
    assert outer.count("- Provider ") == sum(
        len(group.observations) for group in hostile_groups
    )
    assert "pipe &#124; creates column" in outer
    assert "backslash &#92; value" in outer
    assert "&#42;&#42;forged bold&#42;&#42;" in outer
    assert "&#95;forged emphasis&#95;" in outer
    assert "&#91;forged link&#93;&#40;https://example.invalid&#41;" in outer
    assert (
        "&#33;&#91;forged image&#93;&#40;https://example.invalid/image.png&#41;"
        in outer
    )
    assert "&lt;script&gt;alert&#40;1&#41;&lt;/script&gt;" in outer
    assert "&lt;https://example.invalid&gt;" in outer
    assert "ampersand &amp; entity ## forged subheading - forged list item" in outer
    assert "`ordinary-safe`" in outer
    assert "`` `single backtick` ``" in outer
    assert "``` ``double backtick run`` ```" in outer
    assert "```` ```triple fence``` ````" in outer
    assert "` leading space  `" in outer
    assert "`` `edge backtick` ``" in outer
    expected_title_span = (
        "````` `single backtick` ``double backtick run`` ```triple fence``` "
        "````longest run` # forged heading 1. forged ordered item "
        "> forged quote `````"
    )
    expected_locator_span = (
        "`````` `loc````` | [brackets](https://example.invalid) "
        "<https://example.invalid> > forged quote ``````"
    )
    assert f"- Selected title: {expected_title_span}" in outer
    assert f"; locator {expected_locator_span}" in outer
    for active_raw in (
        "\n## forged",
        "\n- forged",
        "\n> forged",
        "[forged link](",
        "![forged image](",
        "<script",
    ):
        assert active_raw not in outer
    assert outer.count("<https://") == 1
    assert "\r" not in markdown
    assert rendered_inner == inner_markdown.strip() + "\n"
    assert markdown.endswith("\n") and not markdown.endswith("\n\n")
    assert data["rendered_markdown"] == export["markdown"]


def test_exact_script_tag_reaches_wikidata_source_without_changing_igdb() -> None:
    igdb = FakeIgdbSource()
    wikidata = FakeWikidataSource()
    client, openai = _client(igdb=igdb, wikidata=wikidata)
    request = _request()
    request["requested_language"] = "zh-Hans"

    response = client.post(_PATH, json=request)

    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    assert igdb.calls == [1942]
    assert wikidata.calls == [("Q42", "zh-Hans")]
    assert [call["stage"] for call in openai.responses.calls] == [
        "extraction",
        "selection",
    ]
    assert all(call["store"] is False for call in openai.responses.calls)
    export = response.json()["data"]["json_export"]
    assert export["source_coverage"]["publication_mode"] == "combined"
    assert len(export["report"]["source_records"]) == 2
    assert len(response.content) <= 1_048_576


def test_ordinary_wikidata_failure_publishes_truthful_igdb_partial() -> None:
    client, openai = _client(wikidata=FakeWikidataSource(fail=True))
    response = client.post(_PATH, json=_request())
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["warnings"][0]["category"] == ("cross_source_relation_unverified")
    export = payload["data"]["json_export"]
    coverage = export["source_coverage"]
    assert coverage["publication_mode"] == "igdb_partial"
    assert coverage["collected_source_count"] == 1
    assert coverage["sources"][1]["status"] == "failed"
    assert coverage["sources"][1]["source_error_code"] == "source_upstream"
    markdown = export["markdown"]
    assert (
        "| WIKIDATA | failed | — | source&#95;upstream | "
        "Wikidata is temporarily unavailable. |" in markdown
    )
    assert markdown.endswith(export["report"]["markdown"])
    assert export["selection_binding"]["fresh_cross_source_relation"] == (
        "relation_unverified"
    )
    assert export["conflict_groups"] == []
    assert len(openai.responses.calls) == 2
    serialized_report = json.dumps(export["report"], ensure_ascii=False).casefold()
    assert "no second source" not in serialized_report
    assert "no second provider" not in serialized_report
    assert "one exact-id igdb game-profile source was collected" not in (
        serialized_report
    )
    assert "remains explicit in outer source coverage" in export["report"]["markdown"]


def test_strong_relation_contradiction_invalidates_whole_selection() -> None:
    client, openai = _client(
        wikidata=FakeWikidataSource(_wikidata_profile(igdb_ids=("9999",)))
    )
    response = client.post(_PATH, json=_request())
    assert response.status_code == 409
    assert response.json()["errors"][0] == {
        "category": "source_identity_mismatch",
        "message": (
            "The fresh exact sources contradict the selected strong relation. "
            "Resolve and select the game again."
        ),
        "field": "fresh_cross_source_relation",
    }
    assert openai.responses.calls == []


@pytest.mark.parametrize("language", ["zh-hans", "zh_Hans"])
def test_api_rejects_invalid_language_without_any_source_or_model_call(
    language: str,
) -> None:
    igdb = FakeIgdbSource()
    wikidata = FakeWikidataSource()
    client, openai = _client(igdb=igdb, wikidata=wikidata)
    request = _request()
    request["requested_language"] = language

    response = client.post(_PATH, json=request)

    assert response.status_code == 400
    assert response.headers["cache-control"] == "no-store"
    assert response.json()["errors"][0]["category"] == "research_report_input"
    assert igdb.calls == [] and wikidata.calls == []
    assert openai.responses.calls == []


def test_request_order_and_stateless_match_id_fail_closed() -> None:
    client, _openai = _client()
    request = _request()
    member_source_references = request["member_source_references"]
    assert isinstance(member_source_references, list)
    request["member_source_references"] = list(reversed(member_source_references))
    wrong_order = client.post(_PATH, json=request)
    assert wrong_order.status_code == 400
    assert wrong_order.json()["errors"][0]["category"] == "research_report_input"

    request = _request()
    request["selected_match_id"] = "gim-000000000000"
    mismatch = client.post(_PATH, json=request)
    assert mismatch.status_code == 409
    assert mismatch.json()["errors"][0]["field"] == "selected_match_id"

    request = _request()
    request["selected_title"] = "Unbound title"
    title_mismatch = client.post(_PATH, json=request)
    assert title_mismatch.status_code == 409
    assert title_mismatch.json()["errors"][0]["field"] == "selected_title"


def test_partial_to_combined_preserves_scope_and_unaffected_ids_only() -> None:
    combined_client, _combined_openai = _client()
    partial_client, _partial_openai = _client(wikidata=FakeWikidataSource(fail=True))
    combined = combined_client.post(_PATH, json=_request()).json()["data"][
        "json_export"
    ]["report"]
    partial = partial_client.post(_PATH, json=_request()).json()["data"]["json_export"][
        "report"
    ]

    assert combined["research_object"] == partial["research_object"]
    assert (
        combined["source_records"][0]["source_id"]
        == partial["source_records"][0]["source_id"]
    )
    combined_by_statement = {
        fact["statement"]: fact for fact in combined["structured_facts"]
    }
    partial_by_statement = {
        fact["statement"]: fact for fact in partial["structured_facts"]
    }
    unaffected = [
        statement
        for statement in combined_by_statement.keys() & partial_by_statement.keys()
        if combined_by_statement[statement]["conflict_group"] is None
        and partial_by_statement[statement]["conflict_group"] is None
    ]
    assert unaffected
    assert all(
        combined_by_statement[statement]["fact_id"]
        == partial_by_statement[statement]["fact_id"]
        for statement in unaffected
    )
    release_statement = next(
        statement
        for statement in combined_by_statement.keys() & partial_by_statement.keys()
        if statement.startswith("IGDB reports the first release date")
    )
    assert combined_by_statement[release_statement]["conflict_group"] is not None
    assert partial_by_statement[release_statement]["conflict_group"] is None
    assert (
        combined_by_statement[release_statement]["fact_id"]
        != partial_by_statement[release_statement]["fact_id"]
    )


def test_incomplete_source_local_representation_omits_only_that_difference() -> None:
    profile = _wikidata_profile()
    projection = replace(
        profile.structured_projection,
        platforms=(
            WikidataItemValue(
                qid="Q48263",
                entity_url="https://www.wikidata.org/wiki/Q48263",
                label=None,
                label_language=None,
            ),
        ),
    )
    profile = replace(
        profile,
        structured_projection=projection,
        content_text=json.dumps(
            projection.canonical_dict(),
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        ),
    )
    client, _openai = _client(wikidata=FakeWikidataSource(profile))
    response = client.post(_PATH, json=_request())
    assert response.status_code == 200, response.text
    export = response.json()["data"]["json_export"]
    assert [group["comparison_field"] for group in export["conflict_groups"]] == [
        "release_date",
        "game_mode",
    ]
    assert export["source_coverage"]["limitation_codes"] == [
        "source_local_fact_representation_incomplete"
    ]


def test_fresh_source_local_drift_invalidates_the_whole_selection() -> None:
    drifted = replace(_igdb_profile(), title="Different IGDB title")
    client, openai = _client(igdb=FakeIgdbSource(drifted))
    response = client.post(_PATH, json=_request())
    assert response.status_code == 409
    assert response.json()["errors"][0]["field"] == "member_source_references[1]"
    assert openai.responses.calls == []
