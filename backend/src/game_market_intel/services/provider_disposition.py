"""Durable historical-risk scheduling for a protected offline Journal.

The trusted host calls tick on startup, a timer and evidence-change signals.
No user session, business permission, paid action or supplier adapter belongs
here. The separate custody adapter authenticates the inputs, including the
reviewer's signature, the original audit and the live disposition mandate.
"""

from __future__ import annotations

import sqlite3
from contextlib import closing
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from functools import partial
from typing import Literal, Protocol

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.strategy_contract import Hash

from .provider_expiry import Approval, Cut, Opening, review_at, rule_pin
from .provider_expiry_journal import FollowUp, Journal, Summary

_ZERO = "0" * 64
_SCHEMA = """
BEGIN IMMEDIATE;
CREATE TABLE dispositions (
    ordinal INTEGER PRIMARY KEY,
    receipt TEXT UNIQUE NOT NULL,
    body TEXT NOT NULL
);
CREATE TABLE interruptions (
    ordinal INTEGER PRIMARY KEY,
    opening TEXT NOT NULL,
    mandate TEXT NOT NULL,
    audit_head TEXT NOT NULL,
    observed TEXT NOT NULL,
    reason TEXT NOT NULL,
    UNIQUE(opening, mandate, audit_head, observed)
);
CREATE TRIGGER keep_disposition BEFORE DELETE ON dispositions
    BEGIN SELECT RAISE(ABORT,'Retain dispositions'); END;
CREATE TRIGGER freeze_disposition BEFORE UPDATE ON dispositions
    BEGIN SELECT RAISE(ABORT,'Immutable disposition'); END;
CREATE TRIGGER keep_failure BEFORE DELETE ON interruptions
    BEGIN SELECT RAISE(ABORT,'Retain failures'); END;
CREATE TRIGGER freeze_failure BEFORE UPDATE ON interruptions
    BEGIN SELECT RAISE(ABORT,'Immutable failure'); END;
COMMIT;
"""


class Mandate(Frozen):
    """One audited app and event class, or one unattributed opening."""

    purpose: Literal["internal-60-90"]
    policy: Hash
    scope: Hash
    accountable: Hash
    reviewer: Hash
    executor: Hash
    review: Hash


class Withdrawal(Frozen):
    purpose: Literal["withdraw-disposition"]
    target: Hash | Literal["all-dispositions"]


class Directive(Frozen):
    """The signatures cover this exact statement, including its predecessor."""

    previous: Hash | None
    at: datetime
    evidence: Hash
    subject: Opening | Mandate | Withdrawal

    @property
    def key(self) -> Hash:
        return digest(["disposition-v1", self.model_dump(mode="json")])


class Observation(Frozen):
    """Technical verification is renewable independently of the mandate."""

    mandate: Hash
    # Independently authenticated revocation watermark, never from the local copy.
    latest_directive: Hash
    technical_until: datetime
    cut: Cut


class Custody(Protocol):
    def now(self) -> datetime: ...

    def certified(self, receipt: Hash) -> Directive:
        """Resolve a verified immutable decision, never an unsigned request."""
        ...

    def independent(self, receipt: Hash, original: Opening) -> Observation:
        """Recheck live authority, audit, controls, risk and technical access."""
        ...


@dataclass
class _Book:
    rows: dict[Hash, Directive] = field(default_factory=dict)
    originals: dict[Hash, Opening] = field(default_factory=dict)
    revoked: set[Hash] = field(default_factory=set)

    @property
    def head(self) -> Hash | None:
        return next(reversed(self.rows), None)

    def add(self, row: Directive) -> None:
        require_utc(row.at)
        prior = self.head
        if (
            row.previous != prior
            or row.evidence == _ZERO
            or any(old.evidence == row.evidence for old in self.rows.values())
            or (prior is not None and self.rows[prior].at > row.at)
        ):
            raise ValueError("Invalid disposition sequence.")
        subject = row.subject
        if isinstance(subject, Opening):
            review_at(subject)
            if subject.recorded > row.at or any(
                o.permit == subject.permit or o.event == subject.event
                for o in self.originals.values()
            ):
                raise ValueError("Original already bound or unavailable.")
            self.originals[subject.key] = subject
        elif isinstance(subject, Mandate):
            actors = {subject.accountable, subject.reviewer, subject.executor}
            refs = {subject.review, subject.policy, subject.scope, row.evidence}
            if len(actors) != 3 or len(refs) != 4 or _ZERO in actors | refs:
                raise PermissionError("Independent review required.")
        elif subject.target == "all-dispositions":
            self.revoked.update(self.rows)
        else:
            old = self.rows.get(subject.target)
            if not old or not isinstance(old.subject, Mandate):
                raise ValueError("Unknown disposition.")
            self.revoked.add(subject.target)
        self.rows[row.key] = row

    def select(self, original: Opening) -> Directive | None:
        # No fallback to an older approval after the latest was withdrawn.
        for row in reversed(self.rows.values()):
            rule = row.subject
            if isinstance(rule, Mandate):
                if rule.scope == rule_pin(original, rule.policy):
                    return row
        return None


def _read(db: sqlite3.Connection) -> _Book:
    book = _Book()
    query = "SELECT receipt,body FROM dispositions ORDER BY ordinal"
    for key, body in db.execute(query):
        row = Directive.model_validate_json(body)
        if row.key != key:
            raise ValueError("Invalid disposition fingerprint.")
        book.add(row)
    return book


class Panel(Frozen):
    """Last audit and scheduler state. No operational authority or capacity."""

    audit: Summary
    disposition: Literal["absent", "withdrawn", "active", "finished"]
    interruption: FollowUp | None
    next_at: datetime | None


class _Superseded(Exception):
    """Another transaction completed or revoked the scanned work."""


class _Unavailable(Exception):
    """A failed independent check, raised before the journal can commit."""


def _authorized(row: Directive, original: Opening, reading: Observation) -> Cut:
    rule = row.subject
    cut = reading.cut
    require_utc(cut.at)
    require_utc(reading.technical_until)
    skew = timedelta(seconds=cut.uncertainty)
    if (
        not isinstance(rule, Mandate)
        or reading.mandate != row.key
        or cut.executor != rule.executor
        or cut.original != original.key
        or cut.at - skew < row.at
        or any((cut.rule, cut.rule_current, cut.proof, cut.approval, cut.current))
    ):
        raise _Unavailable("authority")
    if cut.at + skew >= reading.technical_until:
        raise _Unavailable("technical")
    controls = cut.controls
    if not controls or controls.policy != rule.policy:
        raise _Unavailable("controls")
    # A check-specific projection only. Neither its deadline nor technical
    # renewal alters the signed policy, approval epoch or the original clock.
    projection = Approval(
        proof=rule.scope,
        authority=row.key,
        review=rule.review,
        accountable=rule.accountable,
        reviewer=rule.reviewer,
        executor=rule.executor,
        starts=row.at,
        until=controls.until,
    )
    return cut.model_copy(update={"rule": projection, "rule_current": projection.key})


@dataclass(frozen=True)
class Scheduler:
    journal: Journal
    custody: Custody

    @classmethod
    def install(cls, journal: Journal, custody: Custody) -> Scheduler:
        """Once on the isolated journal. Reopen via the ordinary constructor."""
        with closing(journal._connect("rw")) as db:
            db.executescript(_SCHEMA)
        return cls(journal, custody)

    def _book(self) -> _Book:
        with closing(self.journal._connect("ro")) as db:
            return _read(db)

    def publish(self, receipt: Hash) -> None:
        """Only the trusted signer can introduce a new lifecycle decision."""
        row = self.custody.certified(receipt)
        row = Directive.model_validate_json(row.model_dump_json())
        now = self.custody.now()
        require_utc(now)
        if row.key != receipt or row.at > now:
            raise PermissionError("Unverified or future directive.")
        with closing(self.journal._connect("rw")) as db:
            db.execute("BEGIN IMMEDIATE")
            book = _read(db)
            if receipt in book.rows:
                return
            book.add(row)
            db.execute(
                "INSERT INTO dispositions(receipt,body) VALUES (?,?)",
                (receipt, row.model_dump_json()),
            )
            try:
                db.commit()
            except (sqlite3.Error, TimeoutError, ConnectionError):
                pass
        if self._book().rows.get(receipt) != row:
            raise ValueError("Disposition unconfirmed. Read back before proceeding.")

    def _observe(
        self,
        row: Directive,
        head: Hash,
        reads: list[Observation],
        original: Opening,
    ) -> Cut:
        # Journal.reconcile holds BEGIN IMMEDIATE on this very database
        # throughout both reads and the final append. A queued tick cannot
        # pass a withdrawal that won that lock, even after a stale due scan.
        book = self._book()
        history = self.journal.history(original)
        if (
            row.key in book.revoked
            or book.select(original) != row
            or (history[-1].key if history else _ZERO) != head
        ):
            raise _Superseded
        try:
            start = self.custody.now()
            observation = self.custody.independent(row.key, original)
            finish = self.custody.now()
            require_utc(start)
            require_utc(finish)
            require_utc(observation.cut.at)
            require_utc(observation.technical_until)
            if not start <= observation.cut.at <= finish:
                raise _Unavailable("clock")
            margin = timedelta(seconds=observation.cut.uncertainty)
            if finish + margin >= observation.technical_until:
                raise _Unavailable("technical")
            if observation.latest_directive != book.head:
                raise _Unavailable("authority")
            current = _authorized(row, original, observation)
            controls = current.controls
            if not controls:
                raise _Unavailable("controls")
            require_utc(controls.checked)
            require_utc(controls.until)
            if (
                controls.opening != original.key
                or not original.recorded <= controls.checked <= current.at - margin
                or finish + margin >= controls.until
            ):
                raise _Unavailable("controls")
            if not reads:
                reads.append(observation)
                return current
            # Keep the first, narrower lease only when the same control
            # evidence has independently been revalidated through completion.
            prior = reads[0]
            initial = prior.cut.controls
            bound = finish + timedelta(
                seconds=max(current.uncertainty, prior.cut.uncertainty)
            )
            if bound >= prior.technical_until:
                raise _Unavailable("technical")
            if not initial or bound >= initial.until:
                raise _Unavailable("controls")
            if controls.observation == initial.observation:
                if controls.checked < initial.checked or controls.until < initial.until:
                    raise _Unavailable("controls")
                return _authorized(
                    row,
                    original,
                    observation.model_copy(
                        update={
                            "cut": observation.cut.model_copy(
                                update={"controls": initial}
                            )
                        }
                    ),
                )
            # Distinct controls or a changed risk view must reach the journal
            # as such. A new observation cannot silently stand in for the old.
            return current
        except (TimeoutError, ConnectionError):
            raise _Unavailable("reader") from None
        except (PermissionError, ValueError, OverflowError):
            raise _Unavailable("authority") from None

    def _failure(
        self, row: Directive, original: Opening, head: Hash, reason: str
    ) -> None:
        now = self.custody.now()
        require_utc(now)
        if reason not in ("technical", "authority", "controls", "clock", "reader"):
            reason = "reader"
        with closing(self.journal._connect("rw")) as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute(
                "INSERT INTO interruptions "
                "(opening,mandate,audit_head,observed,reason) VALUES (?,?,?,?,?) "
                "ON CONFLICT(opening,mandate,audit_head,observed) DO NOTHING",
                (original.key, row.key, head, now.isoformat(), reason),
            )
            db.commit()

    def _panel(
        self, book: _Book, original: Opening, now: datetime
    ) -> tuple[Panel, Hash]:
        row = book.select(original)
        history = self.journal.history(original)
        audit = self.journal.summary(original, now)
        head = history[-1].key if history else _ZERO
        if not row or row.key in book.revoked:
            return Panel(
                audit=audit,
                disposition=("absent" if not row else "withdrawn"),
                interruption=None,
                next_at=None,
            ), head
        with closing(self.journal._connect("ro")) as db:
            error = db.execute(
                "SELECT observed,reason FROM interruptions WHERE "
                "opening=? AND mandate=? AND audit_head=? "
                "ORDER BY ordinal DESC LIMIT 1",
                (original.key, row.key, head),
            ).fetchone()
        deadline = audit.next_at if audit.reserved else None
        retry = None
        if error:
            observed, why = error
            when = datetime.fromisoformat(observed)
            require_utc(when)
            routes = {
                "reader": ("operator", "restore-independent-reader"),
                "technical": ("operator", "renew-technical-access"),
                "authority": ("risk-owner", "verify-disposition-scope"),
                "controls": ("operator", "recheck-control-policy"),
                "clock": ("operator", "verify-independent-clock"),
            }
            owner, action = routes[why]
            deadline = when + timedelta(minutes=5)
            retry = FollowUp(
                reason=why, scope="event", owner=owner, path=action, at=deadline
            )
        return Panel(
            audit=audit,
            disposition="active" if audit.reserved or retry else "finished",
            interruption=retry,
            next_at=deadline,
        ), head

    def dashboard(self) -> tuple[Panel, ...]:
        """Map to the existing protected read-only management surface."""
        book = self._book()
        now = self.custody.now()
        panels = tuple(self._panel(book, o, now)[0] for o in book.originals.values())
        if book.head != self._book().head:
            raise ValueError("Disposition changed during readback.")
        return panels

    def tick(self, changes: frozenset[Hash] = frozenset()) -> tuple[Panel, ...]:
        """Run due work once. An uncertain journal write is never replayed here."""
        book = self._book()
        for original in book.originals.values():
            now = self.custody.now()
            panel, head = self._panel(book, original, now)
            # An internal retirement is not supplier evidence. A specific
            # subsequent conflict may require a new independent assessment.
            # A supplier fact is handled only by the separate evidence path.
            if panel.disposition in ("absent", "withdrawn") or (
                panel.audit.supplier != "unverified"
            ):
                continue
            if original.key not in changes and (
                panel.next_at is None or now < panel.next_at
            ):
                continue
            row = book.select(original)
            if row is None:
                continue
            try:
                reader = partial(self._observe, row, head, [])
                if panel.interruption:
                    self.journal.reconcile(original, reader, recovery=True)
                else:
                    self.journal.reconcile(original, reader)
            except _Superseded:
                continue
            except _Unavailable as exc:
                self._failure(row, original, head, str(exc))
        return self.dashboard()
