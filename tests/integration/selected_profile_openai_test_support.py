"""Synthetic OpenAI client for selected-profile provider-boundary regressions."""

import json
from typing import Any, Literal, cast

from pydantic import BaseModel

SelectedProfileOutputMode = Literal[
    "g4_source_local",
    "g4_multi_reference",
    "g9b_source_local",
    "g9b_multi_reference",
]


class SelectedProfileParsedResponse:
    def __init__(self, parsed: BaseModel) -> None:
        self._parsed = parsed

    @property
    def output_parsed(self) -> BaseModel:
        return self._parsed


class SelectedProfileResponses:
    def __init__(self, mode: SelectedProfileOutputMode) -> None:
        self.mode = mode
        self.calls: list[dict[str, object]] = []

    def parse(
        self,
        *,
        model: str,
        instructions: str,
        input: str,
        text_format: type[BaseModel],
        store: bool,
    ) -> SelectedProfileParsedResponse:
        del model, instructions
        stage = (
            "extraction"
            if input.startswith("<untrusted_research_text_segments>\n")
            else "selection"
        )
        self.calls.append(
            {
                "stage": stage,
                "text_format": text_format,
                "store": store,
            }
        )
        if stage == "selection":
            payload = _tagged_payload(input, "primary_fact_selection_input")
            candidates = cast(list[dict[str, Any]], payload["primary_candidates"])
            fact_id = cast(str, candidates[0]["fact_id"])
            parsed = text_format.model_validate({"primary_fact_ids": (fact_id,)})
            return SelectedProfileParsedResponse(parsed)

        payload = _tagged_payload(input, "untrusted_research_text_segments")
        sources = cast(list[dict[str, Any]], payload["sources"])
        facts = _selected_facts(self.mode, sources)
        parsed = text_format.model_validate({"facts": facts})
        return SelectedProfileParsedResponse(parsed)


class SelectedProfileOpenAIClient:
    def __init__(self, mode: SelectedProfileOutputMode) -> None:
        self._responses = SelectedProfileResponses(mode)

    @property
    def responses(self) -> SelectedProfileResponses:
        return self._responses


def _tagged_payload(input_text: str, tag: str) -> dict[str, Any]:
    prefix = f"<{tag}>\n"
    suffix = f"\n</{tag}>"
    assert input_text.startswith(prefix)
    assert input_text.endswith(suffix)
    payload = json.loads(input_text[len(prefix) : -len(suffix)])
    assert isinstance(payload, dict)
    return cast(dict[str, Any], payload)


def _segments_by_kind(
    sources: list[dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    segments: dict[str, dict[str, Any]] = {}
    for source in sources:
        for segment in cast(list[dict[str, Any]], source["segments"]):
            kind = cast(str, segment["segment_kind"])
            segments[kind] = segment
    return segments


def _reference(segment: dict[str, Any]) -> dict[str, str]:
    return {
        "source_id": cast(str, segment["source_id"]),
        "locator": cast(str, segment["locator"]),
    }


def _fact(
    *,
    fact_type: str,
    subject: str,
    statement: str,
    references: tuple[dict[str, str], ...],
) -> dict[str, object]:
    return {
        "fact_type": fact_type,
        "subject": subject,
        "statement": statement,
        "classification": "quotation_summary",
        "source_references": references,
        "conflict_group": None,
        "limitation": None,
    }


def _selected_facts(
    mode: SelectedProfileOutputMode,
    sources: list[dict[str, Any]],
) -> tuple[dict[str, object], ...]:
    segments = _segments_by_kind(sources)
    if mode == "g4_source_local":
        return (
            _fact(
                fact_type="product_positioning",
                subject="Synthetic profile positioning",
                statement="The summary presents a bounded synthetic adventure.",
                references=(_reference(segments["summary"]),),
            ),
            _fact(
                fact_type="core_experience",
                subject="Synthetic profile experience",
                statement="The storyline describes a bounded synthetic journey.",
                references=(_reference(segments["storyline"]),),
            ),
        )
    if mode == "g4_multi_reference":
        return (
            _fact(
                fact_type="core_experience",
                subject="Merged synthetic profile",
                statement="Two profile segments are merged into one forbidden fact.",
                references=(
                    _reference(segments["summary"]),
                    _reference(segments["storyline"]),
                ),
            ),
        )
    if mode == "g9b_source_local":
        return (
            _fact(
                fact_type="product_positioning",
                subject="Synthetic database positioning",
                statement="The database summary presents a tactical synthetic game.",
                references=(_reference(segments["summary"]),),
            ),
            _fact(
                fact_type="product_positioning",
                subject="Synthetic storefront positioning",
                statement="The storefront snippet presents a tactical synthetic game.",
                references=(_reference(segments["steam_short_description"]),),
            ),
        )
    return (
        _fact(
            fact_type="product_positioning",
            subject="Merged synthetic positioning",
            statement="Two similar source segments are merged into one forbidden fact.",
            references=(
                _reference(segments["summary"]),
                _reference(segments["steam_short_description"]),
            ),
        ),
    )
