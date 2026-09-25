"""Synthetic observations at the approved IDs; never copied supplier content."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any, Literal

import httpx
from pydantic import AnyHttpUrl

from game_market_intel.research_reports.ids import create_research_object_id
from game_market_intel.research_reports.joint_configuration import (
    ONE_ROOT_APPROVAL,
    ONE_ROOT_CRITIC_GRANT,
    ONE_ROOT_MANIFEST,
    ONE_ROOT_OPERATION,
    JointConfiguration,
    JointOneRootAuthorization,
)
from game_market_intel.research_reports.joint_contract import (
    STREAMS,
    JointScope,
    Stream,
)
from game_market_intel.research_reports.models import (
    ResearchObject,
    ResearchObjectInput,
)
from tools.verification.joint_fixtures import JointFixtures
from tools.verification.steam_store_fixtures import StoreFixture

if TYPE_CHECKING:
    from test_joint_game_evidence import NOW, scope
else:
    from tests.unit.test_joint_game_evidence import NOW, scope


type CriticMethod = Literal["official_cross_id", "author_confirmed_candidate"]


def hk_scope(
    method: CriticMethod = "author_confirmed_candidate", *, now: datetime = NOW
) -> JointScope:
    data = scope(STREAMS).model_dump()
    original = ResearchObjectInput(
        title="Hollow Knight",
        canonical_source="IGDB",
        canonical_source_id="14593",
        canonical_url=AnyHttpUrl("https://www.igdb.com/games/hollow-knight"),
        revision=1,
    )
    data["research_object"] = ResearchObject(
        **original.model_dump(), research_object_id=create_research_object_id(original)
    ).model_dump()
    identities = {
        "igdb": "14593",
        "steam_store": "367520",
        "steam_reviews": "367520",
        "opencritic": "4002",
    }
    for binding in data["bindings"]:
        binding["provider_id"] = identities.get(
            binding["stream"], binding["provider_id"]
        )
        if binding["stream"] == "opencritic":
            binding.update(
                method=method,
                game_type="unknown",
                evidence_references=("synthetic:binding", ONE_ROOT_APPROVAL),
            )
    for use in data["use_versions"]:
        use["retention_until"] = now + timedelta(days=1)
        if use["stream"] == "opencritic":
            use["version"] = ONE_ROOT_APPROVAL + ":opencritic"
    return JointScope.model_validate(data)


def hk_configuration(selected: JointScope) -> JointConfiguration:
    return JointConfiguration(
        manifest_id=ONE_ROOT_MANIFEST,
        scope=selected,
        configured_streams=STREAMS,
        one_root=JointOneRootAuthorization(
            approval_reference="r4-joint-hk-20260926-one-root-v1",
            operation_id=ONE_ROOT_OPERATION,
            scope_sha256=selected.sha256,
            opencritic_grant_id=ONE_ROOT_CRITIC_GRANT,
            author_confirmed=True,
            allow_missing_game_type=True,
        ),
    )


class HollowKnightFixtures(JointFixtures):
    def __init__(self, *, cross_id: str | None = None) -> None:
        super().__init__()
        self.critic.title, self.critic.igdb_id = "Hollow Knight", 14593
        self.critic.app_id, self.critic.game_id = 367520, 4002
        self.critic.detail.update(
            id=4002,
            name="Hollow Knight",
            type=None,
            url="https://opencritic.com/game/4002/synthetic-hollow-knight",
        )
        self.critic.detail.pop("steamId")
        if cross_id is not None:
            self.critic.detail["steamId"] = cross_id
        self.critic.high = [self.critic.review(1, 90, "Synthetic exploration finding.")]
        self.critic.low = [self.critic.review(2, 40, "Synthetic pacing finding.")]
        self.itad.title, self.itad.igdb_id, self.itad.app_id = (
            "Hollow Knight",
            14593,
            367520,
        )
        self.itad.lookup["game"]["title"] = "Hollow Knight"
        self.itad.info.update(title="Hollow Knight", appid=367520)
        self.store = StoreFixture("Hollow Knight", 14593, 367520)

    def transport(self, stream: Stream) -> httpx.MockTransport:
        base = super().transport(stream)

        async def wire(request: httpx.Request) -> httpx.Response:
            if stream == "igdb" and request.url.host == "api.igdb.com":
                self.requests.append((stream, request.method, request.url.path))
                assert "where id = 14593;" in request.content.decode("utf-8")
                return httpx.Response(200, json=self.itad.bound_payload())
            response = await base.handle_async_request(request)
            if stream == "wikidata" and request.url.params["props"] != "labels":
                body: dict[str, Any] = response.json()
                claims = body["entities"]["Q42"]["claims"]
                for prop, value in (("P5794", "14593"), ("P1733", "367520")):
                    claims[prop] = [
                        {
                            "mainsnak": {
                                "snaktype": "value",
                                "property": prop,
                                "datatype": "external-id",
                                "datavalue": {"value": value, "type": "string"},
                            },
                            "type": "statement",
                            "rank": "normal",
                        }
                    ]
                return httpx.Response(200, json=body)
            return response

        return httpx.MockTransport(wire)
