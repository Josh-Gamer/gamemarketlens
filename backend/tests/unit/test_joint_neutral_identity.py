"""Provider-neutral joint evidence with real parsers and synthetic HTTP only."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Callable
from datetime import timedelta
from typing import TYPE_CHECKING, Any, Literal

import httpx
import pytest
from pydantic import AnyHttpUrl, ValidationError

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.identity.service import IdentityCredentials
from game_market_intel.research_reports.ids import create_research_object_id
from game_market_intel.research_reports.joint_contract import (
    STREAMS,
    JointBinding,
    JointIdentityManifest,
    JointScope,
    JointStop,
    Stream,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.models import (
    ResearchObject,
    ResearchObjectInput,
)
from game_market_intel.services.joint_game_evidence import (
    JointCollectorResources,
    JointGameEvidenceService,
    JointInsufficientResult,
)
from game_market_intel.storage.postgresql.joint_sources import JointRun
from tools.verification.joint_fixtures import JointFixtures as EvidenceFixtures

if TYPE_CHECKING:
    from test_joint_game_evidence import (
        GRANT,
        MANIFEST,
        NOW,
        OWNER,
        RUN,
        Model,
        SyntheticAdmission,
        manifest,
        proof,
        scope,
    )
else:
    from tests.unit.test_joint_game_evidence import (
        GRANT,
        MANIFEST,
        NOW,
        OWNER,
        RUN,
        Model,
        SyntheticAdmission,
        manifest,
        proof,
        scope,
    )


class JointFixtures(EvidenceFixtures):
    """Add explicit game identity to the older evidence-only fixture."""

    def transport(self, stream: Stream) -> httpx.MockTransport:
        base = super().transport(stream)

        async def wire(request: httpx.Request) -> httpx.Response:
            response = await base.handle_async_request(request)
            if (
                stream == "wikidata"
                and response.status_code == 200
                and request.url.params["props"] != "labels"
            ):
                data = response.json()
                data["entities"]["Q42"]["claims"]["P31"] = [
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
                                    "numeric-id": 7889,
                                    "id": "Q7889",
                                },
                            },
                        },
                    }
                ]
                return httpx.Response(200, json=data)
            return response

        return httpx.MockTransport(wire)


def neutral_scope(
    source: Literal["Wikidata", "Steam"], *, auxiliary_igdb: bool = False
) -> JointScope:
    original = scope(STREAMS)
    stream: Stream = "wikidata" if source == "Wikidata" else "steam_store"
    identity = "Q42" if source == "Wikidata" else "123456"
    url = (
        "https://www.wikidata.org/wiki/Q42"
        if source == "Wikidata"
        else "https://store.steampowered.com/app/123456/"
    )
    obj = ResearchObjectInput(
        title="Clockwork Orchard",
        canonical_source=source,
        canonical_source_id=identity,
        canonical_url=AnyHttpUrl(url),
        revision=1,
    )
    retained: list[JointBinding] = []
    for binding in original.bindings:
        if binding.stream == stream:
            retained.append(
                JointBinding(
                    **{
                        **binding.model_dump(),
                        "method": (
                            "canonical_wikidata"
                            if source == "Wikidata"
                            else "canonical_steam"
                        ),
                    }
                )
            )
        elif source == "Steam" and binding.stream == "steam_reviews":
            retained.append(binding)
        elif auxiliary_igdb and binding.stream == "igdb":
            retained.append(
                JointBinding(
                    **{
                        **binding.model_dump(),
                        "method": "official_cross_id",
                        "selected_title": "Clockwork Orchard",
                    }
                )
            )
    return JointScope(
        **{
            **original.model_dump(),
            "research_object": ResearchObject(
                **obj.model_dump(), research_object_id=create_research_object_id(obj)
            ),
            "bindings": tuple(retained),
        }
    )


class NeutralAdmission(SyntheticAdmission):
    def command(self, run: JointRun, action: str, **kwargs: Any) -> dict[str, Any]:
        if action in {"exclude", "renew"}:
            self.actions.append(action)
            return {"outcome": "excluded" if action == "exclude" else "renewed"}
        return super().command(run, action, **kwargs)


def run_neutral(
    selected: JointScope,
    fixtures: JointFixtures,
    *,
    expiry: JointIdentityManifest | None = None,
    transport: Callable[[Stream], httpx.AsyncBaseTransport] | None = None,
    model: Model | None = None,
) -> tuple[JointReportExport | JointInsufficientResult, NeutralAdmission, Model]:
    admission = NeutralAdmission(selected)
    model = model or Model()
    resources = JointCollectorResources(
        configured_streams=STREAMS,
        igdb_credentials=lambda: IdentityCredentials(
            "synthetic-client", "synthetic-secret"
        ),
        synthetic=True,
        transport_factory=transport or fixtures.transport,
    )
    service = JointGameEvidenceService(
        admission, resources, clock=lambda: NOW, auxiliary_conflicts=True
    )
    with authorization_scope(proof()):
        result = asyncio.run(
            service.generate(
                JointRun(OWNER, RUN, MANIFEST, selected.sha256),
                expiry or manifest(selected),
                {provider: GRANT for provider in ("igdb", "wikidata", "steam")},
                model,
                "synthetic-model",
            )
        )
    assert isinstance(result, (JointReportExport, JointInsufficientResult))
    return result, admission, model


@pytest.mark.parametrize("source", ["Wikidata", "Steam"])
def test_real_neutral_collectors_need_no_igdb(
    source: Literal["Wikidata", "Steam"],
) -> None:
    selected = neutral_scope(source)
    fixtures = JointFixtures()
    result, admission, model = run_neutral(selected, fixtures)
    assert isinstance(result, JointReportExport)
    assert result.report.research_object.canonical_source == source
    assert result.igdb_projection is None
    assert result.outcomes[0].reason == "binding_absent"
    assert all(stream != "igdb" for stream, _, _ in fixtures.requests)
    assert len(result.report.sections) == 14 and len(model.calls) == 2
    for section in result.report.sections[7:9]:
        assert section.status == "not_collected"
        assert section.limitation and not section.claim_ids
    assert JointReportExport.model_validate_json(result.model_dump_json()) == result
    assert admission.actions[-1] == "close"


def test_wikidata_identity_only_never_calls_model_or_publishes() -> None:
    fixtures = JointFixtures()

    def transport(stream: Stream) -> httpx.AsyncBaseTransport:
        base = fixtures.transport(stream)

        async def wire(request: httpx.Request) -> httpx.Response:
            response = await base.handle_async_request(request)
            if stream == "wikidata" and request.url.params["props"] != "labels":
                data = response.json()
                entity = data["entities"]["Q42"]
                entity["descriptions"] = {}
                entity["claims"] = {"P31": entity["claims"]["P31"]}
                return httpx.Response(200, json=data)
            return response

        return httpx.MockTransport(wire)

    result, admission, model = run_neutral(
        neutral_scope("Wikidata"), fixtures, transport=transport
    )
    assert isinstance(result, JointInsufficientResult)
    assert result.outcomes[1].reason == "identity_only"
    assert not model.calls and "model" not in admission.actions


def test_non_game_wikidata_cannot_become_a_canonical_game() -> None:
    fixtures = JointFixtures()
    model = Model()

    def transport(stream: Stream) -> httpx.AsyncBaseTransport:
        base = fixtures.transport(stream)

        async def wire(request: httpx.Request) -> httpx.Response:
            response = await base.handle_async_request(request)
            if stream == "wikidata" and request.url.params["props"] != "labels":
                data = response.json()
                data["entities"]["Q42"]["claims"]["P31"] = []
                return httpx.Response(200, json=data)
            return response

        return httpx.MockTransport(wire)

    with pytest.raises(JointStop, match="identity_conflict"):
        run_neutral(
            neutral_scope("Wikidata"), fixtures, transport=transport, model=model
        )
    assert not model.calls
    assert all(stream == "wikidata" for stream, _, _ in fixtures.requests)


@pytest.mark.parametrize("source", ["Wikidata", "Steam"])
def test_expired_identity_uses_verified_native_evidence_or_remains_insufficient(
    source: Literal["Wikidata", "Steam"],
) -> None:
    selected = neutral_scope(source)
    fixtures = JointFixtures()
    fixtures.failures[selected.canonical_stream] = 503
    expired = JointIdentityManifest(
        manifest_id=MANIFEST,
        scope=selected,
        verified_at=NOW - timedelta(hours=24),
        expires_at=NOW,
    )
    model = Model()
    result, admission, _ = run_neutral(selected, fixtures, expiry=expired, model=model)
    if source == "Steam":
        assert isinstance(result, JointReportExport)
        assert {row.stream for row in result.report.source_records} == {"steam_reviews"}
        assert len(model.calls) == 2
        assert admission.actions.index("renew") < admission.actions.index("model")
    else:
        assert isinstance(result, JointInsufficientResult)
        assert not model.calls and "renew" not in admission.actions
    assert {stream for stream, _, _ in fixtures.requests} == {
        binding.stream for binding in selected.bindings
    }


@pytest.mark.parametrize("source", ["Wikidata", "Steam"])
def test_expired_neutral_identity_renews_only_after_canonical_revalidation(
    source: Literal["Wikidata", "Steam"],
) -> None:
    selected = neutral_scope(source)
    expired = JointIdentityManifest(
        manifest_id=MANIFEST,
        scope=selected,
        verified_at=NOW - timedelta(hours=24),
        expires_at=NOW,
    )
    fixtures = JointFixtures()
    result, admission, model = run_neutral(selected, fixtures, expiry=expired)
    assert isinstance(result, JointReportExport) and len(model.calls) == 2
    assert fixtures.requests[0][0] == selected.canonical_stream
    assert admission.actions.count("renew") == 1
    assert admission.actions.index("renew") < admission.actions.index("model")


def test_steam_canonical_title_conflict_stops_before_review_or_model() -> None:
    fixtures = JointFixtures()
    selected = neutral_scope("Steam")
    raw = selected.model_dump(mode="json")
    original = ResearchObjectInput(
        **selected.research_object.model_dump(exclude={"research_object_id", "title"}),
        title="Different Game",
    )
    raw["research_object"] = {
        **original.model_dump(mode="json"),
        "research_object_id": create_research_object_id(original),
    }
    selected = JointScope.model_validate_json(json.dumps(raw))
    model = Model()
    with pytest.raises(JointStop, match="identity_conflict"):
        run_neutral(selected, fixtures, model=model)
    assert not model.calls
    assert {stream for stream, _, _ in fixtures.requests} == {"steam_store"}


def test_current_steam_identity_survives_store_outage_with_review_evidence() -> None:
    fixtures = JointFixtures()
    fixtures.failures["steam_store"] = 503
    result, _, model = run_neutral(neutral_scope("Steam"), fixtures)
    assert isinstance(result, JointReportExport)
    assert result.coverage == "limited" and len(model.calls) == 2
    assert {source.stream for source in result.report.source_records} == {
        "steam_reviews"
    }
    assert result.outcomes[2].reason == "upstream_unavailable"


def test_auxiliary_igdb_conflict_does_not_replace_verified_steam_identity() -> None:
    fixtures = JointFixtures()

    def transport(stream: Stream) -> httpx.AsyncBaseTransport:
        base = fixtures.transport(stream)

        async def wire(request: httpx.Request) -> httpx.Response:
            response = await base.handle_async_request(request)
            if request.url.host == "api.igdb.com":
                data = response.json()
                data[0]["name"] = "A Different Game"
                return httpx.Response(200, json=data)
            return response

        return httpx.MockTransport(wire)

    result, _, model = run_neutral(
        neutral_scope("Steam", auxiliary_igdb=True), fixtures, transport=transport
    )
    assert isinstance(result, JointReportExport) and len(model.calls) == 2
    assert result.outcomes[0].reason == "identity_conflict"
    from game_market_intel.publication.visual_identity import bound_visual_game_id

    assert bound_visual_game_id(result) is None
    assert result.igdb_projection is None
    assert result.outcomes[0].disposition == "excluded"
    assert result.report.research_object.canonical_source == "Steam"
    assert {row.stream for row in result.report.source_records} == {
        "steam_store",
        "steam_reviews",
    }
    assert JointReportExport.model_validate_json(result.model_dump_json()) == result


@pytest.mark.parametrize(
    "mutation",
    ["canonical_method", "wrong_url", "wrong_id", "duplicate_anchor", "excluded"],
)
def test_neutral_scope_rejects_forged_or_ambiguous_canonical_identity(
    mutation: str,
) -> None:
    selected = neutral_scope("Steam")
    raw = selected.model_dump(mode="json")
    if mutation == "canonical_method":
        raw["bindings"][0]["method"] = "official_cross_id"
    elif mutation == "wrong_url":
        raw["research_object"]["canonical_url"] = "https://example.org/app/123456/"
    elif mutation == "wrong_id":
        raw["bindings"][0]["provider_id"] = "123457"
    elif mutation == "duplicate_anchor":
        raw["bindings"].insert(0, scope().bindings[0].model_dump(mode="json"))
    else:
        raw["binding_exclusions"] = [{"stream": "steam_store", "reason": "no_data"}]
    with pytest.raises(ValidationError):
        JointScope.model_validate_json(json.dumps(raw))


def test_old_scope_serialization_does_not_gain_new_null_fields() -> None:
    selected = scope()
    raw = selected.model_dump(mode="json")
    assert all("selected_title" not in binding for binding in raw["bindings"])
    assert "canonical_stream" not in raw and "canonical_binding" not in raw
    restored = JointScope.model_validate_json(json.dumps(raw))
    assert restored.sha256 == selected.sha256
