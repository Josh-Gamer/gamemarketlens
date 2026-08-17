"""Exact request-owned regeneration-descriptor contract tests."""

from __future__ import annotations

import hashlib
import json

import pytest
from pydantic import ValidationError

from game_market_intel.research_reports.regeneration_descriptors import (
    AUTOMATIC_REPORT_REGENERATION_DESCRIPTOR_ADAPTER,
    AutomaticReportRegenerationDescriptor,
    IgdbWikidataGameProfileRegenerationDescriptor,
    regeneration_scope_sha256,
)
from game_market_intel.services.report_regeneration_descriptors import (
    build_igdb_game_profile_descriptor,
    build_igdb_steam_player_feedback_browser_descriptor,
    build_igdb_steam_player_feedback_descriptor,
    build_igdb_steam_store_browser_descriptor,
    build_igdb_steam_store_descriptor,
    build_igdb_wikidata_game_profile_descriptor,
    build_wikidata_game_profile_descriptor,
)
from game_market_intel.services.selected_igdb_research_report import (
    SelectedIgdbResearchReportRequest,
)
from game_market_intel.services.selected_igdb_steam_research_report import (
    SelectedIgdbSteamResearchReportRequest,
)
from game_market_intel.services.selected_igdb_wikidata_research_report import (
    G11cIgdbMemberSourceReference,
    G11cWikidataMemberSourceReference,
    SelectedIgdbWikidataResearchReportRequest,
)
from game_market_intel.services.selected_wikidata_research_report import (
    SelectedWikidataResearchReportRequest,
)
from game_market_intel.services.steam_browser_handoff import (
    SteamBrowserResearchComposite,
)


def _igdb_request() -> SelectedIgdbResearchReportRequest:
    return SelectedIgdbResearchReportRequest(
        igdb_id=123,
        selected_title="Exact Game",
        research_object_revision=4,
    )


def _wikidata_request() -> SelectedWikidataResearchReportRequest:
    return SelectedWikidataResearchReportRequest(
        wikidata_qid="Q456",
        selected_title="Exact Game",
        selected_match_id="gim-111111111111",
        aggregation_revision="agr-222222222222",
        selection_revision=4,
        requested_language="zh-Hans",
    )


def _combined_request() -> SelectedIgdbWikidataResearchReportRequest:
    return SelectedIgdbWikidataResearchReportRequest(
        selected_match_id="gim-111111111111",
        selected_title="Exact Game",
        match_classification="strong_match",
        aggregation_revision="agr-222222222222",
        selection_revision=4,
        member_source_references=(
            G11cWikidataMemberSourceReference(
                provider="wikidata",
                record_id="pir-111111111111",
                provider_record_id="Q456",
                selected_record_title="Exact Game Wikidata",
            ),
            G11cIgdbMemberSourceReference(
                provider="igdb",
                record_id="pir-222222222222",
                provider_record_id=123,
                selected_record_title="Exact Game IGDB",
            ),
        ),
        requested_language="zh-Hans",
    )


def _steam_request() -> SelectedIgdbSteamResearchReportRequest:
    return SelectedIgdbSteamResearchReportRequest(
        igdb_id=123,
        selected_title="Exact Game",
        steam_app_id=570,
        steam_expected_title="Exact Game Steam",
        research_object_revision=4,
    )


def _browser_composite() -> SteamBrowserResearchComposite:
    request = _steam_request()
    return SteamBrowserResearchComposite(
        igdb_id=request.igdb_id,
        selected_title=request.selected_title,
        steam_app_id=request.steam_app_id,
        steam_expected_title=request.steam_expected_title,
        research_object_revision=request.research_object_revision,
    )


def test_all_seven_builders_publish_only_exact_rerun_fields() -> None:
    descriptors: tuple[AutomaticReportRegenerationDescriptor, ...] = (
        build_igdb_game_profile_descriptor(_igdb_request()),
        build_wikidata_game_profile_descriptor(_wikidata_request()),
        build_igdb_wikidata_game_profile_descriptor(_combined_request()),
        build_igdb_steam_store_descriptor(_steam_request()),
        build_igdb_steam_store_browser_descriptor(_browser_composite()),
        build_igdb_steam_player_feedback_descriptor(_steam_request()),
        build_igdb_steam_player_feedback_browser_descriptor(_browser_composite()),
    )

    assert len({item.operation for item in descriptors}) == 7
    assert len({item.report_family for item in descriptors}) == 7
    assert all(item.descriptor_version == 1 for item in descriptors)
    combined = descriptors[2]
    assert isinstance(combined, IgdbWikidataGameProfileRegenerationDescriptor)
    assert tuple(item.provider for item in combined.member_source_references) == (
        "wikidata",
        "igdb",
    )
    assert combined.requested_language == "zh-Hans"
    browser_keys = set(descriptors[4].model_dump(mode="json")) | set(
        descriptors[6].model_dump(mode="json")
    )
    assert not (
        browser_keys
        & {
            "pairing_id",
            "pairing_token",
            "bridge_nonce",
            "page_url",
            "page_html",
            "capture_protocol",
            "capsule",
            "handoff_outcome",
        }
    )


def test_descriptor_union_is_strict_frozen_extra_forbid_and_canonical_language() -> (
    None
):
    descriptor = build_wikidata_game_profile_descriptor(_wikidata_request())
    payload = descriptor.model_dump(mode="json")

    with pytest.raises(ValidationError):
        AUTOMATIC_REPORT_REGENERATION_DESCRIPTOR_ADAPTER.validate_python(
            {**payload, "unknown": "forbidden"}, strict=True
        )
    with pytest.raises(ValidationError):
        AUTOMATIC_REPORT_REGENERATION_DESCRIPTOR_ADAPTER.validate_python(
            {**payload, "requested_language": "zh-hans"}, strict=True
        )
    with pytest.raises(ValidationError):
        descriptor.selected_title = "mutated"


def test_scope_hash_uses_only_the_exact_compact_sorted_v2_payload() -> None:
    descriptor = build_igdb_wikidata_game_profile_descriptor(_combined_request())
    canonical = json.dumps(
        {
            "scope_version": 2,
            "regeneration_descriptor": descriptor.model_dump(mode="json"),
        },
        ensure_ascii=False,
        sort_keys=True,
        allow_nan=False,
        separators=(",", ":"),
    ).encode("utf-8", "strict")

    assert (
        regeneration_scope_sha256(descriptor) == hashlib.sha256(canonical).hexdigest()
    )
