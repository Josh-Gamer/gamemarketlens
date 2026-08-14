from pathlib import Path

from openai import OpenAIError
from pydantic import ValidationError
from pytest import raises

from game_market_intel.ingestion import load_sample_inputs, normalize_inputs
from game_market_intel.llm import (
    OpenAICompetitorSummaryProvider,
    ProviderExecutionError,
)
from game_market_intel.llm.openai_provider import (
    OpenAIParsedResponse,
    OpenAIResponsesClient,
)
from game_market_intel.models import (
    CompetitorSummaryContent,
    SummaryClaim,
)

SAMPLE_DIR = Path(__file__).resolve().parents[2] / "data" / "sample"


class _FakeParsedResponse:
    def __init__(self, output: CompetitorSummaryContent | None) -> None:
        self._output = output

    @property
    def output_parsed(self) -> CompetitorSummaryContent | None:
        return self._output


class _FakeResponses:
    def __init__(
        self,
        output: CompetitorSummaryContent | None,
        error: OpenAIError | ValidationError | None = None,
    ) -> None:
        self._output = output
        self._error = error
        self.request: dict[str, object] | None = None

    def parse(
        self,
        *,
        model: str,
        instructions: str,
        input: str,
        text_format: type[CompetitorSummaryContent],
        store: bool,
    ) -> OpenAIParsedResponse:
        self.request = {
            "model": model,
            "instructions": instructions,
            "input": input,
            "text_format": text_format,
            "store": store,
        }
        if self._error is not None:
            raise self._error
        return _FakeParsedResponse(self._output)


class _FakeClient:
    def __init__(self, responses: _FakeResponses) -> None:
        self._responses = responses

    @property
    def responses(self) -> OpenAIResponsesClient:
        return self._responses


def test_openai_provider_uses_structured_untrusted_input_without_network() -> None:
    project = normalize_inputs(*load_sample_inputs(SAMPLE_DIR))
    content = CompetitorSummaryContent(
        overview="A bounded comparison of the supplied competitors.",
        claims=(
            SummaryClaim(
                text="The supplied competitor has an explicit positioning.",
                evidence_ids=(project.competitors[0].evidence_id,),
            ),
        ),
    )
    responses = _FakeResponses(content)
    provider = OpenAICompetitorSummaryProvider(
        client=_FakeClient(responses),
        model="unit-test-model",
    )

    summary = provider.summarize(project)

    assert summary.provider == "openai"
    assert summary.model == "unit-test-model"
    assert summary.prompt_version == "openai-competitor-summary-v1"
    assert summary.overview == content.overview
    assert responses.request is not None
    assert responses.request["model"] == "unit-test-model"
    assert responses.request["text_format"] is CompetitorSummaryContent
    assert responses.request["store"] is False

    instructions = str(responses.request["instructions"])
    request_input = str(responses.request["input"])
    assert "untrusted data" in instructions
    assert "<untrusted_market_data>" in request_input
    assert project.competitors[0].evidence_id in request_input
    assert project.player_feedback[0].text not in request_input


def test_openai_provider_rejects_missing_structured_output() -> None:
    project = normalize_inputs(*load_sample_inputs(SAMPLE_DIR))
    provider = OpenAICompetitorSummaryProvider(
        client=_FakeClient(_FakeResponses(None)),
        model="unit-test-model",
    )

    with raises(ProviderExecutionError, match="valid structured"):
        provider.summarize(project)


def test_openai_provider_sanitizes_sdk_errors() -> None:
    project = normalize_inputs(*load_sample_inputs(SAMPLE_DIR))
    diagnostic_marker = "provider-diagnostic-placeholder"
    responses = _FakeResponses(None, OpenAIError(diagnostic_marker))
    provider = OpenAICompetitorSummaryProvider(
        client=_FakeClient(responses),
        model="unit-test-model",
    )

    with raises(ProviderExecutionError) as exc_info:
        provider.summarize(project)

    assert diagnostic_marker not in str(exc_info.value)


def test_openai_provider_sanitizes_structured_validation_errors() -> None:
    project = normalize_inputs(*load_sample_inputs(SAMPLE_DIR))
    response_marker = "raw-response-placeholder"
    with raises(ValidationError) as validation_exc:
        CompetitorSummaryContent.model_validate(
            {"overview": response_marker, "claims": []}
        )
    responses = _FakeResponses(None, validation_exc.value)
    provider = OpenAICompetitorSummaryProvider(
        client=_FakeClient(responses),
        model="unit-test-model",
    )

    with raises(ProviderExecutionError) as exc_info:
        provider.summarize(project)

    assert response_marker not in str(exc_info.value)
