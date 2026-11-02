"""Compact language custody beside, never duplicating, saved C identities."""

from __future__ import annotations

from pydantic import Field

from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.sources.igdb_language_profile import (
    LanguageProfileRequest,
    LanguageProfileUse,
    RetainedLanguageProfile,
)
from game_market_intel.sources.igdb_language_support import IgdbLanguageSupports
from game_market_intel.sources.igdb_multiplayer_modes import IgdbMultiplayerModes
from game_market_intel.sources.igdb_news_identity import RetainedNewsIdentity
from game_market_intel.sources.itad_projection import Closed


class CompetitionLanguageProfile(Closed):
    """Join only to the exact saved identity and reuse its full custody checks."""

    request: LanguageProfileRequest
    identity_sha256: Hash
    coverage: IgdbLanguageSupports
    use: LanguageProfileUse
    content_sha256: Hash
    multiplayer: IgdbMultiplayerModes | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    @classmethod
    def from_retained(
        cls, source: RetainedLanguageProfile
    ) -> CompetitionLanguageProfile:
        return cls(
            request=source.request,
            identity_sha256=source.identity.sha256,
            coverage=source.coverage,
            use=source.use,
            content_sha256=source.content_sha256,
            multiplayer=source.multiplayer,
        )

    def bind(self, identity: RetainedNewsIdentity) -> RetainedLanguageProfile:
        if identity.sha256 != self.identity_sha256:
            raise ValueError("Language custody references another saved identity.")
        return RetainedLanguageProfile(
            version="retained-igdb-language-profile-v2"
            if self.request.includes_play_structure
            else "retained-igdb-language-profile-v1",
            request=self.request,
            identity=identity,
            coverage=self.coverage,
            use=self.use,
            content_sha256=self.content_sha256,
            multiplayer=self.multiplayer,
        )
