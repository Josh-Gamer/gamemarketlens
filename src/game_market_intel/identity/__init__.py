"""Bounded identity-only resolver domain and transport."""

from game_market_intel.identity.igdb import IgdbIdentityAdapter
from game_market_intel.identity.models import (
    IdentityResolveRequest,
    IgdbIdIdentityRequest,
    NameIdentityRequest,
)
from game_market_intel.identity.service import (
    IdentityCredentials,
    IdentityResolverService,
    IdentityServiceError,
    IdentityServiceResult,
)
from game_market_intel.identity.transport import (
    HttpxIgdbIdentityTransport,
    IdentityTransport,
)

__all__ = [
    "HttpxIgdbIdentityTransport",
    "IdentityCredentials",
    "IdentityResolveRequest",
    "IdentityResolverService",
    "IdentityServiceError",
    "IdentityServiceResult",
    "IdentityTransport",
    "IgdbIdIdentityRequest",
    "IgdbIdentityAdapter",
    "NameIdentityRequest",
]
