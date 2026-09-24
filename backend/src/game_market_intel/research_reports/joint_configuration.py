"""Explicit joint activation; a scope reference never creates source allowances."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING
from uuid import UUID

from pydantic import Field

from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.joint_contract import JointScope, Stream
from game_market_intel.sources.itad_projection import Closed

if TYPE_CHECKING:
    from game_market_intel.research_reports.controlled_research import (
        ControlledResearchConfiguration,
    )

FAMILY = "joint_game_evidence"


class JointConfiguration(Closed):
    manifest_id: UUID
    scope: JointScope
    configured_streams: tuple[Stream, ...] = Field(max_length=6)


def validate_joint_configuration(config: ControlledResearchConfiguration) -> None:
    from game_market_intel.research_reports.controlled_research import (
        CURRENT_POLICY_VERSION,
    )

    joint = config.joint
    if joint is None:
        raise ResearchCostUnavailable()
    scope = joint.scope
    if (
        type(config.owner) is not UUID
        or config.owner.int == 0
        or type(config.starts_at) is not datetime
        or type(config.ends_at) is not datetime
        or config.starts_at.tzinfo is not UTC
        or config.ends_at.tzinfo is not UTC
        or not timedelta(0) < config.ends_at - config.starts_at <= timedelta(hours=1)
        or config.policy_version != CURRENT_POLICY_VERSION
        or config.families != (FAMILY,)
        or config.igdb_id != int(scope.research_object.canonical_source_id)
        or config.igdb_title != scope.research_object.title
        or config.query != scope.research_object.title
        or config.language != scope.locale
        or len(set(joint.configured_streams)) != len(joint.configured_streams)
        or not set(joint.configured_streams).issubset(scope.requested_streams)
        or any(
            value is not None
            for value in (
                config.opencritic,
                config.saved_parent,
                config.itad_revision,
                config.wikidata_qid,
                config.wikidata_title,
                config.steam_app_id,
                config.steam_title,
            )
        )
    ):
        raise ResearchCostUnavailable()
