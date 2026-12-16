"""Windows base game evidence, independent of discovery ranking and admission."""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Annotated, Any, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

RELEASE_LIMIT = 32
WINDOWS = "PC (Microsoft Windows)"
_Count = Annotated[int, Field(strict=True, ge=0, le=RELEASE_LIMIT)]
_Label = Annotated[str, Field(min_length=1, max_length=180)]
Verdict = Literal["supported", "insufficient", "conflict", "different-edition"]


class ReleaseAssessment(BaseModel):
    """Scope: one provider identity, one platform, one frozen evaluation time.

    Complete means every received row was retained. It does not assert
    worldwide coverage or waive a caller's independent identity checks.
    """

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)

    version: Literal["windows-release-v1"] = "windows-release-v1"
    verdict: Verdict
    source: Literal["igdb", "official", "none"]
    overall: _Label | None
    kind: _Label | None
    checked: _Count
    retained: _Count
    coverage: Literal["missing", "complete", "limited"]
    windows_full: _Count
    conflicts: _Count

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if (
            self.retained > self.checked
            or self.windows_full + self.conflicts > self.checked
            or (self.coverage == "missing") != (self.checked == 0)
            or (self.coverage == "limited") != (self.retained < self.checked)
            or (self.source != "none") != (self.verdict == "supported")
            or (self.source == "igdb" and not self.windows_full)
            or (self.source == "official" and self.windows_full)
            or (self.verdict in ("supported", "insufficient") and self.conflicts)
            or (
                self.verdict == "supported"
                and (self.kind != "Main Game" or self.overall not in (None, "Released"))
            )
        ):
            raise ValueError("Inconsistent platform release evidence.")
        return self

    def with_retention(self, count: int) -> Self:
        return type(self).model_validate(
            dict(
                self.model_dump(),
                retained=count,
                coverage=_coverage(self.checked, count),
            )
        )


def _coverage(checked: int, retained: int) -> Literal["missing", "complete", "limited"]:
    if not checked:
        return "missing"
    return "complete" if checked == retained else "limited"


def _raw(node: Any, key: str) -> str | None:
    # Adapters validate every nested field first. Never let normalization
    # turn an approximate label into positive evidence.
    if node is None:
        return None
    value = node[key]
    if not isinstance(value, str):
        raise ValueError("Invalid release label.")
    return value


def _label(value: str | None) -> str | None:
    if value is None:
        return None
    # Neither a padded nor an overlong taxonomy is the exact qualifying value.
    if len(value) > 180 or any(
        code < 32
        or 127 <= code <= 159
        or 0x202A <= code <= 0x202E
        or 0x2066 <= code <= 0x2069
        for code in map(ord, value)
    ):
        return "unrecognized"
    return value


def _classify(row: Mapping[str, Any], at: float) -> str:
    platform = _raw(row.get("platform"), "name")
    status = _raw(row.get("status"), "name")
    date = row.get("date")
    if date is not None and (type(date) is not int or date < 1):
        raise ValueError("Invalid release time.")
    if platform != WINDOWS:
        if platform is not None and platform.strip().casefold() == WINDOWS.casefold():
            return "conflict"
        if platform is None and (
            status not in (None, "Full Release") or (date is not None and date > at)
        ):
            return "conflict"
        return "other"
    if status == "Full Release":
        if date is None:
            return "undated"
        return "full" if date <= at else "conflict"
    if status is not None:
        return "conflict"
    return "undated" if date is None or date <= at else "conflict"


def _rows(item: Mapping[str, Any], at: float) -> list[Mapping[str, Any]]:
    rows = item.get("release_dates")
    if rows is None:
        rows = []
    if (
        type(at) not in (int, float)
        or at < 0
        or not math.isfinite(at)
        or not isinstance(rows, list)
        or len(rows) > RELEASE_LIMIT
    ):
        raise ValueError("Invalid release evidence scope.")
    return rows


def retention_order(item: Mapping[str, Any], at: float) -> tuple[int, ...]:
    """Prefer a witness for each target outcome before duplicates or other rows."""
    rows = _rows(item, at)
    kinds = [_classify(row, at) for row in rows]
    rank = {"full": 0, "conflict": 1, "undated": 2, "other": 3}

    def key(i: int) -> tuple[bool, bool, int, int]:
        kind = kinds[i]
        return kind == "other", kinds.index(kind) != i, rank[kind], i

    return tuple(sorted(range(len(rows)), key=key))


def assess_igdb(
    item: Mapping[str, Any], at: float, *, retained: int
) -> ReleaseAssessment:
    """Use the entire validated item, before disclosure or display clipping."""
    rows = _rows(item, at)
    kinds = [_classify(row, at) for row in rows]
    kind = _label(_raw(item.get("game_type"), "type"))
    overall = _label(_raw(item.get("game_status"), "status"))
    parent = any(
        item.get(k) is not None
        for k in ("version_parent", "parent_game", "version_title")
    )
    platforms = item.get("platforms") or []
    declared = any(_raw(p, "name") == WINDOWS for p in platforms)
    first = item.get("first_release_date")
    inconsistent = first is not None and (
        first > at
        or any(
            row["date"] // 86400 < first // 86400
            for row, outcome in zip(rows, kinds, strict=True)
            if outcome == "full"
        )
    )
    verdict: Verdict
    if parent or kind not in (None, "Main Game", "Game"):
        verdict = "different-edition"
    elif (
        "conflict" in kinds
        or overall not in (None, "Released")
        or (platforms and not declared)
        or inconsistent
    ):
        verdict = "conflict"
    elif kind == "Main Game" and "full" in kinds:
        verdict = "supported"
    else:
        verdict = "insufficient"
    return ReleaseAssessment(
        verdict=verdict,
        source="igdb" if verdict == "supported" else "none",
        overall=overall,
        kind=kind,
        checked=len(rows),
        retained=retained,
        coverage=_coverage(len(rows), retained),
        windows_full=kinds.count("full"),
        conflicts=kinds.count("conflict"),
    )


def adjudicate(
    assessment: ReleaseAssessment, *, official: bool = False
) -> ReleaseAssessment:
    """Apply only a separately verified, still-authorized official finding.

    This pure decision never issues a permission or fetches a document.
    """
    if (
        official is True
        and assessment.verdict == "insufficient"
        and assessment.kind == "Main Game"
    ):
        return ReleaseAssessment.model_validate(
            dict(assessment.model_dump(), verdict="supported", source="official")
        )
    return assessment
