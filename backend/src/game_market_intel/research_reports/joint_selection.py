"""Exact private joint selections; provider IDs never impersonate IGDB IDs."""

from __future__ import annotations

import re
from typing import Literal, Self

from pydantic import Field, field_validator, model_validator

from game_market_intel.identity.models import normalize_bounded_text
from game_market_intel.research_reports.joint_contract import JointScope
from game_market_intel.services.selected_igdb_research_report import (
    SelectedIgdbResearchReportRequest,
)
from game_market_intel.sources.itad_projection import Closed


class NeutralGameSelection(Closed):
    """A client hint only; preparation must independently verify its source."""

    canonical_source: Literal["Wikidata", "Steam"]
    canonical_source_id: str = Field(min_length=1, max_length=32)
    selected_title: str = Field(min_length=1, max_length=180)

    @field_validator("selected_title")
    @classmethod
    def bounded_title(cls, value: str) -> str:
        return normalize_bounded_text(
            value, minimum_scalars=1, maximum_scalars=180, maximum_bytes=720
        )

    @model_validator(mode="after")
    def native_identity(self) -> Self:
        value = self.canonical_source_id
        valid = (
            re.fullmatch(r"Q[1-9][0-9]{0,19}", value) is not None
            if self.canonical_source == "Wikidata"
            else re.fullmatch(r"[1-9][0-9]{0,9}", value) is not None
            and int(value) <= 4_294_967_295
        )
        if not valid:
            raise ValueError("The game identity must use its provider's exact ID.")
        return self


class NeutralTrialSelection(NeutralGameSelection):
    language: Literal["en", "zh-CN", "zh-TW"]
    exclude_ambiguous_igdb: bool = Field(
        default=False, strict=True, exclude_if=lambda value: not value
    )

    @model_validator(mode="after")
    def disputed_edge(self) -> Self:
        if self.exclude_ambiguous_igdb and self.canonical_source != "Wikidata":
            raise ValueError("Only a Wikidata selection can exclude this link.")
        return self


class SelectedNeutralResearchRequest(NeutralGameSelection):
    research_object_revision: int = Field(strict=True, gt=0)


type JointSelection = SelectedIgdbResearchReportRequest | SelectedNeutralResearchRequest


def selection_for_scope(scope: JointScope) -> JointSelection:
    selected = scope.research_object
    if selected.canonical_source == "IGDB":
        return SelectedIgdbResearchReportRequest(
            igdb_id=int(selected.canonical_source_id),
            selected_title=selected.title,
            research_object_revision=selected.revision,
        )
    return SelectedNeutralResearchRequest.model_validate(
        {
            "canonical_source": selected.canonical_source,
            "canonical_source_id": selected.canonical_source_id,
            "selected_title": selected.title,
            "research_object_revision": selected.revision,
        }
    )


def selection_matches_scope(selection: object, scope: JointScope) -> bool:
    expected = selection_for_scope(scope)
    return type(selection) is type(expected) and selection == expected
