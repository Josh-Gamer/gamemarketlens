"""Private source projections, canonical locators, and extraction segments."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

from game_market_intel.research_reports.models import (
    EvidenceClassification,
    FactType,
    SourceId,
    ValidatedSourceMaterial,
)
from game_market_intel.sources.igdb_game_profile import (
    IgdbGameProfileProjectionV1,
    IgdbProjectionLimitationEvent,
)
from game_market_intel.sources.steam_store_html import (
    STEAM_STORE_PROJECTION_SCHEMA,
    SteamStoreProductPageProjectionV1,
    SteamStoreProjectionLimitationEvent,
)
from game_market_intel.sources.steam_user_reviews import (
    STEAM_REVIEWS_PROJECTION_SCHEMA,
    SteamUserReviewStratumProjectionV1,
)
from game_market_intel.sources.wikidata_game_profile import (
    WIKIDATA_PROJECTION_SCHEMA,
    WikidataGameProfileProjectionV1,
    WikidataProjectionLimitationEvent,
)

IGDB_PROJECTION_SCHEMA = "igdb_game_profile_source_v1"
GENERIC_TEXT_SCHEMA = "source_material_text_v1"
IGDB_SUMMARY_LOCATOR = f"json:{IGDB_PROJECTION_SCHEMA}#/summary"
IGDB_STORYLINE_LOCATOR = f"json:{IGDB_PROJECTION_SCHEMA}#/storyline"
STEAM_SHORT_DESCRIPTION_LOCATOR = (
    f"json:{STEAM_STORE_PROJECTION_SCHEMA}#/short_description"
)
STEAM_ABOUT_TEXT_LOCATOR = f"json:{STEAM_STORE_PROJECTION_SCHEMA}#/about_text"
STEAM_LIMITATIONS_LOCATOR = (
    f"json:{STEAM_STORE_PROJECTION_SCHEMA}#/projection_limitation_events"
)
STEAM_REVIEW_COUNTS_LOCATOR = f"json:{STEAM_REVIEWS_PROJECTION_SCHEMA}#/counts"
WIKIDATA_DESCRIPTION_LOCATOR = f"json:{WIKIDATA_PROJECTION_SCHEMA}#/description"
GENERIC_BODY_LOCATOR = f"text:{GENERIC_TEXT_SCHEMA}#body"

LocatorKind = Literal["json", "text", "review"]
SegmentKind = Literal[
    "summary",
    "storyline",
    "body",
    "steam_short_description",
    "steam_about",
    "steam_review",
    "wikidata_description",
]
StructuredProjection = (
    IgdbGameProfileProjectionV1
    | SteamStoreProductPageProjectionV1
    | SteamUserReviewStratumProjectionV1
    | WikidataGameProfileProjectionV1
)
ProjectionLimitationEvent = (
    IgdbProjectionLimitationEvent
    | SteamStoreProjectionLimitationEvent
    | WikidataProjectionLimitationEvent
)

_LOCATOR_ENVELOPE = re.compile(r"^(json|text):([a-z0-9_]+)#(.+)$", re.ASCII)
_TEXT_KEY = re.compile(r"^[a-z0-9_]+$", re.ASCII)
_REVIEW_LOCATOR = re.compile(
    r"^reviews\[(english|schinese):(positive|negative):([0-9]{2})\]$",
    re.ASCII,
)
_IGDB_POINTER_ROOTS = frozenset(
    {
        "canonical_title",
        "canonical_url",
        "developers",
        "first_release_date",
        "game_modes",
        "game_status",
        "game_type",
        "genres",
        "parent_game",
        "platforms",
        "player_perspectives",
        "projection_limitations",
        "publishers",
        "release_dates",
        "schema_version",
        "source_game_id",
        "storyline",
        "summary",
        "themes",
        "version_parent",
        "version_title",
    }
)
_STEAM_POINTER_ROOTS = frozenset(
    {
        "about_text",
        "canonical_source_url",
        "observed_language",
        "projection_limitation_events",
        "schema_version",
        "short_description",
        "steam_app_id",
        "validated_title",
    }
)
_STEAM_REVIEW_POINTER_ROOTS = frozenset(
    {
        "counts",
        "display_language",
        "endpoint",
        "items",
        "language_code",
        "polarity",
        "request_url",
        "schema_version",
        "steam_app_id",
    }
)
_WIKIDATA_POINTER_ROOTS = frozenset(
    {
        "aliases",
        "canonical_title",
        "canonical_title_language",
        "canonical_url",
        "description",
        "description_language",
        "developers",
        "game_modes",
        "genres",
        "igdb_game_ids",
        "instance_of",
        "official_websites",
        "platforms",
        "projection_limitations",
        "publication_dates",
        "publishers",
        "qid",
        "schema_version",
        "series",
        "statement_contexts",
        "steam_application_ids",
        "titles",
    }
)


class SourceProjectionValidationError(ValueError):
    """A private projection, locator, or segment contract failed closed."""


@dataclass(frozen=True)
class CanonicalLocator:
    kind: LocatorKind
    schema_version: str
    target: str


@dataclass(frozen=True)
class UnstructuredTextSegment:
    source_id: SourceId
    locator: str
    segment_kind: SegmentKind
    text: str
    allowed_fact_types: tuple[FactType, ...]
    allowed_classifications: tuple[EvidenceClassification, ...]
    maximum_facts: int

    def __post_init__(self) -> None:
        if not self.text or len(self.text) > 8_000:
            raise SourceProjectionValidationError("Segment text is outside its bound.")
        if not self.allowed_fact_types or len(set(self.allowed_fact_types)) != len(
            self.allowed_fact_types
        ):
            raise SourceProjectionValidationError("Segment fact types are invalid.")
        if not self.allowed_classifications or len(
            set(self.allowed_classifications)
        ) != len(self.allowed_classifications):
            raise SourceProjectionValidationError(
                "Segment classifications are invalid."
            )
        if not 1 <= self.maximum_facts <= 64:
            raise SourceProjectionValidationError("Segment fact maximum is invalid.")
        parse_canonical_locator(self.locator)


@dataclass(frozen=True)
class ValidatedProjectedSourceMaterial:
    """Process-local wrapper; private fields never enter public exports."""

    material: ValidatedSourceMaterial
    structured_projection: StructuredProjection | None
    limitation_events: tuple[ProjectionLimitationEvent, ...]
    unstructured_segments: tuple[UnstructuredTextSegment, ...]

    def __post_init__(self) -> None:
        source_id = self.material.source_record.source_id
        if any(
            segment.source_id != source_id for segment in self.unstructured_segments
        ):
            raise SourceProjectionValidationError(
                "Every segment must belong to its wrapped source."
            )
        locators = [segment.locator for segment in self.unstructured_segments]
        if len(locators) != len(set(locators)):
            raise SourceProjectionValidationError("Segment locators must be unique.")
        if self.structured_projection is None and self.limitation_events:
            raise SourceProjectionValidationError(
                "Typed limitation events require a structured projection."
            )


@dataclass(frozen=True)
class ValidatedIgdbProjectedSourceMaterial(ValidatedProjectedSourceMaterial):
    structured_projection: IgdbGameProfileProjectionV1
    limitation_events: tuple[IgdbProjectionLimitationEvent, ...]


@dataclass(frozen=True)
class ValidatedSteamStoreProjectedSourceMaterial(ValidatedProjectedSourceMaterial):
    structured_projection: SteamStoreProductPageProjectionV1
    limitation_events: tuple[SteamStoreProjectionLimitationEvent, ...]


@dataclass(frozen=True)
class ValidatedSteamUserReviewProjectedSourceMaterial(ValidatedProjectedSourceMaterial):
    structured_projection: SteamUserReviewStratumProjectionV1
    limitation_events: tuple[()]


@dataclass(frozen=True)
class ValidatedWikidataProjectedSourceMaterial(ValidatedProjectedSourceMaterial):
    structured_projection: WikidataGameProfileProjectionV1
    limitation_events: tuple[WikidataProjectionLimitationEvent, ...]


def decode_rfc6901_pointer(pointer: str) -> tuple[str, ...]:
    """Decode one non-empty RFC-6901 pointer without percent decoding."""

    if not pointer.startswith("/") or pointer == "/" or "%" in pointer:
        raise SourceProjectionValidationError("Structured locator pointer is invalid.")
    decoded: list[str] = []
    for raw_token in pointer[1:].split("/"):
        if not raw_token:
            raise SourceProjectionValidationError(
                "Structured locator pointer tokens must be non-empty."
            )
        token: list[str] = []
        index = 0
        while index < len(raw_token):
            character = raw_token[index]
            if character != "~":
                token.append(character)
                index += 1
                continue
            if index + 1 >= len(raw_token) or raw_token[index + 1] not in {"0", "1"}:
                raise SourceProjectionValidationError(
                    "Structured locator uses invalid RFC-6901 escaping."
                )
            token.append("~" if raw_token[index + 1] == "0" else "/")
            index += 2
        decoded.append("".join(token))
    return tuple(decoded)


def parse_canonical_locator(locator: str) -> CanonicalLocator:
    if (
        not locator
        or locator != locator.strip()
        or len(locator) > 300
        or not locator.isascii()
        or "\\" in locator
    ):
        raise SourceProjectionValidationError("Locator envelope is invalid.")
    review_match = _REVIEW_LOCATOR.fullmatch(locator)
    if review_match is not None:
        ordinal = int(review_match.group(3), 10)
        if not 1 <= ordinal <= 4:
            raise SourceProjectionValidationError("Review locator is unknown.")
        return CanonicalLocator(
            kind="review",
            schema_version=STEAM_REVIEWS_PROJECTION_SCHEMA,
            target=locator,
        )
    matched = _LOCATOR_ENVELOPE.fullmatch(locator)
    if matched is None:
        raise SourceProjectionValidationError("Locator envelope is invalid.")
    kind, schema_version, target = matched.groups()
    if kind == "json":
        roots = {
            IGDB_PROJECTION_SCHEMA: _IGDB_POINTER_ROOTS,
            STEAM_STORE_PROJECTION_SCHEMA: _STEAM_POINTER_ROOTS,
            STEAM_REVIEWS_PROJECTION_SCHEMA: _STEAM_REVIEW_POINTER_ROOTS,
            WIKIDATA_PROJECTION_SCHEMA: _WIKIDATA_POINTER_ROOTS,
        }.get(schema_version)
        if roots is None:
            raise SourceProjectionValidationError(
                "Structured locator schema is not registered."
            )
        tokens = decode_rfc6901_pointer(target)
        if tokens[0] not in roots:
            raise SourceProjectionValidationError("Structured locator is unknown.")
    else:
        if schema_version != GENERIC_TEXT_SCHEMA or _TEXT_KEY.fullmatch(target) is None:
            raise SourceProjectionValidationError("Text locator is not registered.")
        if target != "body":
            raise SourceProjectionValidationError("Text locator is unknown.")
    return CanonicalLocator(
        kind=kind,  # type: ignore[arg-type]
        schema_version=schema_version,
        target=target,
    )


def resolve_structured_locator(
    locator: str,
    projection: StructuredProjection,
) -> object:
    parsed = parse_canonical_locator(locator)
    if parsed.kind != "json" or parsed.schema_version != projection.schema_version:
        raise SourceProjectionValidationError(
            "Locator does not belong to the structured projection."
        )
    current: object = projection.canonical_dict()
    for token in decode_rfc6901_pointer(parsed.target):
        if isinstance(current, dict):
            if token not in current:
                raise SourceProjectionValidationError(
                    "Structured locator does not exist."
                )
            current = current[token]
        elif isinstance(current, list):
            if not token.isdigit() or (token.startswith("0") and token != "0"):
                raise SourceProjectionValidationError(
                    "Structured locator list index is invalid."
                )
            index = int(token)
            if index >= len(current):
                raise SourceProjectionValidationError(
                    "Structured locator does not exist."
                )
            current = current[index]
        else:
            raise SourceProjectionValidationError(
                "Structured locator traverses a scalar."
            )
    return current


def validate_declared_segment_locator(
    locator: str,
    segments: tuple[UnstructuredTextSegment, ...],
) -> UnstructuredTextSegment:
    parse_canonical_locator(locator)
    matches = tuple(segment for segment in segments if segment.locator == locator)
    if len(matches) != 1:
        raise SourceProjectionValidationError(
            "Locator does not resolve to one declared text segment."
        )
    return matches[0]


def build_generic_text_materials(
    materials: tuple[ValidatedSourceMaterial, ...],
) -> tuple[ValidatedProjectedSourceMaterial, ...]:
    """Wrap checked-in bodies as generic bounded optional-OpenAI segments."""

    return tuple(
        ValidatedProjectedSourceMaterial(
            material=material,
            structured_projection=None,
            limitation_events=(),
            unstructured_segments=(
                UnstructuredTextSegment(
                    source_id=material.source_record.source_id,
                    locator=GENERIC_BODY_LOCATOR,
                    segment_kind="body",
                    text=material.content_text,
                    allowed_fact_types=(
                        "game_profile",
                        "product_positioning",
                        "core_experience",
                        "strength_signal",
                        "weakness_signal",
                        "player_feedback_signal",
                        "competitor_signal",
                        "recent_development",
                        "opportunity_signal",
                        "risk_signal",
                        "next_check",
                        "limitation",
                    ),
                    allowed_classifications=(
                        "observation",
                        "quotation_summary",
                        "analysis_inference",
                    ),
                    maximum_facts=64,
                ),
            ),
        )
        for material in materials
    )


def build_selected_igdb_segments(
    source_id: SourceId,
    projection: IgdbGameProfileProjectionV1,
    *,
    two_source: bool = False,
) -> tuple[UnstructuredTextSegment, ...]:
    segments: list[UnstructuredTextSegment] = []
    if projection.summary is not None:
        segments.append(
            UnstructuredTextSegment(
                source_id=source_id,
                locator=IGDB_SUMMARY_LOCATOR,
                segment_kind="summary",
                text=projection.summary,
                allowed_fact_types=(
                    ("product_positioning",)
                    if two_source
                    else ("product_positioning", "core_experience")
                ),
                allowed_classifications=("quotation_summary",),
                maximum_facts=1 if two_source else 2,
            )
        )
    if projection.storyline is not None:
        segments.append(
            UnstructuredTextSegment(
                source_id=source_id,
                locator=IGDB_STORYLINE_LOCATOR,
                segment_kind="storyline",
                text=projection.storyline,
                allowed_fact_types=("core_experience",),
                allowed_classifications=("quotation_summary",),
                maximum_facts=1,
            )
        )
    return tuple(segments)


def build_selected_wikidata_segments(
    source_id: SourceId,
    projection: WikidataGameProfileProjectionV1,
) -> tuple[UnstructuredTextSegment, ...]:
    """Expose only the bounded Wikidata description to the selected extractor."""

    if projection.description is None:
        return ()
    return (
        UnstructuredTextSegment(
            source_id=source_id,
            locator=WIKIDATA_DESCRIPTION_LOCATOR,
            segment_kind="wikidata_description",
            text=projection.description,
            allowed_fact_types=("product_positioning",),
            allowed_classifications=("quotation_summary",),
            maximum_facts=1,
        ),
    )
