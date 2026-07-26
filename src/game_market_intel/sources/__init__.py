"""Bounded source-specific candidate intake clients."""

from game_market_intel.sources.steam_news import (
    HttpxSteamNewsClient,
    SteamNewsClient,
    SteamNewsFetchRequest,
    SteamNewsOperationResult,
    fetch_steam_news_candidates,
)

__all__ = [
    "HttpxSteamNewsClient",
    "SteamNewsClient",
    "SteamNewsFetchRequest",
    "SteamNewsOperationResult",
    "fetch_steam_news_candidates",
]
