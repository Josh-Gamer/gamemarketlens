"""Deterministic structured-fact projection for one typed IGDB profile."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal, Protocol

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
    IgdbProjectionScopeEvent,
)

DISPLAY_COMPONENT_SCALARS = 80
RELEASE_ROW_LIMIT = 2


class StructuredFactProjector(Protocol):
    def project(
        self, source: ValidatedProjectedSourceMaterial
    ) -> tuple[OwnedFactDraft, ...]: ...


def _json_locator(pointer: str) -> str:
    return f"json:{IGDB_PROJECTION_SCHEMA}#{pointer}"


def _display_component(value: str) -> tuple[str, bool]:
    """Render one source component inside the exact 80-scalar display bound."""

    if len(value) <= DISPLAY_COMPONENT_SCALARS:
        return value, False
    return value[: DISPLAY_COMPONENT_SCALARS - 1] + "…", True


def _component_limitation(
    label: str,
    *,
    represented: int,
    available: int,
    truncated_components: int,
) -> str | None:
    messages: list[str] = []
    if represented != available or truncated_components:
        messages.append(
            f"Statement represents {represented} of {available} available projected "
            f"{label}."
        )
    if truncated_components:
        noun = "component was" if truncated_components == 1 else "components were"
        messages.append(
            f"{truncated_components} displayed {noun} shortened to the "
            f"{DISPLAY_COMPONENT_SCALARS}-Unicode-scalar bound."
        )
    return None if not messages else " ".join(messages)


def _list_statement(
    label: str,
    values: tuple[str, ...],
    *,
    maximum_items: int = 8,
    maximum_characters: int = 600,
) -> tuple[str, str | None]:
    """Render bounded whole components and disclose every omission or shortening."""

    represented: list[str] = []
    truncated_components = 0
    for value in values:
        if len(represented) >= maximum_items:
            break
        displayed, truncated = _display_component(value)
        candidate = ", ".join((*represented, displayed))
        if len(candidate) > maximum_characters:
            break
        represented.append(displayed)
        truncated_components += int(truncated)
    if not represented:
        raise FactProjectionValidationError(
            "A projected list value exceeds its statement budget."
        )
    return ", ".join(represented), _component_limitation(
        f"values for {label}",
        represented=len(represented),
        available=len(values),
        truncated_components=truncated_components,
    )


def _bounded_parts(
    parts: tuple[tuple[str, str, int], ...],
    *,
    maximum_characters: int,
) -> tuple[list[str], list[str], str | None]:
    represented: list[str] = []
    pointers: list[str] = []
    truncated_components = 0
    for statement, pointer, truncated in parts:
        candidate = " ".join((*represented, statement))
        if len(candidate) > maximum_characters:
            break
        represented.append(statement)
        pointers.append(pointer)
        truncated_components += truncated
    if not represented:
        raise FactProjectionValidationError(
            "A projected scalar exceeds its statement budget."
        )
    return (
        represented,
        pointers,
        _component_limitation(
            "fields",
            represented=len(represented),
            available=len(parts),
            truncated_components=truncated_components,
        ),
    )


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

    def __init__(
        self,
        *,
        scope: Literal[
            "one_source", "igdb_steam_store", "g11c_combined", "g11c_partial"
        ] = "one_source",
    ) -> None:
        self._scope = scope

    def project(
        self, source: ValidatedProjectedSourceMaterial
    ) -> tuple[OwnedFactDraft, ...]:
        projection = source.structured_projection
        if not isinstance(projection, IgdbGameProfileProjectionV1) or (
            projection.schema_version != IGDB_PROJECTION_SCHEMA
        ):
            raise FactProjectionValidationError("Exact typed IGDB projection required.")
        if (
            not source.limitation_events
            or not isinstance(source.limitation_events[0], IgdbProjectionScopeEvent)
            or source.limitation_events[0].kind != "one_source_scope"
        ):
            raise FactProjectionValidationError("IGDB scope event is missing.")
        displayed_title, title_truncated = _display_component(
            projection.canonical_title
        )
        facts: list[OwnedFactDraft] = [
            _owned(
                source,
                "igdb.identity",
                fact_type="game_profile",
                subject=projection.canonical_title,
                statement=(
                    f'IGDB identifies the exact-ID game profile as "'
                    f'{displayed_title}" with source game ID '
                    f"{projection.source_game_id}."
                ),
                pointers=("/canonical_title", "/source_game_id"),
                limitation=_component_limitation(
                    "identity fields",
                    represented=1,
                    available=1,
                    truncated_components=int(title_truncated),
                ),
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
        if self._scope == "one_source":
            facts.append(
                _owned(
                    source,
                    "igdb.source_scope_limitation",
                    fact_type="limitation",
                    subject="IGDB source scope",
                    statement=(
                        "One exact-ID IGDB game-profile source was collected; "
                        "no second source was collected and no provider fallback "
                        "was used."
                    ),
                    pointers=("/projection_limitations/0",),
                )
            )
            self._append_projection_limitation(facts, source)
        elif self._scope == "igdb_steam_store":
            self._append_two_source_projection_limitation(facts, source)
        else:
            facts.append(
                _owned(
                    source,
                    "igdb.g11c_source_scope_limitation",
                    fact_type="limitation",
                    subject="IGDB G11C source scope",
                    statement=(
                        "This G11C run collected one exact-ID IGDB profile alongside "
                        "one separately acquired exact-QID Wikidata profile. Each "
                        "remains a separate Source Record; neither is a fallback, "
                        "truth winner, or independent triangulation."
                        if self._scope == "g11c_combined"
                        else "This G11C two-profile-source attempt collected the "
                        "exact-ID IGDB profile while the selected Wikidata profile "
                        "was unavailable and remains explicit in outer coverage. "
                        "IGDB did not substitute for it, and the fresh cross-source "
                        "relation is unverified."
                    ),
                    pointers=("/source_game_id", "/canonical_url"),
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
        available: list[tuple[str, str, int]] = []
        if projection.version_title is not None:
            displayed, truncated = _display_component(projection.version_title)
            available.append(
                (
                    f'IGDB reports the version title as "{displayed}".',
                    "/version_title",
                    int(truncated),
                )
            )
        if projection.version_parent is not None:
            displayed, truncated = _display_component(projection.version_parent[1])
            available.append(
                (
                    "IGDB links the version parent to "
                    f'"{displayed}" '
                    f"(ID {projection.version_parent[0]}).",
                    "/version_parent",
                    int(truncated),
                )
            )
        if projection.parent_game is not None:
            displayed, truncated = _display_component(projection.parent_game[1])
            available.append(
                (
                    f'IGDB links the parent game to "{displayed}" '
                    f"(ID {projection.parent_game[0]}).",
                    "/parent_game",
                    int(truncated),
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
        selected_rows = projection.release_dates[:RELEASE_ROW_LIMIT]
        row_budget = 640 if len(selected_rows) == 1 else 320
        represented: list[str] = []
        available_fields = 0
        represented_fields = 0
        available_text_components = 0
        represented_text_components = 0
        truncated_components = 0
        for row_index, row in enumerate(selected_rows, start=1):
            row_components: list[tuple[str, bool, bool]] = []
            if row[0] is not None:
                row_components.append(
                    (f"row {row_index} date {_utc_date(row[0])} UTC", False, False)
                )
            for label, value in zip(
                ("label", "platform", "region", "status"), row[1:], strict=True
            ):
                if value is not None:
                    displayed, truncated = _display_component(value)
                    row_components.append(
                        (f"row {row_index} {label} {displayed}", truncated, True)
                    )
                    available_text_components += 1
            if not row_components:
                row_components.append(
                    (
                        f"row {row_index} has no populated bounded release fields",
                        False,
                        False,
                    )
                )
            available_fields += len(row_components)
            represented_row: list[str] = []
            for component, truncated, is_text in row_components:
                candidate = "; ".join((*represented_row, component))
                if len(candidate) > row_budget:
                    break
                represented_row.append(component)
                represented_fields += 1
                represented_text_components += int(is_text)
                truncated_components += int(truncated)
            if not represented_row:
                raise FactProjectionValidationError(
                    "Projected release row exceeds its statement budget."
                )
            represented.extend(represented_row)
        limitations: list[str] = []
        if len(projection.release_dates) > len(selected_rows):
            limitations.append(
                f"Statement represents {len(selected_rows)} of "
                f"{len(projection.release_dates)} available projected release rows."
            )
        if represented_fields != available_fields:
            limitations.append(
                f"Statement represents {represented_fields} of {available_fields} "
                "available projected release fields from the represented rows."
            )
        component_limitation = _component_limitation(
            "release text components",
            represented=represented_text_components,
            available=available_text_components,
            truncated_components=truncated_components,
        )
        if component_limitation is not None:
            limitations.append(component_limitation)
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
                limitation=_combine_limitations(limitations),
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
        scalar_available = 0
        scalar_represented = 0
        scalar_truncated = 0
        for field, value in (
            ("game_type", projection.game_type),
            ("game_status", projection.game_status),
        ):
            if value is not None:
                scalar_available += 1
                displayed, truncated = _display_component(value)
                parts.append(f"IGDB reports {field}: {displayed}.")
                pointers.append(f"/{field}")
                scalar_represented += 1
                scalar_truncated += int(truncated)
        scalar_limitation = _component_limitation(
            "taxonomy scalar fields",
            represented=scalar_represented,
            available=scalar_available,
            truncated_components=scalar_truncated,
        )
        if scalar_limitation is not None:
            limitations.append(scalar_limitation)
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

    def _append_two_source_projection_limitation(
        self,
        facts: list[OwnedFactDraft],
        source: ValidatedProjectedSourceMaterial,
    ) -> None:
        truncations = source.limitation_events[1:]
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
        suffix = (
            " No IGDB projection-bound truncation was required."
            if not truncations
            else (
                f" The bounded IGDB projection records {len(truncations)} "
                f"truncation events affecting {', '.join(fields)}."
            )
        )
        pointers = (
            ("/projection_limitations/0",)
            if not truncations
            else ("/projection_limitations/0", "/projection_limitations")
        )
        facts.append(
            _owned(
                source,
                "igdb.combined_projection_limitation",
                fact_type="limitation",
                subject="IGDB source and projection scope",
                statement=(
                    "One exact-ID IGDB game-profile source contributes identity and "
                    "profile metadata to a report that separately requires one Steam "
                    "Store product-page source; the two sources are not independent "
                    "triangulation." + suffix
                ),
                pointers=pointers,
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
