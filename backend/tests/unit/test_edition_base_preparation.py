"""Preparation preserves edition identity and verifies each inherited source subject."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

import httpx
import pytest
from pydantic import SecretStr

from game_market_intel.api.bff_trial_runtime import BffTrialResearch
from game_market_intel.identity.service import IdentityCredentials
from game_market_intel.identity.transport import IdentityHttpResponse
from game_market_intel.research_reports.joint_contract import (
    STREAMS,
    JointScope,
    Stream,
)
from game_market_intel.research_reports.trial_policy import (
    ResearchTrialConfiguration,
    TrialSelection,
)
from game_market_intel.services.joint_game_evidence import JointCollectorResources
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.storage.postgresql.research_trial import TrialPermissions
from game_market_intel.storage.postgresql.research_trial_configuration import (
    TrialSourceUse,
)
from tools.verification.itad_fixtures import KEY as ITAD_KEY
from tools.verification.joint_fixtures import JointFixtures
from tools.verification.metadata_research_sources import MetadataTransport
from tools.verification.opencritic_fixtures import KEY as CRITIC_KEY

if TYPE_CHECKING:
    import test_edition_base as edition
    import test_private_source_failures as service
    import test_research_trial_policy as policy
    import test_wikidata_critic_binding as critic
    from test_research_trial_transport import Admission
else:
    from tests.unit import test_edition_base as edition
    from tests.unit import test_private_source_failures as service
    from tests.unit import test_research_trial_policy as policy
    from tests.unit import test_wikidata_critic_binding as critic
    from tests.unit.test_research_trial_transport import Admission


class Fixtures(JointFixtures):
    def transport(self, stream: Stream) -> httpx.MockTransport:
        inner = super().transport(stream)

        async def wire(request: httpx.Request) -> httpx.Response:
            if stream == "opencritic" and request.url.path == "/game/search":
                assert request.url.params["criteria"] == "Clockwork Orchard"
                self.requests.append((stream, request.method, request.url.path))
                return httpx.Response(
                    200, json=[{"id": 42, "name": "Clockwork Orchard"}]
                )
            return await inner.handle_async_request(request)

        return httpx.MockTransport(wire)


class Transport(MetadataTransport):
    def __init__(
        self, fixtures: JointFixtures, wiki: bool, bundle: bool = False
    ) -> None:
        super().__init__("Clockwork Orchard: Deluxe Edition", 200, "Q42")
        self.fixtures, self.wiki, self.bundle = fixtures, wiki, bundle
        self.queries: list[str] = []

    async def query_games(
        self, client_id: str, token: str, query: str, *, timeout_seconds: float
    ) -> IdentityHttpResponse:
        self.queries.append(query)
        reverse = "where bundles = (200)" in query
        assert reverse and self.bundle or "where id = 200" in query
        row = edition.identity_row()
        parent = self.fixtures.itad.bound_payload()[0]
        row["version_parent"] = {
            "id": parent["id"],
            "name": parent["name"],
            "slug": "synthetic-quest",
            "game_type": {"type": "Main Game"},
            "external_games": parent["external_games"],
        }
        if self.wiki:
            row["version_parent"]["external_games"].append(
                {"uid": "Q42", "external_game_source": {"name": "Wikidata"}}
            )
        if self.bundle:
            bundle_base = row.pop("version_parent")
            row.pop("version_title")
            row["game_type"] = {"type": "Bundle"}
            bundle_base["bundles"] = [200]
            return self.response([bundle_base] if reverse else [row])
        return self.response([row])


def prepare_scope(
    wiki: bool,
    bundle: bool,
    catalog_title: str | None = None,
) -> JointScope:
    fixtures, calls = Fixtures(), Admission()
    if catalog_title is not None:
        fixtures.itad.lookup["game"]["title"] = catalog_title
        fixtures.itad.info["title"] = catalog_title
    transport = Transport(fixtures, wiki, bundle)
    saved: list[JointScope] = []
    window = policy.window().model_copy(
        update={"version": "private-research-v2", "retention_until": None}
    )
    permissions = TrialPermissions(
        outcome="available",
        providers=("igdb", "wikidata", "steam", "opencritic", "itad"),
        retention_until=None,
        use_versions=tuple(
            TrialSourceUse.model_validate(u.model_dump(exclude={"retention_until"}))
            for u in service.Admission().scope.use_versions
        ),
    )
    resources = JointCollectorResources(
        STREAMS,
        critic_key=lambda: SecretStr(CRITIC_KEY),
        itad_key=lambda: SecretStr(ITAD_KEY),
        synthetic=True,
        transport_factory=fixtures.transport,
    )
    value = SimpleNamespace(
        require_owner=lambda owner: None,
        reviewed_search=None,
        serial_search=None,
        configuration=ResearchTrialConfiguration(
            version="private-research-v2",
            trial_id=policy.TRIAL,
            owner_user_id=policy.OWNER,
        ),
        admission=SimpleNamespace(
            discovery=calls.discovery,
            window=lambda owner: window,
            permissions=lambda owner: permissions,
            revision=lambda owner: 1,
            prepare=lambda owner, scope: saved.append(scope),
            manifest=lambda *args, **kwargs: SimpleNamespace(
                verified_at=policy.NOW, expires_at=policy.NOW + timedelta(hours=1)
            ),
        ),
        keys=SimpleNamespace(
            configured=lambda stream: True,
            igdb=lambda: IdentityCredentials("synthetic-client", "synthetic-secret"),
        ),
        identity_transport=transport,
        wikidata_identity=critic.Wiki("igdb"),
        resources=resources,
        clock=lambda: policy.NOW,
        monotonic=lambda: 0,
        observation=None,
        source_gate=SourceAcquisitionGate(),
    )
    runtime = cast(BffTrialResearch, value)
    value.identity = lambda owner, **kwargs: BffTrialResearch.identity(
        runtime, owner, **kwargs
    )
    result = asyncio.run(
        BffTrialResearch.prepare(
            runtime,
            policy.OWNER,
            TrialSelection(igdb_id=200, selected_title=transport.title, language="en"),
        )
    )
    assert len(transport.queries) == (2 if bundle else 1)
    assert len(saved) == 1
    assert result.edition_base == saved[0].edition_base
    assert result.edition_base is not None
    assert bool(result.edition_base.bundle_members) is bundle
    assert result.edition_base and result.edition_base.igdb_id == 1950
    assert saved[0].research_object.title == transport.title
    expected = set(STREAMS) - (set() if wiki else {"wikidata"})
    if bundle and catalog_title is not None:
        expected.remove("itad")
        assert [(e.stream, e.reason) for e in result.binding_exclusions] == [
            ("itad", "identity_conflict")
        ]
    else:
        assert not result.binding_exclusions
    assert set(result.bound_streams or ()) == expected
    assert result.steam_candidate
    assert result.steam_candidate.title == "Clockwork Orchard"
    assert result.steam_candidate.binding.provider_id == "123456"
    for binding in saved[0].bindings[1:]:
        assert binding.selected_title == "Clockwork Orchard"
        assert set(result.edition_base.evidence_references).issubset(
            binding.evidence_references
        )
    critic_requests = [s for s, _, _ in fixtures.requests if s == "opencritic"]
    assert bool(critic_requests) is not wiki
    assert not any(
        values["failed"] for action, values in calls.calls if action == "close"
    )
    store = next(b for b in saved[0].bindings if b.stream == "steam_store")
    assert store.verified_title_aliases == (
        (catalog_title,) if catalog_title is not None and not bundle else ()
    )
    return saved[0]


@pytest.mark.parametrize("wiki", [False, True])
@pytest.mark.parametrize("bundle", [False, True])
@pytest.mark.parametrize("catalog_title", [None, "Clockwork Orchard™ - GOTY Edition"])
def test_preparation_uses_verified_base_subject_for_auxiliary_discovery(
    wiki: bool, bundle: bool, catalog_title: str | None
) -> None:
    prepare_scope(wiki, bundle, catalog_title)
