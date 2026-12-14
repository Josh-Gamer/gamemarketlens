"""Reviewed candidate metadata, independent of collection and model access.

Only the trusted reader may supply current method, directory and review pins.
No URL fetch, implicit fallback, credential access or reference rights here.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal
from unicodedata import category, normalize

from pydantic import Field, StrictBool

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.strategy_contract import Hash

from .experiment_capabilities import Plan

type Origin = Literal["project", "offline", "approved-index", "store-related"]
type App = Annotated[int, Field(strict=True, gt=0, le=4294967295)]
_EMPTY = "0" * 64


def rank[T: (str, int)](scores: dict[T, int]) -> tuple[tuple[T, int, bool], ...]:
    """Rank positive overlaps once. Ties use the stable ID, never arrival order."""
    order = sorted(scores, key=lambda k: (-scores[k], k))
    if not order or not scores[order[0]]:
        raise ValueError("No comparable evidence.")
    return tuple((k, scores[k], i < 3 and scores[k] > 0) for i, k in enumerate(order))


class Rules(Frozen):
    """Freeze the method and target before accepting any nominations."""

    version: Literal["comparison-index-v1"]
    plan: Hash
    origin: Origin
    method: Hash
    permission: Hash
    criteria: Hash
    cutoff: datetime
    target_features: tuple[Hash, ...] = Field(min_length=1, max_length=12)
    opens: datetime
    until: datetime

    @property
    def key(self) -> Hash:
        return digest(self.model_dump(mode="json"))


class Entry(Frozen):
    steam: App
    name: str = Field(strict=True, min_length=1, max_length=160, repr=False)
    provenance: Hash


class Directory(Frozen):
    rules: Hash
    captured: datetime
    entries: tuple[Entry, ...] = Field(min_length=1, max_length=10, repr=False)

    @property
    def key(self) -> Hash:
        return digest(self.model_dump(mode="json"))

    def check(
        self,
        plan: Plan,
        rules: Rules,
        *,
        approved: Hash,
        current: Hash,
        at: datetime,
    ) -> None:
        """Admit a complete index only. Never infer eligibility from a listing."""
        plan.check(rules.plan)
        for stamp in (rules.opens, rules.cutoff, self.captured, at, rules.until):
            require_utc(stamp)
        if (
            plan.version != "steam-originals-v1"
            or Rules.model_validate_json(rules.model_dump_json()) != rules
            or Directory.model_validate_json(self.model_dump_json()) != self
            or approved != rules.key
            or current != approved
            or self.rules != approved
            or not rules.opens <= self.captured <= at < rules.until
            or _EMPTY in (rules.method, rules.permission, rules.criteria)
            or len(set(rules.target_features)) != len(rules.target_features)
            or _EMPTY in rules.target_features
        ):
            raise PermissionError("Unreviewed method, changed target or expired grant.")
        ids = {plan.target.steam}
        names = {normalize("NFKC", plan.target.title).casefold()}
        for row in self.entries:
            name = normalize("NFKC", row.name).casefold()
            if (
                row.steam in ids
                or name in names
                or not name.strip()
                or name != name.strip()
                or any(category(c).startswith("C") for c in name)
                or row.provenance == _EMPTY
            ):
                raise ValueError("Duplicate, conflicting or unattributed candidate.")
            names.add(name)
            ids.add(row.steam)


class Assessment(Frozen):
    """New verified evidence belongs to the review, never to the listing."""

    steam: App
    evidence: Hash
    permitted: StrictBool
    windows_main: StrictBool
    conflict: StrictBool
    features: tuple[Hash, ...] = Field(max_length=12)
    as_of: datetime
    expires: datetime


class Screening(Frozen):
    directory: Hash
    cutoff: datetime
    reviewed: datetime
    assessments: tuple[Assessment, ...] = Field(min_length=1, max_length=10)

    @property
    def key(self) -> Hash:
        return digest(self.model_dump(mode="json"))


class Decision(Frozen):
    steam: App
    overlap: int | None
    reason: Literal["permission", "identity", "timing", "unrelated", "limit", "keep"]


def screen(
    plan: Plan,
    rules: Rules,
    directory: Directory,
    review: Screening,
    *,
    approved: Hash,
    current: Hash,
    reviewed: Hash,
    at: datetime,
) -> tuple[Decision, ...]:
    """Independent, complete scoring before opening any comparison original."""
    directory.check(plan, rules, approved=approved, current=current, at=at)
    require_utc(review.cutoff)
    require_utc(review.reviewed)
    if (
        Screening.model_validate_json(review.model_dump_json()) != review
        or review.key != reviewed
        or review.directory != directory.key
        or not directory.captured <= review.reviewed <= at
        or not rules.cutoff == review.cutoff <= review.reviewed
        or len(review.assessments) != len(directory.entries)
        or {e.steam for e in directory.entries} != {a.steam for a in review.assessments}
        or len({a.evidence for a in review.assessments}) != len(directory.entries)
    ):
        raise ValueError("Incomplete or substituted candidate review.")
    scores: dict[int, int] = {}
    excluded: list[Decision] = []
    for a in review.assessments:
        require_utc(a.as_of)
        require_utc(a.expires)
        if _EMPTY in (a.evidence, *a.features) or len(set(a.features)) != len(
            a.features
        ):
            raise ValueError("Unbound or duplicated evidence.")
        if a.permitted and review.reviewed < a.expires <= at:
            raise PermissionError("Review expired. No automatic substitution.")
        if not a.permitted or a.expires <= review.reviewed:
            excluded.append(Decision(steam=a.steam, overlap=None, reason="permission"))
        elif a.conflict or not a.windows_main:
            excluded.append(Decision(steam=a.steam, overlap=None, reason="identity"))
        elif a.as_of != review.cutoff:
            excluded.append(Decision(steam=a.steam, overlap=None, reason="timing"))
        else:
            scores[a.steam] = len(set(rules.target_features).intersection(a.features))
    ranked = tuple(
        Decision(
            steam=k,
            overlap=v,
            reason="keep" if selected else "limit" if v else "unrelated",
        )
        for k, v, selected in rank(scores)
    )
    return (*ranked, *sorted(excluded, key=lambda item: item.steam))
