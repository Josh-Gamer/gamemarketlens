"""Automatic source receipt with an independently frozen maximum inventory."""

from __future__ import annotations

import json
from typing import Self

from pydantic import model_validator

from game_market_intel.research_reports.automatic_product_budget import (
    AutomaticProductBudget,
)
from game_market_intel.research_reports.competition_collection_run import (
    CompetitionCollectionRun,
)


class AutomaticCollectionRun(CompetitionCollectionRun):
    automatic_budget: AutomaticProductBudget

    @property
    def collection_seconds(self) -> int:
        return self.automatic_budget.collection_seconds

    @model_validator(mode="after")
    def bounded_inventory(self) -> Self:
        if (
            not self.collection_seconds
            or len(self.plan.profiles) > self.automatic_budget.profiles
            or len(self.plan.histories) > self.automatic_budget.histories
        ):
            raise ValueError("Automatic collection exceeds its frozen source budget.")
        return self


def parse_collection_run(value: str) -> CompetitionCollectionRun:
    """Retain the legacy receipt shape and its original deadline validation."""
    document = json.loads(value)
    if isinstance(document, dict) and "automatic_budget" in document:
        return AutomaticCollectionRun.model_validate_json(value)
    return CompetitionCollectionRun.model_validate_json(value)
