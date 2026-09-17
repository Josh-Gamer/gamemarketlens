"""R4 source-local statements through the real offline G11C report pipeline."""

from __future__ import annotations

import asyncio
import hashlib
import json
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal

import httpx
import pytest
from report_history_test_support import make_request, write_exact_v1_bundle

from game_market_intel.api.igdb_wikidata_game_profile_report import (
    selected_igdb_wikidata_research_report_run_data,
)
from game_market_intel.identity.service import IdentityCredentials
from game_market_intel.identity.transport import HttpxIgdbIdentityTransport
from game_market_intel.research_reports.ids import create_fact_id
from game_market_intel.research_reports.igdb_fact_projector import (
    RELEASE_ROW_LIMIT,
    IgdbStructuredFactProjector,
)
from game_market_intel.research_reports.models import FactDraft
from game_market_intel.research_reports.selected_igdb_wikidata_export import (
    SelectedIgdbWikidataResearchReportJsonExport,
)
from game_market_intel.research_reports.source_projection import (
    ValidatedProjectedSourceMaterial,
    resolve_structured_locator,
)
from game_market_intel.research_reports.wikidata_fact_projector import (
    WikidataStructuredFactProjector,
)
from game_market_intel.services.report_history import AutomaticReportHistoryService
from game_market_intel.services.selected_igdb_wikidata_research_report import (
    SelectedIgdbWikidataResearchReportError,
    SelectedIgdbWikidataResearchReportRequest,
    SelectedIgdbWikidataResearchReportService,
    _igdb_material,
    _research_object,
    _wikidata_material,
)
from game_market_intel.sources.igdb_game_profile import IgdbGameProfileSourceService
from game_market_intel.sources.wikidata_game_profile import (
    HttpxWikidataGameProfileClient,
    WikidataGameProfileSourceService,
)

if TYPE_CHECKING:
    import test_backend_selected_igdb_wikidata_report_api as combined
    from test_bff_direct_research_runtime import NOW, igdb_payload
    from test_wikidata_game_profile_source import _entity
else:
    from tests.integration import (
        test_backend_selected_igdb_wikidata_report_api as combined,
    )
    from tests.unit.test_bff_direct_research_runtime import NOW, igdb_payload
    from tests.unit.test_wikidata_game_profile_source import _entity


def assert_local_scope(
    fact: FactDraft, material: ValidatedProjectedSourceMaterial, provider: str
) -> None:
    """A deliberately narrow oracle for these two deterministic scope slots."""
    projection = material.structured_projection
    assert projection is not None
    expected_id_field = "/qid" if provider == "wikidata" else "/source_game_id"
    expected_values = []
    for reference, pointer in zip(
        fact.source_references, (expected_id_field, "/canonical_url"), strict=True
    ):
        assert reference.source_id == material.material.source_record.source_id
        assert reference.locator is not None
        assert reference.locator.endswith("#" + pointer)
        expected_values.append(
            resolve_structured_locator(reference.locator, projection)
        )
    identifier, url = expected_values
    name, noun, scope = (
        ("Wikidata", "item", "exact-QID Wikidata")
        if provider == "wikidata"
        else ("IGDB", "game", "exact-ID IGDB")
    )
    assert fact.statement == (
        f"This source describes {name} {noun} {identifier} at {url}; "
        f"its scope is that {scope} profile."
    )


@pytest.mark.parametrize("scope", ["g11c_combined", "g11c_partial"])
@pytest.mark.parametrize("provider", ["igdb", "wikidata"])
def test_scope_locator_semantics_reject_the_old_cross_source_statement(
    scope: Literal["g11c_combined", "g11c_partial"], provider: str
) -> None:
    request = SelectedIgdbWikidataResearchReportRequest.model_validate(
        combined._request()
    )
    research_object = _research_object(request)
    material: ValidatedProjectedSourceMaterial
    if provider == "igdb":
        material = _igdb_material(
            research_object, combined._igdb_profile(), publication_mode="combined"
        )
        drafts = IgdbStructuredFactProjector(scope=scope).project(material)
    else:
        material = _wikidata_material(
            research_object, combined._wikidata_profile(), publication_mode="combined"
        )
        drafts = WikidataStructuredFactProjector(scope=scope).project(material)
    owned = next(
        item
        for item in drafts
        if item.owner_key == provider + ".g11c_source_scope_limitation"
    )
    assert owned.owner == "structured_projector"
    assert owned.draft.fact_type == "limitation"
    assert_local_scope(owned.draft, material, provider)
    old_statement = (
        "This G11C run collected one exact-QID Wikidata profile "
        "alongside one separately acquired exact-ID IGDB profile."
        if provider == "wikidata"
        else "This G11C run collected one exact-ID IGDB profile alongside "
        "one separately acquired exact-QID Wikidata profile."
    )
    if scope == "g11c_partial":
        other = "IGDB" if provider == "wikidata" else "Wikidata"
        old_statement = (
            f"This source was collected while the selected {other} profile "
            "was unavailable; the fresh cross-source relation is unverified."
        )
    old = owned.draft.model_copy(update={"statement": old_statement})
    # These real, resolving local references still do not support that assertion.
    assert old.source_references == owned.draft.source_references
    with pytest.raises(AssertionError):
        assert_local_scope(old, material, provider)
    new_id = create_fact_id(research_object, owned.draft)
    assert new_id == create_fact_id(research_object, owned.draft)
    assert new_id != create_fact_id(research_object, old)
    if provider == "wikidata":
        external = next(
            item.draft
            for item in drafts
            if item.owner_key == "wikidata.official_external"
        )
        assert "IGDB game IDs: 1942" in external.statement
        assert all(
            ref.source_id == material.material.source_record.source_id
            for ref in external.source_references
        )


@pytest.mark.parametrize(
    ("scenario", "mode", "relation"),
    [
        ("combined", "combined", "revalidated"),
        ("igdb_partial", "igdb_partial", "relation_unverified"),
        ("wikidata_partial", "wikidata_partial", "relation_unverified"),
        ("unverified", "combined", "relation_unverified"),
        ("contradicted", None, None),
        ("both_failed", None, None),
    ],
)
def test_real_transports_projectors_and_fake_model_pipeline(
    monkeypatch: pytest.MonkeyPatch,
    scenario: str,
    mode: str | None,
    relation: str | None,
) -> None:
    arrivals: list[str] = []
    clients: list[httpx.AsyncClient] = []
    original = httpx.AsyncClient

    def respond(request: httpx.Request) -> httpx.Response:
        path = request.url.path.rsplit("/", 1)[-1]
        arrivals.append(path)
        if path == "token":
            return httpx.Response(
                200,
                json={
                    "access_token": "synthetic-token",
                    "token_type": "bearer",
                    "expires_in": 3600,
                },
            )
        if path == "validate":
            return httpx.Response(
                200,
                json={
                    "client_id": "synthetic-client",
                    "expires_in": 3600,
                    "scopes": [],
                },
            )
        if path == "revoke":
            return httpx.Response(200)
        if path == "games":
            if scenario in {"wikidata_partial", "both_failed"}:
                return httpx.Response(503)
            return httpx.Response(200, json=igdb_payload())
        assert request.url.host == "www.wikidata.org"
        if scenario in {"igdb_partial", "both_failed"}:
            return httpx.Response(503)
        if request.url.params["props"] == "labels":
            return httpx.Response(
                200,
                json={
                    "entities": {
                        qid: {
                            "id": qid,
                            "type": "item",
                            "labels": {
                                "en": {
                                    "language": "en",
                                    "value": "single-player video game"
                                    if qid == "Q105"
                                    else "Synthetic linked label",
                                }
                            },
                        }
                        for qid in request.url.params["ids"].split("|")
                    }
                },
            )
        payload = _entity()
        entity = payload["entities"]
        assert isinstance(entity, dict)
        item = entity["Q42"]
        item["labels"] = {
            "en": {"language": "mul", "for-language": "en", "value": "Synthetic Quest"}
        }
        if scenario == "unverified":
            del item["claims"]["P5794"]
        elif scenario == "contradicted":
            item["claims"]["P5794"][0]["qualifiers"]["P9043"][0]["datavalue"][
                "value"
            ] = "9999"
        return httpx.Response(200, json=payload)

    def client(**kwargs: Any) -> httpx.AsyncClient:
        result = original(transport=httpx.MockTransport(respond), **kwargs)
        clients.append(result)
        return result

    monkeypatch.setattr(httpx, "AsyncClient", client)
    model = combined.FakeOpenAIClient()
    service = SelectedIgdbWikidataResearchReportService(
        IgdbGameProfileSourceService(
            HttpxIgdbIdentityTransport(),
            IdentityCredentials("synthetic-client", "synthetic-secret"),
            utc_clock=lambda: NOW,
        ),
        WikidataGameProfileSourceService(
            HttpxWikidataGameProfileClient(), clock=lambda: NOW
        ),
        combined._settings(),
        openai_client=model,
    )
    request = SelectedIgdbWikidataResearchReportRequest.model_validate(
        combined._request()
    )
    if mode is None:
        with pytest.raises(SelectedIgdbWikidataResearchReportError) as caught:
            asyncio.run(service.run(request))
        assert caught.value.status_code == (409 if scenario == "contradicted" else 503)
        assert model.responses.calls == []
        assert arrivals.count("games") == arrivals.count("revoke") == 1
        assert all(item.is_closed for item in clients)
        return

    result = asyncio.run(service.run(request))
    data = selected_igdb_wikidata_research_report_run_data(request, result)
    exported = SelectedIgdbWikidataResearchReportJsonExport.model_validate_json(
        json.dumps(data["json_export"])
    )
    assert exported.source_coverage.publication_mode == mode
    assert exported.selection_binding.fresh_cross_source_relation == relation
    assert exported.source_coverage.independent_triangulation is False
    assert data["rendered_markdown"] == exported.markdown
    assert exported.markdown.endswith(exported.report.markdown)
    assert len(model.responses.calls) == 2
    assert len(exported.report.structured_facts) <= 48
    source_ids = {source.source_id for source in exported.report.source_records}
    assert source_ids == {
        item.source_id
        for item in exported.source_coverage.sources
        if item.status == "collected"
    }
    scope_facts = [
        fact
        for fact in exported.report.structured_facts
        if fact.subject in {"Wikidata source scope", "IGDB G11C source scope"}
    ]
    assert len(scope_facts) == (2 if mode == "combined" else 1)
    for fact in scope_facts:
        owner = next(
            source
            for source in exported.report.source_records
            if source.source_id == fact.source_references[0].source_id
        )
        assert all(ref.source_id == owner.source_id for ref in fact.source_references)
        assert owner.provider_source_id in fact.statement
        assert str(owner.canonical_url) in fact.statement
        other = "IGDB" if owner.source_type == "wikidata_game_profile" else "Wikidata"
        assert other not in fact.statement
        claims = [
            claim
            for claim in exported.report.report_claims
            if fact.fact_id in claim.fact_ids
        ]
        assert claims and all(claim.statement == fact.statement for claim in claims)
        assert fact.statement in exported.markdown
    for source in exported.report.source_records:
        if mode == "combined":
            assert (
                "Neither source is a fallback, truth winner, or independent "
                "triangulation." in source.reuse_note
            )
        else:
            assert "does not substitute for the missing source" in source.reuse_note
            assert "cross-source relation remains unverified" in source.reuse_note
    if mode == "combined":
        game_mode = next(
            group
            for group in exported.conflict_groups
            if group.comparison_field == "game_mode"
        )
        assert len(game_mode.observations) == 2
        assert "single-player video game" in json.dumps(
            game_mode.model_dump(mode="json")
        )
        assert "Single player" in exported.markdown
    else:
        assert exported.conflict_groups == ()
        assert [item.status for item in exported.source_coverage.sources].count(
            "failed"
        ) == 1
    if mode != "igdb_partial":
        external = next(
            fact
            for fact in exported.report.structured_facts
            if "Steam application IDs: 123" in fact.statement
        )
        assert external.source_references
        assert any(
            source.language == "mul" for source in exported.report.source_records
        )
    # Same inputs have stable fact and claim content identities on another run.
    again = asyncio.run(service.run(request))
    assert result.report_result.report.structured_facts == (
        again.report_result.report.structured_facts
    )
    assert result.report_result.report.report_claims == (
        again.report_result.report.report_claims
    )
    assert arrivals.count("games") == arrivals.count("revoke") == 2
    assert all(item.is_closed for item in clients)


def test_release_row_limit_remains_two_of_twelve() -> None:
    request = SelectedIgdbWikidataResearchReportRequest.model_validate(
        combined._request()
    )
    material = _igdb_material(
        _research_object(request), combined._igdb_profile(), publication_mode="combined"
    )
    projection = replace(
        material.structured_projection,
        release_dates=tuple(
            (None, f"row-{number}", None, None, None) for number in range(12)
        ),
    )
    facts = IgdbStructuredFactProjector(scope="g11c_combined").project(
        replace(material, structured_projection=projection)
    )
    release = next(
        item.draft for item in facts if item.owner_key == "igdb.release_context"
    )
    assert RELEASE_ROW_LIMIT == 2
    assert release.limitation == (
        "Statement represents 2 of 12 available projected release rows."
    )
    assert "row-2" not in release.statement


def test_synthetic_saved_v1_artifacts_are_read_without_reprojection(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    request = make_request("report-a88888888888")
    write_exact_v1_bundle(tmp_path, request)
    before = {path: path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()}

    def forbidden(*args: Any, **kwargs: Any) -> Any:
        pytest.fail("Stored report reads must never invoke a current projector")

    monkeypatch.setattr(IgdbStructuredFactProjector, "project", forbidden)
    monkeypatch.setattr(WikidataStructuredFactProjector, "project", forbidden)
    detail = AutomaticReportHistoryService(tmp_path).read(
        request.run_metadata.report_id
    )
    bundle = tmp_path / "automatic-reports" / "reports" / request.run_metadata.report_id
    assert detail.report_json_bytes == before[bundle / "report.json"]
    assert detail.report_markdown_bytes == before[bundle / "report.md"]
    for path, content in before.items():
        assert path.read_bytes() == content
        assert (
            hashlib.sha256(path.read_bytes()).digest()
            == hashlib.sha256(content).digest()
        )
