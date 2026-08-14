from pydantic import SecretStr
from pytest import raises

from game_market_intel.config import AppSettings
from game_market_intel.llm import (
    MockCompetitorSummaryProvider,
    OpenAICompetitorSummaryProvider,
    ProviderConfigurationError,
    create_competitor_summary_provider,
)
from game_market_intel.llm.openai_provider import (
    OpenAIParsedResponse,
    OpenAIResponsesClient,
)
from game_market_intel.models import CompetitorSummaryContent


class _UnusedResponses:
    def parse(
        self,
        *,
        model: str,
        instructions: str,
        input: str,
        text_format: type[CompetitorSummaryContent],
        store: bool,
    ) -> OpenAIParsedResponse:
        raise AssertionError("Factory tests must not make provider requests")


class _FakeClient:
    def __init__(self) -> None:
        self._responses = _UnusedResponses()

    @property
    def responses(self) -> OpenAIResponsesClient:
        return self._responses


def test_factory_defaults_to_mock_even_when_openai_values_exist() -> None:
    settings = AppSettings(
        provider="mock",
        openai_api_key=SecretStr("credential-placeholder"),
        openai_model="unit-test-model",
    )

    provider = create_competitor_summary_provider(settings)

    assert isinstance(provider, MockCompetitorSummaryProvider)


def test_factory_requires_key_for_explicit_openai_selection() -> None:
    settings = AppSettings(
        provider="openai",
        openai_api_key=None,
        openai_model="unit-test-model",
    )

    with raises(ProviderConfigurationError, match="OPENAI_API_KEY"):
        create_competitor_summary_provider(settings, openai_client=_FakeClient())


def test_factory_requires_model_for_explicit_openai_selection() -> None:
    settings = AppSettings(
        provider="openai",
        openai_api_key=SecretStr("credential-placeholder"),
        openai_model=None,
    )

    with raises(ProviderConfigurationError, match="OPENAI_MODEL"):
        create_competitor_summary_provider(settings, openai_client=_FakeClient())


def test_factory_builds_openai_provider_with_injected_client() -> None:
    settings = AppSettings(
        provider="openai",
        openai_api_key=SecretStr("credential-placeholder"),
        openai_model="unit-test-model",
    )

    provider = create_competitor_summary_provider(settings, openai_client=_FakeClient())

    assert isinstance(provider, OpenAICompetitorSummaryProvider)
