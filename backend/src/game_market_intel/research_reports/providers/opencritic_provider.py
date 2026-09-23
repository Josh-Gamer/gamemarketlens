"""One composite extraction call; the existing IGDB synthesis stays unchanged."""

from __future__ import annotations

import json
from dataclasses import dataclass
from types import GenericAlias
from typing import Any, Literal

from pydantic import Field, create_model

from game_market_intel.llm.base import ProviderExecutionError
from game_market_intel.research_reports.fact_budgets import FactExtractionResult
from game_market_intel.research_reports.models import (
    ProviderStageMetadata,
    ResearchObject,
)
from game_market_intel.research_reports.opencritic_evidence import (
    CriticSelection,
    quote_candidates,
    validate_selection,
)
from game_market_intel.research_reports.providers.openai_provider import (
    OpenAIClient,
    OpenAISelectedIgdbProfileFactExtractionContent,
    _convert_selected_profile_result,
    _load_prompt,
    _parse,
    _serialize_selected_profile_extractor_input,
)
from game_market_intel.research_reports.source_projection import (
    ValidatedProjectedSourceMaterial,
)
from game_market_intel.sources.itad_projection import Closed
from game_market_intel.sources.opencritic_critic import OpenCriticSnapshot

PROMPT_VERSION = "openai-selected-igdb-opencritic-extraction-v1"


class OpenAISelectedCriticExtractionContent(Closed):
    profile: OpenAISelectedIgdbProfileFactExtractionContent
    selection: CriticSelection


@dataclass
class CriticSelectionState:
    selection: CriticSelection | None = None


def bound_content(
    snapshot: OpenCriticSnapshot,
) -> type[OpenAISelectedCriticExtractionContent]:
    candidates = quote_candidates(snapshot)
    fields: dict[str, Any] = {}
    for band in ("high", "low"):
        ids = tuple(
            key
            for key, ordinal in candidates.items()
            if snapshot.reviews[ordinal].band == band
        )
        item_type = Literal.__getitem__(ids) if ids else str
        fields[band] = (
            GenericAlias(tuple, (item_type, Ellipsis)),
            Field(max_length=min(3, len(ids))),
        )
    selection_type = create_model(
        "BoundCriticSelection", __base__=CriticSelection, **fields
    )
    return create_model(
        "OpenAISelectedCriticExtractionContent",
        __base__=OpenAISelectedCriticExtractionContent,
        selection=(selection_type, ...),
    )


class OpenCriticStructuredFactExtractor:
    def __init__(
        self,
        client: OpenAIClient,
        model: str,
        snapshot: OpenCriticSnapshot,
        state: CriticSelectionState,
    ) -> None:
        self._client, self._model = client, model
        self._snapshot, self._state = snapshot, state
        self._metadata = ProviderStageMetadata(
            provider="openai",
            model=model,
            mode="online",
            prompt_version=PROMPT_VERSION,
        )

    @property
    def metadata(self) -> ProviderStageMetadata:
        return self._metadata

    def extract(
        self,
        research_object: ResearchObject,
        sources: tuple[ValidatedProjectedSourceMaterial, ...],
    ) -> FactExtractionResult:
        candidates = quote_candidates(self._snapshot)
        payload = [
            {
                "fact_id": key,
                "band": self._snapshot.reviews[i].band,
                "outlet": self._snapshot.reviews[i].outlet_name,
                "snippet": self._snapshot.reviews[i].snippet,
                "language": self._snapshot.reviews[i].language,
                "platforms": self._snapshot.reviews[i].platforms,
            }
            for key, i in candidates.items()
        ]
        base_input = _serialize_selected_profile_extractor_input(
            research_object,
            sources,
            "selected_igdb_profile_v1",
        )
        parsed = _parse(
            self._client,
            model=self._model,
            instructions=_load_prompt("fact_extractor_selected_profile_v2.txt")
            + "\n"
            + _load_prompt("fact_extractor_opencritic_v1.txt"),
            input_text=base_input
            + "\n<untrusted_critic_excerpts>\n"
            + json.dumps(payload, ensure_ascii=False)
            + "\n</untrusted_critic_excerpts>",
            text_format=bound_content(self._snapshot),
            expected_type=OpenAISelectedCriticExtractionContent,
            stage="fact-extraction",
        )
        try:
            validate_selection(parsed.selection, self._snapshot)
            profile = _convert_selected_profile_result(
                parsed.profile,
                "selected_igdb_profile_v1",
                sources,
            )
        except ValueError:
            raise ProviderExecutionError(
                "Critic extraction failed its trust boundary."
            ) from None
        self._state.selection = parsed.selection
        return profile
