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
from game_market_intel.identity.wikidata import (
    WikidataIdentityService,
    WikidataIdentityServiceError,
    WikidataIdentityServiceResult,
)
from game_market_intel.identity.wikidata_models import WikidataIdentityResolveRequest
from game_market_intel.identity.wikidata_transport import (
    HttpxWikidataIdentityClient,
    WikidataIdentityClient,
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
    "HttpxWikidataIdentityClient",
    "WikidataIdentityClient",
    "WikidataIdentityResolveRequest",
    "WikidataIdentityService",
    "WikidataIdentityServiceError",
    "WikidataIdentityServiceResult",
]
