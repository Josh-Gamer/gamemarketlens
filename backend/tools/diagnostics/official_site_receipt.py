"""Prepare a policy input from independently reviewed site and transport evidence.

This operator tool reads local attestations. It cannot fetch a site, grant page
rights, activate a policy or establish the authenticity of its input files.
"""

from __future__ import annotations

import argparse
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal, Self
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.product_job_checkpoint import ProductJobCheckpoint
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.joint_contract import digest, utc
from game_market_intel.research_reports.official_site_verification import (
    DeclaredGameSite as DeclaredGameSite,
)
from game_market_intel.research_reports.official_site_verification import (
    RequestSiteReceipt,
    VerifiedOfficialSite,
)
from game_market_intel.research_reports.official_web_search_custody import (
    official_web_use_end,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.request_site_verification import (
    prepare_request_site_check,
)
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.research_reports.uniform_research_policy import (
    CollectionPermission,
    UniformOfficialWebPolicy,
    UniformResearchPolicy,
)
from game_market_intel.sources.itad_projection import Closed
from game_market_intel.sources.official_site_metadata import (
    https_candidate,
    official_host,
)
from game_market_intel.sources.official_web_request import web_host


class ReviewedGamePage(Closed):
    identity_stream: Literal["steam_store", "igdb", "wikidata"]
    provider_source_id: str = Field(pattern=r"^Q?[1-9][0-9]{0,15}$")
    final_url: str = Field(min_length=1, max_length=2048)
    page_sha256: Hash
    subject_evidence_sha256: Hash
    synthetic: bool


class CheckedPage(Closed):
    final_url: str = Field(min_length=1, max_length=2048)
    checked_at: datetime
    page_sha256: Hash
    certificate_sha256: Hash
    certificate_not_before: datetime
    certificate_not_after: datetime
    status: Literal[200]
    redirects: Literal[0]
    chain_and_hostname_verified: Literal[True]
    robots_allowed: Literal[True]
    synthetic: bool

    _utc = field_validator(
        "checked_at", "certificate_not_before", "certificate_not_after"
    )(utc)

    @model_validator(mode="after")
    def valid_at_observation(self) -> Self:
        if (
            not self.certificate_not_before
            <= self.checked_at
            < self.certificate_not_after
        ):
            raise ValueError("Certificate did not cover the page observation.")
        return self


class LicensedSite(Closed):
    host: str
    permission: CollectionPermission

    _host = field_validator("host")(web_host)


def issue(
    source: DeclaredGameSite,
    review: ReviewedGamePage,
    page: CheckedPage,
    site_grant: LicensedSite,
    policy: UniformOfficialWebPolicy,
    *,
    now: datetime,
    valid_until: datetime,
) -> VerifiedOfficialSite:
    target = https_candidate(source.declared_url)
    if (
        target is None
        or target != review.final_url
        or target != page.final_url
        or official_host(target) != site_grant.host
        or (source.identity_stream, source.provider_source_id)
        != (review.identity_stream, review.provider_source_id)
        or page.page_sha256 != review.page_sha256
    ):
        raise ValueError("Declaration, subject review and checked page differ.")
    envelope = policy.page_permission
    rights = site_grant.permission
    if (
        envelope is None
        or not (rights.model_text and rights.display and rights.export)
        or not (envelope.model_text and envelope.display and envelope.export)
        or len(
            {
                source.synthetic,
                review.synthetic,
                page.synthetic,
                rights.synthetic,
                envelope.synthetic,
            }
        )
        != 1
    ):
        raise ValueError("Both site and policy must allow the requested uses.")
    # Extraction binds the frozen page policy to each selected URL. Its retained
    # uses must fit the site license even after the collection window closes.
    if envelope.model_metrics and not rights.model_metrics:
        raise ValueError("Site license does not cover the requested model metrics.")
    if rights.retention_until is not None and (
        envelope.retention_until is None
        or envelope.retention_until > rights.retention_until
    ):
        raise ValueError("Site license does not cover the requested excerpt retention.")
    ends = [page.certificate_not_after, utc(valid_until)]
    for permission in (rights, envelope):
        if permission.expires_at is not None:
            ends.append(permission.expires_at)
        if permission.retention_until is not None:
            ends.append(permission.retention_until)
    expires = min(ends)
    if not (source.observed_at <= utc(now) and page.checked_at <= now < expires):
        raise ValueError("Observation or use window is unavailable.")
    return VerifiedOfficialSite(
        identity_stream=source.identity_stream,
        provider_source_id=source.provider_source_id,
        declared_url=source.declared_url,
        final_url=page.final_url,
        checked_at=page.checked_at,
        valid_until=expires,
        certificate_not_after=page.certificate_not_after,
        certificate_sha256=page.certificate_sha256,
        page_sha256=page.page_sha256,
        subject_evidence_sha256=digest(
            {
                "declaration": source.model_dump(mode="json"),
                "review": review.model_dump(mode="json"),
            }
        ),
        authorization_reference=envelope.authorization_reference,
        site_permission_sha256=digest(site_grant.model_dump(mode="json")),
        page_permission_sha256=digest(envelope.model_dump(mode="json")),
        synthetic=source.synthetic,
    )


class SavedCheckContext(Closed):
    owner_user_id: UUID
    attempt_id: UUID
    request_sha256: Hash
    plan: AutomaticResearchPlan
    current_policy: UniformResearchPolicy
    quote: ProductJobQuote
    checkpoint: ProductJobCheckpoint
    attempt: ProductAttempt


def issue_saved(
    saved: SavedCheckContext,
    original: bytes,
    subject: ReviewedGamePage,
    page: CheckedPage,
    site_grant: LicensedSite,
    *,
    now: datetime,
    valid_until: datetime,
) -> RequestSiteReceipt:
    binding = prepare_request_site_check(
        ProductExecutionContext(
            saved.owner_user_id, saved.attempt_id, saved.request_sha256
        ),
        saved.plan,
        saved.current_policy,
        saved.quote,
        saved.checkpoint,
        saved.attempt,
        original,
        reviewed_stream=subject.identity_stream,
        reviewed_game=subject.provider_source_id,
        reviewed_url=subject.final_url,
        now=now,
    )
    web = saved.current_policy.official_web
    source = saved.attempt.original
    if (
        binding is None
        or web is None
        or source is None
        or page.checked_at < source.bound_at
        or page.checked_at < binding.declaration.observed_at
    ):
        raise ValueError("No eligible observation for this saved product request.")
    proof = issue(
        binding.declaration,
        subject,
        page,
        site_grant,
        web,
        now=now,
        valid_until=valid_until,
    )
    if proof.valid_until <= official_web_use_end(now):
        raise ValueError("Site verification ends within the collection window.")
    return RequestSiteReceipt(binding=binding, verification=proof)


def read_input(path: Path, maximum: int = 65_536) -> bytes:
    with path.open("rb") as handle:
        data = handle.read(maximum + 1)
    if not 0 < len(data) <= maximum:
        raise ValueError("Site verification input exceeds its bound.")
    return data


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--declaration", type=Path)
    mode.add_argument("--saved-context", type=Path)
    parser.add_argument("--original", type=Path)
    parser.add_argument("--web-policy", type=Path)
    for name in ("subject", "transport", "license", "output"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--valid-until", required=True, type=datetime.fromisoformat)
    args = parser.parse_args()
    subject = ReviewedGamePage.model_validate_json(read_input(args.subject))
    page = CheckedPage.model_validate_json(read_input(args.transport))
    grant = LicensedSite.model_validate_json(read_input(args.license))
    now = datetime.now(UTC)
    result: RequestSiteReceipt | VerifiedOfficialSite
    if args.saved_context is not None:
        if args.original is None or args.web_policy is not None:
            parser.error("--saved-context requires --original and its bound policy")
        result = issue_saved(
            SavedCheckContext.model_validate_json(
                read_input(args.saved_context, 1_048_576)
            ),
            read_input(args.original, 1_048_576),
            subject,
            page,
            grant,
            now=now,
            valid_until=args.valid_until,
        )
    else:
        if args.web_policy is None or args.original is not None:
            parser.error("--declaration requires --web-policy and excludes --original")
        result = issue(
            DeclaredGameSite.model_validate_json(read_input(args.declaration)),
            subject,
            page,
            grant,
            UniformOfficialWebPolicy.model_validate_json(read_input(args.web_policy)),
            now=now,
            valid_until=args.valid_until,
        )
    with args.output.open("x", encoding="utf-8", newline="\n") as handle:
        handle.write(result.model_dump_json(indent=2) + "\n")


if __name__ == "__main__":
    main()
