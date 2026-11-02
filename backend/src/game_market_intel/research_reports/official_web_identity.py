"""Derive target-only search filters from already-bound Wikidata metadata.

This pure selector makes no request and grants no Tavily or page-content rights.
The durable owner must still validate account/request, current permissions,
retention, scheduling, fee reservation and the exact saved source reference.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Literal
from urllib.parse import urlsplit

from game_market_intel.research_reports.joint_contract import (
    JointScope,
    JointSourceRecord,
    digest,
    utc,
)
from game_market_intel.sources.official_web_request import (
    OfficialWebScope,
    OfficialWebSearch,
    web_host,
    web_url,
)
from game_market_intel.sources.wikidata_game_profile import (
    WikidataGameProfileProjectionV1,
)


@dataclass(frozen=True)
class OfficialHostSelection:
    request: OfficialWebSearch | None
    reason: Literal["available", "base_game_only", "no_eligible_official_host"]
    invalid_urls: int = 0
    duplicate_hosts: int = 0
    excess_hosts: int = 0


def select_official_web_hosts(
    scope: JointScope,
    source: JointSourceRecord,
    projection: WikidataGameProfileProjectionV1,
    *,
    now: datetime,
) -> OfficialHostSelection:
    """Keep exact source positions; neither URL count nor a title proves identity."""
    utc(now)
    binding = next((row for row in scope.bindings if row.stream == "wikidata"), None)
    use = next((row for row in scope.use_versions if row.stream == "wikidata"), None)
    if (
        binding is None
        or source.stream != "wikidata"
        or source.provider_source_id != binding.provider_id
        or source.provider_source_id != projection.qid
        or source.canonical_url != projection.canonical_url
        or source.content_sha256 != digest(projection.canonical_dict())
        or source.retrieved_at > now
        or "wikidata" not in scope.requested_streams
    ):
        raise ValueError("Official website metadata does not match its bound source.")
    if (
        use is None
        or not use.storage
        or (use.retention_until is not None and now >= use.retention_until)
    ):
        raise ValueError("The original website metadata is not currently reusable.")
    if scope.base_for("wikidata") is not None:
        return OfficialHostSelection(None, "base_game_only")
    # The saved joint source already used the canonical/qualified cross-ID rules.
    # Do not invent a stricter single-ID rule here or reinterpret title similarity.
    # A durable caller must supply that validated original, not new imported data.
    if len(projection.official_websites) > 128:
        raise ValueError("Official website metadata exceeds its selection bound.")
    hosts: list[str] = []
    references: list[dict[str, object]] = []
    invalid = duplicate = excess = 0
    for index, url in enumerate(projection.official_websites):
        try:
            host = web_host(urlsplit(url).hostname or "")
            web_url(url, (host,))
        except ValueError:
            invalid += 1
            continue
        if host in hosts:
            duplicate += 1
            continue
        if len(hosts) == 6:
            excess += 1
            continue
        hosts.append(host)
        references.append({"locator": f"/official_websites/{index}", "url": url})
    if not hosts:
        return OfficialHostSelection(
            None, "no_eligible_official_host", invalid, duplicate, excess
        )
    identity = digest(
        {
            "selected": scope.research_object.model_dump(mode="json"),
            "bindings": [row.model_dump(mode="json") for row in scope.bindings],
        }
    )
    host_binding = digest(
        {
            "version": "wikidata-official-host-selection-v1",
            "identity_sha256": identity,
            "source": source.model_dump(mode="json"),
            "use": use.model_dump(mode="json"),
            "references": references,
        }
    )
    request = OfficialWebSearch(
        scope=OfficialWebScope(
            subject_id="subject-0",
            game_title=scope.research_object.title,
            identity_sha256=identity,
            official_hosts=tuple(hosts),
            host_binding_sha256=host_binding,
        )
    )
    return OfficialHostSelection(request, "available", invalid, duplicate, excess)
