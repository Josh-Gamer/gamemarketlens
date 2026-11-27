"""Immutable normal-flow budget; SQL must bind its hash before admission."""

from __future__ import annotations

from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from game_market_intel.daily_product_source import ProductSourceReservation
from game_market_intel.research_reports.competition_budget import (
    CompetitionBudget,
)
from game_market_intel.research_reports.official_web_accounting_wait import (
    WEB_ACCOUNTING_WAIT_SECONDS,
    WebAccountingPolicy,
)
from game_market_intel.research_reports.root_wait_budget import (
    ROOT_OPERATION_SECONDS,
    ROOT_PRODUCT_EXTRA_SECONDS,
    RootWaitProfile,
)
from game_market_intel.research_reports.strategy_wait_budget import (
    STRATEGY_OPERATION_SECONDS,
    StrategyWaitProfile,
)


class AutomaticProductBudget(BaseModel):
    model_config = ConfigDict(strict=True, frozen=True, extra="forbid")

    version: Literal[
        "automatic-product-v1",
        "automatic-product-v2",
        "automatic-product-v3",
        "automatic-product-v4",
        "automatic-product-v5",
        "automatic-product-v6",
    ] = "automatic-product-v1"
    policy_revision: int = Field(ge=1, le=2_147_483_647)
    plan_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    profiles: int = Field(ge=0, le=6)
    histories: int = Field(ge=0, le=1)
    news_subjects: int | None = Field(
        default=None, ge=1, le=6, exclude_if=lambda value: value is None
    )

    gamalytic_details: int | None = Field(
        default=None, ge=1, le=6, exclude_if=lambda value: value is None
    )

    source_reservations: tuple[ProductSourceReservation, ...] = Field(
        default=(), max_length=2, exclude_if=lambda value: not value
    )
    official_web_accounting_wait: WebAccountingPolicy | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    strategic_wait: StrategyWaitProfile | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    root_wait: RootWaitProfile | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    @model_validator(mode="after")
    def exact_version(self) -> Self:
        if self.root_wait is not None and self.version != "automatic-product-v6":
            raise ValueError("Root role wait requires the complete product budget.")
        if self.strategic_wait is not None and self.version != "automatic-product-v6":
            raise ValueError("Strategic role wait requires the complete C budget.")
        if (
            self.official_web_accounting_wait is not None
            and self.version != "automatic-product-v6"
        ):
            raise ValueError("Accounting wait requires the complete web budget.")
        sources = tuple(item.source for item in self.source_reservations)
        if (self.version == "automatic-product-v6") != bool(sources) or (
            sources and sources != ("official_web_search", "official_web_extract")
        ):
            raise ValueError("Web budget requires exactly its two source reservations.")
        if (
            (
                self.version
                in {
                    "automatic-product-v2",
                    "automatic-product-v4",
                    "automatic-product-v5",
                    "automatic-product-v6",
                }
            )
            != (self.news_subjects is not None)
            or (
                self.news_subjects is not None
                and self.news_subjects > max(1, self.profiles)
            )
            or (self.version in {"automatic-product-v5", "automatic-product-v6"})
            != (self.gamalytic_details is not None)
            or (
                self.gamalytic_details is not None
                and self.gamalytic_details > max(1, self.profiles)
            )
        ):
            raise ValueError("Sources require their complete successor budget.")
        return self

    @property
    def root_operation_seconds(self) -> Literal[270, 1110]:
        return ROOT_OPERATION_SECONDS if self.root_wait is not None else 270

    @property
    def strategy_model_seconds(self) -> Literal[120, 270, 960]:
        # Each explicit profile owns only its own operation. Omission retains
        # the historical plan; news and translation remain unchanged.
        if self.strategic_wait is not None:
            return STRATEGY_OPERATION_SECONDS
        return (
            270
            if self.version
            in {
                "automatic-product-v3",
                "automatic-product-v4",
                "automatic-product-v5",
                "automatic-product-v6",
            }
            else 120
        )

    @property
    def gamalytic_target_seconds(self) -> int:
        # One shared-provider wait90, service30 and durable completion30.
        # Service30 bounds HTTP10, dispatch/observation SQL5 each and local work.
        # These are protocol ceilings, not measured latency or dispatch rights.
        return 150 if self.gamalytic_details is not None else 0

    @property
    def gamalytic_comparison_seconds(self) -> int:
        # Independent later phase; no target refetch and no empty-phase overhead.
        count = (self.gamalytic_details or 1) - 1
        return count * 120 + 30 if count else 0

    @property
    def news_seconds(self) -> int:
        if self.news_subjects is None:
            return 0
        # V2/V4 news bound: each source queue90 + service8, then model queue330,
        # two roles sharing operation270 and completion30. Tests compare the
        # source/model owners. This never extends an already bound request.
        return self.news_subjects * 98 + 630

    @property
    def collection_seconds(self) -> int:
        if self.profiles + self.histories == 0:
            return 0
        return CompetitionBudget(self.profiles, self.histories).collection_seconds

    @property
    def official_web_seconds(self) -> int:
        # Two independent queue90/service30 bounds plus durable completion30.
        # Protocol ceiling only; neither a measured latency nor a fresh grant.
        return 270 if self.source_reservations else 0

    @property
    def official_web_accounting_seconds(self) -> int:
        # Explicit opt-in is hashed into the new request. Historical budgets
        # retain their exact bytes/deadlines; collection and model caps do not grow.
        return (
            WEB_ACCOUNTING_WAIT_SECONDS
            if self.official_web_accounting_wait is not None
            else 0
        )

    def lease_seconds(self, kind: Literal["report", "translation", "strategy"]) -> int:
        if kind != "report":
            raise ValueError("Automatic planning applies only to a new report.")
        extra = (
            self.news_seconds
            + self.gamalytic_target_seconds
            + self.gamalytic_comparison_seconds
            + self.official_web_seconds
            + self.official_web_accounting_seconds
            + (ROOT_PRODUCT_EXTRA_SECONDS if self.root_wait is not None else 0)
        )
        if self.profiles + self.histories == 0:
            seconds = 1800 + self.strategy_model_seconds - 120
            return ((seconds + 59) // 60) * 60 + extra
        return (
            CompetitionBudget(
                self.profiles, self.histories, self.strategy_model_seconds
            ).report_deadline_seconds
            + extra
        )
