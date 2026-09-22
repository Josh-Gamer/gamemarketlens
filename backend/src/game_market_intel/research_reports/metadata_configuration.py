"""Finite server configuration for one metadata identity group; no API DTO."""

from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING
from uuid import UUID

from game_market_intel.identity.models import normalize_bounded_text
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable

if TYPE_CHECKING:
    from game_market_intel.research_reports.controlled_research import (
        ControlledResearchConfiguration,
    )

METADATA_FAMILIES = frozenset({"igdb", "wikidata", "combined"})
METADATA_JSON_BYTES = 4096


def validate_metadata_configuration(config: ControlledResearchConfiguration) -> None:
    from game_market_intel.research_reports.controlled_research import (
        CURRENT_POLICY_VERSION,
    )

    try:
        if (
            type(config.owner) is not UUID
            or config.owner.int == 0
            or type(config.starts_at) is not datetime
            or type(config.ends_at) is not datetime
            or config.starts_at.tzinfo is not UTC
            or config.ends_at.tzinfo is not UTC
            or not timedelta(0)
            < config.ends_at - config.starts_at
            <= timedelta(hours=1)
            or config.policy_version != CURRENT_POLICY_VERSION
            or config.language != "en"
            or type(config.families) is not tuple
            or any(type(family) is not str for family in config.families)
            or len(set(config.families)) != len(config.families)
            or not set(config.families) <= METADATA_FAMILIES
            or (config.mode == "metadata_search" and config.families)
            or (config.mode == "metadata_selected" and not config.families)
        ):
            raise ValueError
        query = normalize_bounded_text(
            config.query, minimum_scalars=1, maximum_scalars=120, maximum_bytes=480
        )
        object.__setattr__(config, "query", query)
        needs_igdb = bool(set(config.families) & {"igdb", "combined"})
        needs_wikidata = bool(set(config.families) & {"wikidata", "combined"})
        if needs_igdb:
            if type(config.igdb_id) is not int or not 1 <= config.igdb_id < 10**16:
                raise ValueError
        elif config.igdb_id is not None or config.igdb_title is not None:
            raise ValueError
        if needs_wikidata:
            if (
                type(config.wikidata_qid) is not str
                or re.fullmatch(r"Q[1-9][0-9]{0,15}", config.wikidata_qid) is None
            ):
                raise ValueError
        elif config.wikidata_qid is not None or config.wikidata_title is not None:
            raise ValueError
        for needed, field in (
            (needs_igdb, "igdb_title"),
            (needs_wikidata, "wikidata_title"),
        ):
            if needed:
                # A single-member selected title uses the existing 180/720 bound.
                title = normalize_bounded_text(
                    getattr(config, field),
                    minimum_scalars=1,
                    maximum_scalars=180,
                    maximum_bytes=720,
                )
                object.__setattr__(config, field, title)
    except (ValueError, TypeError, AttributeError):
        raise ResearchCostUnavailable() from None
