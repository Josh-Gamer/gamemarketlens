"""Finite configuration for the existing IGDB plus Steam Store report families."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING
from uuid import UUID

from game_market_intel.identity.models import normalize_bounded_text
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.sources.steam_store_html import (
    TITLE_BYTES,
    TITLE_SCALARS,
    UINT32_MAX,
)

if TYPE_CHECKING:
    from game_market_intel.research_reports.controlled_research import (
        ControlledResearchConfiguration,
    )


def validate_steam_configuration(config: ControlledResearchConfiguration) -> None:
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
            or config.families
            not in (
                (("steam",), ("steam", "steam_browser"))
                if config.mode == "steam_store_selected"
                else (("feedback",), ("feedback", "feedback_browser"))
            )
            or type(config.igdb_id) is not int
            or not 1 <= config.igdb_id < 10**16
            or type(config.steam_app_id) is not int
            or not 1 <= config.steam_app_id <= UINT32_MAX
            or config.wikidata_qid is not None
            or config.wikidata_title is not None
        ):
            raise ValueError
        object.__setattr__(
            config,
            "query",
            normalize_bounded_text(
                config.query, minimum_scalars=1, maximum_scalars=120, maximum_bytes=480
            ),
        )
        for field in ("igdb_title", "steam_title"):
            object.__setattr__(
                config,
                field,
                normalize_bounded_text(
                    getattr(config, field),
                    minimum_scalars=1,
                    maximum_scalars=TITLE_SCALARS,
                    maximum_bytes=TITLE_BYTES,
                ),
            )
    except (ValueError, TypeError, AttributeError):
        raise ResearchCostUnavailable() from None
