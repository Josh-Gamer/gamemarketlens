"""The existing Wikidata client inside the shared durable discovery operation."""

from __future__ import annotations

from game_market_intel.api.bff_trial_identity import TrialIdentityTransport
from game_market_intel.identity.wikidata_transport import (
    WikidataHttpResponse,
    WikidataIdentityClient,
    WikidataMatchEnrichmentClient,
    WikidataTransportResponseInvalidError,
)


class TrialWikidataIdentityClient:
    def __init__(
        self, discovery: TrialIdentityTransport, client: WikidataIdentityClient
    ) -> None:
        self._discovery, self._client = discovery, client

    async def search_entities(
        self, game_name: str, language: str, *, timeout_seconds: float
    ) -> WikidataHttpResponse:
        return await self._discovery._call(
            "wikidata:search",
            lambda: self._client.search_entities(
                game_name, language, timeout_seconds=timeout_seconds
            ),
        )

    async def get_match_entities(
        self, qids: tuple[str, ...], language: str, *, timeout_seconds: float
    ) -> WikidataHttpResponse:
        client = self._client
        if not isinstance(client, WikidataMatchEnrichmentClient):
            raise WikidataTransportResponseInvalidError
        return await self._discovery._call(
            "wikidata:match_enrichment",
            lambda: client.get_match_entities(
                qids, language, timeout_seconds=timeout_seconds
            ),
        )
