"""Deterministic facts for one typed exact-QID Wikidata profile."""

from __future__ import annotations

import json
from typing import Literal

from game_market_intel.research_reports.fact_budgets import (
    FactProjectionValidationError,
    OwnedFactDraft,
)
from game_market_intel.research_reports.models import (
    FactDraft,
    FactType,
    SourceReference,
)
from game_market_intel.research_reports.source_projection import (
    ValidatedProjectedSourceMaterial,
    resolve_structured_locator,
)
from game_market_intel.sources.wikidata_game_profile import (
    WIKIDATA_PROJECTION_SCHEMA,
    WikidataGameProfileProjectionV1,
    WikidataItemValue,
)

WIKIDATA_SELECTOR_PRIVATE_OWNER_KEYS = frozenset(
    {
        "wikidata.instance",
        "wikidata.organizations",
        "wikidata.platforms",
        "wikidata.taxonomy_series",
        "wikidata.game_modes",
        "wikidata.projection_limitation",
    }
)


def _locator(pointer: str) -> str:
    return f"json:{WIKIDATA_PROJECTION_SCHEMA}#{pointer}"


def _references(
    source: ValidatedProjectedSourceMaterial, pointers: tuple[str, ...]
) -> tuple[SourceReference, ...]:
    projection = source.structured_projection
    if projection is None:
        raise FactProjectionValidationError("Typed Wikidata projection is required.")
    result: list[SourceReference] = []
    for pointer in pointers:
        locator = _locator(pointer)
        resolve_structured_locator(locator, projection)
        result.append(
            SourceReference(
                source_id=source.material.source_record.source_id,
                locator=locator,
            )
        )
    return tuple(result)


def _owned(
    source: ValidatedProjectedSourceMaterial,
    owner_key: str,
    *,
    fact_type: FactType,
    subject: str,
    statement: str,
    pointers: tuple[str, ...],
    limitation: str | None = None,
) -> OwnedFactDraft:
    return OwnedFactDraft(
        owner="structured_projector",
        owner_key=owner_key,
        draft=FactDraft(
            fact_type=fact_type,
            subject=subject,
            statement=statement,
            classification="observation",
            source_references=_references(source, pointers),
            conflict_group=None,
            limitation=limitation,
        ),
    )


def _item_text(values: tuple[WikidataItemValue, ...]) -> str:
    return ", ".join(
        (
            f"Wikidata references item "
            f"{json.dumps(value.label, ensure_ascii=False)} ({value.qid})"
            if value.label is not None
            else f"Wikidata references item {value.qid}"
        )
        for value in values
    )


def _item_limitation(values: tuple[WikidataItemValue, ...]) -> str | None:
    unresolved = sum(value.label is None for value in values)
    if not unresolved:
        return None
    return (
        f"{unresolved} linked item value(s) remain unresolved; exact QIDs and "
        "entity URLs are retained in evidence."
    )


def _linked_label_limitation_text(
    projection: WikidataGameProfileProjectionV1,
) -> str:
    details = tuple(
        detail
        for event in projection.projection_limitations
        if isinstance((code := event.get("code")), str)
        and code.startswith("linked_item_labels_")
        and isinstance((detail := event.get("detail")), str)
    )
    if not details:
        return ""
    return " Label-stage limitations: " + "; ".join(details)


class WikidataStructuredFactProjector:
    """Project the fixed G11B slots with bounded same-source label readability."""

    def __init__(
        self,
        *,
        scope: Literal["one_source", "g11c_combined", "g11c_partial"] = "one_source",
    ) -> None:
        self._scope = scope

    def project(
        self, source: ValidatedProjectedSourceMaterial
    ) -> tuple[OwnedFactDraft, ...]:
        projection = source.structured_projection
        if not isinstance(projection, WikidataGameProfileProjectionV1) or (
            projection.schema_version != WIKIDATA_PROJECTION_SCHEMA
        ):
            raise FactProjectionValidationError(
                "Exact typed Wikidata projection required."
            )
        title = projection.canonical_title
        facts: list[OwnedFactDraft] = [
            _owned(
                source,
                "wikidata.identity",
                fact_type="game_profile",
                subject=title,
                statement=(
                    f'Wikidata item {projection.qid} has canonical title "{title}" '
                    f"in language {projection.canonical_title_language}."
                ),
                pointers=("/qid", "/canonical_title", "/canonical_title_language"),
            )
        ]
        if projection.instance_of:
            facts.append(
                _owned(
                    source,
                    "wikidata.instance",
                    fact_type="game_profile",
                    subject=title,
                    statement=(
                        f"Instance-of values: {_item_text(projection.instance_of)}."
                    ),
                    pointers=("/instance_of",),
                    limitation=_item_limitation(projection.instance_of),
                )
            )
        if projection.publication_dates:
            facts.append(
                _owned(
                    source,
                    "wikidata.publication",
                    fact_type="game_profile",
                    subject=title,
                    statement=(
                        "Wikidata publication date values are "
                        + ", ".join(
                            value.display for value in projection.publication_dates
                        )
                        + "."
                    ),
                    pointers=("/publication_dates",),
                    limitation=(
                        "Display preserves each source precision and calendar metadata "
                        "in evidence."
                    ),
                )
            )
        organizations: list[str] = []
        pointers: list[str] = []
        if projection.developers:
            organizations.append(f"developers: {_item_text(projection.developers)}")
            pointers.append("/developers")
        if projection.publishers:
            organizations.append(f"publishers: {_item_text(projection.publishers)}")
            pointers.append("/publishers")
        if organizations:
            facts.append(
                _owned(
                    source,
                    "wikidata.organizations",
                    fact_type="game_profile",
                    subject=title,
                    statement="Wikidata organization references — "
                    + "; ".join(organizations)
                    + ".",
                    pointers=tuple(pointers),
                    limitation=_item_limitation(
                        (*projection.developers, *projection.publishers)
                    ),
                )
            )
        if projection.platforms:
            facts.append(
                _owned(
                    source,
                    "wikidata.platforms",
                    fact_type="game_profile",
                    subject=title,
                    statement=f"Platform values: {_item_text(projection.platforms)}.",
                    pointers=("/platforms",),
                    limitation=_item_limitation(projection.platforms),
                )
            )
        taxonomy: list[str] = []
        taxonomy_pointers: list[str] = []
        if projection.genres:
            taxonomy.append(f"genres: {_item_text(projection.genres)}")
            taxonomy_pointers.append("/genres")
        if projection.series:
            taxonomy.append(f"series: {_item_text(projection.series)}")
            taxonomy_pointers.append("/series")
        if taxonomy:
            facts.append(
                _owned(
                    source,
                    "wikidata.taxonomy_series",
                    fact_type="game_profile",
                    subject=title,
                    statement="Wikidata taxonomy references — "
                    + "; ".join(taxonomy)
                    + ".",
                    pointers=tuple(taxonomy_pointers),
                    limitation=_item_limitation(
                        (*projection.genres, *projection.series)
                    ),
                )
            )
        external: list[str] = []
        external_pointers: list[str] = []
        if projection.official_websites:
            external.append(
                "official websites: " + ", ".join(projection.official_websites)
            )
            external_pointers.append("/official_websites")
        if projection.steam_application_ids:
            external.append(
                "Steam application IDs: " + ", ".join(projection.steam_application_ids)
            )
            external_pointers.append("/steam_application_ids")
        if projection.igdb_game_ids:
            external.append("IGDB game IDs: " + ", ".join(projection.igdb_game_ids))
            external_pointers.append("/igdb_game_ids")
        if external:
            facts.append(
                _owned(
                    source,
                    "wikidata.official_external",
                    fact_type="game_profile",
                    subject=title,
                    statement="Wikidata external values — " + "; ".join(external) + ".",
                    pointers=tuple(external_pointers),
                )
            )
        if projection.game_modes:
            facts.append(
                _owned(
                    source,
                    "wikidata.game_modes",
                    fact_type="core_experience",
                    subject=title,
                    statement=f"Game-mode values: {_item_text(projection.game_modes)}.",
                    pointers=("/game_modes",),
                    limitation=_item_limitation(projection.game_modes),
                )
            )
        facts.extend(
            (
                _owned(
                    source,
                    (
                        "wikidata.source_scope_limitation"
                        if self._scope == "one_source"
                        else "wikidata.g11c_source_scope_limitation"
                    ),
                    fact_type="limitation",
                    subject="Wikidata source scope",
                    statement=(
                        "One community-maintained exact-QID Wikidata entity snapshot "
                        "was collected with at most one same-source linked-item label "
                        "batch; no second provider source, SPARQL, recursive "
                        "expansion, provider fallback, or linked claims, descriptions, "
                        "or aliases were acquired."
                        if self._scope == "one_source"
                        else "This G11C run collected one exact-QID Wikidata profile "
                        "alongside one separately acquired exact-ID IGDB profile. Each "
                        "remains a separate Source Record; neither is a fallback, "
                        "truth winner, or independent triangulation."
                        if self._scope == "g11c_combined"
                        else "This G11C two-profile-source attempt collected the "
                        "exact-QID Wikidata profile while the selected IGDB profile "
                        "was unavailable and remains explicit in outer coverage. "
                        "Wikidata did not substitute for it, and the fresh "
                        "cross-source relation is unverified."
                    ),
                    pointers=("/qid", "/canonical_url"),
                ),
                _owned(
                    source,
                    "wikidata.projection_limitation",
                    fact_type="limitation",
                    subject="Wikidata projection limits",
                    statement=(
                        "The projection uses best-rank statements, preserves exact "
                        "QIDs "
                        "when requested-language or English labels remain unresolved, "
                        "does not interpret statement qualifiers or references, and "
                        "discloses bounded label-stage limitations in evidence."
                        + _linked_label_limitation_text(projection)
                    ),
                    pointers=("/projection_limitations",),
                ),
            )
        )
        return tuple(facts)
