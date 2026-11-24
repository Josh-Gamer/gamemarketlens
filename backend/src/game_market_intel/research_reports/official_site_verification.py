"""Evidence for using the exact HTTPS counterpart of a provider declaration.

Only the policy owner or the admitted source verifier may supply these checks.
A provider URL, a successful TLS connection and permission to quote a page
each establish a different fact.
"""

from datetime import datetime
from typing import Literal, Self

from pydantic import Field, field_validator, model_validator

from game_market_intel.research_reports.joint_contract import JointScope, utc
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.sources.itad_projection import Closed
from game_market_intel.sources.official_site_metadata import https_candidate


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
