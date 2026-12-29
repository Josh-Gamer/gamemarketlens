"""Compare preregistered duties only after an isolated sealed panel replay."""

from __future__ import annotations

from dataclasses import InitVar, asdict, dataclass, field
from datetime import datetime
from uuid import UUID, uuid5

from ..model_recovery import canonical_sha256 as digest
from ..report_language import ReportLanguage
from ..strategy_contract import Hash
from .editions import LOCALE
from .experiment_freeze import Freeze
from .experiment_panel_risk import ORDERED_FEES, OrderedHistory
from .experiment_rounds import (
    CitedPanel,
    FirstCell,
    Progress,
    Receipt,
    Request,
    require_dispatch,
)
from .experiment_scoring import Audit, Comparison, Pair


@dataclass(frozen=True, repr=False)
class _Registration:
    panel: CitedPanel
    history: tuple[Receipt, ...]
    expected: Hash
    at: datetime
    allocation: Hash
    contexts: tuple[Hash, ...]
    verified: Progress
    inherited: FirstCell

    def replay(self) -> tuple[Progress, tuple[Request, ...]]:
        panel = self.panel
        if type(panel) is not CitedPanel or panel.synthetic is not True:
            raise ValueError("Synthetic cited panel required.")
        require_dispatch(panel, synthetic=True)
        if panel.key != self.expected or panel.allocation() != self.allocation:
            raise ValueError("Different registered panel or allocation.")
        if panel.inherited != self.inherited or panel.inherited is None:
            raise ValueError("Different historical cell.")
        if (
            len(self.contexts) != 33
            or len(set(self.contexts)) != 33
            or not self.inherited.identities.isdisjoint(self.contexts)
            or any(
                not isinstance(c, str)
                or len(c) != 64
                or c == "0" * 64
                or set(c) - set("0123456789abcdef")
                for c in self.contexts
            )
        ):
            raise ValueError("Invalid or repeated review context.")
        progress, requests = panel.inspect(
            self.history, expected=self.expected, at=self.at
        )
        if progress.next_vote is not None or len(progress.results) != 12:
            raise ValueError("Incomplete panel.")
        if progress != self.verified or progress.results[0] != self.inherited.result:
            raise ValueError("Different sealed assessment.")
        return progress, requests


def _assignments(
    source: _Registration, progress: Progress, requests: tuple[Request, ...]
) -> tuple[Pair, ...]:
    """Check duties in native order, including relationship-only adjudication."""
    first: list[Pair] = []
    calls = iter(zip(requests, source.history, strict=True))
    for index, unit in enumerate(progress.results):
        pair = unit.pair
        if pair is None or unit.relations is None:
            raise ValueError("Missing independent assessments.")
        if (index == 0) != (unit.inherited_plan is not None):
            raise ValueError("Different inheritance scope.")
        actors = source.panel.roster(unit.stage, unit.sample, unit.language)
        votes: tuple[Audit, ...] = (pair.first, pair.second)
        if pair.ruling is not None:
            votes += (pair.ruling.adjudicator,)
        for role, vote in enumerate(votes):
            if (
                vote.assignment.display.reviewer != actors[role]
                or vote.ballot.kind != "model"
            ):
                raise ValueError("Different reviewer or qualification.")
        if unit.stage == "first_visible":
            first.append(pair)
        third = pair.ruling is not None or unit.relationship_dispute
        if index == 0:
            if not third or any(
                v.ballot.independence not in source.inherited.identities for v in votes
            ):
                raise ValueError("Incomplete historical adjudication.")
            continue
        for role in range(2 + int(third)):
            call = next(calls, None)
            if call is None:
                raise ValueError("Missing registered review.")
            ask, receipt = call
            if (
                ask.packet.assignment.display.reviewer != actors[role]
                or receipt.context != source.contexts[3 * (index - 1) + role]
            ):
                raise ValueError("Unexpected review assignment or context.")
    if next(calls, None) is not None or len(first) != 6:
        raise ValueError("Unexpected review schedule.")
    return tuple(first)


def _projection(cell: FirstCell) -> tuple[Freeze, list[object]]:
    unit = cell.result
    original, pair = unit.inherited_plan, unit.pair
    if original is None or pair is None or unit.relations is None:
        raise ValueError("Missing original plan or relationship findings.")

    def vote_key(vote: Audit) -> tuple[Hash, str, Hash]:
        view = vote.assignment
        return view.display.key, view.candidate, vote.ballot.key

    # A cell root binds the three references. Bind the projected result
    # too, even when a relationship-only third vote has no casting grade.
    ruling = pair.ruling
    return original, [
        cell.root,
        sorted(cell.identities),
        original.key,
        str(unit.sample),
        unit.language,
        unit.stage,
        vote_key(pair.first),
        vote_key(pair.second),
        [ruling.votes, vote_key(ruling.adjudicator), ruling.reason] if ruling else None,
        pair.review_pending,
        pair.relationship_reverse,
        unit.relationship_dispute,
        [asdict(count) for count in unit.relations],
    ]


def historical_pin(
    cell: FirstCell, paid: tuple[UUID, ...], *, ordered: OrderedHistory | None = None
) -> Hash:
    """Register the verify_cell result with its original five payments.

    Supply the same OrderedHistory at registration. Rebuild against the
    independent pin on readback without retaining that source or its ballots.
    """
    if (
        type(cell) is not FirstCell
        or type(paid) is not tuple
        or len(paid) != 8
        or any(type(op) is not UUID or not op.int for op in paid)
        or len(set(paid)) != 8
    ):
        raise ValueError("Invalid historical cell or payment sequence.")
    original, projection = _projection(cell)
    operations = paid[2:7]
    if ordered is not None and (
        type(ordered) is not OrderedHistory
        or ordered.study != original.rules.study
        or tuple(row.operation for row in ordered.entries) != operations
        or tuple(row.paid for row in ordered.entries) != ORDERED_FEES
        or any(
            row.operation != uuid5(ordered.ticket, f"blind-v1/{i}")
            or (row.review_seal is not None) != (i <= 3)
            for i, row in enumerate(ordered.entries, 1)
        )
        or tuple(ordered.reference(cell.binding, i) for i in (1, 2, 3))
        != cell.references
    ):
        raise ValueError("Different original review history.")
    fees = tuple(zip(map(str, operations), ORDERED_FEES, strict=True))
    return digest(["synthetic-historical-cell-v1", projection, fees])


@dataclass(frozen=True, slots=True, repr=False)
class VerifiedRoster:
    """Keep original votes and plans. No access, dispatch or settlement grant."""

    source: InitVar[_Registration]
    _plans: tuple[Freeze, ...] = field(init=False)
    _original: Freeze = field(init=False)
    _first: tuple[Pair, ...] = field(init=False)
    commitment: Hash = field(init=False)

    def __post_init__(self, source: _Registration) -> None:
        if type(source) is not _Registration:
            raise ValueError("Unknown roster source.")
        progress, requests = source.replay()
        first = _assignments(source, progress, requests)
        original, projection = _projection(source.inherited)
        commitment = digest(
            [
                "synthetic-review-roster-v1",
                source.expected,
                source.allocation,
                source.contexts,
                projection,
                progress.root,
            ]
        )
        object.__setattr__(self, "_plans", tuple(c.plan for c in source.panel.cases))
        object.__setattr__(self, "_original", original)
        object.__setattr__(self, "_first", first)
        object.__setattr__(self, "commitment", commitment)

    def check(self, comparison: Comparison) -> int:
        """Match all three intact first deliveries, including order and contexts."""
        if comparison.plan not in self._plans:
            raise ValueError("Different review plan.")
        game = self._plans.index(comparison.plan)
        if comparison.pairs != self._first[3 * game : 3 * (game + 1)]:
            raise ValueError("Different first-delivery votes.")
        return game

    def origin(self, game: int, lang: ReportLanguage) -> Freeze:
        if type(game) is not int or game not in (0, 1) or lang not in LOCALE:
            raise ValueError("Unknown first-delivery unit.")
        if game == 0 and lang == "en":
            return self._original
        return self._plans[game]


def verify_roster(
    panel: CitedPanel,
    history: tuple[Receipt, ...],
    *,
    expected: Hash,
    at: datetime,
    allocation: Hash,
    contexts: tuple[Hash, ...],
    verified: Progress,
    inherited: FirstCell,
) -> VerifiedRoster:
    """Use the independently verified original cell and 33 reserved contexts.

    The caller supplies the service's verify_cell result and the registered
    context sequence, including slots where no adjudication was necessary.
    """
    return VerifiedRoster(
        _Registration(
            panel, history, expected, at, allocation, contexts, verified, inherited
        )
    )
