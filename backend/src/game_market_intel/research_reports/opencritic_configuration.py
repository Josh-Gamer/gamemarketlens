"""Finite OpenCritic activation scope, independent of model and ITAD budgets."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Literal, Self
from uuid import UUID

from pydantic import Field, model_validator

from game_market_intel.identity.models import normalize_bounded_text
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.sources.itad_projection import Closed
from game_market_intel.sources.opencritic_critic import (
    OpenCriticBinding,
    OpenCriticInitialScope,
)

if TYPE_CHECKING:
    from game_market_intel.research_reports.controlled_research import (
        ControlledResearchConfiguration,
    )

FAMILY = "igdb_opencritic_critic_evidence"


class OpenCriticConfiguration(Closed):
    binding: OpenCriticBinding | OpenCriticInitialScope
    provider_plan: Literal["BASIC", "ULTRA", "MEGA"]
    use_authorization: Literal["attributed-excerpts-and-agent-opinion-v1"]
    max_generations: int = Field(ge=1, le=5)
    max_source_requests: int = Field(ge=3, le=15)

    @model_validator(mode="after")
    def bounded_requests(self) -> Self:
        if self.max_source_requests != self.max_generations * 3 or (
            isinstance(self.binding, OpenCriticInitialScope)
            and self.max_generations > 3
        ):
            raise ValueError("Initial scope permits at most three bounded attempts.")
        return self


def validate_opencritic_configuration(config: ControlledResearchConfiguration) -> None:
    from game_market_intel.research_reports.controlled_research import (
        CURRENT_POLICY_VERSION,
    )

    try:
        critic = config.opencritic
        if (
            type(critic) is not OpenCriticConfiguration
            or type(config.owner) is not UUID
            or config.owner.int == 0
            or type(config.starts_at) is not datetime
            or type(config.ends_at) is not datetime
            or config.starts_at.tzinfo is not UTC
            or config.ends_at.tzinfo is not UTC
            or not timedelta(0)
            < config.ends_at - config.starts_at
            <= timedelta(
                hours=2 if isinstance(critic.binding, OpenCriticInitialScope) else 1
            )
            or config.policy_version != CURRENT_POLICY_VERSION
            or config.language != "en"
            or config.families != (FAMILY,)
            or config.igdb_id != critic.binding.igdb_id
            or config.steam_app_id != critic.binding.steam_app_id
            or any(
                value is not None
                for value in (
                    config.wikidata_qid,
                    config.wikidata_title,
                    config.steam_title,
                    config.itad_revision,
                    config.saved_parent,
                )
            )
        ):
            raise ValueError
        for field, maximum in (("query", 120), ("igdb_title", 180)):
            value = getattr(config, field)
            if value != normalize_bounded_text(
                value,
                minimum_scalars=1,
                maximum_scalars=maximum,
                maximum_bytes=maximum * 4,
            ):
                raise ValueError
    except (ValueError, TypeError, AttributeError):
        raise ResearchCostUnavailable() from None
