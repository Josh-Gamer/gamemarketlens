"""Synthetic delayed HTTP beneath the actual source dispatch/permission boundary."""

from __future__ import annotations

import asyncio
import time

import httpx

from game_market_intel.authentication.business_session import current_authorization
from game_market_intel.services.durable_source_scheduler import current_source_turn
from tools.verification.metadata_research_sources import MetadataTransport
from tools.verification.private_research_failures import PrivateFixtures
from tools.verification.source_turn_observer import read_running_turn


class GameWikidata(MetadataTransport):
    def __init__(self):
        super().__init__("Clockwork Orchard", 1950, "Q42")
        self.related = True

    def wikidata_payload(self):
        value = super().wikidata_payload()
        value["entities"]["Q42"]["claims"]["P31"] = [
            {
                "type": "statement",
                "rank": "normal",
                "mainsnak": {
                    "snaktype": "value",
                    "property": "P31",
                    "datatype": "wikibase-item",
                    "datavalue": {
                        "type": "wikibase-entityid",
                        "value": {
                            "entity-type": "item",
                            "id": "Q7889",
                            "numeric-id": 7889,
                        },
                    },
                },
            }
        ]
        return value


class InteractiveSources(PrivateFixtures):
    def __init__(self, admin):
        super().__init__()
        self.admin = admin
        self.wikidata = GameWikidata()
        self.started = asyncio.Event()
        self.slow_turn = None
        self.events = []
        self.active = {}
        self.peak = 0
        self.enabled = False
        self.pause_preparation = False
        self.preparation_started = asyncio.Event()
        self.preparation_release = asyncio.Event()

    def transport(self, stream):
        original = super().transport(stream)

        async def wire(request):
            proof = current_authorization()
            assert proof is not None
            turn = current_source_turn(proof.owner)
            assert turn is not None

            owner = proof.owner
            provider = "steam" if stream.startswith("steam_") else stream
            purpose = await read_running_turn(self.admin, turn, owner, provider)
            assert provider not in self.active, self.active
            self.active[provider] = str(turn)
            self.peak = max(self.peak, len(self.active))
            assert self.peak <= 2
            event = {
                "owner": str(owner),
                "turn": str(turn),
                "stream": stream,
                "purpose": purpose,
                "path": request.url.path,
                "start": time.monotonic(),
            }
            self.events.append(event)
            try:
                if (
                    self.pause_preparation
                    and purpose == "prepare"
                    and stream == "opencritic"
                ):
                    self.preparation_started.set()
                    await self.preparation_release.wait()
                if self.enabled and purpose == "report" and stream == "steam_reviews":
                    if self.slow_turn is None:
                        self.slow_turn = turn
                    if turn == self.slow_turn:
                        self.started.set()
                        # Four separately bounded responses, each within its HTTP
                        # timeout, together exceed the predecessor 10s outer wait.
                        await asyncio.sleep(3.2)
                return await original.handle_async_request(request)
            finally:
                event["finish"] = time.monotonic()
                del self.active[provider]

        return httpx.MockTransport(wire)
