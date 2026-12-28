"""SC173. Verify the independently approved, metadata-only withdrawal scope."""

import json
import re
from dataclasses import dataclass
from datetime import UTC, date, datetime
from uuid import UUID, uuid5

from game_market_intel.research_reports.quality_pair.experiment_panel_risk import UNIT

_DIGEST = re.compile("[0-9a-f]{64}")
_CODE = re.compile("[0-9a-f]{40}")


def _pin(value: object) -> bool:
    return type(value) is str and value != "0" * 64 and bool(_DIGEST.fullmatch(value))


def _uuid(value: object) -> bool:
    return type(value) is str and str(UUID(value)) == value and UUID(value).int != 0


def _day(value: object) -> date:
    if type(value) is not str or date.fromisoformat(value).isoformat() != value:
        raise ValueError("Missing original accounting day.")
    return date.fromisoformat(value)


def _list(value: object, size: int) -> list[object]:
    if type(value) is not list or len(value) != size:
        raise ValueError("Unexpected withdrawal evidence shape.")
    return value


def _array(raw: str, size: int) -> list[object]:
    if type(raw) is not str or not 1 <= len(raw) <= 4096 or not raw.isascii():
        raise ValueError("Invalid withdrawal evidence.")
    parts = _list(json.loads(raw), size)
    if json.dumps(parts, separators=(",", ":"), allow_nan=False) != raw:
        raise ValueError("Noncanonical withdrawal evidence.")
    return parts


def _amounts(values: object, size: int, held: int, risk: int) -> None:
    row = _list(values, size)
    if (
        any(type(n) is not int or not 0 <= n < 2**63 for n in row)
        or row[0] != held
        or type(row[2]) is not int
        or row[2] < risk
        or (size == 4 and row[3] != 1)
    ):
        raise ValueError("Invalid withdrawal balance.")


def _instant(value: object) -> datetime:
    if type(value) is not str:
        raise ValueError("Missing withdrawal timestamp.")
    instant = datetime.fromisoformat(value)
    if instant.tzinfo is not UTC or instant.strftime("%Y-%m-%dT%H:%M:%S.%fZ") != value:
        raise ValueError("Invalid withdrawal timestamp.")
    return instant


def _check_positions(row: list[object]) -> None:
    checked, stopped = map(_instant, row[21:])
    ticket = UUID(str(row[1]))
    operations = [str(uuid5(ticket, f"blind-v1/{i}")) for i in range(1, 5)]
    if (
        _list(row[20], 3) + [row[2]] != operations
        or checked.date() != _day(row[4])
        or checked > stopped
    ):
        raise ValueError("Wrong operation sequence or withdrawal time.")


@dataclass(frozen=True, slots=True, repr=False)
class Withdrawal:
    """Immutable facts from the independently authorized withdrawn review."""

    owner: UUID
    history: str
    isolation: str
    decision: str
    sources: str
    sixth: str
    books: str

    def validate(self) -> None:
        pins = (self.isolation, self.decision, self.history, self.sources)
        if (
            type(self.owner) is not UUID
            or not self.owner.int
            or not all(map(_pin, pins))
            or len(set(pins)) != len(pins)
        ):
            raise ValueError("Invalid or shared authority pins.")
        row = _array(self.sixth, 23)
        ids = row[:4] + row[16:18] + _list(row[20], 3)
        links = row[5:10] + row[11:16] + _list(row[19], 3)
        if (
            not all(map(_uuid, ids))
            or len(set(ids)) != len(ids)
            or str(self.owner) in ids
            or not all(map(_pin, links))
            or set(links).intersection(pins)
            or type(row[10]) is not str
            or not _CODE.fullmatch(row[10])
            or row[10] == "0" * 40
            or type(row[18]) is not int
            or not 0 < row[18] < 2**63
        ):
            raise ValueError("Invalid operation or predecessor binding.")
        _check_positions(row)
        account, site, days = _array(self.books, 3)
        for balance in account, site:
            _amounts(balance, 4, UNIT, 5 * UNIT)
        dates = []
        for entry, prior in zip(_list(days, 3), (2, 3, 0), strict=True):
            day, amounts = _list(entry, 2)
            dates.append(_day(day))
            _amounts(amounts, 3, 0 if prior else UNIT, prior * UNIT)
        if not dates[0] < dates[1] < dates[2] == _day(row[4]):
            raise ValueError("Different original accounting days.")
