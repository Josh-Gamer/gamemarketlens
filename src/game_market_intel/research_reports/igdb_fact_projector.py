"""Deterministic structured-fact projection for one typed IGDB profile."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Protocol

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
    IGDB_PROJECTION_SCHEMA,
    ValidatedProjectedSourceMaterial,
    resolve_structured_locator,
)
from game_market_intel.sources.igdb_game_profile import (
    PROJECTED_LIST_CAP,
    SUMMARY_PROJECTED_SCALARS,
    IgdbGameProfileProjectionV1,
    IgdbProjectionListTruncationEvent,
    IgdbProjectionLongTextTruncationEvent,
)


class StructuredFactProjector(Protocol):
    def project(
        self, source: ValidatedProjectedSourceMaterial
    ) -> tuple[OwnedFactDraft, ...]: ...


def _json_locator(pointer: str) -> str:
    return f"json:{IGDB_PROJECTION_SCHEMA}#{pointer}"


def _list_statement(
    label: str,
    values: tuple[str, ...],
    *,
    maximum_items: int = 8,
    maximum_characters: int = 600,
) -> tuple[str, str | None]:
    """Render only whole validated values inside an explicit statement budget."""

    represented: list[str] = []
    for value in values:
        if len(represented) >= maximum_items:
            break
        candidate = ", ".join((*represented, value))
        if len(candidate) > maximum_characters:
            break
        represented.append(value)
    if not represented:
        raise FactProjectionValidationError(
            "A projected list value exceeds its statement budget."
        )
    rendered = ", ".join(represented)
    limitation = None
    if len(values) > len(represented):
        limitation = (
            f"Statement represents {len(represented)} of {len(values)} available "
            f"projected values for {label}."
        )
    return rendered, limitation


def _bounded_parts(
    parts: tuple[tuple[str, str], ...],
    *,
    maximum_characters: int,
) -> tuple[list[str], list[str], str | None]:
    represented: list[str] = []
    pointers: list[str] = []
    for statement, pointer in parts:
        candidate = " ".join((*represented, statement))
        if len(candidate) > maximum_characters:
            break
        represented.append(statement)
        pointers.append(pointer)
    if not represented:
        raise FactProjectionValidationError(
            "A projected scalar exceeds its statement budget."
        )
    limitation = None
    if len(parts) > len(represented):
        limitation = (
            f"Statement represents {len(represented)} of {len(parts)} available "
            "projected fields."
        )
    return represented, pointers, limitation


def _combine_limitations(parts: list[str]) -> str | None:
    return None if not parts else " ".join(parts)


def _utc_date(value: int) -> str:
    try:
        return datetime.fromtimestamp(value, tz=UTC).date().isoformat()
    except (OSError, OverflowError, ValueError) as exc:
        raise FactProjectionValidationError(
            "Projected release timestamp is outside the UTC date range."
        ) from exc


def _references(
    source: ValidatedProjectedSourceMaterial,
    pointers: tuple[str, ...],
) -> tuple[SourceReference, ...]:
    projection = source.structured_projection
    if projection is None:
        raise FactProjectionValidationError("Typed source projection is required.")
    references: list[SourceReference] = []
    for pointer in pointers:
        locator = _json_locator(pointer)
        resolve_structured_locator(locator, projection)
        references.append(
            SourceReference(
                source_id=source.material.source_record.source_id,
                locator=locator,
            )
        )
    return tuple(references)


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


class IgdbStructuredFactProjector:
    """Project the exact selected-IGDB slot registry in deterministic order."""

    def project(
        self, source: ValidatedProjectedSourceMaterial
    ) -> tuple[OwnedFactDraft, ...]:
        projection = source.structured_projection
        if projection is None or projection.schema_version != IGDB_PROJECTION_SCHEMA:
            raise FactProjectionValidationError("Exact typed IGDB projection required.")
        if not source.limitation_events or (
            source.limitation_events[0].kind != "one_source_scope"
        ):
            raise FactProjectionValidationError("IGDB scope event is missing.")
        facts: list[OwnedFactDraft] = [
            _owned(
                source,
                "igdb.identity",
                fact_type="game_profile",
                subject=projection.canonical_title,
                statement=(
                    f'IGDB identifies the exact-ID game profile as "'
                    f'{projection.canonical_title}" with source game ID '
                    f"{projection.source_game_id}."
                ),
                pointers=("/canonical_title", "/source_game_id"),
            )
        ]
        self._append_version_relationship(facts, source, projection)
        self._append_organizations(facts, source, projection)
        if projection.first_release_date is not None:
            facts.append(
                _owned(
                    source,
                    "igdb.first_release",
                    fact_type="game_profile",
                    subject=projection.canonical_title,
                    statement=(
                        "IGDB reports the first release date as "
                        f"{_utc_date(projection.first_release_date)} UTC."
                    ),
                    pointers=("/first_release_date",),
                )
            )
        self._append_release_context(facts, source, projection)
        self._append_list_fact(
            facts,
            source,
            projection.canonical_title,
            "igdb.platforms",
            "game_profile",
            "platforms",
            projection.platforms,
        )
        self._append_taxonomy(facts, source, projection)
        self._append_list_fact(
            facts,
            source,
            projection.canonical_title,
            "igdb.game_modes",
            "core_experience",
            "game_modes",
            projection.game_modes,
        )
        self._append_list_fact(
            facts,
            source,
            projection.canonical_title,
            "igdb.themes",
            "core_experience",
            "themes",
            projection.themes,
        )
        self._append_list_fact(
            facts,
            source,
            projection.canonical_title,
            "igdb.player_perspectives",
            "core_experience",
            "player_perspectives",
            projection.player_perspectives,
        )
        facts.append(
            _owned(
                source,
                "igdb.source_scope_limitation",
                fact_type="limitation",
                subject="IGDB source scope",
                statement=(
                    "One exact-ID IGDB game-profile source was collected; "
                    "no second source was collected and no provider fallback was used."
                ),
                pointers=("/projection_limitations/0",),
            )
        )
        self._append_projection_limitation(facts, source)
        return tuple(facts)

    def _append_version_relationship(
        self,
        facts: list[OwnedFactDraft],
        source: ValidatedProjectedSourceMaterial,
        projection: IgdbGameProfileProjectionV1,
    ) -> None:
        available: list[tuple[str, str]] = []
        if projection.version_title is not None:
            available.append(
                (
                    f'IGDB reports the version title as "{projection.version_title}".',
                    "/version_title",
                )
            )
        if projection.version_parent is not None:
            available.append(
                (
                    "IGDB links the version parent to "
                    f'"{projection.version_parent[1]}" '
                    f"(ID {projection.version_parent[0]}).",
                    "/version_parent",
                )
            )
        if projection.parent_game is not None:
            available.append(
                (
                    f'IGDB links the parent game to "{projection.parent_game[1]}" '
                    f"(ID {projection.parent_game[0]}).",
                    "/parent_game",
                )
            )
        if available:
            parts, pointers, limitation = _bounded_parts(
                tuple(available),
                maximum_characters=700,
            )
            facts.append(
                _owned(
                    source,
                    "igdb.version_relationship",
                    fact_type="game_profile",
                    subject=projection.canonical_title,
                    statement=" ".join(parts),
                    pointers=tuple(pointers),
                    limitation=limitation,
                )
            )

    def _append_organizations(
        self,
        facts: list[OwnedFactDraft],
        source: ValidatedProjectedSourceMaterial,
        projection: IgdbGameProfileProjectionV1,
    ) -> None:
        parts: list[str] = []
        limitations: list[str] = []
        pointers: list[str] = []
        for field, values in (
            ("developers", projection.developers),
            ("publishers", projection.publishers),
        ):
            if not values:
                continue
            rendered, limitation = _list_statement(
                field,
                values,
                maximum_items=4,
                maximum_characters=300,
            )
            parts.append(f"IGDB lists {field}: {rendered}.")
            pointers.append(f"/{field}")
            if limitation is not None:
                limitations.append(limitation)
        if parts:
            facts.append(
                _owned(
                    source,
                    "igdb.organizations",
                    fact_type="game_profile",
                    subject=projection.canonical_title,
                    statement=" ".join(parts),
                    pointers=tuple(pointers),
                    limitation=_combine_limitations(limitations),
                )
            )

    def _append_release_context(
        self,
        facts: list[OwnedFactDraft],
        source: ValidatedProjectedSourceMaterial,
        projection: IgdbGameProfileProjectionV1,
    ) -> None:
        if not projection.release_dates:
            return
        available: list[str] = []
        for row_index, row in enumerate(projection.release_dates, start=1):
            row_start = len(available)
            if row[0] is not None:
                available.append(f"row {row_index} date {_utc_date(row[0])} UTC")
            for label, value in zip(
                ("label", "platform", "region", "status"), row[1:], strict=True
            ):
                if value is not None:
                    available.append(f"row {row_index} {label} {value}")
            if len(available) == row_start:
                available.append(
                    f"row {row_index} has no populated bounded release fields"
                )
        represented: list[str] = []
        for component in available:
            if len(represented) >= 10:
                break
            candidate = "; ".join((*represented, component))
            if len(candidate) > 680:
                break
            represented.append(component)
        if not represented:
            raise FactProjectionValidationError(
                "Projected release context exceeds its statement budget."
            )
        limitation = None
        if len(available) > len(represented):
            limitation = (
                f"Statement represents {len(represented)} of {len(available)} "
                "available projected release fields."
            )
        facts.append(
            _owned(
                source,
                "igdb.release_context",
                fact_type="game_profile",
                subject=projection.canonical_title,
                statement=(
                    "IGDB reports release context: " + "; ".join(represented) + "."
                ),
                pointers=("/release_dates",),
                limitation=limitation,
            )
        )

    def _append_list_fact(
        self,
        facts: list[OwnedFactDraft],
        source: ValidatedProjectedSourceMaterial,
        subject: str,
        owner_key: str,
        fact_type: FactType,
        field: str,
        values: tuple[str, ...],
    ) -> None:
        if not values:
            return
        rendered, limitation = _list_statement(field, values)
        facts.append(
            _owned(
                source,
                owner_key,
                fact_type=fact_type,
                subject=subject,
                statement=f"IGDB lists {field}: {rendered}.",
                pointers=(f"/{field}",),
                limitation=limitation,
            )
        )

    def _append_taxonomy(
        self,
        facts: list[OwnedFactDraft],
        source: ValidatedProjectedSourceMaterial,
        projection: IgdbGameProfileProjectionV1,
    ) -> None:
        parts: list[str] = []
        limitations: list[str] = []
        pointers: list[str] = []
        if projection.genres:
            rendered, limitation = _list_statement(
                "genres",
                projection.genres,
                maximum_characters=260,
            )
            parts.append(f"IGDB lists genres: {rendered}.")
            pointers.append("/genres")
            if limitation is not None:
                limitations.append(limitation)
        for field, value in (
            ("game_type", projection.game_type),
            ("game_status", projection.game_status),
        ):
            if value is not None:
                parts.append(f"IGDB reports {field}: {value}.")
                pointers.append(f"/{field}")
        if parts:
            facts.append(
                _owned(
                    source,
                    "igdb.taxonomy",
                    fact_type="game_profile",
                    subject=projection.canonical_title,
                    statement=" ".join(parts),
                    pointers=tuple(pointers),
                    limitation=_combine_limitations(limitations),
                )
            )

    def _append_projection_limitation(
        self,
        facts: list[OwnedFactDraft],
        source: ValidatedProjectedSourceMaterial,
    ) -> None:
        truncations = source.limitation_events[1:]
        if not truncations:
            return
        fields: list[str] = []
        for event in truncations:
            if not isinstance(
                event,
                (
                    IgdbProjectionListTruncationEvent,
                    IgdbProjectionLongTextTruncationEvent,
                ),
            ):
                raise FactProjectionValidationError(
                    "IGDB limitation-event registry is invalid."
                )
            if event.field not in fields:
                fields.append(event.field)
        facts.append(
            _owned(
                source,
                "igdb.projection_bound_limitation",
                fact_type="limitation",
                subject="IGDB projection bounds",
                statement=(
                    "The bounded IGDB projection records "
                    f"{len(truncations)} truncation events affecting "
                    f"{', '.join(fields)}; list fields are capped at "
                    f"{PROJECTED_LIST_CAP} projected values and summary/storyline text "
                    f"at {SUMMARY_PROJECTED_SCALARS} Unicode scalars."
                ),
                pointers=("/projection_limitations",),
            )
        )
