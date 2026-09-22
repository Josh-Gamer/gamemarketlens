"""Explicit provider selection for automatic research reports."""

from typing import cast

from openai import OpenAI

from game_market_intel.config import AppSettings
from game_market_intel.llm.base import ProviderConfigurationError
from game_market_intel.research_report_examples import ResearchReportExamplePack
from game_market_intel.research_reports.cost_policy import HISTORIC_MODEL, LUNA_MODEL
from game_market_intel.research_reports.providers.base import (
    ResearchReportSynthesizer,
    StructuredFactExtractor,
)
from game_market_intel.research_reports.providers.fixture import (
    FixtureResearchReportSynthesizer,
    FixtureStructuredFactExtractor,
)
from game_market_intel.research_reports.providers.openai_provider import (
    OpenAIClient,
    OpenAIPlayerFeedbackStructuredFactExtractor,
    OpenAIResearchReportSynthesizer,
    OpenAISelectedProfileStructuredFactExtractor,
    OpenAIStructuredFactExtractor,
    SelectedProfilePresetId,
)


def _create_configured_openai_client(
    settings: AppSettings,
    *,
    openai_client: OpenAIClient | None = None,
) -> tuple[OpenAIClient, str]:
    if settings.research_report_provider != "openai":
        raise ProviderConfigurationError(
            "Selected-game automatic reports require "
            "GMI_RESEARCH_REPORT_PROVIDER=openai."
        )
    if (
        settings.research_report_openai_model
        and settings.research_report_openai_model.strip() == HISTORIC_MODEL
    ):
        raise ProviderConfigurationError(
            f"GMI_RESEARCH_REPORT_OPENAI_MODEL={HISTORIC_MODEL} is retired "
            f"for new requests; set GMI_RESEARCH_REPORT_OPENAI_MODEL={LUNA_MODEL}."
        )
    key = (
        settings.openai_api_key.get_secret_value().strip()
        if settings.openai_api_key is not None
        else ""
    )
    if not key:
        raise ProviderConfigurationError(
            "GMI_RESEARCH_REPORT_PROVIDER=openai requires OPENAI_API_KEY."
        )
    model = (
        settings.research_report_openai_model.strip()
        if settings.research_report_openai_model
        else ""
    )
    if not model:
        raise ProviderConfigurationError(
            "GMI_RESEARCH_REPORT_PROVIDER=openai requires "
            "GMI_RESEARCH_REPORT_OPENAI_MODEL."
        )
    client = openai_client
    if client is None:
        try:
            client = cast(
                OpenAIClient,
                OpenAI(
                    api_key=key,
                    timeout=30.0,
                    max_retries=0,
                ),
            )
        except Exception:
            raise ProviderConfigurationError(
                "The OpenAI research-report client could not be configured safely."
            ) from None
    return client, model


def create_openai_research_report_providers(
    settings: AppSettings,
    *,
    openai_client: OpenAIClient | None = None,
) -> tuple[StructuredFactExtractor, ResearchReportSynthesizer]:
    """Create the generic configured OpenAI extractor/synthesizer pair."""

    client, model = _create_configured_openai_client(
        settings,
        openai_client=openai_client,
    )
    return (
        OpenAIStructuredFactExtractor(client, model),
        OpenAIResearchReportSynthesizer(client, model),
    )


def create_openai_selected_profile_research_report_providers(
    settings: AppSettings,
    *,
    preset_id: SelectedProfilePresetId,
    openai_client: OpenAIClient | None = None,
) -> tuple[StructuredFactExtractor, ResearchReportSynthesizer]:
    """Create the exact owner-slot extractor for one selected report preset."""

    client, model = _create_configured_openai_client(
        settings,
        openai_client=openai_client,
    )
    return (
        OpenAISelectedProfileStructuredFactExtractor(
            client,
            model,
            preset_id=preset_id,
        ),
        OpenAIResearchReportSynthesizer(client, model),
    )


def create_openai_player_feedback_research_report_providers(
    settings: AppSettings,
    *,
    openai_client: OpenAIClient | None = None,
) -> tuple[StructuredFactExtractor, ResearchReportSynthesizer]:
    """Create the exact combined G10B extractor and unchanged selector."""

    client, model = _create_configured_openai_client(
        settings,
        openai_client=openai_client,
    )
    return (
        OpenAIPlayerFeedbackStructuredFactExtractor(client, model),
        OpenAIResearchReportSynthesizer(client, model),
    )


def create_research_report_providers(
    settings: AppSettings,
    example: ResearchReportExamplePack,
    *,
    openai_client: OpenAIClient | None = None,
) -> tuple[StructuredFactExtractor, ResearchReportSynthesizer]:
    if settings.research_report_provider == "mock":
        return (
            FixtureStructuredFactExtractor(example.fact_extraction_fixture_path),
            FixtureResearchReportSynthesizer(
                example.primary_fact_selection_fixture_path
            ),
        )
    return create_openai_research_report_providers(
        settings,
        openai_client=openai_client,
    )
