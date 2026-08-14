"""G8A text partition, zero-text runtime, fixture parity, and migration proof."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from pydantic import BaseModel

from game_market_intel.config import AppSettings
from game_market_intel.research_reports.fact_budgets import (
    FactExtractionResult,
    selected_igdb_profile_budget,
)
from game_market_intel.research_reports.models import (
    FactDraft,
    FactType,
    ProviderStageMetadata,
    ResearchObject,
    SourceReference,
)
from game_market_intel.research_reports.providers.openai_provider import (
    OpenAIStructuredFactExtractor,
)
from game_market_intel.research_reports.source_projection import (
    IGDB_SUMMARY_LOCATOR,
    ValidatedProjectedSourceMaterial,
)
from game_market_intel.research_reports.synthesis import (
    ReportFactSelectionPlan,
    ReportPrimaryFactCandidate,
)
from game_market_intel.services.research_reports import (
    ResearchReportPipelineError,
    run_research_report_example,
    run_research_report_from_validated_materials,
)
from game_market_intel.services.selected_igdb_research_report import (
    build_igdb_validated_material,
)
from game_market_intel.sources.igdb_game_profile import (
    ProjectedIgdbGameProfile,
    project_igdb_game_profile,
)

_NOW = datetime(2026, 8, 2, tzinfo=UTC)
_REPORT_ID = "report-0123456789ab"
_ROOT = Path(__file__).resolve().parents[2]
_MANIFEST = (
    _ROOT
    / "tests"
    / "fixtures"
    / "research_reports"
    / "g8a_selected_igdb_migration_manifest.json"
)


def _payload(**updates: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "id": 1942,
        "name": "Synthetic Quest",
        "url": "https://www.igdb.com/games/synthetic-quest",
        "summary": "A bounded synthetic profile.",
        "storyline": "A synthetic storyline.",
        "genres": [{"id": 1, "name": "Adventure"}],
        "game_modes": [{"name": "Single player"}],
        "themes": [{"name": "Fantasy"}],
        "player_perspectives": [{"name": "Third person"}],
        "game_type": {"id": 0, "type": "Main Game"},
        "game_status": {"id": 0, "status": "Released"},
        "version_parent": None,
        "version_title": None,
        "parent_game": None,
        "involved_companies": [
            {
                "developer": True,
                "publisher": False,
                "company": {"name": "Dev"},
            },
            {
                "developer": False,
                "publisher": True,
                "company": {"name": "Pub"},
            },
        ],
        "platforms": [{"name": "PC"}],
        "first_release_date": 1_700_000_000,
        "release_dates": [
            {
                "date": 1_700_000_000,
                "human": "2023",
                "platform": {"name": "PC"},
                "release_region": {"region": "Worldwide"},
                "status": {"name": "Full Release"},
            }
        ],
    }
    payload.update(updates)
    return payload


def _material(
    **updates: Any,
) -> tuple[
    ProjectedIgdbGameProfile,
    ResearchObject,
    ValidatedProjectedSourceMaterial,
]:
    profile = project_igdb_game_profile(
        [_payload(**updates)],
        1942,
        retrieved_at=_NOW,
    )
    research_object, material = build_igdb_validated_material(profile, revision=7)
    return profile, research_object, material


class EmptyExtractor:
    def __init__(self, output: FactExtractionResult | None = None) -> None:
        self.output = output or FactExtractionResult()
        self.calls = 0
        self.segments: tuple[str, ...] | None = None

    @property
    def metadata(self) -> ProviderStageMetadata:
        return ProviderStageMetadata(
            provider="openai",
            model="g8a-fake",
            prompt_version="openai-research-unstructured-fact-extractor-v2",
            mode="online",
        )

    def extract(
        self,
        research_object: ResearchObject,
        sources: tuple[ValidatedProjectedSourceMaterial, ...],
    ) -> FactExtractionResult:
        del research_object
        self.calls += 1
        self.segments = tuple(
            segment.locator
            for source in sources
            for segment in source.unstructured_segments
        )
        return self.output


class FirstSelector:
    def __init__(self) -> None:
        self.calls = 0

    @property
    def metadata(self) -> ProviderStageMetadata:
        return ProviderStageMetadata(
            provider="openai",
            model="g8a-fake",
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
        return ReportFactSelectionPlan(
            primary_fact_ids=(primary_candidates[0].fact_id,)
        )


class ParsedResponse:
    def __init__(self, output: BaseModel) -> None:
        self._output = output

    @property
    def output_parsed(self) -> object:
        return self._output


class CaptureResponses:
    def __init__(self, output: BaseModel) -> None:
        self.output = output
        self.calls: list[dict[str, object]] = []

    def parse(
        self,
        *,
        model: str,
        instructions: str,
        input: str,
        text_format: type[BaseModel],
        store: bool,
    ) -> ParsedResponse:
        self.calls.append(
            {
                "model": model,
                "instructions": instructions,
                "input": input,
                "text_format": text_format,
                "store": store,
            }
        )
        return ParsedResponse(self.output)


class CaptureClient:
    def __init__(self, output: BaseModel) -> None:
        self._responses = CaptureResponses(output)

    @property
    def responses(self) -> CaptureResponses:
        return self._responses


def test_selected_extractor_input_is_summary_storyline_only() -> None:
    _, research_object, material = _material()
    client = CaptureClient(FactExtractionResult())
    extractor = OpenAIStructuredFactExtractor(client, "g8a-fake")

    assert extractor.extract(research_object, (material,)).facts == ()

    assert len(client.responses.calls) == 1
    call = client.responses.calls[0]
    assert call["store"] is False
    assert call["text_format"] is FactExtractionResult
    serialized = str(call["input"])
    assert serialized.startswith("<untrusted_research_text_segments>\n")
    assert serialized.endswith("\n</untrusted_research_text_segments>")
    payload = json.loads(serialized.split("\n", 1)[1].rsplit("\n", 1)[0])
    assert set(payload) == {"research_object", "sources"}
    assert set(payload["research_object"]) == {
        "research_object_id",
        "title",
        "revision",
    }
    assert len(payload["sources"]) == 1
    source = payload["sources"][0]
    assert set(source) == {
        "source_id",
        "source_family",
        "source_type",
        "segments",
    }
    assert [segment["segment_kind"] for segment in source["segments"]] == [
        "summary",
        "storyline",
    ]
    assert [segment["maximum_facts"] for segment in source["segments"]] == [2, 1]
    assert [segment["locator"] for segment in source["segments"]] == [
        "json:igdb_game_profile_source_v1#/summary",
        "json:igdb_game_profile_source_v1#/storyline",
    ]
    assert source["segments"][0]["allowed_fact_types"] == [
        "product_positioning",
        "core_experience",
    ]
    assert source["segments"][0]["allowed_classifications"] == ["quotation_summary"]

    for forbidden_key in (
        "content_text",
        "source_record",
        "canonical_title",
        "canonical_url",
        "developers",
        "publishers",
        "platforms",
        "release_dates",
        "genres",
        "game_type",
        "game_status",
        "projection_limitations",
        "safe_excerpt",
        "reuse_note",
        "attribution",
        "provider_source_id",
        "retrieved_at",
    ):
        assert f'"{forbidden_key}"' not in serialized
    for forbidden_value in (
        "Dev",
        "Pub",
        "Adventure",
        "Worldwide",
        "OPENAI_API_KEY",
        "synthetic-token",
    ):
        assert forbidden_value not in serialized


def test_zero_text_still_calls_extractor_and_selector_once() -> None:
    _, research_object, material = _material(summary=None, storyline=None)
    extractor = EmptyExtractor()
    selector = FirstSelector()

    result = run_research_report_from_validated_materials(
        research_object,
        (material,),
        extractor,
        selector,
        budget_plan=selected_igdb_profile_budget(),
        clock=lambda: _NOW,
        report_id_factory=lambda: _REPORT_ID,
    )

    assert extractor.calls == selector.calls == 1
    assert extractor.segments == ()
    assert result.report.provider_metadata.provider_call_count == 2
    assert len(result.report.structured_facts) == 10
    assert all(
        reference.locator
        not in {IGDB_SUMMARY_LOCATOR, "json:igdb_game_profile_source_v1#/storyline"}
        for fact in result.report.structured_facts
        for reference in fact.source_references
    )


def test_zero_text_rejects_nonempty_extractor_output_before_selector() -> None:
    _, research_object, material = _material(summary=None, storyline=None)
    source_id = material.material.source_record.source_id
    output = FactExtractionResult(
        facts=(
            FactDraft(
                fact_type="product_positioning",
                subject="Synthetic Quest",
                statement="This draft has no declared segment.",
                classification="quotation_summary",
                source_references=(
                    SourceReference(
                        source_id=source_id,
                        locator=IGDB_SUMMARY_LOCATOR,
                    ),
                ),
            ),
        )
    )
    extractor = EmptyExtractor(output)
    selector = FirstSelector()

    with pytest.raises(ResearchReportPipelineError) as error:
        run_research_report_from_validated_materials(
            research_object,
            (material,),
            extractor,
            selector,
            budget_plan=selected_igdb_profile_budget(),
        )

    assert error.value.kind == "provider_execution"
    assert str(error.value) == (
        "The fact-extraction output did not satisfy the required structured contract."
    )
    assert extractor.calls == 1
    assert selector.calls == 0


@pytest.mark.parametrize("fact_type", ["product_positioning", "core_experience"])
def test_injected_selected_provider_still_rejects_summary_owner_slot_overflow(
    fact_type: FactType,
) -> None:
    _, research_object, material = _material()
    source_id = material.material.source_record.source_id
    facts = tuple(
        FactDraft(
            fact_type=fact_type,
            subject=f"Synthetic duplicate {index}",
            statement=f"Synthetic duplicate summary statement {index}.",
            classification="quotation_summary",
            source_references=(
                SourceReference(
                    source_id=source_id,
                    locator=IGDB_SUMMARY_LOCATOR,
                ),
            ),
        )
        for index in (1, 2)
    )
    extractor = EmptyExtractor(FactExtractionResult(facts=facts))
    selector = FirstSelector()

    with pytest.raises(ResearchReportPipelineError) as error:
        run_research_report_from_validated_materials(
            research_object,
            (material,),
            extractor,
            selector,
            budget_plan=selected_igdb_profile_budget(),
        )

    assert error.value.kind == "provider_execution"
    assert str(error.value) == (
        "The fact-extraction output did not satisfy the required structured contract."
    )
    assert extractor.calls == 1
    assert selector.calls == 0


def _after_snapshot() -> dict[str, object]:
    profile, research_object, material = _material()
    extractor = EmptyExtractor()
    selector = FirstSelector()
    result = run_research_report_from_validated_materials(
        research_object,
        (material,),
        extractor,
        selector,
        budget_plan=selected_igdb_profile_budget(),
        clock=lambda: _NOW,
        report_id_factory=lambda: _REPORT_ID,
    )
    report = result.report
    return {
        "audit": [item.model_dump(mode="json") for item in report.claim_evidence_audit],
        "claim_ids": [item.claim_id for item in report.report_claims],
        "claim_sections": [
            {"claim_id": item.claim_id, "section_id": item.section_id}
            for item in report.report_claims
        ],
        "content_sha256": material.material.source_record.content_sha256,
        "content_text_utf8_sha256": hashlib.sha256(
            material.material.content_text.encode("utf-8")
        ).hexdigest(),
        "fact_ids": [item.fact_id for item in report.structured_facts],
        "facts": [item.model_dump(mode="json") for item in report.structured_facts],
        "json_bytes": len(result.json_export.encode("utf-8")),
        "json_sha256": hashlib.sha256(result.json_export.encode("utf-8")).hexdigest(),
        "markdown_bytes": len(result.markdown.encode("utf-8")),
        "markdown_sha256": hashlib.sha256(result.markdown.encode("utf-8")).hexdigest(),
        "provider_metadata": report.provider_metadata.model_dump(mode="json"),
        "research_object_id": research_object.research_object_id,
        "safe_excerpt_sha256": hashlib.sha256(
            material.material.source_record.safe_excerpt.encode("utf-8")
        ).hexdigest(),
        "section_claim_ids": [
            {
                "section_id": item.section_id,
                "claim_ids": list(item.claim_ids),
            }
            for item in report.sections
        ],
        "source_id": material.material.source_record.source_id,
        "top_finding_claim_ids": list(report.top_finding_claim_ids),
    }


def test_selected_g4_migration_manifest_is_complete_and_reproducible() -> None:
    manifest = json.loads(_MANIFEST.read_text(encoding="utf-8"))
    assert manifest["manifest_version"] == "g8a_selected_igdb_migration_v1"
    assert manifest["baseline_commit"] == ("b43eed20abea89b5d8bb2028e45c492bd0b3ebe2")
    assert manifest["fake_input"] == {
        "identifier": "g8a-selected-igdb-full-profile-v1",
        "sha256": ("4e4476857adac6ce1c67ce350ff522e64229d8bced2e21a8c2a035be8214f108"),
    }
    fake_hash = hashlib.sha256(
        json.dumps(
            _payload(),
            ensure_ascii=False,
            separators=(",", ":"),
            sort_keys=True,
        ).encode("utf-8")
    ).hexdigest()
    assert fake_hash == manifest["fake_input"]["sha256"]

    before = manifest["before"]
    after = manifest["after"]
    assert after == _after_snapshot()
    for field in manifest["stable_fields"]:
        assert before[field] == after[field]
    assert manifest["stable_fields"] == [
        "research_object_id",
        "source_id",
        "content_sha256",
        "content_text_utf8_sha256",
        "safe_excerpt_sha256",
    ]
    assert set(manifest["intentionally_migrated_fields"]) == {
        "fact_ids",
        "facts",
        "claim_ids",
        "claim_sections",
        "section_claim_ids",
        "top_finding_claim_ids",
        "audit",
        "markdown_sha256",
        "markdown_bytes",
        "json_sha256",
        "json_bytes",
        "provider_metadata",
    }
    assert set(before["fact_ids"]).isdisjoint(after["fact_ids"])
    assert set(before["claim_ids"]).isdisjoint(after["claim_ids"])
    assert manifest["migration_reasons"] == {
        "facts": (
            "Selected IGDB structured metadata moved from model-owned drafts to "
            "the deterministic slot projector; the injected v2 extractor "
            "returned zero optional text facts."
        ),
        "claims_and_audit": (
            "Trusted fact payloads and IDs changed deterministically, so exact-"
            "fact claims, section relationships, top findings, and audit rows "
            "migrated transitively."
        ),
        "rendered_bytes": (
            "The fixed report renders the migrated deterministic facts and "
            "relationships without a public shape change."
        ),
        "provider_metadata": (
            "The extractor prompt contract advanced from full-packet v1 to "
            "unstructured-segment-only v2; the configured two-stage call count "
            "remained two."
        ),
    }

    for snapshot in (before, after):
        fact_ids = set(snapshot["fact_ids"])
        claim_ids = set(snapshot["claim_ids"])
        source_id = snapshot["source_id"]
        assert {fact["fact_id"] for fact in snapshot["facts"]} == fact_ids
        assert {item["claim_id"] for item in snapshot["claim_sections"]} == claim_ids
        assert {item["claim_id"] for item in snapshot["audit"]} == claim_ids
        assert all(
            set(item["resolved_fact_ids"]) <= fact_ids
            and item["resolved_source_ids"] == [source_id]
            for item in snapshot["audit"]
        )
        assert set(snapshot["top_finding_claim_ids"]) <= claim_ids
        assert {
            claim_id
            for section in snapshot["section_claim_ids"]
            for claim_id in section["claim_ids"]
        } <= claim_ids


def test_g2_checked_in_fixture_remains_exact_at_ids_and_bytes() -> None:
    result = run_research_report_example(
        "synthetic-foundation",
        settings=AppSettings.model_validate(
            {
                "GMI_PROVIDER": "mock",
                "GMI_RESEARCH_REPORT_PROVIDER": "mock",
            }
        ),
        clock=lambda: datetime(2026, 8, 1, tzinfo=UTC),
        report_id_factory=lambda: _REPORT_ID,
    )
    report = result.report
    assert [item.source_id for item in report.source_records] == [
        "src-469ad202e09f",
        "src-ea8238cbcad4",
        "src-e10bcf2c99a4",
        "src-7c2c542a134e",
        "src-cddc0445f270",
        "src-7d5a27db4565",
    ]
    assert [item.fact_id for item in report.structured_facts] == [
        "fact-b876b9f0dca5",
        "fact-fa8af1a430d9",
        "fact-29b8a20cbec1",
        "fact-70b49e0c3948",
        "fact-2a0c0c05da8d",
        "fact-cb51f4287e1a",
        "fact-1adf984a8c6d",
        "fact-a80c50f54b4e",
        "fact-ac176c514219",
        "fact-8ecd7271731d",
        "fact-9d0d72185503",
        "fact-d46fd51c74f8",
        "fact-ae29aee6499b",
        "fact-58320222aaae",
        "fact-c491a3ea9da6",
        "fact-316c9051c127",
    ]
    assert [item.claim_id for item in report.report_claims] == [
        "claim-50f22466303c",
        "claim-9a09b3d5335b",
        "claim-bd8d74b9ce13",
        "claim-a23cc86b26f7",
        "claim-01da7f1359ae",
        "claim-ce4a103beaf1",
        "claim-eef1ad4ca8ca",
        "claim-ab884a0c1bf0",
        "claim-8cb43bd5aea5",
        "claim-a846faf7e80e",
        "claim-6417d7b44e9c",
        "claim-74ef7ac4ff16",
        "claim-8f907189d6c8",
        "claim-05ac55bf2d1b",
        "claim-472ff6e50a3c",
        "claim-0964ddce78c9",
    ]
    assert list(report.top_finding_claim_ids) == [
        "claim-01da7f1359ae",
        "claim-eef1ad4ca8ca",
        "claim-a846faf7e80e",
        "claim-05ac55bf2d1b",
    ]
    assert hashlib.sha256(result.markdown.encode("utf-8")).hexdigest() == (
        "1d93c9f915a2cd4770eebc92309470c7a4e10b92d05912342105349254b12c58"
    )
    assert len(result.markdown.encode("utf-8")) == 25_654
    assert hashlib.sha256(result.json_export.encode("utf-8")).hexdigest() == (
        "eb3e2b817ba1716f10a6b703819d924e8cad52d84eaec9c87ee3c07593eb8e23"
    )
    assert len(result.json_export.encode("utf-8")) == 64_780
    assert report.provider_metadata.model_dump(mode="json") == {
        "provider": "mock",
        "mode": "offline",
        "extractor_model": "checked-in-fact-fixture-v1",
        "extractor_prompt_version": "fixture-fact-extractor-v1",
        "synthesizer_model": "checked-in-primary-fact-selection-fixture-v3",
        "synthesizer_prompt_version": "fixture-primary-fact-selector-v3",
        "provider_call_count": 0,
    }
