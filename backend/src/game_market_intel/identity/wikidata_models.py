"""Strict models for the volatile Wikidata identity-only helper."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

from game_market_intel.identity.models import (
    MAX_LANGUAGE_BYTES,
    MAX_NAME_BYTES,
    MAX_NAME_SCALARS,
    normalize_bounded_text,
    normalize_language_tag,
)

MAX_PROJECTED_RESPONSE_BYTES = 196_608
MAX_FINAL_CANDIDATES = 5
MAX_TITLE_SCALARS = 300
MAX_TITLE_BYTES = 1_200
MAX_DESCRIPTION_SCALARS = 500
MAX_DESCRIPTION_BYTES = 2_000

WikidataIdentityErrorCategory = Literal[
    "identity_input",
    "identity_busy",
    "identity_source_queue_busy",
    "identity_source_wait_expired",
    "identity_timeout",
    "identity_rate_limited",
    "identity_upstream",
    "identity_response_invalid",
]


class StrictWikidataIdentityModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, validate_default=True)


class WikidataIdentityResolveRequest(StrictWikidataIdentityModel):
    game_name: str
    language: str = "en"

    @field_validator("game_name", mode="before")
    @classmethod
    def validate_game_name(cls, value: Any) -> str:
        return normalize_bounded_text(
            value,
            minimum_scalars=1,
            maximum_scalars=MAX_NAME_SCALARS,
            maximum_bytes=MAX_NAME_BYTES,
        )

    @field_validator("language", mode="before")
    @classmethod
    def validate_language(cls, value: Any) -> str:
        return normalize_language_tag(value)


class WikidataIdentityAttribution(StrictWikidataIdentityModel):
    source: Literal["Wikidata"] = "Wikidata"
    information_url: Literal["https://www.wikidata.org/"] = "https://www.wikidata.org/"
    license: Literal["CC0"] = "CC0"


class WikidataIdentityProvenance(StrictWikidataIdentityModel):
    provider: Literal["wikidata"] = "wikidata"
    wikidata_id: Annotated[str, Field(pattern=r"^Q[1-9][0-9]*$")]
    entity_url: str

    @model_validator(mode="after")
    def validate_entity_url(self) -> WikidataIdentityProvenance:
        if self.entity_url != f"https://www.wikidata.org/wiki/{self.wikidata_id}":
            raise ValueError("entity_url must be derived from the validated QID")
        return self


def _safe_text(
    value: Any,
    *,
    maximum_scalars: int,
    maximum_bytes: int,
) -> str:
    return normalize_bounded_text(
        value,
        minimum_scalars=1,
        maximum_scalars=maximum_scalars,
        maximum_bytes=maximum_bytes,
    )


class WikidataIdentityCandidate(StrictWikidataIdentityModel):
    candidate_id: Annotated[str, Field(pattern=r"^wdc-[0-9a-f]{12}$")]
    source: Literal["wikidata"] = "wikidata"
    wikidata_id: Annotated[str, Field(pattern=r"^Q[1-9][0-9]*$")]
    display_title: str
    description: str | None
    identity_provenance: WikidataIdentityProvenance
    requires_confirmation: Literal[True] = True

    @field_validator("display_title", mode="before")
    @classmethod
    def validate_title(cls, value: Any) -> str:
        return _safe_text(
            value,
            maximum_scalars=MAX_TITLE_SCALARS,
            maximum_bytes=MAX_TITLE_BYTES,
        )

    @field_validator("description", mode="before")
    @classmethod
    def validate_description(cls, value: Any) -> str | None:
        if value is None:
            return None
        return _safe_text(
            value,
            maximum_scalars=MAX_DESCRIPTION_SCALARS,
            maximum_bytes=MAX_DESCRIPTION_BYTES,
        )

    @model_validator(mode="after")
    def validate_provenance(self) -> WikidataIdentityCandidate:
        if self.identity_provenance.wikidata_id != self.wikidata_id:
            raise ValueError("candidate and provenance QIDs must agree")
        return self


class WikidataIdentityResolveData(StrictWikidataIdentityModel):
    operation: Literal["wikidata_identity_resolve"] = "wikidata_identity_resolve"
    provider: Literal["wikidata"] = "wikidata"
    request_mode: Literal["name"] = "name"
    requested_language: str
    candidates: tuple[WikidataIdentityCandidate, ...] = Field(
        max_length=MAX_FINAL_CANDIDATES
    )
    attribution: WikidataIdentityAttribution = Field(
        default_factory=WikidataIdentityAttribution
    )

    @field_validator("requested_language", mode="before")
    @classmethod
    def validate_requested_language(cls, value: Any) -> str:
        normalized = normalize_language_tag(value)
        if len(normalized.encode("utf-8", "strict")) > MAX_LANGUAGE_BYTES:
            raise ValueError("language exceeds its byte limit")
        return normalized
