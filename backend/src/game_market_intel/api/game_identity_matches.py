"""Bounded API constants for provider-neutral identity matching."""

from game_market_intel.identity.game_match_models import (
    MAX_GAME_IDENTITY_MATCH_RESPONSE_BYTES,
)

GAME_IDENTITY_MATCH_RESOLVE_PATH = "/api/game-identities/matches/resolve"

__all__ = [
    "GAME_IDENTITY_MATCH_RESOLVE_PATH",
    "MAX_GAME_IDENTITY_MATCH_RESPONSE_BYTES",
]
