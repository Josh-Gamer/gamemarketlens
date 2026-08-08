"""G9B two-source budgets, atomic publication, and migration proof."""

from __future__ import annotations

import asyncio
import hashlib
import json
from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

import pytest

from game_market_intel.api.igdb_steam_store_report import (
    limited_multi_source_coverage,
    selected_igdb_steam_research_report_run_data,
)
from game_market_intel.config import AppSettings
from game_market_intel.llm.base import ProviderExecutionError
from game_market_intel.research_reports.fact_budgets import (
    FactExtractionResult,
    selected_igdb_steam_store_budget,
)
from game_market_intel.research_reports.models import (
    FactDraft,
    ProviderStageMetadata,
    ResearchObject,
    ResearchReportResult,
    SourceReference,
)
from game_market_intel.research_reports.source_projection import (
    IGDB_SUMMARY_LOCATOR,
    STEAM_ABOUT_TEXT_LOCATOR,
    STEAM_SHORT_DESCRIPTION_LOCATOR,
    ValidatedProjectedSourceMaterial,
)
from game_market_intel.research_reports.steam_store_source_projection import (
    build_steam_store_validated_material,
)
from game_market_intel.research_reports.synthesis import (
    FACT_TYPE_SECTION_MATRIX,
    ReportFactSelectionPlan,
    ReportPrimaryFactCandidate,
)
from game_market_intel.services.research_reports import (
    ResearchReportPipelineError,
    run_research_report_from_validated_materials,
)
from game_market_intel.services.selected_igdb_research_report import (
    SelectedIgdbResearchSource,
    build_igdb_validated_material,
)
from game_market_intel.services.selected_igdb_steam_research_report import (
    SelectedIgdbSteamResearchReportError,
    SelectedIgdbSteamResearchReportRequest,
    SelectedIgdbSteamResearchReportResult,
    SelectedIgdbSteamResearchReportService,
    SelectedIgdbSteamResearchSources,
    SteamStoreResearchSource,
)
from game_market_intel.sources.igdb_game_profile import (
    ProjectedIgdbGameProfile,
    project_igdb_game_profile,
)
from game_market_intel.sources.steam_store_html import (
    SteamStoreProductPageProjectionV1,
    project_steam_store_html,
)

_NOW = datetime(2026, 8, 7, tzinfo=UTC)
_REPORT_ID = "report-123456789abc"
_ROOT = Path(__file__).resolve().parents[2]
_MANIFEST = (
    _ROOT
    / "tests"
    / "fixtures"
    / "research_reports"
    / "g9b_selected_igdb_steam_migration_manifest.json"
)
_HTML_PATH = (
    _ROOT
    / "tests"
    / "fixtures"
    / "research_reports"
    / "steam_store_product_page_valid.html"
)
_REQUEST = SelectedIgdbSteamResearchReportRequest(
    igdb_id=1942,
    selected_title="Hades",
    steam_app_id=1_145_360,
    steam_expected_title="Hades",
    research_object_revision=9,
)


def _profile() -> ProjectedIgdbGameProfile:
    return project_igdb_game_profile(
        [
            {
                "id": 1942,
                "name": "Hades",
                "url": "https://www.igdb.com/games/hades",
                "summary": "A bounded third-party profile summary.",
                "storyline": "Escape the Underworld through repeated runs.",
                "genres": [{"name": "Rogue-like"}],
                "game_modes": [{"name": "Single player"}],
                "themes": [{"name": "Action"}],
                "player_perspectives": [{"name": "Bird view"}],
                "game_type": {"type": "Main Game"},
                "game_status": {"status": "Released"},
                "version_parent": None,
                "version_title": None,
                "parent_game": None,
                "involved_companies": [
                    {
                        "developer": True,
                        "publisher": True,
                        "company": {"name": "Supergiant Games"},
                    }
                ],
                "platforms": [{"name": "PC"}],
                "first_release_date": 1_595_203_200,
                "release_dates": [],
            }
        ],
        1942,
        retrieved_at=_NOW,
    )


def _projection() -> SteamStoreProductPageProjectionV1:
    return project_steam_store_html(
        _HTML_PATH.read_text(encoding="utf-8"),
        steam_app_id=1_145_360,
        expected_title="Hades",
        retrieved_at=_NOW,
    )


def _materials() -> tuple[
    ResearchObject,
    ValidatedProjectedSourceMaterial,
    ValidatedProjectedSourceMaterial,
]:
    research_object, igdb = build_igdb_validated_material(
        _profile(), revision=9, two_source=True
    )
    steam = build_steam_store_validated_material(research_object, _projection())
    return research_object, igdb, steam


def _drafts(
    igdb: ValidatedProjectedSourceMaterial,
    steam: ValidatedProjectedSourceMaterial,
) -> tuple[FactDraft, ...]:
    return (
        FactDraft(
            fact_type="product_positioning",
            subject="Hades IGDB positioning",
            statement="The IGDB summary describes a bounded game profile.",
            classification="quotation_summary",
            source_references=(
                SourceReference(
                    source_id=igdb.material.source_record.source_id,
                    locator=IGDB_SUMMARY_LOCATOR,
                ),
            ),
        ),
        FactDraft(
            fact_type="product_positioning",
            subject="Hades Store positioning",
            statement="The Store snippet presents an Underworld escape.",
            classification="quotation_summary",
            source_references=(
                SourceReference(
                    source_id=steam.material.source_record.source_id,
                    locator=STEAM_SHORT_DESCRIPTION_LOCATOR,
                ),
            ),
        ),
        FactDraft(
            fact_type="core_experience",
            subject="Hades Store experience",
            statement="The Store About copy describes a rogue-like crawler.",
            classification="quotation_summary",
            source_references=(
                SourceReference(
                    source_id=steam.material.source_record.source_id,
                    locator=STEAM_ABOUT_TEXT_LOCATOR,
                ),
            ),
        ),
    )


class _Extractor:
    def __init__(
        self,
        facts: Sequence[FactDraft],
        *,
        failure: Exception | None = None,
    ) -> None:
        self.facts = tuple(facts)
        self.failure = failure
        self.calls = 0

    @property
    def metadata(self) -> ProviderStageMetadata:
        return ProviderStageMetadata(
            provider="openai",
            model="bounded-model",
            prompt_version="openai-research-unstructured-fact-extractor-v2",
            mode="online",
        )

    def extract(
        self,
        research_object: ResearchObject,
        sources: tuple[ValidatedProjectedSourceMaterial, ...],
    ) -> FactExtractionResult:
        del research_object, sources
        self.calls += 1
        if self.failure is not None:
            raise self.failure
        return FactExtractionResult(facts=self.facts)


class _Selector:
    def __init__(self, *, failure: Exception | None = None) -> None:
        self.failure = failure
        self.calls = 0

    @property
    def metadata(self) -> ProviderStageMetadata:
        return ProviderStageMetadata(
            provider="openai",
            model="bounded-model",
            prompt_version="openai-research-report-synthesizer-v6",
            mode="online",
        )

    def synthesize(
        self,
        research_object: ResearchObject,
        primary_candidates: tuple[ReportPrimaryFactCandidate, ...],
    ) -> ReportFactSelectionPlan:
        del research_object
        self.calls += 1
        if self.failure is not None:
            raise self.failure
        return ReportFactSelectionPlan(
            primary_fact_ids=tuple(
                candidate.fact_id for candidate in primary_candidates[:5]
            )
        )


def _run(
    *,
    facts: Sequence[FactDraft] | None = None,
    materials: tuple[ValidatedProjectedSourceMaterial, ...] | None = None,
    extractor_failure: Exception | None = None,
    selector_failure: Exception | None = None,
) -> tuple[ResearchReportResult, _Extractor, _Selector]:
    research_object, igdb, steam = _materials()
    active_materials = materials or (igdb, steam)
    extractor = _Extractor(
        facts if facts is not None else _drafts(igdb, steam),
        failure=extractor_failure,
    )
    selector = _Selector(failure=selector_failure)
    result = run_research_report_from_validated_materials(
        research_object,
        active_materials,
        extractor,
        selector,
        budget_plan=selected_igdb_steam_store_budget(),
        clock=lambda: _NOW,
        report_id_factory=lambda: _REPORT_ID,
    )
    return result, extractor, selector


def test_two_source_report_contract_and_disclosure() -> None:
    result, extractor, selector = _run()
    report = result.report
    source_records = report.source_records

    assert extractor.calls == selector.calls == 1
    assert [record.source_type for record in source_records] == [
        "igdb_game_profile",
        "steam_store_app_page",
    ]
    assert len(source_records) == 2
    assert len(report.structured_facts) <= 18
    assert len(result.json_export.encode()) < 1_048_576
    assert result.markdown == report.markdown
    assert json.loads(result.json_export) == report.model_dump(mode="json")
    assert "Limited multi-source research report" in result.markdown
    assert "not independent verification" in result.markdown
    assert "Technical availability is not Valve permission" in result.markdown
    assert report.provider_metadata.provider_call_count == 2

    caps = dict(selected_igdb_steam_store_budget().section_caps)
    section_counts = {section: 0 for section in caps}
    for fact in report.structured_facts:
        section_counts[FACT_TYPE_SECTION_MATRIX[fact.fact_type]] += 1
    assert all(section_counts[section] <= cap for section, cap in caps.items())
    unsupported = {section for section, cap in caps.items() if cap == 0}
    assert all(
        section.status == "not_collected" and section.claim_ids == ()
        for section in report.sections
        if section.section_id in unsupported
    )

    source_ids = {record.source_id for record in source_records}
    fact_ids = {fact.fact_id for fact in report.structured_facts}
    claim_ids = {claim.claim_id for claim in report.report_claims}
    assert all(
        reference.source_id in source_ids
        for fact in report.structured_facts
        for reference in fact.source_references
    )
    assert all(
        fact_id in fact_ids
        for claim in report.report_claims
        for fact_id in claim.fact_ids
    )
    assert all(row.claim_id in claim_ids for row in report.claim_evidence_audit)
    assert all(
        set(row.resolved_fact_ids) <= fact_ids
        and set(row.resolved_source_ids) <= source_ids
        for row in report.claim_evidence_audit
    )
    steam_id = source_records[1].source_id
    assert any(
        fact.fact_type in {"product_positioning", "core_experience"}
        and any(ref.source_id == steam_id for ref in fact.source_references)
        for fact in report.structured_facts
    )

    steam_record = source_records[1]
    projection = _projection()
    assert len(steam_record.safe_excerpt) <= 200
    assert len(steam_record.safe_excerpt.encode()) <= 800
    assert steam_record.safe_excerpt.endswith("…")
    assert steam_record.safe_excerpt != projection.short_description
    assert projection.about_text not in result.markdown
    assert "<!doctype html>" not in result.markdown + result.json_export
    assert steam_record.attribution == (
        "Steam Store — Valve-hosted product page. The product copy is "
        "developer/publisher-controlled Store marketing material."
    )
    assert "Technical availability is not Valve permission" in steam_record.reuse_note


@pytest.mark.parametrize(
    "shape", ["missing", "duplicate", "reversed", "family", "type", "schema"]
)
def test_exact_ordered_source_slots_fail_closed(shape: str) -> None:
    research_object, igdb, steam = _materials()
    materials: tuple[ValidatedProjectedSourceMaterial, ...]
    if shape == "missing":
        materials = (igdb,)
    elif shape == "duplicate":
        materials = (igdb, steam, steam)
    elif shape == "reversed":
        materials = (steam, igdb)
    elif shape in {"family", "type"}:
        record = steam.material.source_record.model_copy(
            update={
                "source_family": "manual_input"
                if shape == "family"
                else steam.material.source_record.source_family,
                "source_type": "wrong_source_type"
                if shape == "type"
                else steam.material.source_record.source_type,
            }
        )
        material = steam.material.model_copy(update={"source_record": record})
        materials = (igdb, replace(steam, material=material))
    else:
        assert steam.structured_projection is not None
        projection = replace(
            steam.structured_projection,
            schema_version=cast(Any, "unknown_projection_v1"),
        )
        materials = (igdb, replace(steam, structured_projection=projection))
    extractor = _Extractor(_drafts(igdb, steam))
    selector = _Selector()

    with pytest.raises(ResearchReportPipelineError):
        run_research_report_from_validated_materials(
            research_object,
            materials,
            extractor,
            selector,
            budget_plan=selected_igdb_steam_store_budget(),
        )
    assert selector.calls == 0


@pytest.mark.parametrize(
    "mutation",
    [
        "missing_steam",
        "steam_observation",
        "steam_forbidden_type",
        "multi_reference",
        "unknown_locator",
        "duplicate_canonical",
        "short_segment_over_cap",
        "about_owner_over_cap",
        "about_core_owner_over_cap",
        "conflicted_only_steam",
        "over_total",
    ],
)
def test_owner_locator_type_segment_and_publication_budgets_fail_without_truncation(
    mutation: str,
) -> None:
    _research_object, igdb, steam = _materials()
    valid = list(_drafts(igdb, steam))
    if mutation == "missing_steam":
        facts = valid[:1]
    elif mutation == "steam_observation":
        facts = [
            valid[0],
            valid[1].model_copy(update={"classification": "observation"}),
        ]
    elif mutation == "steam_forbidden_type":
        facts = [valid[0], valid[1].model_copy(update={"fact_type": "strength_signal"})]
    elif mutation == "multi_reference":
        facts = [
            valid[0].model_copy(
                update={
                    "source_references": (
                        *valid[0].source_references,
                        *valid[1].source_references,
                    )
                }
            ),
            valid[1],
        ]
    elif mutation == "unknown_locator":
        facts = [
            valid[0],
            valid[1].model_copy(
                update={
                    "source_references": (
                        SourceReference(
                            source_id=steam.material.source_record.source_id,
                            locator="json:steam_store_product_page_v1#/unknown",
                        ),
                    )
                }
            ),
        ]
    elif mutation == "duplicate_canonical":
        facts = [valid[0], valid[1], valid[1]]
    elif mutation == "short_segment_over_cap":
        facts = [
            valid[0],
            valid[1],
            valid[1].model_copy(update={"statement": "A second short fact."}),
        ]
    elif mutation == "about_owner_over_cap":
        base = valid[2].model_copy(update={"fact_type": "product_positioning"})
        facts = [
            valid[0],
            valid[1],
            base,
            base.model_copy(update={"statement": "Second About positioning."}),
            base.model_copy(update={"statement": "Third About positioning."}),
        ]
    elif mutation == "about_core_owner_over_cap":
        facts = [
            valid[0],
            valid[1],
            valid[2],
            valid[2].model_copy(update={"statement": "Second About core fact."}),
        ]
    elif mutation == "conflicted_only_steam":
        facts = [valid[0], valid[1].model_copy(update={"conflict_group": "identity"})]
    else:
        base = valid[2].model_copy(update={"fact_type": "product_positioning"})
        facts = [
            valid[0],
            valid[1],
            *(
                base.model_copy(update={"statement": f"Bounded fact {index}."})
                for index in range(17)
            ),
        ]
    extractor = _Extractor(facts)
    selector = _Selector()
    research_object, active_igdb, active_steam = _materials()

    with pytest.raises(ResearchReportPipelineError) as error:
        run_research_report_from_validated_materials(
            research_object,
            (active_igdb, active_steam),
            extractor,
            selector,
            budget_plan=selected_igdb_steam_store_budget(),
        )

    assert error.value.kind == "provider_execution"
    assert extractor.calls == 1
    assert selector.calls == 0


def test_extractor_and_selector_failures_are_atomic_with_zero_fallback() -> None:
    extraction = ProviderExecutionError("safe extraction failure")
    with pytest.raises(ResearchReportPipelineError) as extraction_error:
        _run(extractor_failure=extraction)
    assert extraction_error.value.kind == "provider_execution"

    selection = ProviderExecutionError("safe selection failure")
    research_object, igdb, steam = _materials()
    extractor = _Extractor(_drafts(igdb, steam))
    selector = _Selector(failure=selection)
    with pytest.raises(ResearchReportPipelineError) as selection_error:
        run_research_report_from_validated_materials(
            research_object,
            (igdb, steam),
            extractor,
            selector,
            budget_plan=selected_igdb_steam_store_budget(),
        )
    assert selection_error.value.kind == "provider_execution"
    assert extractor.calls == selector.calls == 1


def _settings() -> AppSettings:
    return AppSettings.model_validate(
        {
            "GMI_RESEARCH_REPORT_PROVIDER": "openai",
            "GMI_RESEARCH_REPORT_OPENAI_MODEL": "bounded-model",
            "OPENAI_API_KEY": "synthetic-key",
            "GMI_IGDB_CLIENT_ID": "synthetic-client",
            "GMI_IGDB_CLIENT_SECRET": "synthetic-secret",
        }
    )


class _BlockingIgdb:
    def __init__(self) -> None:
        self.started = asyncio.Event()
        self.release = asyncio.Event()
        self.block = True
        self.calls = 0

    async def acquire(self, igdb_id: int) -> ProjectedIgdbGameProfile:
        assert igdb_id == 1942
        self.calls += 1
        if self.block:
            self.started.set()
            await self.release.wait()
        return _profile()


class _SteamSource:
    def __init__(self) -> None:
        self.calls = 0

    async def acquire(
        self, steam_app_id: int, expected_title: str
    ) -> SteamStoreProductPageProjectionV1:
        assert (steam_app_id, expected_title) == (1_145_360, "Hades")
        self.calls += 1
        return _projection()


def test_full_run_guard_rejects_overlap_and_releases_after_cancellation() -> None:
    async def exercise() -> tuple[int, int]:
        igdb = _BlockingIgdb()
        steam = _SteamSource()
        research_object, material_igdb, material_steam = _materials()
        del research_object
        extractor = _Extractor(_drafts(material_igdb, material_steam))
        selector = _Selector()
        service = SelectedIgdbSteamResearchReportService(
            igdb,
            steam,
            _settings(),
            provider_factory=lambda _settings: (extractor, selector),
        )
        first = asyncio.create_task(service.run(_REQUEST))
        await igdb.started.wait()
        with pytest.raises(SelectedIgdbSteamResearchReportError) as busy:
            await service.run(_REQUEST)
        assert busy.value.category == "research_report_busy"
        assert steam.calls == 0
        first.cancel()
        with pytest.raises(asyncio.CancelledError):
            await first
        igdb.block = False
        completed = await service.run(_REQUEST)
        assert completed.report_result.report.report_id.startswith("report-")
        return igdb.calls, steam.calls

    assert asyncio.run(exercise()) == (2, 1)


def _snapshot() -> dict[str, object]:
    result, _extractor, _selector = _run()
    sources = SelectedIgdbSteamResearchSources(
        igdb_game_profile=SelectedIgdbResearchSource(
            source_game_id=1942,
            title="Hades",
        ),
        steam_store_product_page=SteamStoreResearchSource(
            steam_app_id=1_145_360,
            title="Hades",
            canonical_url=cast(
                Any, "https://store.steampowered.com/app/1145360/hades/"
            ),
        ),
    )
    wrapped = SelectedIgdbSteamResearchReportResult(
        research_sources=sources,
        report_result=result,
    )
    data = selected_igdb_steam_research_report_run_data(_REQUEST, wrapped)
    api_bytes = json.dumps(
        data,
        ensure_ascii=False,
        allow_nan=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode()
    report = result.report
    return {
        "manifest_version": "g9b_selected_igdb_steam_migration_v1",
        "baseline_commit": "7e9d1d19a17d0de134dd4c39133169066825bd38",
        "request": _REQUEST.model_dump(mode="json"),
        "research_object": report.research_object.model_dump(mode="json"),
        "source_records": [
            record.model_dump(mode="json") for record in report.source_records
        ],
        "content_digests": [
            {
                "source_id": record.source_id,
                "content_sha256": record.content_sha256,
            }
            for record in report.source_records
        ],
        "source_ids": [record.source_id for record in report.source_records],
        "facts": [fact.model_dump(mode="json") for fact in report.structured_facts],
        "claims": [claim.model_dump(mode="json") for claim in report.report_claims],
        "top_finding_claim_ids": list(report.top_finding_claim_ids),
        "audit": [row.model_dump(mode="json") for row in report.claim_evidence_audit],
        "sections": [section.model_dump(mode="json") for section in report.sections],
        "provider_metadata": report.provider_metadata.model_dump(mode="json"),
        "markdown_sha256": hashlib.sha256(result.markdown.encode()).hexdigest(),
        "markdown_bytes": len(result.markdown.encode()),
        "json_sha256": hashlib.sha256(result.json_export.encode()).hexdigest(),
        "json_bytes": len(result.json_export.encode()),
        "coverage": limited_multi_source_coverage(),
        "api_success_data_identity": {
            "keys": list(data),
            "sha256": hashlib.sha256(api_bytes).hexdigest(),
            "bytes": len(api_bytes),
        },
    }


def test_g9b_migration_manifest_is_complete_and_reproducible() -> None:
    manifest = json.loads(_MANIFEST.read_text(encoding="utf-8"))

    assert manifest == _snapshot()
    assert manifest["api_success_data_identity"]["keys"] == [
        "operation",
        "research_sources",
        "coverage",
        "rendered_markdown",
        "json_export",
        "run_metadata",
    ]
    assert len(manifest["source_records"]) == 2
    assert manifest["coverage"]["independent_triangulation"] is False
