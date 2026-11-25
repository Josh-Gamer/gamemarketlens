"""Library commands for linked versions; compare/save/reopen never dispatch research."""

from collections.abc import Callable
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import Field, TypeAdapter, model_validator

from game_market_intel.api.bff_strategy_runtime import BffStrategyRuntime
from game_market_intel.research_reports.market_refresh import PriceRefreshScope
from game_market_intel.research_reports.market_selection import (
    MarketObservationOrder,
    SavedMarketSelection,
)
from game_market_intel.research_reports.market_version import (
    LinkedMarketRecord,
    MarketVersion,
    describe_version,
)
from game_market_intel.research_reports.models import ReportId
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.services.market_comparison import (
    MarketVersionUnavailable,
    compare_owned_reports,
)
from game_market_intel.sources.itad_projection import Closed
from game_market_intel.storage.persistence_errors import PersistenceNotFoundError


class Preview(SavedMarketSelection):
    action: Literal["compare", "preview"]


class Save(SavedMarketSelection):
    action: Literal["save"]
    version_sha256: Hash


class Reopen(Closed):
    action: Literal["reopen"]
    baseline_id: ReportId
    version_sha256: Hash


class Versions(Closed):
    action: Literal["versions"]
    baseline_id: ReportId
    after: Hash | None = None


class PriceUpdate(Closed):
    action: Literal["price_refresh_status", "price_refresh_start", "price_refresh_open"]
    baseline_id: ReportId
    scope: PriceRefreshScope
    library: Literal["versions"] | None = None
    operation: Annotated[UUID, Field(strict=False)] | None = None

    @model_validator(mode="after")
    def check_operation(self) -> Self:
        if (
            (self.action == "price_refresh_open" and self.operation is None)
            or (self.action == "price_refresh_status" and self.operation is not None)
            or (self.library is not None and self.action != "price_refresh_status")
        ):
            raise ValueError("Invalid price library selection.")
        return self


type MarketCommand = Annotated[
    Preview | Save | Reopen | Versions | PriceUpdate, Field(discriminator="action")
]
command_adapter: TypeAdapter[MarketCommand] = TypeAdapter(MarketCommand)


def _summary(record: LinkedMarketRecord) -> dict[str, object]:
    return {
        **record.version.selection.model_dump(),
        "version_sha256": record.version.result_sha256,
        "saved_at": record.model_dump(mode="json", include={"saved_at"})["saved_at"],
    }


def market_result(
    owner: UUID,
    runtime: BffStrategyRuntime,
    command: MarketCommand,
    check: Callable[[], None],
) -> dict[str, object]:
    library = runtime.market_versions
    if isinstance(command, PriceUpdate):
        start = command.action == "price_refresh_start"
        if runtime.price_refresh is None:
            if start or command.operation is not None:
                raise MarketVersionUnavailable()
            return {"refresh": None}
        check()
        return runtime.price_refresh.select(
            owner,
            command.baseline_id,
            command.scope,
            start=start,
            check=check,
            library=command.library == "versions" or command.operation is not None,
            operation=command.operation,
        )
    if isinstance(command, Versions):
        if library is None:
            return {"available": False, "versions": [], "next_after": None}
        rows, cursor = library.page(owner, command.baseline_id, command.after)
        return {
            "available": True,
            "versions": [_summary(r) for r in rows],
            "next_after": cursor,
        }
    selected: SavedMarketSelection | MarketVersion
    event_runs = None
    saved: LinkedMarketRecord | None = None
    if isinstance(command, Reopen):
        if library is None:
            raise MarketVersionUnavailable()
        record = library.find(owner, command.baseline_id, command.version_sha256)
        selected = record.version
        event_runs = record.event_runs
        pair = selected.selection
    else:
        pair = SavedMarketSelection(
            baseline_id=command.baseline_id,
            update_id=command.update_id,
            scope=command.scope,
        )
        selected = pair
        if isinstance(command, Save) and library is not None:
            try:
                saved = library.find(owner, command.baseline_id, command.version_sha256)
            except PersistenceNotFoundError:
                pass
            if saved is not None:
                if saved.version.selection != pair:
                    raise MarketVersionUnavailable()
                selected, event_runs = saved.version, saved.event_runs
    state = "ready"
    try:
        comparison = compare_owned_reports(
            owner,
            selected,
            strategy=runtime.service,
            news=runtime.news,
            check=check,
            event_runs=event_runs,
        )
        if comparison is None:
            state = "missing_analysis"
    except MarketObservationOrder:
        if isinstance(command, Reopen):
            raise MarketVersionUnavailable() from None
        comparison = None
        state = "update_not_later"
    if isinstance(command, Save):
        if library is None or comparison is None:
            raise MarketVersionUnavailable()
        version = describe_version(comparison)
        if version.result_sha256 != command.version_sha256:
            raise MarketVersionUnavailable()
        check()
        return _summary(saved if saved is not None else library.save(owner, version))
    data = {
        **pair.model_dump(),
        "state": state,
        "comparison": comparison.model_dump(mode="json") if comparison else None,
    }
    if isinstance(command, Preview) and command.action == "preview":
        data["version_sha256"] = (
            describe_version(comparison).result_sha256
            if comparison is not None and library is not None
            else None
        )
    return data
