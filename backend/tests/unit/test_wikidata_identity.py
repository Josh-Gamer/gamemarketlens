from __future__ import annotations

import asyncio
import json
from dataclasses import fields
from typing import Any, cast

import pytest
from pydantic import ValidationError

import game_market_intel.identity.wikidata as wikidata_identity
from game_market_intel.identity.wikidata import (
    WIKIDATA_IDENTITY_SERVICE_FAILURE_STAGES,
    WIKIDATA_MATCH_ENRICHMENT_ENVELOPE_FAILURE_REASONS,
    WIKIDATA_MATCH_ENRICHMENT_SERVICE_FAILURE_STAGES,
    WIKIDATA_SEARCH_SERVICE_FAILURE_STAGES,
    WikidataIdentityService,
    WikidataIdentityServiceError,
    WikidataIdentityServiceFailureStage,
    WikidataIdentityServiceResult,
    WikidataMatchEnrichmentEnvelopeFailureReason,
    WikidataMatchEnrichmentProjectionFailureCount,
    WikidataMatchEnrichmentServiceFailure,
    WikidataMatchEnrichmentServiceFailureStage,
)
from game_market_intel.identity.wikidata_models import WikidataIdentityResolveRequest
from game_market_intel.identity.wikidata_transport import (
    HttpxWikidataIdentityClient,
    WikidataHttpResponse,
    WikidataTransportResponseInvalidError,
    WikidataTransportTimeoutError,
)
from game_market_intel.sources.wikidata_game_profile import (
    WikidataGameProfileProjectionError,
    WikidataGameProfileProjectionStage,
)


def _response(
    payload: Any,
    status_code: int = 200,
    *,
    content_type: str | None = "application/json",
    retry_after_present: bool = False,
) -> WikidataHttpResponse:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    return WikidataHttpResponse(
        status_code=status_code,
        content_type=content_type,
        content_length=str(len(body)),
        retry_after_present=retry_after_present,
        body=body,
    )


class FakeClient:
    def __init__(
        self,
        search: WikidataHttpResponse,
        match_enrichment: WikidataHttpResponse | None = None,
    ) -> None:
        self.search = search
        self.match_enrichment = match_enrichment
        self.calls: list[tuple[str, Any, str, float]] = []

    async def search_entities(
        self, game_name: str, language: str, *, timeout_seconds: float
    ) -> WikidataHttpResponse:
        self.calls.append(("search", game_name, language, timeout_seconds))
        return self.search

    async def get_match_entities(
        self,
        qids: tuple[str, ...],
        language: str,
        *,
        timeout_seconds: float,
    ) -> WikidataHttpResponse:
        self.calls.append(("match_enrichment", qids, language, timeout_seconds))
        assert self.match_enrichment is not None
        return self.match_enrichment


def _resolve(
    client: FakeClient,
    *,
    game_name: str = "Synthetic Quest",
    language: str = "en",
) -> WikidataIdentityServiceResult:
    request = WikidataIdentityResolveRequest(
        game_name=game_name,
        language=language,
    )
    return asyncio.run(WikidataIdentityService(client).resolve(request))


def _resolve_for_matching(
    client: FakeClient,
    *,
    game_name: str = "Synthetic Quest",
    language: str = "en",
) -> WikidataIdentityServiceResult:
    request = WikidataIdentityResolveRequest(
        game_name=game_name,
        language=language,
    )
    return asyncio.run(WikidataIdentityService(client).resolve_for_matching(request))


def _statement(
    property_id: str,
    datatype: str,
    datavalue: dict[str, Any],
    *,
    qualifiers: dict[str, list[dict[str, Any]]] | None = None,
) -> dict[str, Any]:
    statement = {
        "type": "statement",
        "rank": "normal",
        "mainsnak": {
            "snaktype": "value",
            "property": property_id,
            "datatype": datatype,
            "datavalue": datavalue,
        },
    }
    if qualifiers is not None:
        statement["qualifiers"] = qualifiers
        statement["qualifiers-order"] = list(qualifiers)
    return statement


def _qualifier(
    property_id: str, datatype: str, datavalue: dict[str, Any]
) -> dict[str, Any]:
    return {
        "snaktype": "value",
        "property": property_id,
        "datatype": datatype,
        "datavalue": datavalue,
    }


def _match_entity(qid: str, *, igdb_game_id: str = "1942") -> dict[str, Any]:
    return {
        "type": "item",
        "id": qid,
        "labels": {
            "zh-Hans": {"language": "zh-Hans", "value": "合成任务 重制版"},
            "en": {"language": "en", "value": "Synthetic Quest"},
        },
        "aliases": {
            "zh-Hans": [{"language": "zh-Hans", "value": "合成任务"}],
            "en": [{"language": "en", "value": "Synthetic Quest Remake"}],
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
            "P577": [
                _statement(
                    "P577",
                    "time",
                    {
                        "type": "time",
                        "value": {
                            "time": "+2023-03-24T00:00:00Z",
                            "timezone": 0,
                            "before": 0,
                            "after": 0,
                            "precision": 11,
                            "calendarmodel": (
                                "http://www.wikidata.org/entity/Q1985727"
                            ),
                        },
                    },
                )
            ],
            "P5794": [
                _statement(
                    "P5794",
                    "external-id",
                    {"type": "string", "value": "synthetic-quest"},
                    qualifiers={
                        "P9043": [
                            _qualifier(
                                "P9043",
                                "external-id",
                                {"type": "string", "value": igdb_game_id},
                            )
                        ]
                    },
                )
            ],
        },
    }


def test_request_is_strict_normalized_and_language_is_canonical() -> None:
    request = WikidataIdentityResolveRequest(
        game_name="  Cafe\N{COMBINING ACUTE ACCENT} Quest  ",
        language="zh-hans-cn",
    )

    assert request.game_name == "Caf\N{LATIN SMALL LETTER E WITH ACUTE} Quest"
    assert request.language == "zh-Hans-CN"
    with pytest.raises(ValidationError):
        WikidataIdentityResolveRequest.model_validate(
            {"game_name": "Quest", "language": "en", "extra": True}
        )
    with pytest.raises(ValidationError):
        WikidataIdentityResolveRequest(game_name="Quest\n", language="en")


def test_happy_path_projects_lightweight_rows_in_one_call_without_reordering() -> None:
    client = FakeClient(
        _response(
            {
                "search": [
                    {
                        "id": "Q101",
                        "label": "Synthetic Quest DLC",
                        "description": "First upstream row",
                    },
                    {
                        "id": "Q100",
                        "label": "Synthetic Quest",
                        "description": "Second upstream row",
                    },
                ]
            }
        )
    )

    result = _resolve(client, language="zh-Hans-CN")

    assert [call[0] for call in client.calls] == ["search"]
    assert client.calls[0][2] == "zh-hans-cn"
    assert [candidate.wikidata_id for candidate in result.data.candidates] == [
        "Q101",
        "Q100",
    ]
    candidate = result.data.candidates[0]
    assert candidate.display_title == "Synthetic Quest DLC"
    assert candidate.description == "First upstream row"
    assert set(candidate.model_dump()) == {
        "candidate_id",
        "source",
        "wikidata_id",
        "display_title",
        "description",
        "identity_provenance",
        "requires_confirmation",
    }
    assert candidate.requires_confirmation is True
    assert candidate.identity_provenance.entity_url == (
        "https://www.wikidata.org/wiki/Q101"
    )
    assert result.data.requested_language == "zh-Hans-CN"
    assert result.data.attribution.license == "CC0"
    assert result.warnings == ()
    assert result.match_enrichment_projection_failure_counts == ()
    assert result.match_enrichment_service_failure is None


def test_matching_mode_enriches_at_most_five_candidates_in_one_batch() -> None:
    client = FakeClient(
        _response(
            {
                "search": [
                    {
                        "id": "Q101",
                        "label": "合成任务 重制版",
                        "description": "电子游戏",
                    }
                ]
            }
        ),
        _response({"entities": {"Q101": _match_entity("Q101")}, "success": 1}),
    )

    result = _resolve_for_matching(client, language="zh-Hans")

    assert [call[0] for call in client.calls] == ["search", "match_enrichment"]
    assert client.calls[1][1:3] == (("Q101",), "zh-Hans")
    assert result.warnings == ()
    assert result.match_enrichment_projection_failure_counts == ()
    assert result.match_enrichment_service_failure is None
    assert len(result.match_enrichments) == 1
    enrichment = result.match_enrichments[0]
    assert enrichment.wikidata_id == "Q101"
    assert enrichment.titles == (
        "合成任务 重制版",
        "Synthetic Quest",
        "合成任务",
        "Synthetic Quest Remake",
    )
    assert enrichment.first_release_year == 2023
    assert enrichment.entity_class == "video game"
    assert enrichment.is_video_game is True
    assert enrichment.igdb_game_ids == ("1942",)


def test_matching_mode_reuses_steam_ids_without_an_extra_request() -> None:
    entity = _match_entity("Q101")
    entity["claims"]["P1733"] = [
        _statement("P1733", "external-id", {"type": "string", "value": "123456"}),
        _statement("P1733", "external-id", {"type": "string", "value": "789012"}),
    ]
    client = FakeClient(
        _response({"search": [{"id": "Q101", "label": "Synthetic Quest"}]}),
        _response({"entities": {"Q101": entity}, "success": 1}),
    )
    result = _resolve_for_matching(client)
    assert [call[0] for call in client.calls] == ["search", "match_enrichment"]
    assert result.match_enrichments[0].steam_application_ids == ("123456", "789012")
    assert result.match_enrichments[0].igdb_game_ids == ("1942",)


def test_matching_mode_accepts_wikibase_source_language_fallback_metadata() -> None:
    entity = _match_entity(qid="Q101")
    entity["labels"]["zh-Hans"] = {
        "language": "zh-hans",
        "value": "合成任务 重制版",
        "for-language": "zh-Hans",
        "source-language": "zh",
    }
    client = FakeClient(
        _response(
            {
                "search": [
                    {
                        "id": "Q101",
                        "label": "合成任务 重制版",
                        "description": "电子游戏",
                    }
                ]
            }
        ),
        _response({"entities": {"Q101": entity}}),
    )

    result = _resolve_for_matching(client, language="zh-Hans")

    assert result.warnings == ()
    assert result.match_enrichment_projection_failure_counts == ()
    assert len(result.match_enrichments) == 1
    enrichment = result.match_enrichments[0]
    assert enrichment.first_release_year == 2023
    assert enrichment.entity_class == "video game"
    assert enrichment.is_video_game is True
    assert enrichment.igdb_game_ids == ("1942",)
    assert "合成任务 重制版" in enrichment.titles


def test_matching_mode_accepts_observed_mul_default_label_shape() -> None:
    entity = _match_entity("Q101")
    entity["labels"] = {
        "en": {
            "language": "mul",
            "value": "Synthetic Quest",
            "for-language": "en",
        }
    }
    client = FakeClient(
        _response(
            {
                "search": [
                    {
                        "id": "Q101",
                        "label": "合成任务 重制版",
                        "description": "电子游戏",
                    }
                ]
            }
        ),
        _response({"entities": {"Q101": entity}}),
    )

    result = _resolve_for_matching(
        client,
        game_name="Synthetic Quest",
        language="zh-Hans",
    )

    assert result.warnings == ()
    assert result.match_enrichment_projection_failure_counts == ()
    assert result.match_enrichment_service_failure is None
    assert len(result.match_enrichments) == 1
    enrichment = result.match_enrichments[0]
    assert enrichment.wikidata_id == "Q101"
    assert "Synthetic Quest" in enrichment.titles
    assert enrichment.first_release_year == 2023
    assert enrichment.entity_class == "video game"
    assert enrichment.is_video_game is True
    assert enrichment.igdb_game_ids == ("1942",)


def test_matching_mode_rejects_invalid_source_language_and_fails_soft() -> None:
    entity = _match_entity("Q101")
    entity["labels"]["zh-Hans"]["source-language"] = "invalid language"
    client = FakeClient(
        _response(
            {
                "search": [
                    {
                        "id": "Q101",
                        "label": "合成任务 重制版",
                        "description": "电子游戏",
                    }
                ]
            }
        ),
        _response({"entities": {"Q101": entity}}),
    )

    result = _resolve_for_matching(client, language="zh-Hans")

    assert len(result.data.candidates) == 1
    assert result.match_enrichments == ()
    assert [warning.category for warning in result.warnings] == ["identity_partial"]
    assert [
        (count.stage, count.omitted_entity_count)
        for count in result.match_enrichment_projection_failure_counts
    ] == [("labels", 1)]


def test_projection_failure_count_is_frozen_stage_and_count_only() -> None:
    assert tuple(
        field.name for field in fields(WikidataMatchEnrichmentProjectionFailureCount)
    ) == ("stage", "omitted_entity_count")
    count = WikidataMatchEnrichmentProjectionFailureCount(
        stage="aliases",
        omitted_entity_count=1,
    )
    assert repr(count) == (
        "WikidataMatchEnrichmentProjectionFailureCount("
        "stage='aliases', omitted_entity_count=1)"
    )
    with pytest.raises(ValueError):
        WikidataMatchEnrichmentProjectionFailureCount(
            stage=cast(WikidataGameProfileProjectionStage, "invalid_stage"),
            omitted_entity_count=1,
        )
    for invalid_count in (0, 6, True):
        with pytest.raises(ValueError):
            WikidataMatchEnrichmentProjectionFailureCount(
                stage="aliases",
                omitted_entity_count=invalid_count,
            )


def test_service_failure_vocabulary_and_match_failure_shape_are_frozen() -> None:
    assert WIKIDATA_SEARCH_SERVICE_FAILURE_STAGES == (
        "search_deadline",
        "search_transport",
        "search_response",
        "search_projection",
        "search_finalize",
        "search_unclassified",
    )
    assert WIKIDATA_MATCH_ENRICHMENT_SERVICE_FAILURE_STAGES == (
        "match_enrichment_capability",
        "match_enrichment_deadline",
        "match_enrichment_transport",
        "match_enrichment_response",
        "match_enrichment_envelope",
        "match_enrichment_unclassified",
    )
    assert WIKIDATA_IDENTITY_SERVICE_FAILURE_STAGES == (
        *WIKIDATA_SEARCH_SERVICE_FAILURE_STAGES,
        *WIKIDATA_MATCH_ENRICHMENT_SERVICE_FAILURE_STAGES,
    )
    assert WIKIDATA_MATCH_ENRICHMENT_ENVELOPE_FAILURE_REASONS == (
        "unexpected_top_level_member",
        "entities_missing",
        "entities_wrong_type",
        "unrequested_entity_member",
    )
    assert tuple(
        field.name for field in fields(WikidataMatchEnrichmentServiceFailure)
    ) == (
        "stage",
        "error_category",
        "envelope_reason",
    )
    failure = WikidataMatchEnrichmentServiceFailure(
        stage="match_enrichment_response",
        error_category="identity_response_invalid",
    )
    assert repr(failure) == (
        "WikidataMatchEnrichmentServiceFailure("
        "stage='match_enrichment_response', "
        "error_category='identity_response_invalid', envelope_reason=None)"
    )
    envelope_failure = WikidataMatchEnrichmentServiceFailure(
        stage="match_enrichment_envelope",
        error_category="identity_response_invalid",
        envelope_reason="entities_missing",
    )
    assert repr(envelope_failure) == (
        "WikidataMatchEnrichmentServiceFailure("
        "stage='match_enrichment_envelope', "
        "error_category='identity_response_invalid', "
        "envelope_reason='entities_missing')"
    )
    with pytest.raises(ValueError):
        WikidataMatchEnrichmentServiceFailure(
            stage=cast(
                WikidataMatchEnrichmentServiceFailureStage,
                "PRIVATE_INVALID_STAGE",
            ),
            error_category="identity_response_invalid",
        )
    with pytest.raises(ValueError):
        WikidataMatchEnrichmentServiceFailure(
            stage="match_enrichment_envelope",
            error_category="identity_response_invalid",
        )
    with pytest.raises(ValueError):
        WikidataMatchEnrichmentServiceFailure(
            stage="match_enrichment_response",
            error_category="identity_response_invalid",
            envelope_reason="entities_missing",
        )
    with pytest.raises(ValueError):
        WikidataMatchEnrichmentServiceFailure(
            stage="match_enrichment_envelope",
            error_category="identity_response_invalid",
            envelope_reason=cast(
                WikidataMatchEnrichmentEnvelopeFailureReason,
                "PRIVATE_INVALID_REASON",
            ),
        )
    with pytest.raises(ValueError):
        WikidataIdentityServiceError(
            "identity_response_invalid",
            "Safe generic error.",
            502,
            failure_stage=cast(
                WikidataIdentityServiceFailureStage,
                "PRIVATE_INVALID_STAGE",
            ),
        )
    with pytest.raises(ValueError):
        WikidataIdentityServiceError(
            "identity_response_invalid",
            "Safe generic error.",
            502,
            failure_stage="match_enrichment_envelope",
        )
    with pytest.raises(ValueError):
        WikidataIdentityServiceError(
            "identity_response_invalid",
            "Safe generic error.",
            502,
            failure_stage="match_enrichment_response",
            envelope_reason="entities_missing",
        )


def test_one_failed_entity_retains_one_success_and_counts_only_fixed_stage() -> None:
    failed = _match_entity("Q101")
    failed["aliases"]["en"][0]["source-language"] = "en"
    client = FakeClient(
        _response(
            {
                "search": [
                    {"id": "Q101", "label": "Synthetic Failed"},
                    {"id": "Q102", "label": "Synthetic Retained"},
                ]
            }
        ),
        _response(
            {
                "entities": {
                    "Q101": failed,
                    "Q102": _match_entity("Q102"),
                }
            }
        ),
    )

    result = _resolve_for_matching(client)

    assert [value.wikidata_id for value in result.match_enrichments] == ["Q102"]
    assert [
        (count.stage, count.omitted_entity_count)
        for count in result.match_enrichment_projection_failure_counts
    ] == [("aliases", 1)]
    assert result.match_enrichment_service_failure is None
    assert [warning.category for warning in result.warnings] == ["identity_partial"]


def test_five_failures_at_same_stage_collapse_to_one_count_row() -> None:
    qids = tuple(f"Q{101 + index}" for index in range(5))
    entities = {qid: _match_entity(qid) for qid in qids}
    for entity in entities.values():
        entity["aliases"]["en"][0]["for-language"] = "en"
    client = FakeClient(
        _response(
            {
                "search": [
                    {"id": qid, "label": f"Synthetic Candidate {index}"}
                    for index, qid in enumerate(qids)
                ]
            }
        ),
        _response({"entities": entities}),
    )

    result = _resolve_for_matching(client)

    assert result.match_enrichments == ()
    assert result.match_enrichment_projection_failure_counts == (
        WikidataMatchEnrichmentProjectionFailureCount(
            stage="aliases",
            omitted_entity_count=5,
        ),
    )
    assert [warning.category for warning in result.warnings] == ["identity_partial"]


def test_mixed_projection_failures_use_stable_stage_order_and_no_private_detail() -> (
    None
):
    qids = ("Q101", "Q102", "Q103", "Q104", "Q105")
    label_failure = _match_entity("Q102")
    label_failure["labels"]["en"]["source"] = "PRIVATE_SYNTHETIC_LABEL"
    alias_failure = _match_entity("Q103")
    alias_failure["aliases"]["en"][0].update(
        {
            "source-language": "en",
            "value": "PRIVATE_SYNTHETIC_ALIAS",
        }
    )
    identifier_failure = _match_entity("Q104")
    identifier_failure["claims"]["P5794"][0]["mainsnak"]["datatype"] = (
        "PRIVATE_SYNTHETIC_IDENTIFIER"
    )
    client = FakeClient(
        _response(
            {
                "search": [
                    {
                        "id": qid,
                        "label": f"PRIVATE_SYNTHETIC_TITLE_{index}",
                        "description": f"PRIVATE_SYNTHETIC_DESCRIPTION_{index}",
                    }
                    for index, qid in enumerate(qids)
                ]
            }
        ),
        _response(
            {
                "entities": {
                    "Q102": label_failure,
                    "Q103": alias_failure,
                    "Q104": identifier_failure,
                    "Q105": _match_entity("Q105"),
                }
            }
        ),
    )

    result = _resolve_for_matching(client)

    assert [value.wikidata_id for value in result.match_enrichments] == ["Q105"]
    assert [
        (count.stage, count.omitted_entity_count)
        for count in result.match_enrichment_projection_failure_counts
    ] == [
        ("entity_missing", 1),
        ("labels", 1),
        ("aliases", 1),
        ("igdb_external_identifier_claims", 1),
    ]
    assert (
        sum(
            count.omitted_entity_count
            for count in result.match_enrichment_projection_failure_counts
        )
        == 4
    )
    diagnostics = json.dumps(
        [
            {
                "stage": count.stage,
                "omitted_entity_count": count.omitted_entity_count,
            }
            for count in result.match_enrichment_projection_failure_counts
        ],
        sort_keys=True,
    )
    warning_text = " ".join(warning.message for warning in result.warnings)
    for private_value in (
        "Q101",
        "Q102",
        "Q103",
        "Q104",
        "PRIVATE_SYNTHETIC_LABEL",
        "PRIVATE_SYNTHETIC_ALIAS",
        "PRIVATE_SYNTHETIC_IDENTIFIER",
        "PRIVATE_SYNTHETIC_TITLE",
        "PRIVATE_SYNTHETIC_DESCRIPTION",
        "https://private.invalid/value",
    ):
        assert private_value not in diagnostics
        assert private_value not in warning_text
    assert [warning.category for warning in result.warnings] == ["identity_partial"]


def test_missing_requested_entity_is_counted_without_discarding_discovery() -> None:
    client = FakeClient(
        _response({"search": [{"id": "Q101", "label": "Synthetic Candidate"}]}),
        _response({"entities": {}}),
    )

    result = _resolve_for_matching(client)

    assert len(result.data.candidates) == 1
    assert result.match_enrichments == ()
    assert result.match_enrichment_projection_failure_counts == (
        WikidataMatchEnrichmentProjectionFailureCount(
            stage="entity_missing",
            omitted_entity_count=1,
        ),
    )


def test_post_projection_failure_uses_only_fixed_post_projection_stage(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail_post_projection(*_args: Any, **_kwargs: Any) -> Any:
        raise RuntimeError("PRIVATE_SYNTHETIC_POST_PROJECTION")

    monkeypatch.setattr(
        wikidata_identity,
        "_match_enrichment_from_profile",
        fail_post_projection,
    )
    client = FakeClient(
        _response({"search": [{"id": "Q101", "label": "Synthetic Candidate"}]}),
        _response({"entities": {"Q101": _match_entity("Q101")}}),
    )

    result = _resolve_for_matching(client)

    assert result.match_enrichments == ()
    assert result.match_enrichment_projection_failure_counts == (
        WikidataMatchEnrichmentProjectionFailureCount(
            stage="match_enrichment_post_projection",
            omitted_entity_count=1,
        ),
    )
    assert "PRIVATE_SYNTHETIC_POST_PROJECTION" not in repr(
        result.match_enrichment_projection_failure_counts
    )


def test_unstaged_projector_error_maps_to_fixed_unclassified_stage(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail_unclassified(*_args: Any, **_kwargs: Any) -> Any:
        raise WikidataGameProfileProjectionError

    monkeypatch.setattr(
        wikidata_identity,
        "project_wikidata_game_profile",
        fail_unclassified,
    )
    client = FakeClient(
        _response({"search": [{"id": "Q101", "label": "Synthetic Candidate"}]}),
        _response({"entities": {"Q101": _match_entity("Q101")}}),
    )

    result = _resolve_for_matching(client)

    assert result.match_enrichment_projection_failure_counts == (
        WikidataMatchEnrichmentProjectionFailureCount(
            stage="exact_qid_projection_unclassified",
            omitted_entity_count=1,
        ),
    )


def test_matching_enrichment_failure_retains_discovery_candidates_safely() -> None:
    class TimeoutEnrichmentClient(FakeClient):
        async def get_match_entities(
            self,
            qids: tuple[str, ...],
            language: str,
            *,
            timeout_seconds: float,
        ) -> WikidataHttpResponse:
            self.calls.append(("match_enrichment", qids, language, timeout_seconds))
            raise WikidataTransportTimeoutError

    client = TimeoutEnrichmentClient(
        _response({"search": [{"id": "Q101", "label": "Synthetic Quest"}]})
    )

    result = _resolve_for_matching(client)

    assert len(result.data.candidates) == 1
    assert result.match_enrichments == ()
    assert [call[0] for call in client.calls] == ["search", "match_enrichment"]
    assert [warning.category for warning in result.warnings] == ["identity_partial"]
    assert "Q101" not in result.warnings[0].message
    assert result.match_enrichment_projection_failure_counts == ()
    assert result.match_enrichment_service_failure == (
        WikidataMatchEnrichmentServiceFailure(
            stage="match_enrichment_transport",
            error_category="identity_timeout",
        )
    )


def test_matching_enrichment_ignores_official_top_level_warnings_privately() -> None:
    client = FakeClient(
        _response({"search": [{"id": "Q101", "label": "Synthetic Quest"}]}),
        _response(
            {
                "entities": {"Q101": _match_entity("Q101")},
                "success": 1,
                "warnings": {
                    "wbgetentities": {
                        "warnings": "PRIVATE_SYNTHETIC_WARNING_VALUE",
                    }
                },
            }
        ),
    )

    result = _resolve_for_matching(client)

    assert len(result.data.candidates) == 1
    assert len(result.match_enrichments) == 1
    assert result.match_enrichment_projection_failure_counts == ()
    assert result.match_enrichment_service_failure is None
    assert result.warnings == ()
    assert "PRIVATE_SYNTHETIC_WARNING_VALUE" not in repr(result)


@pytest.mark.parametrize(
    (
        "match_enrichment",
        "expected_stage",
        "expected_category",
        "expected_reason",
    ),
    [
        (
            _response({}, 429),
            "match_enrichment_response",
            "identity_rate_limited",
            None,
        ),
        (
            _response({}, content_type="text/html"),
            "match_enrichment_response",
            "identity_response_invalid",
            None,
        ),
        (
            _response([]),
            "match_enrichment_response",
            "identity_response_invalid",
            None,
        ),
        (
            _response(
                {
                    "entities": {"Q101": _match_entity("Q101")},
                    "warnings": {
                        "wbgetentities": {
                            "warnings": "PRIVATE_SYNTHETIC_WARNING_VALUE",
                        }
                    },
                    "PRIVATE_SYNTHETIC_TOP_LEVEL": "PRIVATE_SYNTHETIC_ENVELOPE",
                }
            ),
            "match_enrichment_envelope",
            "identity_response_invalid",
            "unexpected_top_level_member",
        ),
        (
            _response({"success": 1}),
            "match_enrichment_envelope",
            "identity_response_invalid",
            "entities_missing",
        ),
        (
            _response({"entities": ["PRIVATE_SYNTHETIC_ENTITY_LIST"]}),
            "match_enrichment_envelope",
            "identity_response_invalid",
            "entities_wrong_type",
        ),
        (
            _response(
                {"entities": {"Q999": {"PRIVATE_SYNTHETIC_ENTITY": "PRIVATE_VALUE"}}}
            ),
            "match_enrichment_envelope",
            "identity_response_invalid",
            "unrequested_entity_member",
        ),
    ],
)
def test_matching_enrichment_service_failures_are_fixed_and_private(
    match_enrichment: WikidataHttpResponse,
    expected_stage: str,
    expected_category: str,
    expected_reason: str | None,
) -> None:
    client = FakeClient(
        _response({"search": [{"id": "Q101", "label": "PRIVATE_SYNTHETIC_TITLE"}]}),
        match_enrichment,
    )

    result = _resolve_for_matching(client)

    assert len(result.data.candidates) == 1
    assert result.match_enrichments == ()
    assert result.match_enrichment_projection_failure_counts == ()
    assert result.match_enrichment_service_failure is not None
    assert result.match_enrichment_service_failure.stage == expected_stage
    assert result.match_enrichment_service_failure.error_category == expected_category
    assert result.match_enrichment_service_failure.envelope_reason == expected_reason
    safe_diagnostic = repr(result.match_enrichment_service_failure)
    assert "PRIVATE_SYNTHETIC_TITLE" not in safe_diagnostic
    assert "PRIVATE_SYNTHETIC_ENVELOPE" not in safe_diagnostic
    assert "PRIVATE_SYNTHETIC_WARNING_VALUE" not in safe_diagnostic
    assert "PRIVATE_SYNTHETIC_TOP_LEVEL" not in safe_diagnostic
    assert "PRIVATE_SYNTHETIC_ENTITY_LIST" not in safe_diagnostic
    assert "PRIVATE_SYNTHETIC_ENTITY" not in safe_diagnostic
    assert "PRIVATE_VALUE" not in safe_diagnostic
    assert "Q999" not in safe_diagnostic
    assert [warning.category for warning in result.warnings] == ["identity_partial"]


def test_matching_enrichment_deadline_is_fixed_and_retains_discovery() -> None:
    times = iter((0.0, 0.0, 15.0))
    client = FakeClient(
        _response({"search": [{"id": "Q101", "label": "PRIVATE_SYNTHETIC_TITLE"}]}),
        _response({"entities": {"Q101": _match_entity("Q101")}}),
    )
    request = WikidataIdentityResolveRequest(
        game_name="Synthetic Quest",
        language="en",
    )

    result = asyncio.run(
        WikidataIdentityService(client, clock=lambda: next(times)).resolve_for_matching(
            request
        )
    )

    assert len(result.data.candidates) == 1
    assert [call[0] for call in client.calls] == ["search"]
    assert result.match_enrichment_service_failure == (
        WikidataMatchEnrichmentServiceFailure(
            stage="match_enrichment_deadline",
            error_category="identity_timeout",
        )
    )


def test_unexpected_matching_enrichment_failure_uses_fixed_unclassified_stage(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail_private(*_args: Any, **_kwargs: Any) -> Any:
        raise RuntimeError("PRIVATE_SYNTHETIC_MATCH_SERVICE_FAILURE")

    monkeypatch.setattr(
        wikidata_identity,
        "_match_enrichment_projections",
        fail_private,
    )
    client = FakeClient(
        _response({"search": [{"id": "Q101", "label": "PRIVATE_SYNTHETIC_TITLE"}]}),
        _response({"entities": {"Q101": _match_entity("Q101")}}),
    )

    result = _resolve_for_matching(client)

    assert len(result.data.candidates) == 1
    assert result.match_enrichments == ()
    assert result.match_enrichment_projection_failure_counts == ()
    assert result.match_enrichment_service_failure == (
        WikidataMatchEnrichmentServiceFailure(
            stage="match_enrichment_unclassified",
            error_category="identity_response_invalid",
        )
    )
    assert "PRIVATE_SYNTHETIC_MATCH_SERVICE_FAILURE" not in repr(
        result.match_enrichment_service_failure
    )
    assert [warning.category for warning in result.warnings] == ["identity_partial"]


def test_search_only_client_remains_compatible_and_matching_degrades_safely() -> None:
    class SearchOnlyClient:
        def __init__(self) -> None:
            self.calls = 0

        async def search_entities(
            self, game_name: str, language: str, *, timeout_seconds: float
        ) -> WikidataHttpResponse:
            self.calls += 1
            return _response({"search": [{"id": "Q101", "label": "Synthetic Quest"}]})

    client = SearchOnlyClient()
    request = WikidataIdentityResolveRequest(
        game_name="Synthetic Quest",
        language="en",
    )

    result = asyncio.run(WikidataIdentityService(client).resolve_for_matching(request))

    assert client.calls == 1
    assert len(result.data.candidates) == 1
    assert result.match_enrichments == ()
    assert [warning.category for warning in result.warnings] == ["identity_partial"]
    assert result.match_enrichment_projection_failure_counts == ()
    assert result.match_enrichment_service_failure == (
        WikidataMatchEnrichmentServiceFailure(
            stage="match_enrichment_capability",
            error_category=None,
        )
    )


def test_duplicate_qids_keep_first_ordinal_and_candidate_id_is_deterministic() -> None:
    client = FakeClient(
        _response(
            {
                "search": [
                    {"id": "Q10", "label": "First title", "description": "First"},
                    {"id": "Q10", "label": "Later title", "description": "Later"},
                    {"id": "Q11", "label": "Second QID", "description": None},
                ]
            }
        )
    )

    first = _resolve(client)
    second = _resolve(FakeClient(client.search))

    assert [candidate.wikidata_id for candidate in first.data.candidates] == [
        "Q10",
        "Q11",
    ]
    assert first.data.candidates[0].display_title == "First title"
    assert (
        first.data.candidates[0].candidate_id == second.data.candidates[0].candidate_id
    )
    assert first.warnings == ()


def test_malformed_rows_and_description_are_omitted_with_count_only_warning() -> None:
    client = FakeClient(
        _response(
            {
                "search": [
                    {"id": "Q20", "label": "Private Valid Q20", "description": 3},
                    {"id": "bad", "label": "Private Invalid QID"},
                    {"id": "Q30", "label": "Private\nInvalid title"},
                ]
            }
        )
    )

    result = _resolve(client)

    assert [candidate.wikidata_id for candidate in result.data.candidates] == ["Q20"]
    assert result.data.candidates[0].description is None
    assert [warning.category for warning in result.warnings] == ["identity_partial"]
    warning_text = " ".join(warning.message for warning in result.warnings)
    assert "3" in warning_text
    assert "Q20" not in warning_text
    assert "Q30" not in warning_text
    assert "Private" not in warning_text
    assert [call[0] for call in client.calls] == ["search"]


def test_more_than_five_search_rows_fail_closed_after_one_call() -> None:
    client = FakeClient(
        _response(
            {
                "search": [
                    {"id": f"Q{index}", "label": f"Candidate {index}"}
                    for index in range(1, 7)
                ]
            }
        )
    )

    with pytest.raises(WikidataIdentityServiceError) as captured:
        _resolve(client)

    assert captured.value.category == "identity_response_invalid"
    assert captured.value.status_code == 502
    assert captured.value.failure_stage == "search_projection"
    assert [call[0] for call in client.calls] == ["search"]


def test_empty_search_stops_after_one_call() -> None:
    client = FakeClient(_response({"search": []}))

    result = _resolve(client)

    assert result.data.candidates == ()
    assert [warning.category for warning in result.warnings] == ["identity_no_matches"]
    assert [call[0] for call in client.calls] == ["search"]


@pytest.mark.parametrize(
    ("response", "category", "status_code", "failure_stage"),
    [
        (_response({}, 429), "identity_rate_limited", 429, "search_response"),
        (
            _response({}, 503, retry_after_present=True),
            "identity_rate_limited",
            429,
            "search_response",
        ),
        (_response({}, 500), "identity_upstream", 503, "search_response"),
        (
            _response({}, content_type="text/html"),
            "identity_response_invalid",
            502,
            "search_response",
        ),
        (
            _response({"error": {"code": "maxlag"}}),
            "identity_rate_limited",
            429,
            "search_response",
        ),
    ],
)
def test_safe_error_categories_are_deterministic(
    response: WikidataHttpResponse,
    category: str,
    status_code: int,
    failure_stage: str,
) -> None:
    client = FakeClient(response)

    with pytest.raises(WikidataIdentityServiceError) as captured:
        _resolve(client)

    assert captured.value.category == category
    assert captured.value.status_code == status_code
    assert captured.value.failure_stage == failure_stage
    assert [call[0] for call in client.calls] == ["search"]


def test_transport_timeout_is_safe_and_never_retried() -> None:
    class TimeoutClient(FakeClient):
        async def search_entities(
            self, game_name: str, language: str, *, timeout_seconds: float
        ) -> WikidataHttpResponse:
            self.calls.append(("search", game_name, language, timeout_seconds))
            raise WikidataTransportTimeoutError

    client = TimeoutClient(_response({"search": []}))

    with pytest.raises(WikidataIdentityServiceError) as captured:
        _resolve(client)

    assert captured.value.category == "identity_timeout"
    assert captured.value.failure_stage == "search_transport"
    assert len(client.calls) == 1


def test_search_deadline_is_classified_before_transport_invocation() -> None:
    times = iter((0.0, 7.0))
    client = FakeClient(_response({"search": []}))
    request = WikidataIdentityResolveRequest(
        game_name="Synthetic Quest",
        language="en",
    )

    with pytest.raises(WikidataIdentityServiceError) as captured:
        asyncio.run(
            WikidataIdentityService(client, clock=lambda: next(times)).resolve(request)
        )

    assert captured.value.category == "identity_timeout"
    assert captured.value.failure_stage == "search_deadline"
    assert client.calls == []


@pytest.mark.parametrize(
    ("owner", "expected_stage"),
    [
        ("projection", "search_unclassified"),
        ("finalize", "search_finalize"),
    ],
)
def test_unexpected_search_service_failures_are_safely_classified(
    monkeypatch: pytest.MonkeyPatch,
    owner: str,
    expected_stage: str,
) -> None:
    def fail_private(*_args: Any, **_kwargs: Any) -> Any:
        raise RuntimeError("PRIVATE_SYNTHETIC_SEARCH_SERVICE_FAILURE")

    if owner == "projection":
        monkeypatch.setattr(wikidata_identity, "_search_projections", fail_private)
    else:
        monkeypatch.setattr(
            wikidata_identity,
            "WikidataIdentityResolveData",
            fail_private,
        )
    client = FakeClient(_response({"search": []}))

    with pytest.raises(WikidataIdentityServiceError) as captured:
        _resolve(client)

    assert captured.value.category == "identity_response_invalid"
    assert captured.value.failure_stage == expected_stage
    assert "PRIVATE_SYNTHETIC_SEARCH_SERVICE_FAILURE" not in repr(captured.value)
    assert [call[0] for call in client.calls] == ["search"]


def test_one_active_lookup_guard_is_independent_and_released() -> None:
    class BlockingClient(FakeClient):
        def __init__(self) -> None:
            super().__init__(_response({"search": []}))
            self.entered = asyncio.Event()
            self.release = asyncio.Event()

        async def search_entities(
            self, game_name: str, language: str, *, timeout_seconds: float
        ) -> WikidataHttpResponse:
            self.calls.append(("search", game_name, language, timeout_seconds))
            self.entered.set()
            await self.release.wait()
            return self.search

    async def scenario() -> None:
        client = BlockingClient()
        service = WikidataIdentityService(client)
        request = WikidataIdentityResolveRequest(game_name="Synthetic Quest")
        first = asyncio.create_task(service.resolve(request))
        await client.entered.wait()
        with pytest.raises(WikidataIdentityServiceError) as captured:
            await service.resolve(request)
        assert captured.value.category == "identity_busy"
        client.release.set()
        await first
        await service.resolve(request)

    asyncio.run(scenario())


def test_frozen_transport_parameters_cover_search_and_one_match_enrichment() -> None:
    class CapturingClient(HttpxWikidataIdentityClient):
        def __init__(self) -> None:
            self.captured: list[tuple[str, tuple[tuple[str, str], ...], float]] = []

        async def _request(
            self,
            stage: Any,
            params: tuple[tuple[str, str], ...],
            *,
            timeout_seconds: float,
        ) -> WikidataHttpResponse:
            self.captured.append((stage, params, timeout_seconds))
            return _response({})

    async def scenario() -> CapturingClient:
        client = CapturingClient()
        await client.search_entities("Synthetic Quest", "fr", timeout_seconds=5.0)
        await client.get_match_entities(("Q101", "Q102"), "fr", timeout_seconds=8.0)
        return client

    client = asyncio.run(scenario())

    assert client.captured == [
        (
            "search",
            (
                ("action", "wbsearchentities"),
                ("format", "json"),
                ("formatversion", "2"),
                ("search", "Synthetic Quest"),
                ("language", "fr"),
                ("uselang", "fr"),
                ("type", "item"),
                ("limit", "5"),
                ("maxlag", "5"),
            ),
            5.0,
        ),
        (
            "match_enrichment",
            (
                ("action", "wbgetentities"),
                ("format", "json"),
                ("formatversion", "2"),
                ("ids", "Q101|Q102"),
                ("props", "labels|aliases|claims"),
                ("languages", "fr|en|mul"),
                ("languagefallback", "1"),
                ("uselang", "en"),
                ("maxlag", "5"),
            ),
            8.0,
        ),
    ]


def test_match_enrichment_transport_rejects_unbounded_or_invalid_qids_before_io() -> (
    None
):
    async def scenario() -> None:
        client = HttpxWikidataIdentityClient()
        for qids in (
            (),
            ("Q1", "Q2", "Q3", "Q4", "Q5", "Q6"),
            ("Q1", "Q1"),
            ("bad",),
        ):
            with pytest.raises(WikidataTransportResponseInvalidError):
                await client.get_match_entities(qids, "en", timeout_seconds=8.0)

    asyncio.run(scenario())
