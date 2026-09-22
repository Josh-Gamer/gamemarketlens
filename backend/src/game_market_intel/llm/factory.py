"""Create the configured competitor-summary provider."""

from typing import cast

from openai import OpenAI

from game_market_intel.config import AppSettings
from game_market_intel.llm.base import (
    CompetitorSummaryProvider,
    ProviderConfigurationError,
)
from game_market_intel.llm.mock import MockCompetitorSummaryProvider
from game_market_intel.llm.openai_provider import (
    OpenAIClient,
    OpenAICompetitorSummaryProvider,
)
from game_market_intel.research_reports.cost_policy import HISTORIC_MODEL, LUNA_MODEL


def create_competitor_summary_provider(
    settings: AppSettings,
    *,
    openai_client: OpenAIClient | None = None,
) -> CompetitorSummaryProvider:
    """Build the selected provider without silently changing provider mode."""

    if settings.provider == "mock":
        return MockCompetitorSummaryProvider()
    if settings.openai_model and settings.openai_model.strip() == HISTORIC_MODEL:
        raise ProviderConfigurationError(
            f"OPENAI_MODEL={HISTORIC_MODEL} is retired for new requests; "
            f"set OPENAI_MODEL={LUNA_MODEL}."
        )

    key = (
        settings.openai_api_key.get_secret_value().strip()
        if settings.openai_api_key is not None
        else ""
    )
    if not key:
        raise ProviderConfigurationError(
            "GMI_PROVIDER=openai requires OPENAI_API_KEY in the local .env file "
            "or process environment. Set it and rerun, or use GMI_PROVIDER=mock."
        )

    model = settings.openai_model.strip() if settings.openai_model else ""
    if not model:
        raise ProviderConfigurationError(
            "GMI_PROVIDER=openai requires OPENAI_MODEL in the local .env file "
            "or process environment. Set an available model and rerun."
        )

    client = openai_client
    if client is None:
        client = cast(OpenAIClient, OpenAI(api_key=key))
    return OpenAICompetitorSummaryProvider(client=client, model=model)
