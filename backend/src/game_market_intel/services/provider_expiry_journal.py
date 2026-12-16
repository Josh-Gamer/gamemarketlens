"""Isolated local expiry audit. No production database or provider adapter.

Use a dedicated, protected local directory and a trusted independent reader.
The unique release and its audit are one append. Reopening never creates an
empty replacement. A released row is a historical finding, not a reusable
credit, live capacity estimate, supplier receipt or authorization to dispatch.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.strategy_contract import Hash

from .provider_expiry import Assessment, Cut, Opening, evaluate, review_at

_SCHEMA = """
CREATE TABLE audit (
    permit TEXT NOT NULL,
    ordinal INTEGER NOT NULL,
    previous TEXT,
    fingerprint TEXT UNIQUE NOT NULL,
    released INTEGER NOT NULL CHECK (released IN (0,1)),
    entry TEXT NOT NULL,
    PRIMARY KEY (permit,ordinal)
);
CREATE UNIQUE INDEX one_release ON audit(permit) WHERE released=1;
CREATE TRIGGER immutable BEFORE UPDATE ON audit
    BEGIN SELECT RAISE(ABORT,'Immutable audit'); END;
CREATE TRIGGER retained BEFORE DELETE ON audit
    BEGIN SELECT RAISE(ABORT,'Immutable audit'); END;
"""


class FollowUp(Frozen):
    """Sanitized recovery routing, with an upper bound on local recheck delay."""

    reason: str
    scope: str
    owner: str
    path: str
    at: datetime


def _follow_up(original: Opening, cut: Cut, result: Assessment) -> FollowUp | None:
    why = result.blocked_by
    if not why:
        return None
    routes = {
        "controls": ("operator", "restore-and-reverify-controls"),
        "authority": ("risk-owner", "verify-rule-approval-or-revocation"),
        "conflict": ("reviewer", "resolve-contradictory-evidence"),
        "major-risk": ("risk-owner", "isolate-and-review-new-exposure"),
        "reassessment": ("reviewer", "obtain-fresh-disposition"),
    }
    owner, path = routes[why]
    target = review_at(original) + timedelta(days=30, seconds=cut.uncertainty)
    retry = cut.at + timedelta(days=1)
    return FollowUp(
        reason=why,
        scope="shared-application" if why == "major-risk" else "event",
        owner=owner,
        path=path,
        at=min(target, retry) if target > cut.at else retry,
    )


class Entry(Frozen):
    original: Opening
    cut: Cut
    before: Assessment
    result: Assessment
    reserve_delta: int
    follow_up: FollowUp | None
    previous: Hash | None
    released_once: int
    proposal: Cut
    review_after: datetime | None

    @property
    def key(self) -> Hash:
        return digest(self.model_dump(mode="json"))


def _entry(
    history: tuple[Entry, ...],
    original: Opening,
    cut: Cut,
    proposal: Cut,
) -> Entry:
    prior = history[-1] if history else None
    proposed = evaluate(original, proposal)
    result = evaluate(original, cut)
    if cut.at < proposal.at or prior and proposal.at < prior.cut.at:
        raise ValueError("Clock regressed.")
    changed = proposal.model_copy(update={"at": cut.at}) != cut
    # An internal age threshold cannot extend a separate proof mandate.
    # Keep only controls supported on both sides of the time boundary.
    if not changed and proposed != result and not result.extra_hold:
        if proposed.supplier_resolved or result.supplier_resolved:
            result = Assessment(
                status="review-required", restrictions=result.restrictions
            )
        elif proposed.released < result.released or proposed.extra_hold:
            result = proposed
    barrier = prior.review_after if prior else None
    if (
        changed
        or cut.conflicts
        or (cut.major and not result.supplier_resolved)
        or (
            prior
            and (
                prior.result.released > result.released
                or not prior.result.extra_hold
                and result.extra_hold
            )
        )
    ):
        # Losing authority or discovering a conflict invalidates old reviews.
        horizon = cut.at + timedelta(seconds=cut.uncertainty)
        barrier = max(horizon, barrier) if barrier else horizon
    approval = cut.approval if result.supplier_resolved else cut.rule
    if not result.extra_hold and (
        changed or barrier and (not approval or approval.starts <= barrier)
    ):
        result = Assessment(
            status="review-required",
            blocked_by="reassessment",
            restrictions=result.restrictions,
        )
    before = prior.result if prior else Assessment(status="scheduled")
    return Entry(
        original=original,
        cut=cut,
        before=before,
        result=result,
        reserve_delta=before.released - result.released,
        follow_up=_follow_up(original, cut, result),
        previous=prior.key if prior else None,
        released_once=int(
            result.released and not any(e.released_once for e in history)
        ),
        proposal=proposal,
        review_after=barrier,
    )


def _history(db: sqlite3.Connection, original: Opening) -> tuple[Entry, ...]:
    rows = db.execute(
        "SELECT ordinal,previous,fingerprint,released,entry FROM audit "
        "WHERE permit=? ORDER BY ordinal",
        (original.permit,),
    )
    chain: list[Entry] = []
    for number, previous, fingerprint, released, entry in rows:
        item = Entry.model_validate_json(entry)
        if (
            number != len(chain) + 1
            or previous != (chain[-1].key if chain else None)
            or item.original != original
            or fingerprint != item.key
            or item != _entry(tuple(chain), original, item.cut, item.proposal)
            or item.released_once != released
        ):
            raise ValueError("Inconsistent historical risk journal.")
        chain.append(item)
    return tuple(chain)


def _next(entry: Entry) -> datetime | None:
    cut = entry.cut
    result = entry.result
    if (
        entry.proposal.at < cut.at
        and entry.proposal.model_copy(update={"at": cut.at}) == cut
        and result != evaluate(entry.original, cut)
        and result.blocked_by != "reassessment"
    ):
        return cut.at
    skew = timedelta(seconds=cut.uncertainty)
    first = review_at(entry.original) + skew
    deadlines: list[datetime] = []
    if not result.released:
        deadlines.extend((first, first + timedelta(days=30)))
    if result.next_at:
        deadlines.append(result.next_at)
    if entry.follow_up:
        deadlines.append(entry.follow_up.at)
    if not result.extra_hold:
        auth = cut.approval if result.supplier_resolved else cut.rule
        if auth:
            deadlines.append(auth.until - skew)
        if not result.supplier_resolved and cut.controls:
            deadlines.append(cut.controls.until - skew)
    return min((t for t in deadlines if t > cut.at), default=None)


class Summary(Frozen):
    """Read-only as-of values. No identifiers or capacity/permission grants."""

    kind: str
    original_state: str
    basis: str
    time_source: str
    confidence: str
    origin_at: datetime
    review_at: datetime
    retire_at: datetime
    checked_at: datetime | None
    check_due: bool
    supplier: str
    internal: str
    extra_hold: bool
    reserved: int
    independent_holds: int | None
    follow_up: FollowUp | None
    next_at: datetime | None


def _commit(db: sqlite3.Connection) -> None:
    db.commit()


@dataclass(frozen=True)
class Journal:
    path: Path

    @classmethod
    def create(cls, path: Path) -> Journal:
        journal = cls(path)
        if not path.is_absolute() or path.suffix != ".sqlite3":
            raise ValueError("A dedicated local journal is required.")
        path.touch(mode=0o600, exist_ok=False)
        with closing(journal._connect("rw")) as db:
            db.executescript(_SCHEMA)
        return journal

    def _connect(self, mode: str) -> sqlite3.Connection:
        if not self.path.is_file() or self.path.is_symlink():
            raise ValueError("Missing or replaced journal.")
        db = sqlite3.connect(
            self.path.as_uri() + "?mode=" + mode, uri=True, isolation_level=None
        )
        db.execute("PRAGMA trusted_schema=OFF")
        return db

    def history(self, original: Opening) -> tuple[Entry, ...]:
        with closing(self._connect("ro")) as db:
            return _history(db, original)

    def due(self, original: Opening, now: datetime) -> bool:
        """Rebuild scheduled work from the journal after restart.

        Evidence, authority or clock changes trigger reconcile independently
        even before the reminder. Never poll an unchanged missing finding.
        """
        require_utc(now)
        history = self.history(original)
        deadline = _next(history[-1]) if history else review_at(original)
        return deadline is not None and now >= deadline

    def summary(self, original: Opening, now: datetime) -> Summary:
        """No renewal, network activity or operational release on read."""
        require_utc(now)
        first = review_at(original)
        history = self.history(original)
        last = history[-1] if history else None
        if last and last.cut.at > now:
            raise ValueError("Clock regressed.")
        deadline = _next(last) if last else first
        due = deadline is not None and now >= deadline
        result = last.result if last else Assessment(status="scheduled")
        issuance = original.kind in ("study", "issue-gap")
        timing = original.timing
        return Summary(
            kind=original.kind,
            original_state="issuance-unknown" if issuance else "cleanup-unconfirmed",
            basis=timing.basis,
            time_source=(
                "independent-bound"
                if timing.basis == "latest-issue"
                else "original-anomaly-audit"
            ),
            confidence=timing.confidence,
            origin_at=timing.at,
            review_at=first,
            retire_at=first + timedelta(days=30),
            checked_at=last.cut.at if last else None,
            check_due=due,
            supplier=result.status if result.supplier_resolved else "unverified",
            internal=result.internal,
            extra_hold=result.extra_hold,
            reserved=1 - result.released,
            independent_holds=len(result.restrictions) if last else None,
            follow_up=last.follow_up if last else None,
            next_at=deadline,
        )

    def reconcile(
        self,
        original: Opening,
        independent: Callable[[Opening], Cut],
        *,
        recovery: bool = False,
    ) -> Entry:
        """One timer or evidence-change tick. Never retry an uncertain commit.

        The two independent reads must agree inside the serialized decision.
        Never publish a proposed release. A lost second read aborts the
        transaction, leaving the prior audit and any due work intact.
        After commit reopen the durable journal for independent verification.
        """
        with closing(self._connect("rw")) as db:
            db.execute("BEGIN IMMEDIATE")
            before = _history(db, original)
            prior = before[-1] if before else None
            proposal = independent(original)
            cut = independent(original)
            item = _entry(before, original, cut, proposal)
            # A recovery acknowledgment supersedes a pending interruption even
            # if the same controls are still valid. It cannot release twice.
            if (
                not recovery
                and prior
                and prior.cut.model_copy(update={"at": cut.at}) == cut
            ):
                deadline = _next(prior)
                if (
                    prior.result == item.result
                    and prior.review_after == item.review_after
                    and (deadline is None or cut.at < deadline)
                ):
                    return prior
            db.execute(
                "INSERT INTO audit VALUES (?,?,?,?,?,?)",
                (
                    original.permit,
                    len(before) + 1,
                    item.previous,
                    item.key,
                    item.released_once,
                    item.model_dump_json(),
                ),
            )
            try:
                _commit(db)
            except (ConnectionError, TimeoutError, sqlite3.Error):
                # Closing rolls back any uncommitted append before readback.
                pass
        if self.history(original) != (*before, item):
            raise ValueError("Unconfirmed review. Preserve the original occupancy.")
        return item
