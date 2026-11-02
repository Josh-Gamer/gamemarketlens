"""Host selection reuses exact synthetic joint metadata without a live lookup."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING

import pytest

from game_market_intel.research_reports.joint_contract import (
    JointScope,
    JointSourceRecord,
)
from game_market_intel.research_reports.joint_projection import project_joint_source
from game_market_intel.research_reports.official_web_identity import (
    select_official_web_hosts,
)
from game_market_intel.sources.wikidata_game_profile import (
    WikidataGameProfileProjectionV1,
    project_wikidata_game_profile,
)

if TYPE_CHECKING:
    from test_joint_game_evidence import NOW, scope
else:
    from tests.unit.test_joint_game_evidence import NOW, scope


def material(
    urls: tuple[str, ...] = ("https://studio.example.com/game",),
) -> tuple[JointScope, JointSourceRecord, WikidataGameProfileProjectionV1]:
    selected = scope(("wikidata",))
    projected = project_wikidata_game_profile(
        {
            "entities": {
                "Q42": {
                    "type": "item",
                    "id": "Q42",
                    "labels": {"en": {"language": "en", "value": "Clockwork Orchard"}},
                    "descriptions": {
                        "en": {"language": "en", "value": "Synthetic platform game"}
                    },
                    "claims": {},
                }
            }
        },
        "Q42",
        "en",
        retrieved_at=NOW,
    )
    projection = replace(projected.structured_projection, official_websites=urls)
    projected = replace(projected, structured_projection=projection)
    use = selected.use_versions[0]
    collected = project_joint_source(
        selected, "wikidata", projected, use, synthetic=True
    )
    return selected, collected.source, projection


def test_exact_host_order_and_fingerprint_without_new_lookup() -> None:
    selected, source, projection = material(
        (
            "https://studio.example.com/game",
            "https://studio.example.com/other",
            "https://www.studio.example.com/",
            "https://127.0.0.1/",
            "https://private.example.com/?token=synthetic",
        )
    )
    before = projection.canonical_dict()
    result = select_official_web_hosts(selected, source, projection, now=NOW)
    assert result.request is not None
    assert result.request.scope.subject_id == "subject-0"
    assert result.request.scope.game_title == selected.research_object.title
    assert result.request.scope.official_hosts == (
        "studio.example.com",
        "www.studio.example.com",
    )
    assert result.reason == "available"
    assert (result.invalid_urls, result.duplicate_hosts, result.excess_hosts) == (
        2,
        1,
        0,
    )
    assert projection.canonical_dict() == before
    repeated = select_official_web_hosts(selected, source, projection, now=NOW)
    assert repeated == result
    other_scope, other_source, other_projection = material(
        ("https://studio.example.com/other", "https://www.studio.example.com/")
    )
    other = select_official_web_hosts(
        other_scope, other_source, other_projection, now=NOW
    )
    assert other.request is not None
    assert other.request.scope.official_hosts == result.request.scope.official_hosts
    assert (
        other.request.scope.host_binding_sha256
        != result.request.scope.host_binding_sha256
    )


@pytest.mark.parametrize("urls", ((), ("https://127.0.0.1/",)))
def test_no_eligible_host_does_not_expand_to_open_search(urls: tuple[str, ...]) -> None:
    selected, source, projection = material(urls)
    result = select_official_web_hosts(selected, source, projection, now=NOW)
    assert result.request is None
    assert result.reason == "no_eligible_official_host"


def test_six_hosts_are_a_declared_filter_bound() -> None:
    urls = tuple(f"https://official{i}.example.com/" for i in range(8))
    selected, source, projection = material(urls)
    result = select_official_web_hosts(selected, source, projection, now=NOW)
    assert result.request is not None
    assert len(result.request.scope.official_hosts) == 6
    assert result.excess_hosts == 2


@pytest.mark.parametrize(
    "field,value",
    (
        ("content_sha256", "0" * 64),
        ("provider_source_id", "Q100"),
        ("canonical_url", "https://www.wikidata.org/wiki/Q100"),
        ("stream", "igdb"),
        ("retrieved_at", NOW + timedelta(seconds=1)),
    ),
)
def test_changed_or_future_source_is_rejected(field: str, value: object) -> None:
    selected, source, projection = material()
    altered = JointSourceRecord.model_validate({**source.model_dump(), field: value})
    with pytest.raises(ValueError, match="bound source"):
        select_official_web_hosts(selected, altered, projection, now=NOW)


@pytest.mark.parametrize("expired", (False, True))
def test_stored_use_and_retention_are_not_extended(expired: bool) -> None:
    selected, source, projection = material()
    use = selected.use_versions[0]
    changed = use.model_copy(
        update={"retention_until": NOW} if expired else {"storage": False}
    )
    selected = selected.model_copy(update={"use_versions": (changed,)})
    with pytest.raises(ValueError, match="currently reusable"):
        select_official_web_hosts(selected, source, projection, now=NOW)


def test_manual_retention_is_valid_but_grants_no_web_execution() -> None:
    selected, source, projection = material()
    use = selected.use_versions[0].model_copy(update={"retention_until": None})
    selected = selected.model_copy(update={"use_versions": (use,)})
    result = select_official_web_hosts(
        selected, source, projection, now=NOW + timedelta(days=10)
    )
    assert result.request is not None
    assert result.request.parameters["include_domains"] == ["studio.example.com"]
    assert "owner_user_id" not in result.request.parameters
