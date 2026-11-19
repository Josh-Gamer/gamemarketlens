from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Any

import httpx
import pytest

import game_market_intel.sources.wikidata_game_profile as wikidata_source
from game_market_intel.sources.wikidata_game_profile import (
    WIKIDATA_GAME_PROFILE_CONTENT_BYTES,
    WIKIDATA_GAME_PROFILE_OVERALL_TIMEOUT_SECONDS,
    WIKIDATA_GAME_PROFILE_RESPONSE_BYTES,
    WIKIDATA_LINKED_LABEL_QID_CAP,
    WIKIDATA_LINKED_LABEL_RESPONSE_BYTES,
    HttpxWikidataGameProfileClient,
    WikidataGameProfileHttpResponse,
    WikidataGameProfileProjectionError,
    WikidataGameProfileProjectionStage,
    WikidataGameProfileSourceError,
    WikidataGameProfileSourceService,
    WikidataGameProfileTransportResponseInvalidError,
    WikidataGameProfileTransportTimeoutError,
    WikidataProjectionLimitationEvent,
    collect_wikidata_linked_item_qids,
    project_wikidata_game_profile,
    project_wikidata_linked_item_labels,
)

_NOW = datetime(2026, 8, 11, 0, 0, tzinfo=UTC)


def _item(qid: str) -> dict[str, object]:
    return {
        "type": "wikibase-entityid",
        "value": {
            "entity-type": "item",
            "numeric-id": int(qid[1:]),
            "id": qid,
        },
    }


def _statement(
    property_id: str,
    datatype: str,
    datavalue: object | None,
    *,
    rank: str = "normal",
    snaktype: str = "value",
    qualified: bool = False,
    qualifiers: dict[str, list[dict[str, object]]] | None = None,
) -> dict[str, object]:
    mainsnak: dict[str, object] = {
        "snaktype": snaktype,
        "property": property_id,
        "datatype": datatype,
    }
    if datavalue is not None:
        mainsnak["datavalue"] = datavalue
    statement: dict[str, object] = {
        "type": "statement",
        "rank": rank,
        "mainsnak": mainsnak,
    }
    if qualified:
        statement["qualifiers"] = {"P585": []}
        statement["qualifiers-order"] = ["P585"]
        statement["references"] = [{"snaks": {}, "snaks-order": []}]
    elif qualifiers is not None:
        statement["qualifiers"] = qualifiers
        statement["qualifiers-order"] = list(qualifiers)
    return statement


def _qualifier(
    property_id: str,
    datatype: str,
    datavalue: object | None,
    *,
    snaktype: str = "value",
) -> dict[str, object]:
    qualifier: dict[str, object] = {
        "snaktype": snaktype,
        "property": property_id,
        "datatype": datatype,
    }
    if datavalue is not None:
        qualifier["datavalue"] = datavalue
    return qualifier


def _entity() -> dict[str, object]:
    return {
        "entities": {
            "Q42": {
                "pageid": 42,
                "ns": 0,
                "title": "Q42",
                "lastrevid": 7,
                "modified": "2026-08-11T00:00:00Z",
                "type": "item",
                "id": "Q42",
                "labels": {
                    "zh": {"language": "zh", "value": "合成任务"},
                    "en": {"language": "en", "value": "Synthetic Quest"},
                },
                "descriptions": {
                    "zh": {"language": "zh", "value": "一款合成冒险游戏"},
                    "en": {"language": "en", "value": "synthetic adventure game"},
                },
                "aliases": {
                    "zh": [{"language": "zh", "value": "合成冒险"}],
                    "en": [{"language": "en", "value": "Synthetic Adventure"}],
                },
                "claims": {
                    "P31": [
                        _statement("P31", "wikibase-item", _item("Q7889")),
                        _statement(
                            "P31", "wikibase-item", _item("Q999"), rank="preferred"
                        ),
                        _statement(
                            "P31", "wikibase-item", _item("Q1"), rank="deprecated"
                        ),
                    ],
                    "P577": [
                        _statement(
                            "P577",
                            "time",
                            {
                                "type": "time",
                                "value": {
                                    "time": "+2024-03-00T00:00:00Z",
                                    "timezone": 0,
                                    "before": 0,
                                    "after": 0,
                                    "precision": 10,
                                    "calendarmodel": "http://www.wikidata.org/entity/Q1985727",
                                },
                            },
                            qualified=True,
                        )
                    ],
                    "P178": [_statement("P178", "wikibase-item", _item("Q100"))],
                    "P123": [_statement("P123", "wikibase-item", _item("Q101"))],
                    "P400": [_statement("P400", "wikibase-item", _item("Q102"))],
                    "P136": [_statement("P136", "wikibase-item", _item("Q103"))],
                    "P179": [_statement("P179", "wikibase-item", _item("Q104"))],
                    "P404": [_statement("P404", "wikibase-item", _item("Q105"))],
                    "P856": [
                        _statement(
                            "P856",
                            "url",
                            {"type": "string", "value": "https://example.test/game"},
                        )
                    ],
                    "P1476": [
                        _statement(
                            "P1476",
                            "monolingualtext",
                            {
                                "type": "monolingualtext",
                                "value": {"text": "Synthetic Quest", "language": "en"},
                            },
                        )
                    ],
                    "P1733": [
                        _statement(
                            "P1733", "external-id", {"type": "string", "value": "123"}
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
                                        {"type": "string", "value": "1942"},
                                    )
                                ]
                            },
                        )
                    ],
                    "P999": {"ignored": "without validation"},
                },
            }
        }
    }


def _response(payload: object, status: int = 200) -> WikidataGameProfileHttpResponse:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    return WikidataGameProfileHttpResponse(
        status,
        "application/json; charset=utf-8",
        str(len(body)),
        False,
        body,
    )


def _label_payload(
    rows: tuple[tuple[str, dict[str, object]], ...],
) -> dict[str, object]:
    return {
        "entities": {
            qid: {"id": qid, "type": "item", "labels": labels} for qid, labels in rows
        }
    }


def _english_label(value: str) -> dict[str, object]:
    return {"en": {"language": "en", "value": value}}


def test_projection_preserves_exact_qid_rank_precision_and_safe_bounds() -> None:
    profile = project_wikidata_game_profile(_entity(), "Q42", "zh", retrieved_at=_NOW)

    projection = profile.structured_projection
    assert profile.title == "合成任务"
    assert profile.title_candidates == (
        "合成任务",
        "合成冒险",
        "Synthetic Adventure",
        "Synthetic Quest",
    )
    assert tuple(value.qid for value in projection.instance_of) == ("Q999",)
    assert projection.publication_dates[0].display == "2024-03"
    assert projection.publication_dates[0].source_time == "+2024-03-00T00:00:00Z"
    assert projection.developers[0].canonical_dict() == {
        "entity_url": "https://www.wikidata.org/wiki/Q100",
        "label": None,
        "label_language": None,
        "qid": "Q100",
    }
    assert projection.official_websites == ("https://example.test/game",)
    assert projection.steam_application_ids == ("123",)
    assert projection.igdb_game_ids == ("1942",)
    codes = [event.code for event in profile.limitation_events]
    assert codes == [
        "deprecated_rank_omitted",
        "normal_rank_omitted",
        "qualifiers_references_not_interpreted",
    ]
    assert (
        len(profile.content_text.encode("utf-8")) <= WIKIDATA_GAME_PROFILE_CONTENT_BYTES
    )
    assert "ignored" not in profile.content_text
    assert '"references":' not in profile.content_text


def test_projection_accepts_valid_wikibase_source_language_fallback_metadata() -> None:
    payload = _entity()
    entity = payload["entities"]["Q42"]  # type: ignore[index]
    labels = entity["labels"]
    labels.pop("zh")
    labels["zh-Hans"] = {
        "language": "zh-hans",
        "value": "合成任务",
        "for-language": "zh-Hans",
        "source-language": "zh",
    }
    descriptions = entity["descriptions"]
    descriptions.pop("zh")
    descriptions["zh-Hans"] = {
        "language": "zh-hans",
        "value": "一款合成冒险游戏",
        "source-language": "zh",
    }

    profile = project_wikidata_game_profile(
        payload, "Q42", "zh-Hans", retrieved_at=_NOW
    )

    projection = profile.structured_projection
    assert profile.title == "合成任务"
    assert profile.title_language == "zh-hans"
    assert projection.description == "一款合成冒险游戏"
    assert projection.description_language == "zh-hans"
    assert projection.publication_dates[0].display == "2024-03"
    assert projection.igdb_game_ids == ("1942",)
    assert "source-language" not in profile.content_text
    assert "for-language" not in profile.content_text


def test_projection_reads_numeric_igdb_id_only_from_p9043_qualifier() -> None:
    payload = _entity()
    profile = project_wikidata_game_profile(payload, "Q42", "en", retrieved_at=_NOW)

    assert profile.structured_projection.igdb_game_ids == ("1942",)
    assert "synthetic-quest" not in profile.content_text
    assert "P9043" not in profile.content_text


def test_projection_does_not_treat_unqualified_p5794_slug_as_numeric_igdb_id() -> None:
    payload = _entity()
    statement = payload["entities"]["Q42"]["claims"]["P5794"][0]  # type: ignore[index]
    statement.pop("qualifiers")
    statement.pop("qualifiers-order")

    profile = project_wikidata_game_profile(payload, "Q42", "en", retrieved_at=_NOW)

    assert profile.structured_projection.igdb_game_ids == ()


@pytest.mark.parametrize(
    "mutate",
    [
        lambda snak: snak.__setitem__("datatype", "string"),
        lambda snak: snak.__setitem__("property", "P5794"),
        lambda snak: snak["datavalue"].__setitem__("type", "unknown"),
        lambda snak: snak["datavalue"].__setitem__("value", "0"),
        lambda snak: snak.__setitem__("unexpected", "PRIVATE_SYNTHETIC_VALUE"),
    ],
)
def test_projection_rejects_malformed_p9043_qualifier_at_fixed_stage(
    mutate: Any,
) -> None:
    payload = _entity()
    snak = payload["entities"]["Q42"]["claims"]["P5794"][0]["qualifiers"][  # type: ignore[index]
        "P9043"
    ][0]
    mutate(snak)

    with pytest.raises(WikidataGameProfileProjectionError) as exc_info:
        project_wikidata_game_profile(payload, "Q42", "en", retrieved_at=_NOW)

    assert exc_info.value.stage == "igdb_external_identifier_claims"
    assert "PRIVATE_SYNTHETIC_VALUE" not in str(exc_info.value)


def test_projection_bounds_and_deduplicates_p9043_qualifier_values() -> None:
    payload = _entity()
    qualifiers = payload["entities"]["Q42"]["claims"]["P5794"][0][  # type: ignore[index]
        "qualifiers"
    ]["P9043"]
    qualifiers.extend(
        [
            _qualifier(
                "P9043",
                "external-id",
                {"type": "string", "value": str(value)},
            )
            for value in (1942, *range(2000, 2015))
        ]
    )

    profile = project_wikidata_game_profile(payload, "Q42", "en", retrieved_at=_NOW)

    assert profile.structured_projection.igdb_game_ids == (
        "1942",
        *(str(value) for value in range(2000, 2011)),
    )
    assert any(
        event.code == "property_projected_bound" and event.property_id == "P9043"
        for event in profile.limitation_events
    )


def test_projection_omits_non_value_p9043_qualifiers_with_typed_limits() -> None:
    payload = _entity()
    qualifiers = payload["entities"]["Q42"]["claims"]["P5794"][0][  # type: ignore[index]
        "qualifiers"
    ]
    qualifiers["P9043"] = [
        _qualifier("P9043", "external-id", None, snaktype="somevalue"),
        _qualifier("P9043", "external-id", None, snaktype="novalue"),
    ]

    profile = project_wikidata_game_profile(payload, "Q42", "en", retrieved_at=_NOW)

    assert profile.structured_projection.igdb_game_ids == ()
    assert [
        event.code
        for event in profile.limitation_events
        if event.property_id == "P9043"
    ] == ["somevalue_omitted", "novalue_omitted"]


def test_projection_validates_p9043_before_deprecated_rank_omission() -> None:
    payload = _entity()
    statement = payload["entities"]["Q42"]["claims"]["P5794"][0]  # type: ignore[index]
    statement["rank"] = "deprecated"
    statement["qualifiers"]["P9043"][0]["datatype"] = "string"

    with pytest.raises(WikidataGameProfileProjectionError) as exc_info:
        project_wikidata_game_profile(payload, "Q42", "en", retrieved_at=_NOW)

    assert exc_info.value.stage == "igdb_external_identifier_claims"


def test_projection_accepts_exactly_bound_mul_default_label_fallback() -> None:
    payload = _entity()
    entity = payload["entities"]["Q42"]  # type: ignore[index]
    entity["labels"] = {
        "en": {
            "language": "mul",
            "value": "Synthetic Quest",
            "for-language": "en",
        }
    }

    profile = project_wikidata_game_profile(
        payload, "Q42", "zh-Hans", retrieved_at=_NOW
    )

    assert profile.title == "Synthetic Quest"
    assert profile.title_language == "mul"
    assert profile.structured_projection.publication_dates[0].display == "2024-03"
    assert profile.structured_projection.igdb_game_ids == ("1942",)
    assert "for-language" not in profile.content_text


@pytest.mark.parametrize(
    "label",
    [
        {"language": "mul", "value": "Synthetic Quest"},
        {
            "language": "mul",
            "value": "Synthetic Quest",
            "for-language": "zh-Hans",
        },
        {
            "language": "fr",
            "value": "Synthetic Quest",
            "for-language": "en",
        },
    ],
)
def test_projection_rejects_unbound_mismatched_or_arbitrary_label_fallback(
    label: dict[str, str],
) -> None:
    payload = _entity()
    payload["entities"]["Q42"]["labels"] = {"en": label}  # type: ignore[index]

    _assert_projection_failure_stage(payload, "labels", language="zh-Hans")


def test_projection_does_not_extend_mul_fallback_to_descriptions() -> None:
    payload = _entity()
    payload["entities"]["Q42"]["descriptions"]["en"] = {  # type: ignore[index]
        "language": "mul",
        "value": "Synthetic adventure game",
        "for-language": "en",
    }

    _assert_projection_failure_stage(payload, "descriptions")


def _assert_projection_failure_stage(
    payload: Any,
    expected_stage: WikidataGameProfileProjectionStage,
    *,
    language: str = "en",
) -> None:
    with pytest.raises(WikidataGameProfileProjectionError) as captured:
        project_wikidata_game_profile(payload, "Q42", language, retrieved_at=_NOW)

    assert captured.value.stage == expected_stage
    error_text = str(captured.value)
    assert error_text == ""
    for private_value in (
        "Q42",
        "Synthetic Quest",
        "PRIVATE_SYNTHETIC_STAGE_VALUE",
        "https://private.invalid/value",
    ):
        assert private_value not in error_text


@pytest.mark.parametrize(
    ("mutate", "expected_stage"),
    [
        (
            lambda payload: payload.update(
                {"PRIVATE_SYNTHETIC_STAGE_VALUE": "entity envelope drift"}
            ),
            "entity_envelope",
        ),
        (
            lambda payload: payload["entities"]["Q42"]["labels"]["en"].update(
                {"source": "PRIVATE_SYNTHETIC_STAGE_VALUE"}
            ),
            "labels",
        ),
        (
            lambda payload: payload["entities"]["Q42"]["descriptions"]["en"].update(
                {"source": "PRIVATE_SYNTHETIC_STAGE_VALUE"}
            ),
            "descriptions",
        ),
        (
            lambda payload: payload["entities"]["Q42"]["aliases"]["en"][0].update(
                {"source-language": "en"}
            ),
            "aliases",
        ),
        (
            lambda payload: payload["entities"]["Q42"]["claims"].update(
                {"PRIVATE_SYNTHETIC_STAGE_VALUE": []}
            ),
            "claims_envelope",
        ),
    ],
)
def test_projection_attributes_envelope_and_term_drift_to_fixed_stage(
    mutate: Any,
    expected_stage: WikidataGameProfileProjectionStage,
) -> None:
    payload = _entity()
    mutate(payload)

    _assert_projection_failure_stage(payload, expected_stage)


@pytest.mark.parametrize(
    ("property_id", "expected_stage"),
    [
        ("P31", "instance_of_claims"),
        ("P577", "publication_date_claims"),
        ("P178", "developer_claims"),
        ("P123", "publisher_claims"),
        ("P400", "platform_claims"),
        ("P136", "genre_claims"),
        ("P179", "series_claims"),
        ("P404", "game_mode_claims"),
        ("P856", "official_website_claims"),
        ("P1476", "monolingual_title_claims"),
        ("P1733", "steam_external_identifier_claims"),
        ("P5794", "igdb_external_identifier_claims"),
    ],
)
def test_projection_attributes_every_allowlisted_property_drift_to_fixed_stage(
    property_id: str,
    expected_stage: WikidataGameProfileProjectionStage,
) -> None:
    payload = _entity()
    claims = payload["entities"]["Q42"]["claims"]  # type: ignore[index]
    claims[property_id][0]["mainsnak"]["datatype"] = "PRIVATE_SYNTHETIC_STAGE_VALUE"

    _assert_projection_failure_stage(payload, expected_stage)


def test_projection_attributes_existing_content_bound_to_fixed_stage(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(wikidata_source, "WIKIDATA_GAME_PROFILE_CONTENT_BYTES", 1)

    _assert_projection_failure_stage(_entity(), "content_bound")


def test_projection_attributes_final_assembly_failure_to_fixed_stage(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail_projection(**_kwargs: Any) -> Any:
        raise RuntimeError("PRIVATE_SYNTHETIC_STAGE_VALUE")

    monkeypatch.setattr(
        wikidata_source, "WikidataGameProfileProjectionV1", fail_projection
    )

    _assert_projection_failure_stage(_entity(), "projection_finalize")


def test_projection_classifies_unstaged_internal_projection_error_without_detail(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail_unstaged(*_args: Any, **_kwargs: Any) -> Any:
        raise WikidataGameProfileProjectionError

    monkeypatch.setattr(
        wikidata_source, "_project_wikidata_game_profile", fail_unstaged
    )

    _assert_projection_failure_stage(_entity(), "exact_qid_projection_unclassified")


def test_aliases_keep_only_language_value_shape_and_stable_bounded_order() -> None:
    payload = _entity()
    entity = payload["entities"]["Q42"]  # type: ignore[index]
    entity["aliases"] = {
        "en": [
            {"language": "en", "value": "Synthetic Alias A"},
            {"language": "en", "value": "Synthetic Alias B"},
            {"language": "en", "value": "Synthetic Alias A"},
        ]
    }

    profile = project_wikidata_game_profile(
        payload,
        "Q42",
        "en",
        retrieved_at=_NOW,
    )

    assert profile.structured_projection.aliases == (
        "Synthetic Alias A",
        "Synthetic Alias B",
    )
    assert profile.limitation_events == (
        WikidataProjectionLimitationEvent(
            "deprecated_rank_omitted",
            "A deprecated statement was omitted.",
            "P31",
        ),
        WikidataProjectionLimitationEvent(
            "normal_rank_omitted",
            "Normal-rank statements were omitted because preferred-rank "
            "statements exist.",
            "P31",
        ),
        WikidataProjectionLimitationEvent(
            "qualifiers_references_not_interpreted",
            "Received qualifiers or references were validated structurally but "
            "not interpreted or retained.",
            "P577",
        ),
    )


def test_aliases_disclose_projected_cap_and_fail_closed_above_receive_cap() -> None:
    payload = _entity()
    entity = payload["entities"]["Q42"]  # type: ignore[index]
    entity["aliases"] = {
        "en": [
            {"language": "en", "value": f"Synthetic Alias {index:02d}"}
            for index in range(13)
        ]
    }

    profile = project_wikidata_game_profile(
        payload,
        "Q42",
        "en",
        retrieved_at=_NOW,
    )
    assert profile.structured_projection.aliases == tuple(
        f"Synthetic Alias {index:02d}" for index in range(12)
    )
    assert any(
        event.code == "aliases_projected_bound"
        and event.detail == "Projected 12 of 13 received aliases."
        for event in profile.limitation_events
    )

    entity["aliases"] = {
        "en": [
            {"language": "en", "value": f"Synthetic Alias {index:02d}"}
            for index in range(65)
        ]
    }
    _assert_projection_failure_stage(payload, "aliases")


@pytest.mark.parametrize(
    "aliases",
    [
        {"en": [{"language": "en", "value": "Alias", "source-language": "en"}]},
        {"en": [{"language": "en", "value": "Alias", "for-language": "en"}]},
        {"en": [{"language": "en", "value": "Alias", "source": "en"}]},
        {"en": [{"value": "Alias"}]},
        {"en": [{"language": "en"}]},
        {"en": [{"language": "invalid language", "value": "Alias"}]},
        {"en": [{"language": "en", "value": "<b>unsafe</b>"}]},
        [],
        {"en": {}},
    ],
)
def test_aliases_hostile_compatibility_shapes_fail_at_aliases_stage(
    aliases: Any,
) -> None:
    payload = _entity()
    payload["entities"]["Q42"]["aliases"] = aliases  # type: ignore[index]

    _assert_projection_failure_stage(payload, "aliases")


def test_projection_caps_each_allowlisted_property_and_discloses_excess() -> None:
    payload = _entity()
    claims = payload["entities"]["Q42"]["claims"]  # type: ignore[index]
    claims["P400"] = [
        _statement("P400", "wikibase-item", _item(f"Q{1000 + index}"))
        for index in range(13)
    ]
    profile = project_wikidata_game_profile(payload, "Q42", "en", retrieved_at=_NOW)
    assert len(profile.structured_projection.platforms) == 12
    assert any(
        event.code == "property_projected_bound" and event.property_id == "P400"
        for event in profile.limitation_events
    )

    claims["P400"] = [
        _statement("P400", "wikibase-item", _item(f"Q{2000 + index}"))
        for index in range(65)
    ]
    with pytest.raises(WikidataGameProfileProjectionError):
        project_wikidata_game_profile(payload, "Q42", "en", retrieved_at=_NOW)


@pytest.mark.parametrize(
    "mutate",
    [
        lambda entity: entity["entities"].update(
            {"Q43": entity["entities"].pop("Q42")}
        ),
        lambda entity: entity["entities"]["Q42"].update({"type": "property"}),
        lambda entity: entity["entities"]["Q42"].update({"missing": ""}),
        lambda entity: entity["entities"]["Q42"].update({"redirects": {"from": "Q42"}}),
        lambda entity: entity["entities"]["Q42"]["labels"]["en"].update(
            {"value": "<b>unsafe</b>"}
        ),
        lambda entity: entity["entities"]["Q42"]["labels"]["en"].update(
            {"source-language": "invalid language"}
        ),
        lambda entity: entity["entities"]["Q42"]["labels"]["en"].update(
            {"source": "en"}
        ),
        lambda entity: entity["entities"]["Q42"]["claims"]["P856"][0]["mainsnak"][
            "datavalue"
        ].update({"value": "https://user:pass@example.test"}),
        lambda entity: entity["entities"]["Q42"]["claims"]["P178"][0][
            "mainsnak"
        ].update({"datatype": "string"}),
    ],
)
def test_projection_fails_closed_for_identity_term_url_and_datatype_drift(
    mutate: Any,
) -> None:
    payload = _entity()
    mutate(payload)
    with pytest.raises(WikidataGameProfileProjectionError):
        project_wikidata_game_profile(payload, "Q42", "en", retrieved_at=_NOW)


class _SingleResponseClient:
    def __init__(
        self,
        response: WikidataGameProfileHttpResponse,
        *,
        label_response: WikidataGameProfileHttpResponse | Exception | None = None,
    ) -> None:
        self.response = response
        self.label_response = label_response or _response({"entities": {}})
        self.calls: list[tuple[str, str, float]] = []
        self.label_calls: list[tuple[tuple[str, ...], str, float]] = []

    async def get_entity(
        self, qid: str, language: str, *, timeout_seconds: float
    ) -> WikidataGameProfileHttpResponse:
        self.calls.append((qid, language, timeout_seconds))
        return self.response

    async def get_linked_item_labels(
        self,
        qids: tuple[str, ...],
        language: str,
        *,
        timeout_seconds: float,
    ) -> WikidataGameProfileHttpResponse:
        self.label_calls.append((qids, language, timeout_seconds))
        if isinstance(self.label_response, Exception):
            raise self.label_response
        return self.label_response


def test_service_uses_one_request_and_maps_rate_limit_without_retry() -> None:
    success = _SingleResponseClient(_response(_entity()))
    profile = asyncio.run(
        WikidataGameProfileSourceService(success, clock=lambda: _NOW).acquire(
            "Q42", "en"
        )
    )
    assert profile.qid == "Q42"
    assert success.calls == [("Q42", "en", 8.0)]
    assert success.label_calls == [
        (("Q999", "Q100", "Q101", "Q102", "Q103", "Q104", "Q105"), "en", 5.0)
    ]

    lagging = _SingleResponseClient(
        WikidataGameProfileHttpResponse(
            200, "application/json", None, False, b'{"error":{"code":"maxlag"}}'
        )
    )
    with pytest.raises(WikidataGameProfileSourceError) as error:
        asyncio.run(WikidataGameProfileSourceService(lagging).acquire("Q42", "en"))
    assert error.value.category == "source_upstream"
    assert error.value.status_code == 503
    assert "replica" in error.value.message
    assert len(lagging.calls) == 1
    assert lagging.label_calls == []


def test_transport_uses_exact_ordered_get_and_isolated_client(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, Any] = {}

    class FakeResponse:
        status_code = 200
        headers = {"Content-Type": "application/json", "Content-Length": "2"}

        async def aiter_bytes(self) -> AsyncIterator[bytes]:
            yield b"{}"

    class FakeStream:
        async def __aenter__(self) -> FakeResponse:
            return FakeResponse()

        async def __aexit__(self, *args: object) -> None:
            return None

    class FakeClient:
        def __init__(self, **kwargs: Any) -> None:
            captured["client"] = kwargs

        async def __aenter__(self) -> FakeClient:
            return self

        async def __aexit__(self, *args: object) -> None:
            return None

        def stream(self, method: str, url: str, **kwargs: Any) -> FakeStream:
            captured["stream"] = (method, url, kwargs)
            return FakeStream()

    monkeypatch.setattr(httpx, "AsyncClient", FakeClient)
    asyncio.run(
        HttpxWikidataGameProfileClient().get_entity("Q42", "zh", timeout_seconds=8.0)
    )
    client = captured["client"]
    assert client["auth"] is None and client["cookies"] == {}
    assert client["follow_redirects"] is False and client["trust_env"] is False
    method, url, kwargs = captured["stream"]
    assert (method, url) == ("GET", "https://www.wikidata.org/w/api.php")
    assert kwargs["params"] == (
        ("action", "wbgetentities"),
        ("format", "json"),
        ("formatversion", "2"),
        ("ids", "Q42"),
        ("props", "labels|descriptions|aliases|claims"),
        ("languages", "zh|en"),
        ("languagefallback", "1"),
        ("uselang", "en"),
        ("maxlag", "5"),
    )
    assert kwargs["headers"] == {
        "Accept": "application/json",
        "Accept-Encoding": "gzip",
        "User-Agent": (
            "GameMarketIntelligenceAgent-WikidataProfile/0.1 "
            "(https://github.com/Josh-Gamer/game-market-intelligence-agent)"
        ),
    }

    asyncio.run(
        HttpxWikidataGameProfileClient().get_linked_item_labels(
            ("Q100", "Q200"), "en", timeout_seconds=5.0
        )
    )
    label_client = captured["client"]
    assert label_client["auth"] is None and label_client["cookies"] == {}
    assert label_client["follow_redirects"] is False
    assert label_client["trust_env"] is False
    method, url, label_kwargs = captured["stream"]
    assert (method, url) == ("GET", "https://www.wikidata.org/w/api.php")
    assert label_kwargs["params"] == (
        ("action", "wbgetentities"),
        ("format", "json"),
        ("formatversion", "2"),
        ("ids", "Q100|Q200"),
        ("props", "labels"),
        ("languages", "en"),
        ("languagefallback", "1"),
        ("uselang", "en"),
        ("maxlag", "5"),
    )


def test_transport_streamed_decompressed_cap_fails_without_retry(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = 0

    class FakeResponse:
        status_code = 200
        headers = {"Content-Type": "application/json"}

        async def aiter_bytes(self) -> AsyncIterator[bytes]:
            yield b"x" * WIKIDATA_GAME_PROFILE_RESPONSE_BYTES
            yield b"x"

    class FakeStream:
        async def __aenter__(self) -> FakeResponse:
            return FakeResponse()

        async def __aexit__(self, *args: object) -> None:
            return None

    class FakeClient:
        def __init__(self, **kwargs: Any) -> None:
            pass

        async def __aenter__(self) -> FakeClient:
            return self

        async def __aexit__(self, *args: object) -> None:
            return None

        def stream(self, *args: Any, **kwargs: Any) -> FakeStream:
            nonlocal calls
            calls += 1
            return FakeStream()

    monkeypatch.setattr(httpx, "AsyncClient", FakeClient)
    with pytest.raises(WikidataGameProfileTransportResponseInvalidError):
        asyncio.run(
            HttpxWikidataGameProfileClient().get_entity(
                "Q42", "en", timeout_seconds=8.0
            )
        )
    assert calls == 1


@pytest.mark.parametrize(
    ("declared_length", "chunks"),
    [
        (str(WIKIDATA_LINKED_LABEL_RESPONSE_BYTES + 1), (b"{}",)),
        (None, (b"x" * WIKIDATA_LINKED_LABEL_RESPONSE_BYTES, b"x")),
    ],
)
def test_label_transport_enforces_declared_and_streamed_caps(
    monkeypatch: pytest.MonkeyPatch,
    declared_length: str | None,
    chunks: tuple[bytes, ...],
) -> None:
    calls = 0

    class FakeResponse:
        status_code = 200
        headers = {
            "Content-Type": "application/json",
            **(
                {"Content-Length": declared_length}
                if declared_length is not None
                else {}
            ),
        }

        async def aiter_bytes(self) -> AsyncIterator[bytes]:
            for chunk in chunks:
                yield chunk

    class FakeStream:
        async def __aenter__(self) -> FakeResponse:
            return FakeResponse()

        async def __aexit__(self, *args: object) -> None:
            return None

    class FakeClient:
        def __init__(self, **kwargs: Any) -> None:
            pass

        async def __aenter__(self) -> FakeClient:
            return self

        async def __aexit__(self, *args: object) -> None:
            return None

        def stream(self, *args: Any, **kwargs: Any) -> FakeStream:
            nonlocal calls
            calls += 1
            return FakeStream()

    monkeypatch.setattr(httpx, "AsyncClient", FakeClient)
    with pytest.raises(WikidataGameProfileTransportResponseInvalidError):
        asyncio.run(
            HttpxWikidataGameProfileClient().get_linked_item_labels(
                ("Q100",), "zh", timeout_seconds=5.0
            )
        )
    assert calls == 1


def test_linked_qid_collection_preserves_family_and_statement_order_with_dedup() -> (
    None
):
    payload = _entity()
    claims = payload["entities"]["Q42"]["claims"]  # type: ignore[index]
    claims["P31"] = [
        _statement("P31", "wikibase-item", _item("Q200")),
        _statement("P31", "wikibase-item", _item("Q201")),
        _statement("P31", "wikibase-item", _item("Q200")),
    ]
    claims["P178"] = [
        _statement("P178", "wikibase-item", _item("Q201")),
        _statement("P178", "wikibase-item", _item("Q202")),
    ]
    claims["P123"] = [_statement("P123", "wikibase-item", _item("Q203"))]
    claims["P400"] = [_statement("P400", "wikibase-item", _item("Q204"))]
    claims["P136"] = [_statement("P136", "wikibase-item", _item("Q205"))]
    claims["P179"] = [_statement("P179", "wikibase-item", _item("Q206"))]
    claims["P404"] = [_statement("P404", "wikibase-item", _item("Q207"))]

    projection = project_wikidata_game_profile(
        payload, "Q42", "en", retrieved_at=_NOW
    ).structured_projection

    assert tuple(value.qid for value in projection.instance_of) == (
        "Q200",
        "Q201",
        "Q200",
    )
    assert collect_wikidata_linked_item_qids(projection) == (
        "Q200",
        "Q201",
        "Q202",
        "Q203",
        "Q204",
        "Q205",
        "Q206",
        "Q207",
    )


def test_zero_linked_items_makes_zero_label_request() -> None:
    payload = _entity()
    claims = payload["entities"]["Q42"]["claims"]  # type: ignore[index]
    for property_id in ("P31", "P178", "P123", "P400", "P136", "P179", "P404"):
        claims.pop(property_id)
    client = _SingleResponseClient(_response(payload))

    profile = asyncio.run(
        WikidataGameProfileSourceService(client, clock=lambda: _NOW).acquire(
            "Q42", "en"
        )
    )

    assert client.label_calls == []
    assert collect_wikidata_linked_item_qids(profile.structured_projection) == ()
    assert not any(
        event.code.startswith("linked_item_labels")
        for event in profile.limitation_events
    )


def test_one_linked_qid_uses_one_labels_only_batch() -> None:
    payload = _entity()
    claims = payload["entities"]["Q42"]["claims"]  # type: ignore[index]
    for property_id in ("P178", "P123", "P400", "P136", "P179", "P404"):
        claims.pop(property_id)
    claims["P31"] = [_statement("P31", "wikibase-item", _item("Q900"))]
    client = _SingleResponseClient(
        _response(payload),
        label_response=_response(
            _label_payload((("Q900", _english_label("One readable item")),))
        ),
    )

    profile = asyncio.run(
        WikidataGameProfileSourceService(client, clock=lambda: _NOW).acquire(
            "Q42", "en"
        )
    )

    assert client.label_calls == [(("Q900",), "en", 5.0)]
    assert profile.structured_projection.instance_of[0].canonical_dict() == {
        "entity_url": "https://www.wikidata.org/wiki/Q900",
        "label": "One readable item",
        "label_language": "en",
        "qid": "Q900",
    }


def test_exactly_32_linked_qids_has_no_request_bound_limitation() -> None:
    payload = _entity()
    claims = payload["entities"]["Q42"]["claims"]  # type: ignore[index]
    next_qid = 3000
    for property_id, count in zip(("P31", "P178", "P123"), (12, 12, 8), strict=True):
        claims[property_id] = [
            _statement(property_id, "wikibase-item", _item(f"Q{next_qid + index}"))
            for index in range(count)
        ]
        next_qid += count
    for property_id in ("P400", "P136", "P179", "P404"):
        claims.pop(property_id)
    qids = tuple(f"Q{3000 + index}" for index in range(32))
    client = _SingleResponseClient(
        _response(payload),
        label_response=_response(
            _label_payload(tuple((qid, _english_label(f"Label {qid}")) for qid in qids))
        ),
    )

    profile = asyncio.run(
        WikidataGameProfileSourceService(client, clock=lambda: _NOW).acquire(
            "Q42", "en"
        )
    )

    assert client.label_calls == [(qids, "en", 5.0)]
    assert not any(
        event.code == "linked_item_labels_request_bound"
        for event in profile.limitation_events
    )


def test_exact_32_and_overflow_request_stable_prefix_without_value_loss() -> None:
    payload = _entity()
    claims = payload["entities"]["Q42"]["claims"]  # type: ignore[index]
    item_properties = ("P31", "P178", "P123")
    next_qid = 1000
    for property_id, count in zip(item_properties, (12, 12, 10), strict=True):
        claims[property_id] = [
            _statement(property_id, "wikibase-item", _item(f"Q{next_qid + index}"))
            for index in range(count)
        ]
        next_qid += count
    for property_id in ("P400", "P136", "P179", "P404"):
        claims.pop(property_id)
    all_qids = tuple(f"Q{1000 + index}" for index in range(34))
    label_rows = tuple((qid, _english_label(f"Label {qid}")) for qid in all_qids[:32])
    client = _SingleResponseClient(
        _response(payload),
        label_response=_response(_label_payload(tuple(reversed(label_rows)))),
    )

    profile = asyncio.run(
        WikidataGameProfileSourceService(client, clock=lambda: _NOW).acquire(
            "Q42", "en"
        )
    )
    projection = profile.structured_projection
    projected_values = (
        *projection.instance_of,
        *projection.developers,
        *projection.publishers,
    )

    assert client.label_calls == [(all_qids[:32], "en", 5.0)]
    assert tuple(value.qid for value in projected_values) == all_qids
    assert tuple(value.label for value in projected_values[:32]) == tuple(
        f"Label {qid}" for qid in all_qids[:32]
    )
    assert tuple(value.label for value in projected_values[32:]) == (None, None)
    assert [
        event.code
        for event in profile.limitation_events
        if event.code.startswith("linked_item_labels")
    ] == [
        "linked_item_labels_request_bound",
        "linked_item_labels_unresolved",
    ]


def test_reversed_label_response_order_does_not_reorder_projection() -> None:
    requested = ("Q999", "Q100", "Q101", "Q102", "Q103", "Q104", "Q105")
    rows = tuple(
        (qid, _english_label(f"Readable {qid}")) for qid in reversed(requested)
    )
    client = _SingleResponseClient(
        _response(_entity()),
        label_response=_response(_label_payload(rows)),
    )

    profile = asyncio.run(
        WikidataGameProfileSourceService(client, clock=lambda: _NOW).acquire(
            "Q42", "en"
        )
    )

    assert collect_wikidata_linked_item_qids(profile.structured_projection) == requested
    assert profile.structured_projection.instance_of[0].label == "Readable Q999"
    assert profile.structured_projection.developers[0].label == "Readable Q100"


def test_linked_label_language_selection_is_requested_then_english_then_qid() -> None:
    payload = _label_payload(
        (
            (
                "Q1",
                {
                    "zh": {"language": "zh", "value": "请求语言"},
                    "en": {"language": "en", "value": "English ignored"},
                },
            ),
            ("Q2", _english_label("English fallback")),
            (
                "Q3",
                {"zh": {"language": "en", "value": "English under requested key"}},
            ),
            (
                "Q4",
                {"zh": {"language": "fr", "value": "Arbitrary French fallback"}},
            ),
            ("Q5", {}),
            (
                "Q6",
                {
                    "en": {
                        "language": "mul",
                        "value": "Default-label fallback",
                        "for-language": "en",
                    }
                },
            ),
        )
    )

    labels = project_wikidata_linked_item_labels(
        payload,
        ("Q1", "Q2", "Q3", "Q4", "Q5", "Q6"),
        "zh",
    )

    assert labels == {
        "Q1": ("请求语言", "zh"),
        "Q2": ("English fallback", "en"),
        "Q3": ("English under requested key", "en"),
        "Q6": ("Default-label fallback", "mul"),
    }


@pytest.mark.parametrize(
    "label",
    [
        {"language": "mul", "value": "Unbound default label"},
        {
            "language": "mul",
            "value": "Mismatched default label",
            "for-language": "zh",
        },
    ],
)
def test_linked_label_rejects_unbound_or_mismatched_mul_fallback(
    label: dict[str, str],
) -> None:
    with pytest.raises(WikidataGameProfileProjectionError):
        project_wikidata_linked_item_labels(
            _label_payload((("Q1", {"en": label}),)),
            ("Q1",),
            "zh",
        )


def test_linked_label_safe_text_bound_and_html_fail_closed() -> None:
    safe = "x" * 180
    assert project_wikidata_linked_item_labels(
        _label_payload((("Q1", _english_label(safe)),)),
        ("Q1",),
        "en",
    ) == {"Q1": (safe, "en")}
    with pytest.raises(WikidataGameProfileProjectionError):
        project_wikidata_linked_item_labels(
            _label_payload((("Q1", _english_label("<b>unsafe</b>")),)),
            ("Q1",),
            "en",
        )


@pytest.mark.parametrize(
    "label_response",
    [
        WikidataGameProfileHttpResponse(429, "application/json", "2", True, b"{}"),
        WikidataGameProfileHttpResponse(503, "application/json", "2", True, b"{}"),
        WikidataGameProfileHttpResponse(200, "text/html", "2", False, b"{}"),
        WikidataGameProfileHttpResponse(200, "application/json", "1", False, b"\xff"),
        WikidataGameProfileHttpResponse(200, "application/json", "1", False, b"["),
        WikidataGameProfileHttpResponse(200, "application/json", "2", True, b"{}"),
        WikidataGameProfileHttpResponse(
            200,
            "application/json",
            str(WIKIDATA_LINKED_LABEL_RESPONSE_BYTES + 1),
            False,
            b"{}",
        ),
        _response({"error": {"code": "maxlag"}}),
        _response(_label_payload((("Q9999", _english_label("Extra")),))),
        _response(
            {
                "entities": {
                    "Q999": {
                        "id": "Q999",
                        "type": "item",
                        "redirects": {"from": "Q999", "to": "Q1000"},
                        "labels": _english_label("Redirected"),
                    }
                }
            }
        ),
        _response(
            {
                "entities": {
                    "Q999": {
                        "id": "Q1000",
                        "type": "item",
                        "labels": _english_label("Substituted"),
                    }
                }
            }
        ),
        _response(
            {
                "entities": {
                    "Q999": {
                        "id": "Q999",
                        "type": "item",
                        "labels": {"en": {"language": "en"}},
                    }
                }
            }
        ),
        _response(_label_payload((("Q999", _english_label("<b>unsafe</b>")),))),
        WikidataGameProfileTransportTimeoutError(),
    ],
)
def test_optional_label_stage_failures_publish_qid_only_with_one_safe_event(
    label_response: WikidataGameProfileHttpResponse | Exception,
) -> None:
    client = _SingleResponseClient(
        _response(_entity()),
        label_response=label_response,
    )

    profile = asyncio.run(
        WikidataGameProfileSourceService(client, clock=lambda: _NOW).acquire(
            "Q42", "en"
        )
    )

    assert all(
        value.label is None
        for field_name in (
            "instance_of",
            "developers",
            "publishers",
            "platforms",
            "genres",
            "series",
            "game_modes",
        )
        for value in getattr(profile.structured_projection, field_name)
    )
    label_events = [
        event
        for event in profile.limitation_events
        if event.code.startswith("linked_item_labels")
    ]
    assert [event.code for event in label_events] == ["linked_item_labels_unavailable"]
    assert label_events[0].detail == (
        "Linked-item labels were unavailable for 7 requested QIDs."
    )


def test_missing_deleted_and_unlabelled_items_are_safe_partial_outcomes() -> None:
    payload = {
        "entities": {
            "Q999": {"id": "Q999", "type": "item", "missing": ""},
            "Q100": {"id": "Q100", "type": "item", "deleted": ""},
            "Q101": {"id": "Q101", "type": "item", "labels": {}},
            "Q102": {
                "id": "Q102",
                "type": "item",
                "labels": _english_label("Platform label"),
            },
        }
    }
    client = _SingleResponseClient(
        _response(_entity()),
        label_response=_response(payload),
    )

    profile = asyncio.run(
        WikidataGameProfileSourceService(client, clock=lambda: _NOW).acquire(
            "Q42", "en"
        )
    )

    assert profile.structured_projection.platforms[0].label == "Platform label"
    assert profile.structured_projection.instance_of[0].label is None
    assert [
        event.code
        for event in profile.limitation_events
        if event.code.startswith("linked_item_labels")
    ] == ["linked_item_labels_unresolved"]


def test_content_bound_retains_stable_resolved_label_prefix(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    primary = project_wikidata_game_profile(_entity(), "Q42", "en", retrieved_at=_NOW)
    base_size = len(primary.content_text.encode("utf-8"))
    monkeypatch.setattr(
        wikidata_source,
        "WIKIDATA_GAME_PROFILE_CONTENT_BYTES",
        base_size + 650,
    )
    requested = collect_wikidata_linked_item_qids(primary.structured_projection)
    rows = tuple((qid, _english_label("L" * 120)) for qid in requested)
    client = _SingleResponseClient(
        _response(_entity()),
        label_response=_response(_label_payload(rows)),
    )

    profile = asyncio.run(
        WikidataGameProfileSourceService(client, clock=lambda: _NOW).acquire(
            "Q42", "en"
        )
    )
    values_by_qid = {
        value.qid: value
        for field_name in (
            "instance_of",
            "developers",
            "publishers",
            "platforms",
            "genres",
            "series",
            "game_modes",
        )
        for value in getattr(profile.structured_projection, field_name)
    }
    resolved = tuple(qid for qid in requested if values_by_qid[qid].label is not None)

    assert 0 < len(resolved) < len(requested)
    assert resolved == requested[: len(resolved)]
    assert any(
        event.code == "linked_item_labels_content_bound"
        for event in profile.limitation_events
    )
    assert len(profile.content_text.encode("utf-8")) <= base_size + 650


def test_label_stage_cancellation_propagates_and_whole_bound_is_frozen() -> None:
    class BlockingLabelClient(_SingleResponseClient):
        def __init__(self) -> None:
            super().__init__(_response(_entity()))
            self.entered = asyncio.Event()

        async def get_linked_item_labels(
            self,
            qids: tuple[str, ...],
            language: str,
            *,
            timeout_seconds: float,
        ) -> WikidataGameProfileHttpResponse:
            self.label_calls.append((qids, language, timeout_seconds))
            self.entered.set()
            await asyncio.Event().wait()
            raise AssertionError("unreachable")

    async def scenario() -> None:
        client = BlockingLabelClient()
        task = asyncio.create_task(
            WikidataGameProfileSourceService(client, clock=lambda: _NOW).acquire(
                "Q42", "en"
            )
        )
        await client.entered.wait()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert len(client.calls) == 1 and len(client.label_calls) == 1

    assert WIKIDATA_GAME_PROFILE_OVERALL_TIMEOUT_SECONDS == 16.0
    assert WIKIDATA_LINKED_LABEL_QID_CAP == 32
    asyncio.run(scenario())
