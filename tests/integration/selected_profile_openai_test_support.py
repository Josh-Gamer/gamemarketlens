"""Synthetic OpenAI client for selected-profile provider-boundary regressions."""

import json
from typing import Any, Literal, cast

from pydantic import BaseModel

SelectedProfileOutputMode = Literal[
    "g4_source_local",
    "g4_multi_reference",
    "g4_summary_positioning_overflow",
    "g4_summary_core_overflow",
    "g9b_source_local",
    "g9b_multi_reference",
    "g9b_about_observed_overflow",
    "g9b_about_positioning_overflow",
    "g9b_about_lawful_max",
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
        preset_id = cast(str, payload["selected_preset_id"])
        fact_slots = _selected_fact_slots(self.mode, preset_id, sources)
        parsed = text_format.model_validate({"fact_slots": fact_slots})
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


def _selected_fact_slots(
    mode: SelectedProfileOutputMode,
    preset_id: str,
    sources: list[dict[str, Any]],
) -> dict[str, tuple[dict[str, object], ...]]:
    segments = _segments_by_kind(sources)
    if preset_id == "selected_igdb_profile_v1":
        slots: dict[str, tuple[dict[str, object], ...]] = {
            "igdb_summary_product_positioning": (),
            "igdb_summary_core_experience": (),
            "igdb_storyline_core_experience": (),
        }
    else:
        slots = {
            "igdb_summary_product_positioning": (),
            "igdb_storyline_core_experience": (),
            "steam_short_product_positioning": (),
            "steam_about_product_positioning": (),
            "steam_about_core_experience": (),
        }
    if mode == "g4_source_local":
        slots["igdb_summary_product_positioning"] = (
            _fact(
                fact_type="product_positioning",
                subject="Synthetic profile positioning",
                statement="The summary presents a bounded synthetic adventure.",
                references=(_reference(segments["summary"]),),
            ),
        )
        slots["igdb_storyline_core_experience"] = (
            _fact(
                fact_type="core_experience",
                subject="Synthetic profile experience",
                statement="The storyline describes a bounded synthetic journey.",
                references=(_reference(segments["storyline"]),),
            ),
        )
        return slots
    if mode == "g4_multi_reference":
        slots["igdb_summary_core_experience"] = (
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
        return slots
    if mode in {
        "g4_summary_positioning_overflow",
        "g4_summary_core_overflow",
    }:
        fact_type = (
            "product_positioning"
            if mode == "g4_summary_positioning_overflow"
            else "core_experience"
        )
        slot = (
            "igdb_summary_product_positioning"
            if fact_type == "product_positioning"
            else "igdb_summary_core_experience"
        )
        slots[slot] = tuple(
            _fact(
                fact_type=fact_type,
                subject=f"Synthetic duplicate {index}",
                statement=f"Synthetic summary duplicate {index}.",
                references=(_reference(segments["summary"]),),
            )
            for index in (1, 2)
        )
        return slots
    if mode == "g9b_source_local":
        slots["igdb_summary_product_positioning"] = (
            _fact(
                fact_type="product_positioning",
                subject="Synthetic database positioning",
                statement="The database summary presents a tactical synthetic game.",
                references=(_reference(segments["summary"]),),
            ),
        )
        slots["steam_short_product_positioning"] = (
            _fact(
                fact_type="product_positioning",
                subject="Synthetic storefront positioning",
                statement="The storefront snippet presents a tactical synthetic game.",
                references=(_reference(segments["steam_short_description"]),),
            ),
        )
        return slots
    if mode == "g9b_multi_reference":
        slots["steam_short_product_positioning"] = (
            _fact(
                fact_type="product_positioning",
                subject="Merged synthetic positioning",
                statement=(
                    "Two similar source segments are merged into one forbidden fact."
                ),
                references=(
                    _reference(segments["summary"]),
                    _reference(segments["steam_short_description"]),
                ),
            ),
        )
        return slots
    if mode == "g9b_about_lawful_max":
        slots["steam_about_product_positioning"] = tuple(
            _fact(
                fact_type="product_positioning",
                subject=f"Synthetic About positioning {index}",
                statement=f"Synthetic About positioning statement {index}.",
                references=(_reference(segments["steam_about"]),),
            )
            for index in (1, 2)
        )
        slots["steam_about_core_experience"] = (
            _fact(
                fact_type="core_experience",
                subject="Synthetic About core experience",
                statement="Synthetic About core-experience statement.",
                references=(_reference(segments["steam_about"]),),
            ),
        )
        return slots
    if mode == "g9b_about_observed_overflow":
        slots["steam_about_product_positioning"] = (
            _fact(
                fact_type="product_positioning",
                subject="Synthetic About positioning",
                statement="Synthetic About positioning statement.",
                references=(_reference(segments["steam_about"]),),
            ),
        )
        slots["steam_about_core_experience"] = tuple(
            _fact(
                fact_type="core_experience",
                subject=f"Synthetic About core {index}",
                statement=f"Synthetic About core statement {index}.",
                references=(_reference(segments["steam_about"]),),
            )
            for index in (1, 2)
        )
        return slots
    slots["steam_about_product_positioning"] = tuple(
        _fact(
            fact_type="product_positioning",
            subject=f"Synthetic About positioning {index}",
            statement=f"Synthetic About positioning statement {index}.",
            references=(_reference(segments["steam_about"]),),
        )
        for index in (1, 2, 3)
    )
    return slots
