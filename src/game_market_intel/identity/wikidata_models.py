"""Strict models for the volatile Wikidata identity-only helper."""

from __future__ import annotations

from typing import Annotated, Any, Literal
from urllib.parse import urlsplit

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
MAX_LIST_ITEMS = 12
MAX_TITLE_SCALARS = 300
MAX_TITLE_BYTES = 1_200
MAX_DESCRIPTION_SCALARS = 500
MAX_DESCRIPTION_BYTES = 2_000
MAX_URL_SCALARS = 2_048
MAX_URL_BYTES = 8_192
MAX_NOTE_SCALARS = 500
MAX_NOTE_BYTES = 2_000

WikidataEntityClass = Literal[
    "video_game",
    "video_game_compilation",
    "expansion",
    "downloadable_content",
    "mod",
]
WikidataIdentityErrorCategory = Literal[
    "identity_input",
    "identity_busy",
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


def _safe_text_tuple(
    value: Any,
    *,
    maximum_scalars: int,
    maximum_bytes: int,
) -> tuple[str, ...]:
    if type(value) is not tuple or len(value) > MAX_LIST_ITEMS:
        raise ValueError("value must be a bounded tuple")
    projected = tuple(
        _safe_text(
            item,
            maximum_scalars=maximum_scalars,
            maximum_bytes=maximum_bytes,
        )
        for item in value
    )
    if len(set(projected)) != len(projected):
        raise ValueError("value must be stably deduplicated")
    return projected


class WikidataIdentityCandidate(StrictWikidataIdentityModel):
    candidate_id: Annotated[str, Field(pattern=r"^wdc-[0-9a-f]{12}$")]
    source: Literal["wikidata"] = "wikidata"
    wikidata_id: Annotated[str, Field(pattern=r"^Q[1-9][0-9]*$")]
    canonical_title: str
    alternative_titles: tuple[str, ...] = Field(max_length=MAX_LIST_ITEMS)
    description: str | None
    entity_class: WikidataEntityClass
    developer_names: tuple[str, ...] = Field(max_length=MAX_LIST_ITEMS)
    publisher_names: tuple[str, ...] = Field(max_length=MAX_LIST_ITEMS)
    platforms: tuple[str, ...] = Field(max_length=MAX_LIST_ITEMS)
    publication_dates: tuple[str, ...] = Field(max_length=MAX_LIST_ITEMS)
    official_website: str | None
    steam_app_ids: tuple[str, ...] = Field(max_length=MAX_LIST_ITEMS)
    match_reasons: tuple[str, ...] = Field(max_length=MAX_LIST_ITEMS)
    ambiguity_notes: tuple[str, ...] = Field(max_length=MAX_LIST_ITEMS)
    identity_provenance: WikidataIdentityProvenance
    requires_confirmation: Literal[True] = True

    @field_validator("canonical_title", mode="before")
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

    @field_validator(
        "alternative_titles",
        "developer_names",
        "publisher_names",
        "platforms",
        mode="before",
    )
    @classmethod
    def validate_labels(cls, value: Any) -> tuple[str, ...]:
        return _safe_text_tuple(
            value,
            maximum_scalars=MAX_TITLE_SCALARS,
            maximum_bytes=MAX_TITLE_BYTES,
        )

    @field_validator("publication_dates", mode="before")
    @classmethod
    def validate_publication_dates(cls, value: Any) -> tuple[str, ...]:
        result = _safe_text_tuple(
            value,
            maximum_scalars=10,
            maximum_bytes=10,
        )
        for item in result:
            if not (
                len(item) == 4
                or (len(item) == 7 and item[4] == "-")
                or (len(item) == 10 and item[4] == "-" and item[7] == "-")
            ):
                raise ValueError("publication date has an invalid display shape")
        return result

    @field_validator("official_website", mode="before")
    @classmethod
    def validate_official_website(cls, value: Any) -> str | None:
        if value is None:
            return None
        normalized = _safe_text(
            value,
            maximum_scalars=MAX_URL_SCALARS,
            maximum_bytes=MAX_URL_BYTES,
        )
        parsed = urlsplit(normalized)
        if (
            parsed.scheme not in {"http", "https"}
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
        ):
            raise ValueError("official website is not a safe display URL")
        try:
            port = parsed.port
        except ValueError as exc:
            raise ValueError("official website has an invalid port") from exc
        if port not in {None, 80, 443}:
            raise ValueError("official website has a nonstandard port")
        return normalized

    @field_validator("steam_app_ids", mode="before")
    @classmethod
    def validate_steam_app_ids(cls, value: Any) -> tuple[str, ...]:
        result = _safe_text_tuple(
            value,
            maximum_scalars=10,
            maximum_bytes=10,
        )
        for item in result:
            if not item.isascii() or not item.isdecimal():
                raise ValueError("Steam AppID must be ASCII decimal digits")
            number = int(item, 10)
            if not 1 <= number <= 0xFFFFFFFF or str(number) != item:
                raise ValueError("Steam AppID must be canonical uint32 decimal")
        return result

    @field_validator("match_reasons", "ambiguity_notes", mode="before")
    @classmethod
    def validate_notes(cls, value: Any) -> tuple[str, ...]:
        return _safe_text_tuple(
            value,
            maximum_scalars=MAX_NOTE_SCALARS,
            maximum_bytes=MAX_NOTE_BYTES,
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
