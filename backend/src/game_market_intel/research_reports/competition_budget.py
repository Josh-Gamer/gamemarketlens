"""Frozen candidate B envelope, separate from each existing source/model lease.

These bounds are protocol simulations, not measured production percentiles.
They grant no source, model, session or product authority. A successor product
policy must bind them before B can run; current thirty-minute products do not
inherit a longer deadline merely by importing this module.
"""

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True, slots=True)
class CompetitionBudget:
    profiles: int
    histories: int
    strategy_model_seconds: Literal[120, 270, 960] = 120

    def __post_init__(self) -> None:
        if (
            type(self.profiles) is not int
            or type(self.histories) is not int
            or not 0 <= self.profiles <= 6
            or not 0 <= self.histories <= 6
            or self.profiles + self.histories == 0
            or type(self.strategy_model_seconds) is not int
            or self.strategy_model_seconds not in (120, 270, 960)
        ):
            raise ValueError("Competition timing requires a finite source inventory.")

    @property
    def source_work_seconds(self) -> int:
        # One90-second opportunity per independently scheduled provider turn.
        # Profile24 includes token cleanup; history12 includes its finalization.
        return self.profiles * 114 + self.histories * 102

    @property
    def collection_seconds(self) -> int:
        # Durable validation/publication/closure after the last source turn.
        return self.source_work_seconds + 30

    @property
    def strategy_seconds(self) -> int:
        # Collection precedes queue330 + the versioned shared role cap + close30.
        return self.collection_seconds + 330 + self.strategy_model_seconds + 30

    @property
    def report_execution_seconds(self) -> int:
        # Preserve the frozen1740 baseline; only a successor binds the delta.
        return 1740 + self.collection_seconds + self.strategy_model_seconds - 120

    @property
    def report_deadline_seconds(self) -> int:
        # Keep the existing sixty-second product headroom, round up to a minute.
        # This is a proposed B-only lease, not an extension to current products.
        seconds = self.report_execution_seconds + 60
        return ((seconds + 59) // 60) * 60
