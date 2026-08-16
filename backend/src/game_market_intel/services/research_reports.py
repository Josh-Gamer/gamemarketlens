"""Atomic shared pipeline for checked-in automatic research reports."""

import re
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime
from typing import Literal
from uuid import uuid4

from pydantic import ValidationError

from game_market_intel.config import AppSettings, load_settings
from game_market_intel.llm.base import (
    ProviderConfigurationError,
    ProviderError,
    ProviderExecutionError,
)
from game_market_intel.research_report_examples import (
    get_research_report_example,
)
from game_market_intel.research_reports.export import (
    ResearchReportExportError,
    render_automatic_research_report_json,
)
from game_market_intel.research_reports.fact_budgets import (
    FactProjectionValidationError,
    OwnedFactDraft,
    ResearchFactBudgetPlanV1,
    bind_extracted_drafts,
    checked_in_fixture_budget,
    merge_owned_drafts,
    validate_primary_selection_budget,
)
from game_market_intel.research_reports.ids import create_fact_id
from game_market_intel.research_reports.igdb_fact_projector import (
    IgdbStructuredFactProjector,
)
from game_market_intel.research_reports.models import (
    AutomaticResearchReportExport,
    ResearchObject,
    ResearchReportProviderMetadata,
    ResearchReportResult,
)
from game_market_intel.research_reports.packets import (
    PacketValidationError,
    load_research_source_packet,
    normalize_research_packet,
)
from game_market_intel.research_reports.providers import (
    ResearchReportSynthesizer,
    StructuredFactExtractor,
    create_research_report_providers,
)
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.research_reports.report import (
    render_automatic_research_report,
)
from game_market_intel.research_reports.source_projection import (
    ValidatedProjectedSourceMaterial,
    build_generic_text_materials,
)
from game_market_intel.research_reports.steam_store_fact_projector import (
    SteamStoreStructuredFactProjector,
)
from game_market_intel.research_reports.steam_user_review_fact_filtering import (
    SteamUserReviewFactFilteringExtractor,
    bind_filtered_player_feedback_drafts,
)
from game_market_intel.research_reports.steam_user_review_fact_projector import (
    SteamUserReviewLimitationProjector,
)
from game_market_intel.research_reports.synthesis import (
    build_report_projection_inventory,
    project_report_fact_selection,
)
from game_market_intel.research_reports.validation import (
    GENERAL_REPORT_SECTION_CONTRACT,
    ResearchCitationValidationError,
    build_claim_evidence_audit,
    derive_top_finding_claim_ids,
    validate_fact_extraction,
    validate_report_synthesis,
)
from game_market_intel.research_reports.wikidata_fact_projector import (
    WIKIDATA_SELECTOR_PRIVATE_OWNER_KEYS,
    WikidataStructuredFactProjector,
)
from game_market_intel.sources.steam_user_reviews import SteamUserReviewsCollection

type ResearchReportPipelineErrorKind = Literal[
    "input_validation",
    "provider_configuration",
    "provider_execution",
    "citation_validation",
    "invalid_export",
    "unknown_internal",
]


class ResearchReportPipelineError(RuntimeError):
    """Safe structured error at the automatic-report service boundary."""

    def __init__(self, message: str, *, kind: ResearchReportPipelineErrorKind) -> None:
        super().__init__(message)
        self.kind = kind


def _default_clock() -> datetime:
    return datetime.now(UTC)


def _default_report_id_factory() -> str:
    return f"report-{uuid4().hex[:12]}"


def _provider_metadata(
    extractor: StructuredFactExtractor,
    synthesizer: ResearchReportSynthesizer,
) -> ResearchReportProviderMetadata:
    extractor_metadata = extractor.metadata
    synthesizer_metadata = synthesizer.metadata
    if (
        extractor_metadata.provider != synthesizer_metadata.provider
        or extractor_metadata.mode != synthesizer_metadata.mode
    ):
        raise ProviderConfigurationError(
            "Research-report extractor and synthesizer must use one provider mode."
        )
    return ResearchReportProviderMetadata(
        provider=extractor_metadata.provider,
        mode=extractor_metadata.mode,
        extractor_model=extractor_metadata.model,
        extractor_prompt_version=extractor_metadata.prompt_version,
        synthesizer_model=synthesizer_metadata.model,
        synthesizer_prompt_version=synthesizer_metadata.prompt_version,
        provider_call_count=2 if extractor_metadata.provider == "openai" else 0,
    )


def run_research_report_from_validated_materials(
    research_object: ResearchObject,
    materials: tuple[ValidatedProjectedSourceMaterial, ...],
    extractor: StructuredFactExtractor,
    synthesizer: ResearchReportSynthesizer,
    *,
    budget_plan: ResearchFactBudgetPlanV1,
    clock: Callable[[], datetime] = _default_clock,
    report_id_factory: Callable[[], str] = _default_report_id_factory,
    review_collection: SteamUserReviewsCollection | None = None,
    cancellation_check: Callable[[], None] | None = None,
    deterministic_drafts_override: tuple[OwnedFactDraft, ...] | None = None,
) -> ResearchReportResult:
    """Run the sole fact/claim/render/export pipeline over trusted materials."""

    try:
        metadata = _provider_metadata(extractor, synthesizer)
    except ProviderConfigurationError as exc:
        raise ResearchReportPipelineError(
            str(exc),
            kind="provider_configuration",
        ) from None
    except (ValidationError, ValueError):
        raise ResearchReportPipelineError(
            "The research-report provider configuration is invalid.",
            kind="provider_configuration",
        ) from None
    except Exception:
        raise ResearchReportPipelineError(
            "The research-report provider configuration failed safely.",
            kind="unknown_internal",
        ) from None

    try:
        deterministic_drafts: tuple[OwnedFactDraft, ...] = ()
        if budget_plan.preset_id == "selected_igdb_wikidata_profile_v1":
            if deterministic_drafts_override is None:
                raise FactProjectionValidationError(
                    "G11C requires the finalized deterministic source comparison."
                )
            deterministic_drafts = deterministic_drafts_override
        elif deterministic_drafts_override is not None:
            raise FactProjectionValidationError(
                "A deterministic draft override is forbidden for this preset."
            )
        elif budget_plan.preset_id == "selected_igdb_profile_v1":
            if len(materials) != 1:
                raise FactProjectionValidationError(
                    "Selected IGDB projection requires exactly one source."
                )
            deterministic_drafts = IgdbStructuredFactProjector().project(materials[0])
        elif budget_plan.preset_id == "selected_wikidata_profile_v1":
            if len(materials) != 1:
                raise FactProjectionValidationError(
                    "Selected Wikidata projection requires exactly one source."
                )
            deterministic_drafts = WikidataStructuredFactProjector().project(
                materials[0]
            )
        elif budget_plan.preset_id == "selected_igdb_steam_store_v1":
            if len(materials) != 2:
                raise FactProjectionValidationError(
                    "Selected IGDB and Steam projection requires exactly two sources."
                )
            deterministic_drafts = (
                *IgdbStructuredFactProjector(scope="igdb_steam_store").project(
                    materials[0]
                ),
                *SteamStoreStructuredFactProjector().project(materials[1]),
            )
        elif budget_plan.preset_id == "selected_igdb_steam_store_player_feedback_v1":
            if len(materials) not in {2, 4, 6} or review_collection is None:
                raise FactProjectionValidationError(
                    "Player-feedback projection requires exact base and pair sources."
                )
        if cancellation_check is not None:
            cancellation_check()
        extraction = extractor.extract(research_object, materials)
        if budget_plan.preset_id == "selected_igdb_steam_store_player_feedback_v1":
            if review_collection is None:
                raise FactProjectionValidationError(
                    "Player-feedback review collection is missing."
                )
            if not isinstance(extractor, SteamUserReviewFactFilteringExtractor):
                raise FactProjectionValidationError(
                    "Player-feedback extraction bypassed its filtering boundary."
                )
            review_filtering = extractor.filtering_result
            review_materials = materials[2:]
            deterministic_drafts = (
                *IgdbStructuredFactProjector(scope="igdb_steam_store").project(
                    materials[0]
                ),
                *SteamStoreStructuredFactProjector().project(materials[1]),
                *SteamUserReviewLimitationProjector().project(
                    review_collection,
                    review_materials,
                    filtering=review_filtering,
                ),
            )
            extracted_drafts = bind_filtered_player_feedback_drafts(
                review_filtering,
                materials,
                budget_plan,
            )
        else:
            extracted_drafts = bind_extracted_drafts(
                extraction,
                materials,
                budget_plan,
                fixture_owner=(
                    budget_plan.preset_id == "checked_in_fixture_v1"
                    and metadata.provider == "mock"
                ),
            )
        merged = merge_owned_drafts(
            deterministic_drafts,
            extracted_drafts,
            research_object_id=research_object.research_object_id,
            research_object_revision=research_object.revision,
            sources=materials,
            plan=budget_plan,
        )
        facts = validate_fact_extraction(
            research_object,
            tuple(material.material for material in materials),
            merged,
        )
    except ProviderExecutionError as exc:
        raise ResearchReportPipelineError(
            str(exc),
            kind="provider_execution",
        ) from None
    except ProviderError:
        raise ResearchReportPipelineError(
            "The fact-extraction provider failed safely.",
            kind="provider_execution",
        ) from None
    except FactProjectionValidationError:
        raise ResearchReportPipelineError(
            "The fact-extraction output did not satisfy the required structured "
            "contract.",
            kind="provider_execution",
        ) from None
    except (ResearchCitationValidationError, ValidationError, ValueError) as exc:
        raise ResearchReportPipelineError(
            str(exc),
            kind="citation_validation",
        ) from None
    except Exception:
        raise ResearchReportPipelineError(
            "The fact-extraction stage failed safely.",
            kind="unknown_internal",
        ) from None

    source_records = tuple(material.material.source_record for material in materials)
    selector_private_fact_ids = {
        create_fact_id(research_object, owned.draft)
        for owned in deterministic_drafts
        if budget_plan.preset_id
        in {"selected_wikidata_profile_v1", "selected_igdb_wikidata_profile_v1"}
        and owned.owner_key in WIKIDATA_SELECTOR_PRIVATE_OWNER_KEYS
    }
    try:
        if cancellation_check is not None:
            cancellation_check()
        inventory = build_report_projection_inventory(
            research_object,
            source_records,
            facts,
            budget_plan.coverage,
            GENERAL_REPORT_SECTION_CONTRACT,
        )
        if selector_private_fact_ids:
            inventory = replace(
                inventory,
                primary_candidates=tuple(
                    candidate
                    for candidate in inventory.primary_candidates
                    if candidate.fact_id not in selector_private_fact_ids
                ),
            )
        selection = synthesizer.synthesize(
            research_object,
            inventory.primary_candidates,
        )
        validate_primary_selection_budget(selection)
        synthesis = project_report_fact_selection(
            inventory,
            selection,
            GENERAL_REPORT_SECTION_CONTRACT,
        )
        claims, sections = validate_report_synthesis(
            research_object,
            facts,
            synthesis,
            GENERAL_REPORT_SECTION_CONTRACT,
        )
        top_finding_claim_ids = derive_top_finding_claim_ids(claims)
        audit = build_claim_evidence_audit(
            research_object,
            source_records,
            facts,
            claims,
        )
    except ProviderExecutionError as exc:
        raise ResearchReportPipelineError(
            str(exc),
            kind="provider_execution",
        ) from None
    except ProviderError:
        raise ResearchReportPipelineError(
            "The report-synthesis provider failed safely.",
            kind="provider_execution",
        ) from None
    except FactProjectionValidationError as exc:
        raise ResearchReportPipelineError(
            str(exc),
            kind="provider_execution",
        ) from None
    except (ResearchCitationValidationError, ValidationError, ValueError) as exc:
        raise ResearchReportPipelineError(
            str(exc),
            kind="citation_validation",
        ) from None
    except Exception:
        raise ResearchReportPipelineError(
            "The report-synthesis stage failed safely.",
            kind="unknown_internal",
        ) from None

    try:
        if cancellation_check is not None:
            cancellation_check()
        report_id = report_id_factory()
        if re.fullmatch(r"report-[0-9a-f]{12}", report_id) is None:
            raise ResearchReportExportError("The generated report ID is invalid.")
        generated_at = clock()
        if (
            generated_at.tzinfo is None
            or generated_at.utcoffset() is None
            or generated_at.utcoffset() != UTC.utcoffset(generated_at)
        ):
            raise ResearchReportExportError(
                "The generated report timestamp must be timezone-aware UTC."
            )
        markdown = render_automatic_research_report(
            report_id=report_id,
            research_object=research_object,
            source_records=source_records,
            facts=facts,
            claims=claims,
            sections=sections,
            top_finding_claim_ids=top_finding_claim_ids,
            claim_evidence_audit=audit,
            provider_metadata=metadata,
            generated_at=generated_at,
            presentation_policy=(
                "limited_igdb_steam_store_player_feedback"
                if budget_plan.preset_id
                == "selected_igdb_steam_store_player_feedback_v1"
                else "g11c_igdb_wikidata"
                if budget_plan.preset_id == "selected_igdb_wikidata_profile_v1"
                else "limited_igdb_steam_store"
                if budget_plan.preset_id == "selected_igdb_steam_store_v1"
                else "default"
            ),
        )
        report = AutomaticResearchReportExport(
            report_id=report_id,
            research_object=research_object,
            source_records=source_records,
            structured_facts=facts,
            report_claims=claims,
            sections=sections,
            top_finding_claim_ids=top_finding_claim_ids,
            claim_evidence_audit=audit,
            provider_metadata=metadata,
            generated_at=generated_at,
            markdown=markdown,
        )
        json_export = render_automatic_research_report_json(report)
        return ResearchReportResult(
            report=report,
            markdown=markdown,
            json_export=json_export,
        )
    except (ResearchReportExportError, ValidationError, ValueError) as exc:
        raise ResearchReportPipelineError(
            str(exc),
            kind="invalid_export",
        ) from None
    except Exception:
        raise ResearchReportPipelineError(
            "The automatic report could not be published safely.",
            kind="unknown_internal",
        ) from None


def run_research_report_example(
    example_id: str,
    *,
    extractor: StructuredFactExtractor | None = None,
    synthesizer: ResearchReportSynthesizer | None = None,
    settings: AppSettings | None = None,
    openai_client: OpenAIClient | None = None,
    clock: Callable[[], datetime] = _default_clock,
    report_id_factory: Callable[[], str] = _default_report_id_factory,
) -> ResearchReportResult:
    """Load one checked-in example, then call the shared trusted-material core."""

    try:
        example = get_research_report_example(example_id)
        packet = load_research_source_packet(example.source_packet_path)
        research_object, materials = normalize_research_packet(packet)
    except (PacketValidationError, ValidationError, ValueError):
        raise ResearchReportPipelineError(
            "The selected checked-in research packet is invalid.",
            kind="input_validation",
        ) from None

    try:
        if (extractor is None) != (synthesizer is None):
            raise ProviderConfigurationError(
                "Injected research-report providers must include both stages."
            )
        if extractor is None or synthesizer is None:
            extractor, synthesizer = create_research_report_providers(
                settings or load_settings(env_file=None),
                example,
                openai_client=openai_client,
            )
    except ProviderConfigurationError as exc:
        raise ResearchReportPipelineError(
            str(exc),
            kind="provider_configuration",
        ) from None
    except (ValidationError, ValueError):
        raise ResearchReportPipelineError(
            "The research-report provider configuration is invalid.",
            kind="provider_configuration",
        ) from None
    except Exception:
        raise ResearchReportPipelineError(
            "The research-report provider configuration failed safely.",
            kind="unknown_internal",
        ) from None

    return run_research_report_from_validated_materials(
        research_object,
        build_generic_text_materials(materials),
        extractor,
        synthesizer,
        budget_plan=checked_in_fixture_budget(),
        clock=clock,
        report_id_factory=report_id_factory,
    )
