from __future__ import annotations

import asyncio
from collections.abc import Callable, Coroutine
from copy import deepcopy
from typing import Any, cast

import pytest
from pydantic import ValidationError

from game_market_intel.identity.game_match_models import (
    GameIdentityMatchResolveData,
    GameIdentityMatchResolveRequest,
)
from game_market_intel.identity.game_matches import GameIdentityMatchService
from game_market_intel.identity.models import (
    IdentityAttribution,
    IdentityCandidate,
    IdentityProvenance,
    IdentityReleaseContext,
    IdentityResolveData,
    IdentityVersionContext,
)
from game_market_intel.identity.service import (
    IdentityResolverService,
    IdentityServiceResult,
)
from game_market_intel.identity.wikidata import (
    WikidataIdentityService,
    WikidataIdentityServiceResult,
)
from game_market_intel.identity.wikidata_models import (
    WikidataIdentityAttribution,
    WikidataIdentityCandidate,
    WikidataIdentityProvenance,
    WikidataIdentityResolveData,
)


class _StaticIgdb:
    async def resolve(self, _request: object) -> IdentityServiceResult:
        return IdentityServiceResult(
            IdentityResolveData(
                request_mode="name",
                candidates=(
                    IdentityCandidate(
                        candidate_id="idc-000000000001",
                        source_game_id=101,
                        canonical_title="Synthetic Lantern",
                        alternative_titles=(),
                        localized_titles=(),
                        entity_class="main/base game",
                        entity_status="released",
                        version_or_parent_context=IdentityVersionContext(),
                        developer_names=(),
                        publisher_names=(),
                        platforms=(),
                        release_context=IdentityReleaseContext(
                            first_release_date=None,
                            releases=(),
                        ),
                        external_ids=(),
                        identity_provenance=IdentityProvenance(
                            source_game_id=101,
                            entity_url="https://www.igdb.com/games/synthetic-lantern",
                        ),
                        match_reasons=(),
                        ambiguity_notes=(),
                    ),
                ),
                attribution=IdentityAttribution(),
            )
        )


class _StaticWikidata:
    async def resolve(self, _request: object) -> WikidataIdentityServiceResult:
        return WikidataIdentityServiceResult(
            WikidataIdentityResolveData(
                requested_language="en",
                candidates=(
                    WikidataIdentityCandidate(
                        candidate_id="wdc-000000000001",
                        wikidata_id="Q101",
                        display_title="Synthetic Lantern",
                        description="video game",
                        identity_provenance=WikidataIdentityProvenance(
                            wikidata_id="Q101",
                            entity_url="https://www.wikidata.org/wiki/Q101",
                        ),
                    ),
                ),
                attribution=WikidataIdentityAttribution(),
            )
        )


class _EmptyWikidata:
    async def resolve(self, _request: object) -> WikidataIdentityServiceResult:
        return WikidataIdentityServiceResult(
            WikidataIdentityResolveData(
                requested_language="en",
                candidates=(),
                attribution=WikidataIdentityAttribution(),
            )
        )


def _service() -> GameIdentityMatchService:
    return GameIdentityMatchService(
        cast(IdentityResolverService, _StaticIgdb()),
        cast(WikidataIdentityService, _StaticWikidata()),
    )


def _async_test[T](
    function: Callable[[], Coroutine[Any, Any, T]],
) -> Callable[[], None]:
    def wrapper() -> None:
        asyncio.run(function())

    wrapper.__name__ = function.__name__
    return wrapper


def test_request_delegates_normalization_to_current_provider_contracts() -> None:
    request = GameIdentityMatchResolveRequest(
        game_name="  Synthetic Lantern  ",
        language="EN-us",
        platform=" PC ",
    )
    assert request.model_dump() == {
        "game_name": "Synthetic Lantern",
        "language": "en-US",
        "platform": "PC",
        "region": None,
        "release_or_edition": None,
    }
    igdb, wikidata = request.provider_requests()
    assert igdb.mode == "name"
    assert wikidata.game_name == "Synthetic Lantern"
    assert wikidata.language == "en-US"


@pytest.mark.parametrize(
    "payload",
    [
        {"game_name": "x", "unknown": True},
        {"game_name": ""},
        {"game_name": "x" * 121},
        {"game_name": "x", "language": "bad tag"},
        {"game_name": "x", "platform": "x" * 65},
        {"game_name": "x", "region": "x"},
    ],
)
def test_request_rejects_extra_or_out_of_bound_fields(
    payload: dict[str, object],
) -> None:
    with pytest.raises(ValidationError):
        GameIdentityMatchResolveRequest.model_validate(payload)


@_async_test
async def test_response_validator_rejects_missing_or_double_record_references() -> None:
    result = await _service().resolve(
        GameIdentityMatchResolveRequest(game_name="Synthetic Lantern")
    )
    payload = result.data.model_dump(mode="json")
    missing = deepcopy(payload)
    missing["matches"] = []
    with pytest.raises(ValidationError):
        GameIdentityMatchResolveData.model_validate(missing)

    doubled = deepcopy(payload)
    doubled["matches"].append(deepcopy(doubled["matches"][0]))
    doubled["matches"][1]["match_id"] = "gim-ffffffffffff"
    with pytest.raises(ValidationError):
        GameIdentityMatchResolveData.model_validate(doubled)


@_async_test
async def test_response_validator_rejects_invalid_relation_and_capability() -> None:
    result = await _service().resolve(
        GameIdentityMatchResolveRequest(game_name="Synthetic Lantern")
    )
    payload = result.data.model_dump(mode="json")
    invalid_relation = deepcopy(payload)
    invalid_relation["relations"] = [
        {
            "source_match_id": payload["matches"][0]["match_id"],
            "target_match_id": "gim-ffffffffffff",
            "relation_classification": "related_but_distinct",
            "reason_codes": ["synthetic"],
            "explanation": "Synthetic invalid relation.",
        }
    ]
    with pytest.raises(ValidationError):
        GameIdentityMatchResolveData.model_validate(invalid_relation)

    invalid_capability = deepcopy(payload)
    invalid_capability["matches"][0]["capabilities"]["runtime_report_supported"] = True
    with pytest.raises(ValidationError):
        GameIdentityMatchResolveData.model_validate(invalid_capability)


@_async_test
async def test_response_validator_rejects_suppressed_igdb_only_runtime_support() -> (
    None
):
    service = GameIdentityMatchService(
        cast(IdentityResolverService, _StaticIgdb()),
        cast(WikidataIdentityService, _EmptyWikidata()),
    )
    result = await service.resolve(
        GameIdentityMatchResolveRequest(game_name="Synthetic Lantern")
    )
    payload = result.data.model_dump(mode="json")
    assert payload["matches"][0]["capabilities"]["runtime_report_supported"] is True
    payload["matches"][0]["capabilities"]["runtime_report_supported"] = False
    with pytest.raises(ValidationError):
        GameIdentityMatchResolveData.model_validate(payload)


@_async_test
async def test_response_validator_rejects_widened_ids_caps_and_duplicate_records() -> (
    None
):
    result = await _service().resolve(
        GameIdentityMatchResolveRequest(game_name="Synthetic Lantern")
    )
    payload = result.data.model_dump(mode="json")

    widened = deepcopy(payload)
    widened["hidden"] = True
    with pytest.raises(ValidationError):
        GameIdentityMatchResolveData.model_validate(widened)

    malformed_id = deepcopy(payload)
    malformed_id["provider_records"][0]["record_id"] = "pir-not-hex"
    with pytest.raises(ValidationError):
        GameIdentityMatchResolveData.model_validate(malformed_id)

    duplicate_record = deepcopy(payload)
    duplicate_record["provider_records"].append(
        deepcopy(duplicate_record["provider_records"][0])
    )
    with pytest.raises(ValidationError):
        GameIdentityMatchResolveData.model_validate(duplicate_record)

    over_cap = deepcopy(payload)
    over_cap["provider_records"] = [
        {**deepcopy(payload["provider_records"][0]), "record_id": f"pir-{index:012x}"}
        for index in range(11)
    ]
    with pytest.raises(ValidationError):
        GameIdentityMatchResolveData.model_validate(over_cap)

    missing_key = deepcopy(payload)
    del missing_key["metadata"]
    with pytest.raises(ValidationError):
        GameIdentityMatchResolveData.model_validate(missing_key)
