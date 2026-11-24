"""Short authenticated transactions for the library's linked difference versions."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Literal, Protocol
from uuid import UUID

from game_market_intel.research_reports.market_version import (
    LinkedMarketRecord,
    MarketVersion,
)
from game_market_intel.storage.persistence_errors import PersistenceNotFoundError
from game_market_intel.storage.postgresql.market_versions import (
    PostgresqlMarketVersions,
)


class MarketVersionUnitOfWork(Protocol):
    @property
    def market_versions(self) -> PostgresqlMarketVersions: ...
    def __enter__(self) -> MarketVersionUnitOfWork: ...
    def __exit__(self, *args: Any) -> Literal[False]: ...
    def commit(self) -> None: ...
    def rollback(self) -> None: ...


class OwnedMarketVersions:
    def __init__(self, factory: Callable[[UUID], MarketVersionUnitOfWork]) -> None:
        self._factory = factory

    def save(self, owner: UUID, version: MarketVersion) -> LinkedMarketRecord:
        with self._factory(owner) as uow:
            record = uow.market_versions.save(version)
            uow.commit()
        return record

    def page(
        self, owner: UUID, baseline: str, after: str | None = None
    ) -> tuple[tuple[LinkedMarketRecord, ...], str | None]:
        with self._factory(owner) as uow:
            rows = uow.market_versions.read(baseline, after=after)
            uow.rollback()
        page = rows[:12]
        return page, page[-1].version.result_sha256 if len(rows) > 12 else None

    def find(self, owner: UUID, baseline: str, digest: str) -> LinkedMarketRecord:
        with self._factory(owner) as uow:
            rows = uow.market_versions.read(baseline, digest=digest)
            uow.rollback()
        if not rows:
            raise PersistenceNotFoundError()
        return rows[0]
