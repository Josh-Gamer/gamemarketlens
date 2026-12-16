"""Strict provider-neutral models for volatile game identity resolution."""

from __future__ import annotations

import unicodedata
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .platform_release import RELEASE_LIMIT, ReleaseAssessment

MAX_PROJECTED_RESPONSE_BYTES = 192 * 1024
MAX_FINAL_CANDIDATES = 5
MAX_WORKING_CANDIDATES = 20
MAX_NAME_SCALARS = 120
MAX_NAME_BYTES = 480
MAX_PLATFORM_SCALARS = 64
MAX_PLATFORM_BYTES = 256
MAX_REGION_SCALARS = 32
MAX_REGION_BYTES = 128
MAX_LANGUAGE_BYTES = 35
MAX_LIST_ITEMS = 12
MAX_MATCH_NOTES = 12
MAX_CONTEXT_RELEASES = RELEASE_LIMIT
MAX_EXTERNAL_IDS = 12

EntityClass = Literal[
    "main/base game",
    "DLC",
    "expansion",
    "standalone expansion",
    "bundle",
    "mod",
    "episode",
    "season",
    "remake",
    "remaster",
    "expanded game",
    "port",
    "fork",
    "pack",
    "update",
    "version/edition",
    "unknown",
]
EntityStatus = Literal[
    "released",
    "alpha",
    "beta",
    "Early Access",
    "offline",
    "cancelled",
    "rumored",
    "delisted",
    "unknown",
]
IdentityErrorCategory = Literal[
    "identity_input",
    "identity_configuration",
    "identity_busy",
    "identity_source_queue_busy",
    "identity_source_wait_expired",
    "identity_authentication",
    "identity_timeout",
    "identity_rate_limited",
    "identity_upstream",
    "identity_response_invalid",
    "identity_cleanup_uncertain",
]


class StrictIdentityModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


def _contains_unsafe_character(value: str) -> bool:
    return any(
        ord(character) <= 0x1F
        or ord(character) == 0x7F
        or 0xD800 <= ord(character) <= 0xDFFF
        for character in value
    )


def normalize_bounded_text(
    value: Any,
    *,
    minimum_scalars: int,
    maximum_scalars: int,
    maximum_bytes: int,
) -> str:
    """Normalize a strict string without silently removing unsafe content."""

    if type(value) is not str:
        raise ValueError("value must be a JSON string")
    if _contains_unsafe_character(value):
        raise ValueError("value contains an unsafe control or surrogate")
    normalized = unicodedata.normalize("NFC", value).strip()
    if _contains_unsafe_character(normalized):
        raise ValueError("value contains an unsafe control or surrogate")
    if not minimum_scalars <= len(normalized) <= maximum_scalars:
        raise ValueError("value has an invalid Unicode scalar length")
    try:
        encoded = normalized.encode("utf-8", "strict")
    except UnicodeEncodeError as exc:
        raise ValueError("value is not valid Unicode") from exc
    if len(encoded) > maximum_bytes:
        raise ValueError("value exceeds its UTF-8 byte limit")
    return normalized


def normalize_language_tag(value: Any) -> str:
    normalized = normalize_bounded_text(
        value,
        minimum_scalars=2,
        maximum_scalars=35,
        maximum_bytes=MAX_LANGUAGE_BYTES,
    )
    if not normalized.isascii() or any(character.isspace() for character in normalized):
        raise ValueError("language must be a tag-like ASCII value")
    parts = normalized.split("-")
    if any(not part or not part.isalnum() or len(part) > 8 for part in parts):
        raise ValueError("language contains a malformed separator or subtag")
    if not parts[0].isalpha() or not 2 <= len(parts[0]) <= 8:
        raise ValueError("language must begin with a 2-8 letter language subtag")
    canonical = [parts[0].lower()]
    for part in parts[1:]:
        if len(part) == 4 and part.isalpha():
            canonical.append(part.title())
        elif (len(part) == 2 and part.isalpha()) or (len(part) == 3 and part.isdigit()):
            canonical.append(part.upper())
        else:
            canonical.append(part.lower())
    return "-".join(canonical)


def validate_canonical_language_tag(value: Any) -> str:
    try:
        canonical = normalize_language_tag(value)
    except ValueError as exc:
        raise ValueError("invalid normalized language") from exc
    if canonical != value:
        raise ValueError("invalid normalized language")
    return canonical


class NameIdentityRequest(StrictIdentityModel):
    mode: Literal["name"]
    game_name: str
    platform: str | None = None
    region: str | None = None
    language: str | None = None
    release_or_edition: str | None = None

    @field_validator("game_name", mode="before")
    @classmethod
    def validate_game_name(cls, value: Any) -> str:
        return normalize_bounded_text(
            value,
            minimum_scalars=1,
            maximum_scalars=MAX_NAME_SCALARS,
            maximum_bytes=MAX_NAME_BYTES,
        )

    @field_validator("platform", mode="before")
    @classmethod
    def validate_platform(cls, value: Any) -> str | None:
        if value is None:
            return None
        return normalize_bounded_text(
            value,
            minimum_scalars=1,
            maximum_scalars=MAX_PLATFORM_SCALARS,
            maximum_bytes=MAX_PLATFORM_BYTES,
        )

    @field_validator("region", mode="before")
    @classmethod
    def validate_region(cls, value: Any) -> str | None:
        if value is None:
            return None
        return normalize_bounded_text(
            value,
            minimum_scalars=2,
            maximum_scalars=MAX_REGION_SCALARS,
            maximum_bytes=MAX_REGION_BYTES,
        )

    @field_validator("language", mode="before")
    @classmethod
    def validate_language(cls, value: Any) -> str | None:
        return None if value is None else normalize_language_tag(value)

    @field_validator("release_or_edition", mode="before")
    @classmethod
    def validate_release_or_edition(cls, value: Any) -> str | None:
        if value is None:
            return None
        return normalize_bounded_text(
            value,
            minimum_scalars=1,
            maximum_scalars=MAX_NAME_SCALARS,
            maximum_bytes=MAX_NAME_BYTES,
        )


class IgdbIdIdentityRequest(StrictIdentityModel):
    mode: Literal["igdb_id"]
    igdb_id: Annotated[int, Field(strict=True, ge=1)]


IdentityResolveRequest = Annotated[
    NameIdentityRequest | IgdbIdIdentityRequest,
    Field(discriminator="mode"),
]


class IdentityAttribution(StrictIdentityModel):
    source: Literal["IGDB"] = "IGDB"
    information_url: Literal["https://www.igdb.com/"] = "https://www.igdb.com/"


class IdentityNamedReference(StrictIdentityModel):
    source_game_id: Annotated[int, Field(strict=True, ge=1)]
    name: str


class IdentityVersionContext(StrictIdentityModel):
    version_title: str | None = None
    version_parent: IdentityNamedReference | None = None
    parent_game: IdentityNamedReference | None = None


class IdentityRelease(StrictIdentityModel):
    date: Annotated[int, Field(strict=True, ge=1)] | None = None
    human: str | None = None
    platform: str | None = None
    region: str | None = None
    status: str | None = None


class IdentityReleaseContext(StrictIdentityModel):
    first_release_date: Annotated[int, Field(strict=True, ge=1)] | None = None
    releases: tuple[IdentityRelease, ...] = Field(max_length=MAX_CONTEXT_RELEASES)
    assessment: ReleaseAssessment | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    @model_validator(mode="after")
    def validate_coverage(self) -> IdentityReleaseContext:
        if self.assessment is None:
            if len(self.releases) > 12:
                raise ValueError("Legacy release context overflow.")
        elif self.assessment.retained != len(self.releases):
            raise ValueError("Release retention differs from the audited projection.")
        return self


class IdentityExternalId(StrictIdentityModel):
    source: str
    uid: str
    name: str | None = None


class IdentityProvenance(StrictIdentityModel):
    provider: Literal["igdb"] = "igdb"
    source_game_id: Annotated[int, Field(strict=True, ge=1)]
    information_url: Literal["https://www.igdb.com/"] = "https://www.igdb.com/"
    entity_url: (
        Annotated[
            str,
            Field(
                pattern=r"^https://www\.igdb\.com/games/[a-z0-9](?:[a-z0-9-]{0,198}[a-z0-9])?$"
            ),
        ]
        | None
    ) = None


class IdentityCandidate(StrictIdentityModel):
    candidate_id: Annotated[str, Field(pattern=r"^idc-[0-9a-f]{12}$")]
    source: Literal["igdb"] = "igdb"
    source_game_id: Annotated[int, Field(strict=True, ge=1)]
    canonical_title: str
    alternative_titles: tuple[str, ...] = Field(max_length=MAX_LIST_ITEMS)
    localized_titles: tuple[str, ...] = Field(max_length=MAX_LIST_ITEMS)
    entity_class: EntityClass
    entity_status: EntityStatus
    version_or_parent_context: IdentityVersionContext
    developer_names: tuple[str, ...] = Field(max_length=MAX_LIST_ITEMS)
    publisher_names: tuple[str, ...] = Field(max_length=MAX_LIST_ITEMS)
    platforms: tuple[str, ...] = Field(max_length=MAX_LIST_ITEMS)
    release_context: IdentityReleaseContext
    external_ids: tuple[IdentityExternalId, ...] = Field(max_length=MAX_EXTERNAL_IDS)
    identity_provenance: IdentityProvenance
    match_reasons: tuple[str, ...] = Field(max_length=MAX_MATCH_NOTES)
    ambiguity_notes: tuple[str, ...] = Field(max_length=MAX_MATCH_NOTES)
    requires_confirmation: Literal[True] = True


class IdentityResolveData(StrictIdentityModel):
    operation: Literal["game_identity_resolve"] = "game_identity_resolve"
    provider: Literal["igdb"] = "igdb"
    request_mode: Literal["name", "igdb_id"]
    candidates: tuple[IdentityCandidate, ...] = Field(max_length=MAX_FINAL_CANDIDATES)
    attribution: IdentityAttribution = Field(default_factory=IdentityAttribution)
