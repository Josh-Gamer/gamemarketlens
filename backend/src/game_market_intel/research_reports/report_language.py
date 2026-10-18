"""Closed, source-bound report-language presentation; original evidence is immutable."""

from __future__ import annotations

import hashlib
import re
from collections import Counter
from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal, Self

from pydantic import Field, field_validator, model_validator

from game_market_intel.sources.itad_projection import Closed

if TYPE_CHECKING:
    from game_market_intel.research_reports.joint_contract import JointClaim, JointFact
    from game_market_intel.research_reports.joint_critic import JointCriticEvidence

type ReportLanguage = Literal["en", "zh-CN", "zh-TW"]
type TranslationVersion = Literal[
    "joint-report-translation-v1",
    "joint-report-translation-v2",
    "joint-report-translation-v3",
]

PRESENTATION_VERSION: TranslationVersion = "joint-report-translation-v3"
# v2 expands reader coverage; v3 records local validation gaps without changing
# the original evidence, legacy coverage contracts or provider prompt version.
TRANSLATION_VERSION: Literal["joint-report-translation-v1"] = (
    "joint-report-translation-v1"
)
MAX_TRANSLATION_CHARACTERS = 120_000
NUMERIC_ANCHOR_PATTERN = r"[0-9]+(?:[.,:/-][0-9]+)*"
SOURCE_LINK_PATTERN = r"https?://[^\s<>\"']+"
# Translation does not include typed offers/metrics, IDs, URLs or source locators.
NARRATIVE_KINDS = frozenset(
    {"metadata", "metadata_text", "store_text", "player_text", "critic_entry"}
)


def text_digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@dataclass(frozen=True, slots=True)
class TranslationSource:
    unit_id: str
    original: str
    fact_ids: tuple[str, ...]
    model_eligible: bool

    @property
    def sha256(self) -> str:
        return text_digest(self.original)


class ReportTranslation(Closed):
    unit_id: str = Field(pattern=r"^(fact|claim)-[0-9a-f]{12}$")
    original_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    text: str = Field(min_length=1, max_length=12_000, repr=False)

    @field_validator("text")
    @classmethod
    def plain_text(cls, value: str) -> str:
        if value != value.strip():
            raise ValueError("Translation has surrounding whitespace.")
        if any(
            (ord(char) < 32 and char != "\n") or 127 <= ord(char) <= 159
            for char in value
        ):
            raise ValueError("Translation contains control characters.")
        if any(
            "\u202a" <= char <= "\u202e" or "\u2066" <= char <= "\u2069"
            for char in value
        ):
            raise ValueError("Translation contains direction controls.")
        return value


class ModelReportTranslation(Closed):
    """Bounded transport; each text must still pass ReportTranslation to be saved."""

    unit_id: str = Field(pattern=r"^(fact|claim)-[0-9a-f]{12}$")
    text: str = Field(max_length=12_000, repr=False)


class JointReportPresentation(Closed):
    version: TranslationVersion = PRESENTATION_VERSION
    language: ReportLanguage
    translations: tuple[ReportTranslation, ...] = Field(max_length=64)
    untranslated_unit_ids: tuple[str, ...] = Field(max_length=64)
    coverage: Literal["complete", "partial"]

    @model_validator(mode="after")
    def bounded_unique(self) -> Self:
        keys = tuple(row.unit_id for row in self.translations)
        missing = self.untranslated_unit_ids
        if (
            len(keys) != len(set(keys))
            or len(missing) != len(set(missing))
            or set(keys) & set(missing)
            or self.coverage != ("partial" if missing else "complete")
            or sum(len(row.text) for row in self.translations)
            > MAX_TRANSLATION_CHARACTERS
        ):
            raise ValueError("Invalid translation coverage or bounds.")
        return self

    def validate_sources(self, sources: tuple[TranslationSource, ...]) -> None:
        """Check correspondence, without claiming linguistic-quality assurance."""
        eligible = {row.unit_id: row for row in sources if row.model_eligible}
        missing = tuple(row.unit_id for row in sources if not row.model_eligible)
        translated_ids = {row.unit_id for row in self.translations}
        if self.version == "joint-report-translation-v3":
            # Every omitted unit remains explicit. A local validation gap cannot
            # authorize a new ID, a forbidden source or a dependent summary.
            missing = tuple(
                unit.unit_id for unit in sources if unit.unit_id not in translated_ids
            )
            if not translated_ids <= eligible.keys() or any(
                unit.unit_id in translated_ids
                and unit.unit_id.startswith("claim-")
                and set(unit.fact_ids) & set(missing)
                for unit in sources
            ):
                raise ValueError("Translation has invalid units or dependencies.")
        elif translated_ids != eligible.keys():
            raise ValueError(
                "Translation must cover exactly the permitted reader units."
            )
        if self.untranslated_unit_ids != missing:
            raise ValueError(
                "Translation must declare exactly its missing reader units."
            )
        for row in self.translations:
            validate_translation(row, eligible[row.unit_id])


def validate_translation(row: ReportTranslation, source: TranslationSource) -> None:
    """Validate one derived unit before it can participate in a saved version."""
    if row.unit_id != source.unit_id or row.original_sha256 != source.sha256:
        raise ValueError("Translation no longer matches its original.")
    if _numbers(row.text) != _numbers(source.original):
        raise ValueError("Translation changed a numeric source anchor.")
    if _links(row.text) != _links(source.original):
        raise ValueError("Translation changed a source link.")


def missing_reader_translations(
    presentation: JointReportPresentation,
    facts: tuple[JointFact, ...],
    claims: tuple[JointClaim, ...],
    critic: JointCriticEvidence | None,
) -> tuple[TranslationSource, ...]:
    """Assess current reader coverage without rewriting saved v1 metadata."""
    translated = {row.unit_id for row in presentation.translations}
    return tuple(
        unit
        for unit in translation_sources(facts, claims, critic)
        if unit.unit_id not in translated
    )


def _numbers(text: str) -> Counter[str]:
    return Counter(re.findall(NUMERIC_ANCHOR_PATTERN, text))


def _links(text: str) -> Counter[str]:
    return Counter(re.findall(SOURCE_LINK_PATTERN, text))


def translation_sources(
    facts: tuple[JointFact, ...],
    claims: tuple[JointClaim, ...],
    critic: JointCriticEvidence | None,
    *,
    version: TranslationVersion = PRESENTATION_VERSION,
) -> tuple[TranslationSource, ...]:
    """Cover retained reader excerpts; preserve v1 for immutable saved artifacts."""
    if version not in {
        "joint-report-translation-v1",
        "joint-report-translation-v2",
        "joint-report-translation-v3",
    }:
        raise ValueError("Unknown translation source selection version.")
    cited = {key for claim in claims for key in claim.fact_ids}
    units: list[TranslationSource] = []
    for fact in facts:
        reader_critic = (
            version != "joint-report-translation-v1" and fact.kind == "critic_entry"
        )
        if (
            fact.fact_id not in cited and not reader_critic
        ) or fact.kind not in NARRATIVE_KINDS:
            continue
        # These typed dates already have a deterministic reader with qualifiers.
        # Keep their values and structure; localize only its application labels.
        if fact.kind == "metadata" and (
            fact.stream == "igdb"
            and fact.locator == "json:igdb_game_profile_source_v1#/release_dates"
            or fact.stream == "wikidata"
            and fact.locator
            in {
                "json:wikidata_game_profile_source_v1#/publication_dates",
                "json:wikidata_game_profile_source_v1#/statement_contexts",
            }
        ):
            continue
        original = fact.statement
        if fact.kind == "critic_entry":
            row = (
                next(
                    (
                        item
                        for ordinal, item in enumerate(critic.projection.reviews)
                        if fact.locator == f"/reviews/{ordinal}"
                    ),
                    None,
                )
                if critic
                else None
            )
            if row is None or row.snippet is None:
                raise ValueError("Critic translation has no saved excerpt.")
            original = row.snippet
        units.append(
            TranslationSource(
                fact.fact_id, original, (fact.fact_id,), fact.model_eligible
            )
        )
    by_id = {fact.fact_id: fact for fact in facts}
    for claim in claims:
        if claim.classification == "analysis_inference":
            units.append(
                TranslationSource(
                    claim.claim_id,
                    claim.statement,
                    claim.fact_ids,
                    all(by_id[key].model_eligible for key in claim.fact_ids),
                )
            )
    return tuple(units)
