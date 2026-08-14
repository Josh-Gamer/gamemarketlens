"""Conservative deterministic G11C source comparison and conflict migration."""

from __future__ import annotations

import hashlib
import re
import unicodedata
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal, cast

from pydantic import ConfigDict, Field

from game_market_intel.models import ContractModel
from game_market_intel.research_reports.fact_budgets import OwnedFactDraft
from game_market_intel.research_reports.ids import canonical_payload
from game_market_intel.research_reports.source_projection import (
    IGDB_PROJECTION_SCHEMA,
    ValidatedProjectedSourceMaterial,
)
from game_market_intel.sources.igdb_game_profile import IgdbGameProfileProjectionV1
from game_market_intel.sources.wikidata_game_profile import (
    WIKIDATA_PROJECTION_SCHEMA,
    WikidataGameProfileProjectionV1,
    WikidataItemValue,
    WikidataTimeValue,
)

G11cComparisonField = Literal["release_date", "platform", "game_mode"]


class G11cConflictObservation(ContractModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    provider: Literal["igdb", "wikidata"]
    source_id: str = Field(pattern=r"^src-[0-9a-f]{12}$")
    locator: str = Field(min_length=1, max_length=500)
    canonical_values: tuple[str, ...] = Field(min_length=1, max_length=24)
    language: str | None = Field(default=None, min_length=1, max_length=35)
    precision: tuple[int, ...] | None = Field(default=None, min_length=1, max_length=24)


class G11cConflictGroup(ContractModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    conflict_group_id: str = Field(pattern=r"^cfg-[0-9a-f]{12}$")
    comparison_field: G11cComparisonField
    status: Literal["unresolved_difference"] = "unresolved_difference"
    observations: tuple[G11cConflictObservation, G11cConflictObservation]


@dataclass(frozen=True)
class G11cComparisonResult:
    drafts: tuple[OwnedFactDraft, ...]
    conflict_groups: tuple[G11cConflictGroup, ...]
    limitation_codes: tuple[Literal["source_local_fact_representation_incomplete"], ...]


_GREGORIAN_CALENDAR_QID = "Q1985727"
_WIKIDATA_TIME = re.compile(
    r"^[+](?P<year>[0-9]{1,16})-(?P<month>[0-9]{2})-(?P<day>[0-9]{2})T"
)


def _normalized(value: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", value).casefold().strip().split())


def _source_id(material: ValidatedProjectedSourceMaterial) -> str:
    return material.material.source_record.source_id


def _owner_drafts(
    drafts: tuple[OwnedFactDraft, ...],
) -> dict[str, OwnedFactDraft]:
    return {draft.owner_key: draft for draft in drafts}


def _has_property_bound(
    projection: WikidataGameProfileProjectionV1, property_id: str
) -> bool:
    return any(
        event.get("property_id") == property_id
        and isinstance(event.get("code"), str)
        and "bound" in event["code"]
        for event in projection.projection_limitations
    )


def _release_value(value: WikidataTimeValue) -> tuple[str, int] | None:
    matched = _WIKIDATA_TIME.match(value.source_time)
    if (
        matched is None
        or not value.calendarmodel.rstrip("/").endswith(_GREGORIAN_CALENDAR_QID)
        or value.before != 0
        or value.after != 0
        or value.timezone != 0
        or value.precision not in {9, 10, 11}
    ):
        return None
    year = int(matched.group("year"))
    month = int(matched.group("month"))
    day = int(matched.group("day"))
    if value.precision == 9:
        canonical = f"{year:04d}"
    elif value.precision == 10 and 1 <= month <= 12:
        canonical = f"{year:04d}-{month:02d}"
    elif value.precision == 11:
        try:
            datetime(year, month, day, tzinfo=UTC)
        except ValueError:
            return None
        canonical = f"{year:04d}-{month:02d}-{day:02d}"
    else:
        return None
    return canonical, value.precision


def _item_values_complete(values: tuple[WikidataItemValue, ...]) -> bool:
    return bool(values) and all(
        value.label is not None and value.label_language == "en" for value in values
    )


def _group_id(
    *,
    selected_match_id: str,
    aggregation_revision: str,
    selection_revision: int,
    field: G11cComparisonField,
    observations: tuple[G11cConflictObservation, G11cConflictObservation],
) -> str:
    payload = {
        "schema": "g11c-conflict-group-v1",
        "selection_binding": {
            "selected_match_id": selected_match_id,
            "aggregation_revision": aggregation_revision,
            "selection_revision": selection_revision,
        },
        "comparison_field": field,
        "status": "unresolved_difference",
        "observations": [item.model_dump(mode="json") for item in observations],
    }
    digest = hashlib.sha256(canonical_payload(payload).encode("utf-8")).hexdigest()
    return f"cfg-{digest[:12]}"


def _tag_pair(
    drafts: tuple[OwnedFactDraft, ...],
    owners: tuple[str, str],
    conflict_group_id: str,
) -> tuple[OwnedFactDraft, ...]:
    return tuple(
        OwnedFactDraft(
            owner=draft.owner,
            owner_key=draft.owner_key,
            draft=draft.draft.model_copy(update={"conflict_group": conflict_group_id}),
        )
        if draft.owner_key in owners
        else draft
        for draft in drafts
    )


def compare_g11c_sources(
    igdb_material: ValidatedProjectedSourceMaterial,
    wikidata_material: ValidatedProjectedSourceMaterial,
    drafts: tuple[OwnedFactDraft, ...],
    *,
    selected_match_id: str,
    aggregation_revision: str,
    selection_revision: int,
) -> G11cComparisonResult:
    """Compare only representation-complete release/platform/mode values."""

    igdb = igdb_material.structured_projection
    wikidata = wikidata_material.structured_projection
    if not isinstance(igdb, IgdbGameProfileProjectionV1) or not isinstance(
        wikidata, WikidataGameProfileProjectionV1
    ):
        raise ValueError("G11C comparison requires exact typed projections.")
    by_owner = _owner_drafts(drafts)
    groups: list[G11cConflictGroup] = []
    incomplete = False

    def append_group(
        field: G11cComparisonField,
        owners: tuple[str, str],
        observations: tuple[G11cConflictObservation, G11cConflictObservation],
    ) -> None:
        nonlocal drafts
        group_id = _group_id(
            selected_match_id=selected_match_id,
            aggregation_revision=aggregation_revision,
            selection_revision=selection_revision,
            field=field,
            observations=observations,
        )
        groups.append(
            G11cConflictGroup(
                conflict_group_id=group_id,
                comparison_field=field,
                observations=observations,
            )
        )
        drafts = _tag_pair(drafts, owners, group_id)

    release_owners = ("igdb.first_release", "wikidata.publication")
    release_facts = all(owner in by_owner for owner in release_owners)
    wikidata_release_rows = tuple(
        row
        for item in wikidata.publication_dates
        if (row := _release_value(item)) is not None
    )
    release_complete = (
        release_facts
        and igdb.first_release_date is not None
        and len(wikidata_release_rows) == len(wikidata.publication_dates)
        and bool(wikidata_release_rows)
        and not _has_property_bound(wikidata, "P577")
    )
    if release_complete:
        assert igdb.first_release_date is not None
        igdb_date = datetime.fromtimestamp(igdb.first_release_date, tz=UTC).date()
        igdb_value = igdb_date.isoformat()
        ordered_rows = sorted(set(wikidata_release_rows))
        compatible = all(
            igdb_value == value
            or (len(value) == 7 and igdb_value.startswith(value + "-"))
            or (len(value) == 4 and igdb_value.startswith(value + "-"))
            for value, _precision in ordered_rows
        )
        if not compatible:
            observations = (
                G11cConflictObservation(
                    provider="igdb",
                    source_id=_source_id(igdb_material),
                    locator=f"json:{IGDB_PROJECTION_SCHEMA}#/first_release_date",
                    canonical_values=(igdb_value,),
                    precision=(11,),
                ),
                G11cConflictObservation(
                    provider="wikidata",
                    source_id=_source_id(wikidata_material),
                    locator=f"json:{WIKIDATA_PROJECTION_SCHEMA}#/publication_dates",
                    canonical_values=tuple(value for value, _ in ordered_rows),
                    precision=tuple(precision for _, precision in ordered_rows),
                ),
            )
            append_group("release_date", release_owners, observations)
    elif release_facts:
        incomplete = True

    for (
        field,
        igdb_owner,
        wikidata_owner,
        igdb_values,
        wikidata_values,
        property_id,
    ) in (
        (
            "platform",
            "igdb.platforms",
            "wikidata.platforms",
            igdb.platforms,
            wikidata.platforms,
            "P400",
        ),
        (
            "game_mode",
            "igdb.game_modes",
            "wikidata.game_modes",
            igdb.game_modes,
            wikidata.game_modes,
            "P404",
        ),
    ):
        owner_pair = (igdb_owner, wikidata_owner)
        if not all(owner in by_owner for owner in owner_pair):
            continue
        complete = (
            bool(igdb_values)
            and by_owner[igdb_owner].draft.limitation is None
            and by_owner[wikidata_owner].draft.limitation is None
            and _item_values_complete(wikidata_values)
            and not _has_property_bound(wikidata, property_id)
        )
        if not complete:
            incomplete = True
            continue
        igdb_canonical = tuple(sorted({_normalized(value) for value in igdb_values}))
        wikidata_canonical = tuple(
            sorted(
                {_normalized(value.label) for value in wikidata_values if value.label}
            )
        )
        if igdb_canonical != wikidata_canonical:
            observations = (
                G11cConflictObservation(
                    provider="igdb",
                    source_id=_source_id(igdb_material),
                    locator=(
                        f"json:{IGDB_PROJECTION_SCHEMA}#/platforms"
                        if field == "platform"
                        else f"json:{IGDB_PROJECTION_SCHEMA}#/game_modes"
                    ),
                    canonical_values=igdb_canonical,
                    language="und",
                ),
                G11cConflictObservation(
                    provider="wikidata",
                    source_id=_source_id(wikidata_material),
                    locator=(
                        f"json:{WIKIDATA_PROJECTION_SCHEMA}#/platforms"
                        if field == "platform"
                        else f"json:{WIKIDATA_PROJECTION_SCHEMA}#/game_modes"
                    ),
                    canonical_values=wikidata_canonical,
                    language="en",
                ),
            )
            append_group(cast(G11cComparisonField, field), owner_pair, observations)

    return G11cComparisonResult(
        drafts=drafts,
        conflict_groups=tuple(groups),
        limitation_codes=("source_local_fact_representation_incomplete",)
        if incomplete
        else (),
    )
