"""OpenAI adapter for validated competitor summaries."""

import json
from importlib import resources
from typing import Protocol

from openai import OpenAIError
from pydantic import ValidationError

from game_market_intel.llm.base import ProviderExecutionError
from game_market_intel.models import (
    CompetitorSummary,
    CompetitorSummaryContent,
    NormalizedProject,
)

PROMPT_VERSION = "openai-competitor-summary-v1"


class OpenAIParsedResponse(Protocol):
    """The parsed response surface used by this adapter."""

    @property
    def output_parsed(self) -> CompetitorSummaryContent | None: ...


class OpenAIResponsesClient(Protocol):
    """Narrow Responses API surface that can be replaced by an offline fake."""

    def parse(
        self,
        *,
        model: str,
        instructions: str,
        input: str,
        text_format: type[CompetitorSummaryContent],
        store: bool,
    ) -> OpenAIParsedResponse: ...


class OpenAIClient(Protocol):
    """Client surface required by the adapter."""

    @property
    def responses(self) -> OpenAIResponsesClient: ...


def _load_instructions() -> str:
    prompt = resources.files("game_market_intel.llm.prompts").joinpath(
        "competitor_summary_v1.txt"
    )
    return prompt.read_text(encoding="utf-8")


def _serialize_untrusted_input(project: NormalizedProject) -> str:
    payload = {
        "target_game": project.game.model_dump(mode="json"),
        "competitors": [
            competitor.model_dump(mode="json") for competitor in project.competitors
        ],
    }
    serialized = json.dumps(payload, ensure_ascii=False, indent=2)
    return f"<untrusted_market_data>\n{serialized}\n</untrusted_market_data>"


class OpenAICompetitorSummaryProvider:
    """Generate a structured summary through an injected OpenAI client."""

    def __init__(self, client: OpenAIClient, model: str) -> None:
        self._client = client
        self._model = model
        self._instructions = _load_instructions()

    def summarize(self, project: NormalizedProject) -> CompetitorSummary:
        try:
            response = self._client.responses.parse(
                model=self._model,
                instructions=self._instructions,
                input=_serialize_untrusted_input(project),
                text_format=CompetitorSummaryContent,
                store=False,
            )
        except (OpenAIError, ValidationError):
            raise ProviderExecutionError(
                "The OpenAI request failed. Verify network access, model access, "
                "and provider configuration, then try again."
            ) from None

        parsed = response.output_parsed
        if parsed is None:
            raise ProviderExecutionError(
                "OpenAI did not return a valid structured competitor summary. "
                "Try again or select the mock provider."
            )

        return CompetitorSummary(
            overview=parsed.overview,
            claims=parsed.claims,
            provider="openai",
            model=self._model,
            prompt_version=PROMPT_VERSION,
        )
