"""Deterministic facts for one typed exact-QID Wikidata profile."""

from __future__ import annotations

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
    return ", ".join(f"Wikidata references item {value.qid}" for value in values)


class WikidataStructuredFactProjector:
    """Project the fixed G11B owner slots without resolving linked item names."""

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
                    limitation=(
                        "Linked item labels were not resolved by a second request."
                    ),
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
                    limitation=(
                        "Linked item labels were not resolved by a second request."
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
                    limitation=(
                        "Linked item labels were not resolved by a second request."
                    ),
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
                    limitation=(
                        "Linked item labels were not resolved by a second request."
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
                    limitation=(
                        "Linked item labels were not resolved by a second request."
                    ),
                )
            )
        facts.extend(
            (
                _owned(
                    source,
                    "wikidata.source_scope_limitation",
                    fact_type="limitation",
                    subject="Wikidata source scope",
                    statement=(
                        "One community-maintained exact-QID Wikidata entity snapshot "
                        "was collected; no second source, provider fallback, or "
                        "linked-item label request was used."
                    ),
                    pointers=("/qid", "/canonical_url"),
                ),
                _owned(
                    source,
                    "wikidata.projection_limitation",
                    fact_type="limitation",
                    subject="Wikidata projection limits",
                    statement=(
                        "The projection uses best-rank statements, keeps item values "
                        "as unresolved QIDs, and does not interpret statement "
                        "qualifiers or references."
                    ),
                    pointers=("/projection_limitations",),
                ),
            )
        )
        return tuple(facts)
