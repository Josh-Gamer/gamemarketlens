"""Synthetic large entity response; no live provider traffic."""

import json
from typing import TYPE_CHECKING

import httpx

from game_market_intel.research_reports.joint_contract import Stream

if TYPE_CHECKING:
    from tools.verification.joint_fixtures import JointFixtures as TrialFixtures
else:
    from tools.verification.research_trial_http import TrialFixtures


class LargeWikidataFixtures(TrialFixtures):
    def __init__(self, size: int) -> None:
        super().__init__()
        self.entity_size = size

    def transport(self, stream: Stream) -> httpx.MockTransport:
        inner = super().transport(stream)

        async def wire(request: httpx.Request) -> httpx.Response:
            response = await inner.handle_async_request(request)
            if (
                stream == "wikidata"
                and request.url.params.get("props") != "labels"
                and response.status_code == 200
            ):
                payload = json.loads(await response.aread())
                payload["entities"]["Q42"]["claims"]["P31"] = [
                    {
                        "type": "statement",
                        "rank": "normal",
                        "mainsnak": {
                            "property": "P31",
                            "snaktype": "value",
                            "datatype": "wikibase-item",
                            "datavalue": {
                                "type": "wikibase-entityid",
                                "value": {
                                    "entity-type": "item",
                                    "numeric-id": 7889,
                                    "id": "Q7889",
                                },
                            },
                        },
                    }
                ]
                body = json.dumps(payload).encode("utf-8")
                assert len(body) < self.entity_size
                await response.aclose()
                return httpx.Response(
                    200,
                    content=body + b" " * (self.entity_size - len(body)),
                    headers={"Content-Type": "application/json"},
                )
            return response

        return httpx.MockTransport(wire)
