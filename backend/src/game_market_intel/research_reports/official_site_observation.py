"""Bind an official-site observation to a reviewed page and current use grants."""

from __future__ import annotations

from datetime import datetime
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
    DeclaredGameSite,
    RequestSiteCheck,
    RequestSiteReceipt,
    VerifiedOfficialSite,
)
from game_market_intel.research_reports.official_site_verification import (
    ReviewedGamePage as ReviewedGamePage,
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
    LicensedSite as LicensedSite,
)
from game_market_intel.research_reports.uniform_research_policy import (
    UniformOfficialWebPolicy,
    UniformResearchPolicy,
)
from game_market_intel.sources.itad_projection import Closed
from game_market_intel.sources.official_site_metadata import (
    https_candidate,
    official_host,
)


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


class SiteObservationUnavailable(ValueError):
    """The optional page cannot be used under its current grant or certificate."""


def authorized_until(
    source: DeclaredGameSite,
    review: ReviewedGamePage,
    site_grant: LicensedSite,
    policy: UniformOfficialWebPolicy,
    *,
    now: datetime,
    valid_until: datetime,
) -> datetime:
    """Check the subject and both grants before spending a source request."""
    target = https_candidate(source.declared_url)
    if (
        target is None
        or target != review.final_url
        or official_host(target) != site_grant.host
        or (source.identity_stream, source.provider_source_id)
        != (review.identity_stream, review.provider_source_id)
    ):
        raise ValueError("Declaration, subject review and site grant differ.")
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
                rights.synthetic,
                envelope.synthetic,
            }
        )
        != 1
    ):
        raise SiteObservationUnavailable(
            "Both site and policy must allow the requested uses."
        )
    # Extraction binds the frozen page policy to each selected URL. Its retained
    # uses must fit the site license even after the collection window closes.
    if envelope.model_metrics and not rights.model_metrics:
        raise SiteObservationUnavailable(
            "Site license does not cover the requested model metrics."
        )
    if rights.retention_until is not None and (
        envelope.retention_until is None
        or envelope.retention_until > rights.retention_until
    ):
        raise SiteObservationUnavailable(
            "Site license does not cover the requested excerpt retention."
        )
    ends = [utc(valid_until)]
    for permission in (rights, envelope):
        if permission.expires_at is not None:
            ends.append(permission.expires_at)
        if permission.retention_until is not None:
            ends.append(permission.retention_until)
    expires = min(ends)
    if not source.observed_at <= utc(now) < expires:
        raise SiteObservationUnavailable("Observation or use window is unavailable.")
    return expires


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
    expires = authorized_until(
        source, review, site_grant, policy, now=now, valid_until=valid_until
    )
    expires = min(expires, page.certificate_not_after)
    if (
        review.final_url != page.final_url
        or review.page_sha256 != page.page_sha256
        or page.synthetic != source.synthetic
        or not page.checked_at <= now < expires
    ):
        raise SiteObservationUnavailable(
            "Checked page or certificate differs from the reviewed site."
        )
    envelope = policy.page_permission
    assert envelope is not None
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


def prepare_saved_observation(
    saved: SavedCheckContext,
    original: bytes,
    subject: ReviewedGamePage,
    site_grant: LicensedSite,
    *,
    now: datetime,
    valid_until: datetime,
) -> RequestSiteCheck | None:
    """Check active request custody and the whole upcoming use window."""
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
    if binding is None or web is None:
        return None
    expiry = authorized_until(
        binding.declaration, subject, site_grant, web, now=now, valid_until=valid_until
    )
    if expiry <= official_web_use_end(now):
        raise SiteObservationUnavailable(
            "Site verification ends within the collection window."
        )
    return binding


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
    binding = prepare_saved_observation(
        saved, original, subject, site_grant, now=now, valid_until=valid_until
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
        raise SiteObservationUnavailable(
            "Site verification ends within the collection window."
        )
    return RequestSiteReceipt(binding=binding, verification=proof)
