"""Derive target-only search filters from admitted game metadata.

This pure selector makes no request and grants no Tavily or page-content rights.
The durable owner must still validate account/request, current permissions,
retention, scheduling, fee reservation and the exact saved source reference.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import TYPE_CHECKING, Literal

from game_market_intel.research_reports.joint_contract import (
    JointScope,
    JointSourceRecord,
    digest,
    utc,
)
from game_market_intel.research_reports.official_site_verification import (
    DeclaredGameSite,
)
from game_market_intel.sources.official_site_metadata import (
    https_candidate,
    official_host,
)
from game_market_intel.sources.official_web_request import (
    OfficialWebScope,
    OfficialWebSearch,
)
from game_market_intel.sources.wikidata_game_profile import (
    WikidataGameProfileProjectionV1,
)

if TYPE_CHECKING:
    from game_market_intel.research_reports.joint_report import JointReportExport
    from game_market_intel.research_reports.official_site_verification import (
        RequestSiteReceipt,
        VerifiedOfficialSite,
    )
    from game_market_intel.research_reports.uniform_research_policy import (
        UniformOfficialWebPolicy,
    )


type SiteGapReason = Literal[
    "site_verification_missing",
    "site_verification_outside_window",
    "site_page_rights_unavailable",
]


@dataclass(frozen=True, slots=True)
class SiteVerificationGap:
    source_id: str
    locator: str
    reason: SiteGapReason
    declaration: DeclaredGameSite | None = field(default=None, repr=False)


@dataclass(frozen=True, slots=True)
class OfficialHostSelection:
    request: OfficialWebSearch | None
    reason: Literal[
        "available",
        "base_game_only",
        "metadata_unavailable",
        "no_eligible_official_host",
    ]
    invalid_urls: int = 0
    duplicate_hosts: int = 0
    excess_hosts: int = 0
    verification_gaps: tuple[SiteVerificationGap, ...] = ()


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
        host = official_host(url)
        if host is None:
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


def select_saved_official_sites(
    original: JointReportExport,
    *,
    now: datetime,
    web_policy: UniformOfficialWebPolicy | None = None,
    required_until: datetime | None = None,
    phase_started_at: datetime | None = None,
    request_receipt: RequestSiteReceipt | None = None,
) -> OfficialHostSelection:
    """Combine admitted declarations, binding each HTTP use to a verified TLS target."""
    utc(now)
    scope = original.descriptor.scope
    sources = {row.stream: row for row in original.report.source_records}
    uses = {row.stream: row for row in scope.use_versions}
    records = {row.stream: row for row in original.official_site_records}
    declarations: dict[str, list[tuple[str, dict[str, str]]]] = {}
    verified_mode = (
        web_policy is not None
        and web_policy.host_sources == "verified-official-sites-v3"
    )
    until = utc(required_until) if required_until is not None else now
    as_of = utc(phase_started_at) if phase_started_at is not None else now
    if not as_of <= now <= until:
        raise ValueError("Invalid website verification window.")
    verified: dict[str, VerifiedOfficialSite] = {}
    known_targets: set[str] = set()
    permitted = False
    gaps: list[SiteVerificationGap] = []
    if verified_mode and web_policy is not None:
        page = web_policy.page_permission
        permitted = (
            page is not None
            and page.model_text
            and page.display
            and page.export
            and (page.expires_at is None or until <= page.expires_at)
            and (page.retention_until is None or until < page.retention_until)
        )
        for proof in web_policy.origin_verifications:
            if proof.covers_game(scope):
                known_targets.add(proof.final_url)
                if (
                    permitted
                    and proof.checked_at <= as_of
                    and until < proof.valid_until
                ):
                    verified.setdefault(proof.final_url, proof)
    evidence: dict[str, dict[str, object]] = {}
    base_only = False
    available = False
    invalid = 0
    order: tuple[Literal["steam_store", "igdb", "wikidata"], ...] = (
        "steam_store",
        "igdb",
        "wikidata",
    )
    for stream in order:
        source = sources.get(stream)
        use = uses.get(stream)
        if source is None or use is None or not use.storage:
            continue
        if source.retrieved_at > now or (
            use.retention_until is not None
            and use.retention_until <= (until if verified_mode else now)
        ):
            continue
        if scope.base_for(source.stream) is not None:
            base_only = True
            continue
        if stream == "wikidata":
            wd = original.wikidata_projection
            if wd is None:
                continue
            if len(wd.official_websites) > 128:
                raise ValueError("Wikidata website list exceeds its bound.")
            values = [
                (f"/official_websites/{index}", url)
                for index, url in enumerate(wd.official_websites)
            ]
        else:
            if stream == "steam_store" and original.descriptor.steam_supplement:
                continue
            record = records.get(stream)
            values = [(r.locator, r.url) for r in record.values] if record else []
        available = True
        rows: list[tuple[str, dict[str, str]]] = []
        for locator, url in values:
            reference = {"source_id": source.source_id, "locator": locator, "url": url}
            host = official_host(url)
            if host is None and verified_mode:
                target = https_candidate(url)
                match = verified.get(target) if target is not None else None
                if (
                    match is None
                    and target is not None
                    and request_receipt is not None
                    and request_receipt.matches_reference(source, locator, url)
                ):
                    proof = request_receipt.verification
                    if (
                        permitted
                        and proof.checked_at <= as_of
                        and until < proof.valid_until
                    ):
                        match = proof
                        reference["request_receipt_sha256"] = digest(
                            request_receipt.model_dump(mode="json")
                        )
                    else:
                        known_targets.add(target)
                if match is not None:
                    host = official_host(match.final_url)
                    reference["final_url"] = match.final_url
                    reference["verification_sha256"] = digest(
                        match.model_dump(mode="json")
                    )
                elif target is not None:
                    if not permitted:
                        gap_reason: SiteGapReason = "site_page_rights_unavailable"
                    elif target in known_targets:
                        gap_reason = "site_verification_outside_window"
                    else:
                        gap_reason = "site_verification_missing"
                    candidate = (
                        DeclaredGameSite(
                            identity_stream=stream,
                            provider_source_id=source.provider_source_id,
                            declared_url=url,
                            source_sha256=source.content_sha256,
                            observed_at=source.retrieved_at,
                            synthetic=source.synthetic,
                        )
                        if permitted
                        and len(source.provider_source_id.removeprefix("Q")) <= 16
                        else None
                    )
                    gaps.append(
                        SiteVerificationGap(
                            source.source_id, locator, gap_reason, candidate
                        )
                    )
            if host is None:
                invalid += 1
            else:
                rows.append((host, reference))
        if rows:
            declarations[source.source_id] = rows
            evidence[source.source_id] = {
                "source": source.model_dump(mode="json"),
                "use": use.model_dump(mode="json"),
                "stream": stream,
            }

    # Give each declaring source a turn before one long list fills the filter.
    hosts: list[str] = []
    duplicate = excess = 0
    references: list[dict[str, str]] = []
    for offset in range(max(map(len, declarations.values()), default=0)):
        for rows in declarations.values():
            if offset >= len(rows):
                continue
            host, reference = rows[offset]
            if host in hosts:
                duplicate += 1
            elif len(hosts) < 6:
                hosts.append(host)
            else:
                excess += 1
                continue
            references.append(reference)
    if not hosts:
        if available:
            return OfficialHostSelection(
                None,
                "no_eligible_official_host",
                invalid,
                verification_gaps=tuple(gaps),
            )
        return OfficialHostSelection(
            None, "base_game_only" if base_only else "metadata_unavailable"
        )
    identity = digest(
        {
            "selected": scope.research_object.model_dump(mode="json"),
            "bindings": [row.model_dump(mode="json") for row in scope.bindings],
        }
    )
    binding = digest(
        {
            "version": "verified-official-sites-v3"
            if verified_mode
            else "selected-game-official-sites-v2",
            "identity_sha256": identity,
            "evidence": evidence,
            "references": references,
        }
    )
    search = OfficialWebSearch(
        scope=OfficialWebScope(
            subject_id="subject-0",
            game_title=scope.research_object.title,
            identity_sha256=identity,
            official_hosts=tuple(hosts),
            host_binding_sha256=binding,
        )
    )
    return OfficialHostSelection(
        search, "available", invalid, duplicate, excess, tuple(gaps)
    )
