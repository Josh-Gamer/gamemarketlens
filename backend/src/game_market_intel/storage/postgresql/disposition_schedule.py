"""SC133. Reconcile internal deadlines without any supplier or browser session."""

import logging
import re
from datetime import UTC, datetime, timedelta

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field
from sqlalchemy.engine import Connection, Engine

from game_market_intel.storage.postgresql.private_visual_expiry import DeadlineWorker

_LOG = logging.getLogger(__name__)
# Newly installed out-of-process mandates are found on boot and on reconciliation.
# Do not keep an idle database awake between milestones.
_IDLE = 6 * 60 * 60
_MARGIN = timedelta(seconds=1)


class _Status(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)
    at: AwareDatetime
    watermark: str = Field(pattern="^[a-f0-9]{64}$")
    entries: int = Field(ge=0, le=4)
    due: bool
    held: bool
    next_at: AwareDatetime | None

    @property
    def delay(self) -> float:
        maximum = 900.0 if self.held else float(_IDLE)
        if self.next_at is None or (
            self.held and self.next_at < self.at and not self.due
        ):
            return maximum
        return min(
            maximum, max(1.0, (self.next_at + _MARGIN - self.at).total_seconds())
        )


def _read(c: Connection) -> _Status:
    start = datetime.now(UTC)
    raw = c.exec_driver_sql(
        "SELECT gmi.provider_disposition_status()::text"
    ).scalar_one()
    item = _Status.model_validate_json(raw)
    end = datetime.now(UTC)
    if (
        end < start
        or item.at < start - _MARGIN
        or item.at > end + _MARGIN
        or (item.due and (item.next_at is None or item.next_at + _MARGIN > item.at))
    ):
        raise RuntimeError("Unverified disposition clock.")
    return item


def _bound(c: Connection) -> None:
    c.exec_driver_sql("SET LOCAL statement_timeout = '2s'")
    c.exec_driver_sql("SET LOCAL lock_timeout = '250ms'")


def _observe(engine: Engine) -> _Status:
    with engine.connect() as c:
        c.exec_driver_sql("SET TRANSACTION READ ONLY")
        _bound(c)
        return _read(c)


def reconcile(engine: Engine, *, awaiting_install: bool = False) -> float:
    """Every wake starts by reading durable state, including after a lost COMMIT."""
    before = _observe(engine)
    if not before.due:
        if awaiting_install and not before.entries and before.next_at is None:
            return min(before.delay, 600.0)
        return before.delay
    with engine.connect() as writer:
        with writer.begin():
            _bound(writer)
            ready = _read(writer)
            if ready.at < before.at or ready.entries < before.entries:
                raise RuntimeError("Disposition clock or history changed.")
            if ready.watermark != before.watermark or not ready.due:
                return 1.0
            response = writer.exec_driver_sql(
                "SELECT gmi.provider_disposition_due(%s,%s)",
                (ready.watermark, ready.at),
            ).scalar_one()
            if type(response) is not dict or set(response) != {"written", "watermark"}:
                raise RuntimeError("Invalid disposition count.")
            count = response["written"]
            if type(count) is not int or not 0 < count <= 4 - ready.entries:
                raise RuntimeError("Invalid disposition count.")
            mark = response["watermark"]
            if (
                type(mark) is not str
                or not re.fullmatch("[a-f0-9]{64}", mark)
                or mark == ready.watermark
            ):
                raise RuntimeError("Invalid disposition proof.")
        # Keep the writer checked out so this read uses another physical connection.
        after = _observe(engine)
    if (
        after.entries != ready.entries + count
        or after.at < ready.at
        or after.watermark != response["watermark"]
        or after.watermark == ready.watermark
    ):
        raise RuntimeError("Disposition commit unconfirmed.")
    _LOG.info(
        "Internal disposition verified. Added %d, total %d, control hold %s.",
        count,
        after.entries,
        after.held,
    )
    return after.delay


class DispositionSchedule(DeadlineWorker):
    activity = "internal review"

    # Check for an out-of-process installation during the first hour after
    # adoption. Space reads beyond autosuspend, then return to normal cadence.
    _initial_checks = 6

    def _scan(self) -> float:
        delay = reconcile(self.engine, awaiting_install=self._initial_checks > 0)
        if self._initial_checks:
            self._initial_checks -= 1
        return delay
