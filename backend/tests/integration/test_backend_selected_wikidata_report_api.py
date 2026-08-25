from __future__ import annotations

import asyncio
import json
from dataclasses import replace
from datetime import UTC, datetime
from typing import Any, cast

import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel, ValidationError

from game_market_intel.api.app import create_app
from game_market_intel.config import AppSettings
from game_market_intel.services.research_reports import ResearchReportPipelineError
from game_market_intel.services.selected_wikidata_research_report import (
    SelectedWikidataResearchReportError,
    SelectedWikidataResearchReportRequest,
    SelectedWikidataResearchReportService,
)
from game_market_intel.sources.wikidata_game_profile import (
    ProjectedWikidataGameProfile,
    WikidataGameProfileSourceError,
    WikidataItemValue,
    WikidataProjectionLimitationEvent,
    project_wikidata_game_profile,
)

_NOW = datetime(2026, 8, 11, 0, 0, tzinfo=UTC)
_PATH = "/api/research-reports/wikidata-game-profile"
_REQUEST = {
    "wikidata_qid": "Q42",
    "selected_title": "Synthetic Adventure",
    "selected_match_id": "gim-0123456789ab",
    "aggregation_revision": "agr-0123456789ab",
    "selection_revision": 3,
    "requested_language": "en",
}


def _statement(property_id: str, datatype: str, datavalue: object) -> dict[str, object]:
    return {
        "type": "statement",
        "rank": "normal",
        "mainsnak": {
            "snaktype": "value",
            "property": property_id,
            "datatype": datatype,
            "datavalue": datavalue,
        },
    }


def _profile() -> ProjectedWikidataGameProfile:
    return project_wikidata_game_profile(
        {
            "entities": {
                "Q42": {
                    "type": "item",
                    "id": "Q42",
                    "labels": {"en": {"language": "en", "value": "Synthetic Quest"}},
                    "descriptions": {
                        "en": {
                            "language": "en",
                            "value": "synthetic tactical adventure game",
                        }
                    },
                    "aliases": {
                        "en": [{"language": "en", "value": "Synthetic Adventure"}]
                    },
                    "claims": {
                        "P31": [
                            _statement(
                                "P31",
                                "wikibase-item",
                                {
                                    "type": "wikibase-entityid",
                                    "value": {
                                        "entity-type": "item",
                                        "numeric-id": 7889,
                                        "id": "Q7889",
                                    },
                                },
                            )
                        ],
                        "P404": [
                            _statement(
                                "P404",
                                "wikibase-item",
                                {
                                    "type": "wikibase-entityid",
                                    "value": {
                                        "entity-type": "item",
                                        "numeric-id": 208850,
                                        "id": "Q208850",
                                    },
                                },
                            )
                        ],
                    },
                }
            }
        },
        "Q42",
        "en",
        retrieved_at=_NOW,
    )


def _with_projection(
    profile: ProjectedWikidataGameProfile,
    *,
    instance_of: tuple[WikidataItemValue, ...] | None = None,
    game_modes: tuple[WikidataItemValue, ...] | None = None,
    limitations: tuple[WikidataProjectionLimitationEvent, ...] | None = None,
) -> ProjectedWikidataGameProfile:
    resolved_limitations = limitations or profile.limitation_events
    projection = replace(
        profile.structured_projection,
        instance_of=instance_of or profile.structured_projection.instance_of,
        game_modes=game_modes or profile.structured_projection.game_modes,
        projection_limitations=tuple(
            event.canonical_dict() for event in resolved_limitations
        ),
    )
    content_text = json.dumps(
        projection.canonical_dict(),
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    return replace(
        profile,
        content_text=content_text,
        structured_projection=projection,
        limitation_events=resolved_limitations,
    )


class FakeSource:
    def __init__(self, profile: ProjectedWikidataGameProfile | None = None) -> None:
        self.profile = profile or _profile()
        self.calls: list[tuple[str, str]] = []

    async def acquire(
        self, qid: str, requested_language: str
    ) -> ProjectedWikidataGameProfile:
        self.calls.append((qid, requested_language))
        return self.profile


class BlockingSource(FakeSource):
    def __init__(self) -> None:
        super().__init__()
        self.entered = asyncio.Event()
        self.release = asyncio.Event()

    async def acquire(
        self, qid: str, requested_language: str
    ) -> ProjectedWikidataGameProfile:
        self.entered.set()
        await self.release.wait()
        return await super().acquire(qid, requested_language)


class FailingPrimarySource(FakeSource):
    async def acquire(
        self, qid: str, requested_language: str
    ) -> ProjectedWikidataGameProfile:
        self.calls.append((qid, requested_language))
        raise WikidataGameProfileSourceError(
            "source_upstream",
            "Wikidata is temporarily unavailable.",
            502,
        )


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
        stage = (
            "extraction"
            if input.startswith("<untrusted_research_text_segments>\n")
            else "selection"
        )
        self.calls.append(
            {
                "stage": stage,
                "instructions": instructions,
                "input": input,
                "text_format": text_format,
                "store": store,
            }
        )
        if stage == "extraction":
            payload = _tagged(input, "untrusted_research_text_segments")
            assert payload["selected_preset_id"] == "selected_wikidata_profile_v1"
            assert len(payload["sources"]) == 1
            source = payload["sources"][0]
            assert set(source) == {
                "source_id",
                "source_family",
                "source_type",
                "segments",
            }
            assert len(source["segments"]) == 1
            segment = source["segments"][0]
            assert segment["segment_kind"] == "wikidata_description"
            assert segment["text"] == "synthetic tactical adventure game"
            assert (
                "Q7889" not in input
                and "claims" not in input
                and "references" not in input
            )
            fact = {
                "fact_type": "product_positioning",
                "subject": "Synthetic Quest",
                "statement": (
                    "The description presents a synthetic tactical adventure game."
                ),
                "classification": "quotation_summary",
                "source_references": [
                    {
                        "source_id": segment["source_id"],
                        "locator": segment["locator"],
                    }
                ],
                "conflict_group": None,
                "limitation": None,
            }
            output = text_format.model_validate(
                {"fact_slots": {"wikidata_description_product_positioning": [fact]}}
            )
            return ParsedResponse(output)
        payload = _tagged(input, "primary_fact_selection_input")
        assert "Q7889" not in input and "Q208850" not in input
        assert "linked_item_labels_" not in input
        assert '"label"' not in input and '"label_language"' not in input
        candidates = payload["primary_candidates"]
        output = text_format.model_validate(
            {"primary_fact_ids": (candidates[0]["fact_id"],)}
        )
        return ParsedResponse(output)


class FakeOpenAIClient:
    def __init__(self) -> None:
        self._responses = FakeResponses()

    @property
    def responses(self) -> FakeResponses:
        return self._responses


def _tagged(input_text: str, tag: str) -> dict[str, Any]:
    prefix = f"<{tag}>\n"
    suffix = f"\n</{tag}>"
    assert input_text.startswith(prefix) and input_text.endswith(suffix)
    value = json.loads(input_text[len(prefix) : -len(suffix)])
    assert isinstance(value, dict)
    return value


def _settings(*, configured: bool = True) -> AppSettings:
    payload: dict[str, object] = {
        "GMI_RESEARCH_REPORT_PROVIDER": "openai" if configured else "mock",
        "GMI_IGDB_CLIENT_ID": "synthetic-client",
        "GMI_IGDB_CLIENT_SECRET": "synthetic-secret",
    }
    if configured:
        payload.update(
            {
                "GMI_RESEARCH_REPORT_OPENAI_MODEL": "bounded-model",
                "OPENAI_API_KEY": "synthetic-key",
            }
        )
    return AppSettings.model_validate(payload)


def _service(
    source: FakeSource | None = None,
) -> tuple[SelectedWikidataResearchReportService, FakeSource, FakeOpenAIClient]:
    resolved_source = source or FakeSource()
    openai = FakeOpenAIClient()
    return (
        SelectedWikidataResearchReportService(
            resolved_source, _settings(), openai_client=openai
        ),
        resolved_source,
        openai,
    )


@pytest.mark.parametrize("language", ["en", "en-US", "zh-Hans", "zh-Hant-TW"])
def test_request_accepts_only_exact_canonical_language_values(language: str) -> None:
    request = SelectedWikidataResearchReportRequest.model_validate(
        {**_REQUEST, "requested_language": language}
    )

    assert request.requested_language == language
    assert tuple(SelectedWikidataResearchReportRequest.model_fields) == (
        "wikidata_qid",
        "selected_title",
        "selected_match_id",
        "aggregation_revision",
        "selection_revision",
        "requested_language",
    )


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
    with pytest.raises(ValidationError):
        SelectedWikidataResearchReportRequest.model_validate(
            {**_REQUEST, "requested_language": language}
        )


def test_request_remains_strict_and_forbids_unknown_fields() -> None:
    with pytest.raises(ValidationError):
        SelectedWikidataResearchReportRequest.model_validate(
            {**_REQUEST, "selection_revision": "3"}
        )
    with pytest.raises(ValidationError):
        SelectedWikidataResearchReportRequest.model_validate(
            {**_REQUEST, "unknown": True}
        )


def test_service_preflights_then_accepts_exact_alias_and_uses_two_calls() -> None:
    source = FakeSource()
    unconfigured = SelectedWikidataResearchReportService(
        source, _settings(configured=False), openai_client=FakeOpenAIClient()
    )
    with pytest.raises(ResearchReportPipelineError) as preflight:
        asyncio.run(
            unconfigured.run(
                SelectedWikidataResearchReportRequest.model_validate(_REQUEST)
            )
        )
    assert preflight.value.kind == "provider_configuration"
    assert source.calls == []

    service, source, openai = _service()
    result = asyncio.run(
        service.run(SelectedWikidataResearchReportRequest.model_validate(_REQUEST))
    )
    assert source.calls == [("Q42", "en")]
    assert result.research_source.title == "Synthetic Quest"
    assert [call["stage"] for call in openai.responses.calls] == [
        "extraction",
        "selection",
    ]
    assert all(call["store"] is False for call in openai.responses.calls)
    export = result.report_result.report
    assert export.provider_metadata.provider_call_count == 2
    assert export.provider_metadata.extractor_prompt_version == (
        "openai-research-selected-wikidata-profile-fact-extractor-v1"
    )
    assert [source.source_type for source in export.source_records] == [
        "wikidata_game_profile"
    ]
    sections = {section.section_id: section.status for section in export.sections}
    assert sections["game_profile"] == "available"
    assert sections["product_positioning"] == "available"
    assert sections["core_experience_and_differentiation"] == "available"
    assert sections["strengths"] == "not_collected"
    assert sections["agent_summary_and_next_checks"] == "not_collected"


def test_exact_script_tag_reaches_wikidata_source_once_through_api() -> None:
    service, source, openai = _service()
    client = TestClient(
        create_app(settings=_settings(), selected_wikidata_report_service=service)
    )

    response = client.post(
        _PATH,
        json={**_REQUEST, "requested_language": "zh-Hans"},
    )

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert source.calls == [("Q42", "zh-Hans")]
    assert [call["stage"] for call in openai.responses.calls] == [
        "extraction",
        "selection",
    ]
    assert all(call["store"] is False for call in openai.responses.calls)
    envelope = response.json()
    assert envelope["warnings"] == [] and envelope["errors"] == []
    assert len(envelope["data"]["json_export"]["source_records"]) == 1
    assert len(response.content) <= 1_048_576


def test_service_blocks_title_mismatch_before_openai_and_releases_on_cancel() -> None:
    service, source, openai = _service()
    request = SelectedWikidataResearchReportRequest.model_validate(
        {**_REQUEST, "selected_title": "Different Game"}
    )
    with pytest.raises(SelectedWikidataResearchReportError) as mismatch:
        asyncio.run(service.run(request))
    assert mismatch.value.category == "source_identity_mismatch"
    assert mismatch.value.field == "selected_title"
    assert source.calls == [("Q42", "en")]
    assert openai.responses.calls == []

    async def scenario() -> None:
        blocking = BlockingSource()
        guarded, _, _ = _service(blocking)
        valid = SelectedWikidataResearchReportRequest.model_validate(_REQUEST)
        first = asyncio.create_task(guarded.run(valid))
        await blocking.entered.wait()
        with pytest.raises(SelectedWikidataResearchReportError) as busy:
            await guarded.run(valid)
        assert busy.value.category == "identity_busy"
        first.cancel()
        with pytest.raises(asyncio.CancelledError):
            await first
        blocking.release.set()
        await guarded.run(valid)

    asyncio.run(scenario())


def test_api_returns_exact_current_response_contract_and_no_store() -> None:
    service, _, openai = _service()
    client = TestClient(
        create_app(settings=_settings(), selected_wikidata_report_service=service)
    )
    response = client.post(_PATH, json=_REQUEST)

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    envelope = response.json()
    assert envelope["warnings"] == [] and envelope["errors"] == []
    data = envelope["data"]
    assert data["operation"] == "research_report_wikidata_game_profile_run"
    assert data["history_capture"] == "not_configured"
    assert data["research_source"] == {
        "provider": "wikidata",
        "wikidata_qid": "Q42",
        "title": "Synthetic Quest",
        "selected_match_id": "gim-0123456789ab",
        "aggregation_revision": "agr-0123456789ab",
        "selection_revision": 3,
    }
    report = data["json_export"]
    assert report["research_object"]["canonical_source"] == "Wikidata"
    assert report["research_object"]["canonical_source_id"] == "Q42"
    assert (
        report["research_object"]["canonical_url"]
        == "https://www.wikidata.org/wiki/Q42"
    )
    assert len(report["source_records"]) == 1
    assert report["provider_metadata"]["provider_call_count"] == 2
    assert data["rendered_markdown"] == report["markdown"]
    assert len(response.content) <= 1_048_576
    assert len(openai.responses.calls) == 2


def test_api_publishes_readable_labels_without_model_or_source_expansion() -> None:
    profile = _profile()
    labeled = _with_projection(
        profile,
        instance_of=(
            replace(
                profile.structured_projection.instance_of[0],
                label="video game",
                label_language="en",
            ),
        ),
        game_modes=(
            replace(
                profile.structured_projection.game_modes[0],
                label="single-player video game",
                label_language="en",
            ),
        ),
    )
    service, _, openai = _service(FakeSource(labeled))
    client = TestClient(
        create_app(settings=_settings(), selected_wikidata_report_service=service)
    )

    response = client.post(_PATH, json=_REQUEST)

    assert response.status_code == 200
    report = response.json()["data"]["json_export"]
    statements = tuple(fact["statement"] for fact in report["structured_facts"])
    assert any('"video game" (Q7889)' in statement for statement in statements)
    assert any(
        '"single-player video game" (Q208850)' in statement for statement in statements
    )
    assert len(report["source_records"]) == 1
    assert report["provider_metadata"]["provider_call_count"] == 2
    assert len(openai.responses.calls) == 2


def test_label_unavailable_is_200_and_primary_failure_publishes_none() -> None:
    limitation = WikidataProjectionLimitationEvent(
        "linked_item_labels_unavailable",
        "Linked-item labels were unavailable for 2 requested QIDs.",
    )
    unavailable = _with_projection(_profile(), limitations=(limitation,))
    service, _, openai = _service(FakeSource(unavailable))
    client = TestClient(
        create_app(settings=_settings(), selected_wikidata_report_service=service)
    )

    response = client.post(_PATH, json=_REQUEST)

    assert response.status_code == 200
    report = response.json()["data"]["json_export"]
    statements = tuple(fact["statement"] for fact in report["structured_facts"])
    assert any("Wikidata references item Q7889" in value for value in statements)
    assert any(
        value.endswith(
            "Label-stage limitations: Linked-item labels were unavailable for 2 "
            "requested QIDs."
        )
        for value in statements
    )
    assert len(report["source_records"]) == 1 and len(openai.responses.calls) == 2

    failed_service, failed_source, failed_openai = _service(FailingPrimarySource())
    failed_client = TestClient(
        create_app(
            settings=_settings(),
            selected_wikidata_report_service=failed_service,
        )
    )
    failed = failed_client.post(_PATH, json=_REQUEST)
    assert failed.status_code == 502
    assert failed.json()["data"] is None
    assert failed.json()["errors"][0]["category"] == "source_upstream"
    assert failed_source.calls == [("Q42", "en")]
    assert failed_openai.responses.calls == []


@pytest.mark.parametrize(
    "body",
    [
        {},
        {**_REQUEST, "wikidata_qid": "q42"},
        {**_REQUEST, "selected_match_id": "gim-bad"},
        {**_REQUEST, "requested_language": "EN"},
        {**_REQUEST, "requested_language": "zh-hans"},
        {**_REQUEST, "requested_language": "zh_Hans"},
        {**_REQUEST, "extra": True},
    ],
)
def test_api_rejects_malformed_selected_binding_without_source_call(
    body: dict[str, object],
) -> None:
    service, source, openai = _service()
    client = TestClient(
        create_app(settings=_settings(), selected_wikidata_report_service=service)
    )
    response = client.post(_PATH, json=body)
    assert response.status_code == 400
    assert response.headers["cache-control"] == "no-store"
    assert response.json()["errors"][0]["category"] == "research_report_input"
    assert source.calls == [] and openai.responses.calls == []


def test_route_inventory_and_health_publish_only_the_new_operation() -> None:
    client = TestClient(create_app(settings=_settings()))
    method_paths = {
        (method, route.path)
        for route in cast(Any, client.app).routes
        for method in getattr(route, "methods", set())
        if method in {"GET", "POST", "DELETE"}
    }
    assert ("POST", _PATH) in method_paths
    assert len(method_paths) == 30
    capabilities = client.get("/api/health").json()["data"]["capabilities"]
    assert "research_report_wikidata_game_profile_run" in capabilities
    assert len(capabilities) == 30
