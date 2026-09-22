"""Task-only raw metadata fixtures; every source/model boundary is fake."""

from __future__ import annotations

import hashlib
import json
from typing import TYPE_CHECKING, Any

from game_market_intel.identity.transport import (
    IdentityHttpResponse,
    IdentityTransportTimeoutError,
)
from game_market_intel.identity.wikidata_transport import WikidataHttpResponse
from game_market_intel.research_reports.controlled_research import current_cost_policy
from game_market_intel.sources.wikidata_game_profile import (
    WikidataGameProfileHttpResponse,
    WikidataGameProfileTransportTimeoutError,
)

if TYPE_CHECKING:
    import test_bff_direct_research_runtime as fixtures
    from test_research_cost_luna import luna_model
else:
    from tests.unit import test_bff_direct_research_runtime as fixtures
    from tests.unit.test_research_cost_luna import luna_model


class MetadataTransport(fixtures.SyntheticIdentityTransport):
    def __init__(self, title: str, igdb_id: int, qid: str) -> None:
        super().__init__(fixtures.SyntheticSources())
        self.title, self.igdb_id, self.qid = title, igdb_id, qid
        self.failure = ""
        self.optional_text = True
        self.related = False

    def igdb_payload(self) -> list[dict[str, Any]]:
        value = fixtures.igdb_payload()
        value[0].update(id=self.igdb_id, name=self.title)
        if not self.optional_text:
            value[0].update(summary=None, storyline=None)
        return value

    def wikidata_payload(self) -> dict[str, Any]:
        if TYPE_CHECKING:
            from test_backend_selected_igdb_wikidata_report_api import (
                _external_id,
                _qualifier,
                _statement,
                _time_value,
            )
        else:
            from tests.integration.test_backend_selected_igdb_wikidata_report_api import (  # noqa: E501
                _external_id,
                _qualifier,
                _statement,
                _time_value,
            )

        value = fixtures.wikidata_payload()
        entity = value["entities"].pop("Q42")
        entity["id"] = self.qid
        entity["labels"]["en"]["value"] = self.title
        if not self.optional_text:
            entity["descriptions"] = {}
        if self.related or self.failure == "relation":
            entity["claims"]["P5794"] = [
                _statement(
                    "P5794",
                    "external-id",
                    _external_id("synthetic-quest"),
                    qualifiers={
                        "P9043": [
                            _qualifier(
                                "P9043",
                                "external-id",
                                _external_id(
                                    str(
                                        self.igdb_id
                                        + (1 if self.failure == "relation" else 0)
                                    )
                                ),
                            )
                        ]
                    },
                )
            ]
            entity["claims"]["P577"] = [
                _statement("P577", "time", _time_value("+2024-01-01T00:00:00Z"))
            ]
        value["entities"][self.qid] = entity
        return value

    async def query_games(
        self, client_id: str, token: str, query: str, *, timeout_seconds: float
    ) -> IdentityHttpResponse:
        profile = query.startswith("where id =")
        await self.sources.observe("igdb_profile" if profile else "identity_igdb")
        if profile and self.failure in {"igdb_timeout", "both"}:
            raise IdentityTransportTimeoutError()
        if profile and self.failure == "igdb_429":
            return IdentityHttpResponse(429, "application/json", "2", b"{}")
        if profile and self.failure == "igdb_invalid":
            return IdentityHttpResponse(200, "application/json", "1", b"{")
        value = self.igdb_payload()
        if profile and self.failure == "igdb_id":
            value[0]["id"] += 1
        return self.response(value)

    async def search_entities(
        self, game_name: str, language: str, *, timeout_seconds: float
    ) -> WikidataHttpResponse:
        await self.sources.observe("identity_wikidata")
        body = json.dumps(
            {
                "search": [
                    {
                        "id": self.qid,
                        "label": self.title,
                        "description": "synthetic video game",
                    }
                ]
            }
        ).encode()
        return WikidataHttpResponse(
            200, "application/json", str(len(body)), False, body
        )

    async def get_match_entities(
        self, qids: tuple[str, ...], language: str, *, timeout_seconds: float
    ) -> WikidataHttpResponse:
        await self.sources.observe("identity_enrichment")
        body = json.dumps(self.wikidata_payload()).encode()
        return WikidataHttpResponse(
            200, "application/json", str(len(body)), False, body
        )

    async def get_entity(
        self, qid: str, language: str, *, timeout_seconds: float
    ) -> WikidataGameProfileHttpResponse:
        await self.sources.observe("wikidata_profile")
        if self.failure in {"wikidata_timeout", "both"}:
            raise WikidataGameProfileTransportTimeoutError()
        if self.failure == "wikidata_429":
            return WikidataGameProfileHttpResponse(
                429, "application/json", "2", True, b"{}"
            )
        if self.failure == "wikidata_invalid":
            return WikidataGameProfileHttpResponse(
                200, "application/json", "1", False, b"{"
            )
        value = self.wikidata_payload()
        if self.failure == "wikidata_id":
            value["entities"][self.qid]["id"] = "Q999999"
        body = json.dumps(value).encode()
        return WikidataGameProfileHttpResponse(
            200, "application/json", str(len(body)), False, body
        )

    async def get_linked_item_labels(
        self, qids: tuple[str, ...], language: str, *, timeout_seconds: float
    ) -> WikidataGameProfileHttpResponse:
        raise AssertionError("These fixtures contain no linked-item labels")

    async def fetch_product_page(self, app_id: int) -> Any:
        raise AssertionError("Metadata cannot dispatch Steam")

    async def fetch_reviews(self, *args: Any, **kwargs: Any) -> Any:
        raise AssertionError("Metadata cannot dispatch reviews")

    def selected(self, family: str, *, strong: bool = False) -> dict[str, Any]:
        from typing import cast

        request = fixtures.selected_request(cast(Any, family))
        request["selected_title"] = self.title
        if family == "igdb":
            request["igdb_id"] = self.igdb_id
        elif family == "wikidata":
            request["wikidata_qid"] = self.qid
        elif family == "combined":
            members = request["member_source_references"]
            members[0].update(
                provider_record_id=self.qid, selected_record_title=self.title
            )
            members[1].update(
                provider_record_id=self.igdb_id, selected_record_title=self.title
            )
            if strong:
                request["match_classification"] = "strong_match"
                payload = {
                    "schema": "g11a-match-v1",
                    "aggregation_revision": request["aggregation_revision"],
                    "classification": "strong_match",
                    "member_record_ids": sorted(item["record_id"] for item in members),
                }
                request["selected_match_id"] = (
                    "gim-"
                    + hashlib.sha256(
                        json.dumps(
                            payload,
                            ensure_ascii=False,
                            sort_keys=True,
                            separators=(",", ":"),
                        ).encode()
                    ).hexdigest()[:12]
                )
        return request


def metadata_model() -> Any:
    model = luna_model()
    model.costs.policy = current_cost_policy(synthetic=True)
    model.close = lambda: None  # type: ignore[attr-defined]
    return model
