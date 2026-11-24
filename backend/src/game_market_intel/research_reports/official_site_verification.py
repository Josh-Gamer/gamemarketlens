"""Evidence for using the exact HTTPS counterpart of a provider declaration.

Only the policy owner or the admitted source verifier may supply these checks.
A provider URL, a successful TLS connection and permission to quote a page
each establish a different fact.
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Literal, Self
from uuid import UUID, uuid5

from pydantic import Field, field_validator, model_validator

from game_market_intel.research_reports.joint_contract import JointScope, digest, utc
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.sources.itad_projection import Closed
from game_market_intel.sources.official_site_metadata import https_candidate

if TYPE_CHECKING:
    from game_market_intel.daily_product_usage import SavedProductOriginal
    from game_market_intel.research_reports.joint_contract import JointSourceRecord
    from game_market_intel.research_reports.product_execution import (
        ProductExecutionContext,
    )
    from game_market_intel.research_reports.uniform_research_policy import (
        UniformOfficialWebPolicy,
    )


class DeclaredGameSite(Closed):
    identity_stream: Literal["steam_store", "igdb", "wikidata"]
    provider_source_id: str = Field(pattern=r"^Q?[1-9][0-9]{0,15}$")
    declared_url: str = Field(min_length=1, max_length=2048)
    source_sha256: Hash
    observed_at: datetime
    synthetic: bool

    _utc = field_validator("observed_at")(utc)


class ReviewedGamePage(Closed):
    identity_stream: Literal["steam_store", "igdb", "wikidata"]
    provider_source_id: str = Field(pattern=r"^Q?[1-9][0-9]{0,15}$")
    final_url: str = Field(min_length=1, max_length=2048)
    page_sha256: Hash
    subject_evidence_sha256: Hash
    synthetic: bool


class RequestSiteCheck(Closed):
    owner_user_id: UUID
    attempt_id: UUID
    request_sha256: Hash
    operation_id: UUID
    plan_sha256: Hash
    original_sha256: Hash
    report_id: str = Field(pattern=r"^report-[0-9a-f]{12}$")
    source_id: str = Field(pattern=r"^src-[0-9a-f]{12}$")
    locator: str = Field(min_length=1, max_length=100)
    declaration: DeclaredGameSite

    @staticmethod
    def for_request(owner: UUID, attempt: UUID) -> UUID:
        return uuid5(owner, f"official-site-check-v1:{attempt}")


class VerifiedOfficialSite(Closed):
    identity_stream: Literal["steam_store", "igdb", "wikidata"]
    provider_source_id: str = Field(pattern=r"^(?:Q)?[1-9][0-9]{0,15}$")
    declared_url: str = Field(min_length=1, max_length=2048)
    final_url: str = Field(min_length=1, max_length=2048)
    checked_at: datetime
    valid_until: datetime
    certificate_not_after: datetime
    certificate_sha256: Hash
    site_permission_sha256: Hash
    page_permission_sha256: Hash
    page_sha256: Hash
    subject_evidence_sha256: Hash
    authorization_reference: str = Field(min_length=1, max_length=160)
    synthetic: bool

    _utc = field_validator("checked_at", "valid_until", "certificate_not_after")(utc)

    @model_validator(mode="after")
    def exact_target(self) -> Self:
        if (
            (self.identity_stream == "wikidata")
            != self.provider_source_id.startswith("Q")
            or self.final_url != https_candidate(self.declared_url)
            or not self.checked_at < self.valid_until <= self.certificate_not_after
        ):
            raise ValueError("Invalid official-site verification.")
        return self

    def covers_game(self, scope: JointScope) -> bool:
        return any(
            binding.stream == self.identity_stream
            and binding.provider_id == self.provider_source_id
            and scope.base_for(binding.stream) is None
            for binding in scope.bindings
        )


class RequestSiteReceipt(Closed):
    binding: RequestSiteCheck
    verification: VerifiedOfficialSite

    @model_validator(mode="after")
    def matches_declaration(self) -> Self:
        binding, proof = self.binding, self.verification
        source = binding.declaration
        operation = binding.for_request(binding.owner_user_id, binding.attempt_id)
        if (
            binding.operation_id != operation
            or source.identity_stream != proof.identity_stream
            or source.provider_source_id != proof.provider_source_id
            or source.declared_url != proof.declared_url
            or source.synthetic != proof.synthetic
            or source.observed_at > proof.checked_at
        ):
            raise ValueError("Site receipt differs from its saved declaration.")
        return self

    def require_request(
        self,
        context: ProductExecutionContext,
        plan_sha256: str,
        original: SavedProductOriginal | None,
        policy: UniformOfficialWebPolicy,
    ) -> None:
        binding, proof, page = self.binding, self.verification, policy.page_permission
        if (
            binding.owner_user_id != context.owner_user_id
            or binding.attempt_id != context.attempt_id
            or binding.request_sha256 != context.request_sha256
            or binding.plan_sha256 != plan_sha256
            or original is None
            or binding.report_id != original.report_id
            or binding.original_sha256 != original.content_sha256
            or proof.checked_at < original.bound_at
            or policy.host_sources != "verified-official-sites-v3"
            or page is None
            or proof.synthetic != page.synthetic
            or proof.authorization_reference != page.authorization_reference
            or proof.page_permission_sha256 != digest(page.model_dump(mode="json"))
        ):
            raise ValueError("Saved site receipt differs from this request or grant.")

    def matches_reference(
        self, source: JointSourceRecord, locator: str, url: str
    ) -> bool:
        binding, declaration = self.binding, self.binding.declaration
        return (
            binding.source_id == source.source_id
            and binding.locator == locator
            and declaration.identity_stream == source.stream
            and declaration.provider_source_id == source.provider_source_id
            and declaration.source_sha256 == source.content_sha256
            and declaration.observed_at == source.retrieved_at
            and declaration.synthetic == source.synthetic
            and declaration.declared_url == url
        )
