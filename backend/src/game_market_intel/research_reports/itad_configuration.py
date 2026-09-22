"""Fixed personal ITAD selection; two attempts per process, never a durable quota."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING
from uuid import UUID

from game_market_intel.identity.models import normalize_bounded_text
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable

if TYPE_CHECKING:
    from game_market_intel.research_reports.controlled_research import (
        ControlledResearchConfiguration,
    )


@dataclass(frozen=True, slots=True, repr=False)
class ItadSavedParentConfiguration:
    """One exact author-selected root; integrity values are not credentials."""

    report_id: str
    scope_sha256: str
    json_sha256: str
    markdown_sha256: str

    def __post_init__(self) -> None:
        if (
            type(self.report_id) is not str
            or re.fullmatch(r"report-[0-9a-f]{12}", self.report_id) is None
        ):
            raise ResearchCostUnavailable()
        for digest in (self.scope_sha256, self.json_sha256, self.markdown_sha256):
            if type(digest) is not str or re.fullmatch(r"[0-9a-f]{64}", digest) is None:
                raise ResearchCostUnavailable()


def validate_itad_configuration(config: ControlledResearchConfiguration) -> None:
    # A saved-parent binding neither changes the fixed scope nor opens the gate.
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
            or config.families != ("igdb_itad_price_snapshot",)
            or type(config.igdb_id) is not int
            or not 1 <= config.igdb_id < 10**16
            or type(config.steam_app_id) is not int
            or not 1 <= config.steam_app_id <= 4294967295
            or type(config.itad_revision) is not int
            or not 1 <= config.itad_revision <= 1000000
            or config.wikidata_qid is not None
            or config.wikidata_title is not None
            or config.steam_title is not None
            or (
                config.saved_parent is not None
                and type(config.saved_parent) is not ItadSavedParentConfiguration
            )
        ):
            raise ValueError
        for field, scalars in (("query", 120), ("igdb_title", 180)):
            object.__setattr__(
                config,
                field,
                normalize_bounded_text(
                    getattr(config, field),
                    minimum_scalars=1,
                    maximum_scalars=scalars,
                    maximum_bytes=scalars * 4,
                ),
            )
    except (ValueError, TypeError, AttributeError):
        raise ResearchCostUnavailable() from None
