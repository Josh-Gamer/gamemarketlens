"""Deterministic limitation-fact projection for Steam Store material."""

from __future__ import annotations

from game_market_intel.research_reports.fact_budgets import (
    FactProjectionValidationError,
    OwnedFactDraft,
)
from game_market_intel.research_reports.models import FactDraft, SourceReference
from game_market_intel.research_reports.source_projection import (
    STEAM_LIMITATIONS_LOCATOR,
    ValidatedProjectedSourceMaterial,
    resolve_structured_locator,
)
from game_market_intel.sources.steam_store_html import (
    STEAM_STORE_PROJECTION_SCHEMA,
    SteamStoreProductPageProjectionV1,
    SteamStoreProjectionLimitationEvent,
)


class SteamStoreStructuredFactProjector:
    def project(
        self, source: ValidatedProjectedSourceMaterial
    ) -> tuple[OwnedFactDraft, ...]:
        projection = source.structured_projection
        if not isinstance(projection, SteamStoreProductPageProjectionV1) or (
            projection.schema_version != STEAM_STORE_PROJECTION_SCHEMA
        ):
            raise FactProjectionValidationError(
                "Exact typed Steam Store projection required."
            )
        if not source.limitation_events:
            return ()
        events: list[SteamStoreProjectionLimitationEvent] = []
        for event in source.limitation_events:
            if not isinstance(event, SteamStoreProjectionLimitationEvent):
                raise FactProjectionValidationError(
                    "Steam Store limitation-event registry is invalid."
                )
            events.append(event)
        resolve_structured_locator(STEAM_LIMITATIONS_LOCATOR, projection)
        fields = ", ".join(event.field for event in events)
        statement = (
            f"The bounded Steam Store projection records {len(events)} truncation "
            f"event{'s' if len(events) != 1 else ''} affecting {fields}; each event "
            "records available and represented Unicode-scalar and UTF-8 byte counts."
        )
        return (
            OwnedFactDraft(
                owner="structured_projector",
                owner_key="steam.projection_bound_limitation",
                draft=FactDraft(
                    fact_type="limitation",
                    subject="Steam Store projection bounds",
                    statement=statement,
                    classification="observation",
                    source_references=(
                        SourceReference(
                            source_id=source.material.source_record.source_id,
                            locator=STEAM_LIMITATIONS_LOCATOR,
                        ),
                    ),
                    conflict_group=None,
                    limitation=None,
                ),
            ),
        )
