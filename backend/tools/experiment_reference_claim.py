"""One production prefix decision, independent readback and no write replay.

The reviewed local host supplies short-lived role-bound transactions and a
separate custodian. The decision never comes from the application or a user
form. A receipt records historical linkage only. It cannot authorize work.
"""

from __future__ import annotations

import os
from collections.abc import Callable
from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Literal

from psycopg.pq import TransactionStatus
from sqlalchemy import Connection

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.services.experiment_prefix_decision import Decision, confirm
from tools import experiment_draft_review as drafts
from tools import experiment_source_review as sources
from tools.database_diagnostics import Role, Trace, WriteFence, WriteState
from tools.database_plan import checksum
from tools.experiment_reference_operator import Evidence, endorse, inspect_receipt
from tools.experiment_transfer import Transfer


@dataclass(frozen=True, repr=False)
class Observation:
    """Re-evaluated by the independent custody process, including current rights."""

    decision: Decision
    observed: datetime
    until: datetime
    source_approval: Hash | None = None
    transfer: Transfer | None = None
    sealed_inventory: Hash | None = None

    def check(self, evidence: Evidence, at: datetime) -> None:
        require_utc(self.observed)
        expected = evidence.transfer
        if self.transfer != expected or self.sealed_inventory != (
            expected.sealed_inventory if expected else None
        ):
            raise PermissionError("Unreviewed transfer or predecessor.")
        if self.observed > at:
            raise PermissionError("Premature review.")
        confirm(
            evidence.expected,
            self.decision,
            approved=evidence.approval,
            observed=at,
            audit_until=self.until,
        )


@dataclass(frozen=True, repr=False)
class Receipt:
    approval: Hash
    result: Literal["existing", "committed", "reconciled"]
    verified: datetime
    diagnostic: str | None


class Unconfirmed(Exception):
    """Read-only reconciliation required. This is never permission to retry."""


def _identity(c: Connection, *, reader: bool, actor: Hash) -> tuple[int, datetime]:
    # The local channel has already verified project, database, role and TLS.
    # Check physical independence too, including after an uncertain commit.
    pid, at, same, principal, ro, level, primary, utc = c.exec_driver_sql(
        """SELECT pg_backend_pid(),clock_timestamp(),session_user=current_user,
           encode(sha256(convert_to(session_user::text,'UTF8')),'hex'),
           current_setting('transaction_read_only'),current_setting('transaction_isolation'),
           NOT pg_is_in_recovery(),current_setting('TimeZone')='UTC'"""
    ).one()
    require_utc(at)
    # SQLAlchemy may autobegin even when the driver commits each statement.
    raw = c.connection.driver_connection
    if (
        not c.in_transaction()
        or c.in_nested_transaction()
        or raw is None
        or raw.autocommit is not False
        or raw.info.transaction_status is not TransactionStatus.INTRANS
        or same is not True
        or primary is not True
        or utc is not True
        or not pid
        or (principal == actor) == reader
        or (ro, level)
        != (("on", "repeatable read") if reader else ("off", "read committed"))
    ):
        raise PermissionError("Unverified reference session.")
    return pid, at


def _matches(path: Path, key: str) -> bool:
    try:
        return (
            not path.is_symlink()
            and path.is_file()
            and path.stat().st_size == 64
            and path.read_bytes() == key.encode("ascii")
        )
    except OSError:
        return False


@dataclass(frozen=True, repr=False)
class Claim:
    packet: Registration
    evidence: Evidence
    actor: Hash
    journal: Path
    source: sources.Review | drafts.Endorsement | None = None

    def _key(self) -> str:
        pin = self.evidence.expected
        if self.source is not None:
            return digest(
                [
                    "claim-source-v1",
                    str(pin.owner),
                    str(self.source.ticket.ticket),
                    "inventory"
                    if isinstance(self.source, drafts.Endorsement)
                    else self.source.phase,
                ]
            )
        link = self.evidence.transfer
        if link is not None:
            initial = digest(["transfer-once-v1", str(pin.owner), str(link.previous)])
            if link.recheck_of is None:
                return initial
            link.check(pin)
            previous = self.journal / (initial + ".attempt")
            if not link.prior_approval or not _matches(previous, link.prior_approval):
                raise Unconfirmed("Missing original transfer receipt.")
            second = digest(["recheck-once-v1", initial, str(link.recheck_of)])
            if link.resume_of is None:
                return second
            reviewed = self.journal / (second + ".attempt")
            if not link.recheck_approval or not _matches(
                reviewed, link.recheck_approval
            ):
                raise Unconfirmed("Missing interrupted recheck receipt.")
            third = digest(["resume-once-v1", second, str(link.resume_of)])
            if link.revisit_of is None:
                return third
            interrupted = self.journal / (third + ".attempt")
            if not link.resume_approval or not _matches(
                interrupted, link.resume_approval
            ):
                raise Unconfirmed("Missing interrupted resume receipt.")
            fourth = digest(["revisit-once-v1", third, str(link.revisit_of)])
            if link.rebound_of is None:
                return fourth
            signed = self.journal / (fourth + ".attempt")
            if not link.signed_approval or not _matches(signed, link.signed_approval):
                raise Unconfirmed("Missing signed predecessor receipt.")
            fifth = digest(["inherit-once-v1", fourth, str(link.rebound_of)])
            if link.review_of is None:
                return fifth
            reviewed = self.journal / (fifth + ".attempt")
            if not link.rebound_approval or not _matches(
                reviewed, link.rebound_approval
            ):
                raise Unconfirmed("Missing closed review predecessor receipt.")
            sixth = digest(["review-once-v1", fifth, str(link.review_of)])
            if link.recovery_of is None:
                return sixth
            failed = self.journal / (sixth + ".attempt")
            if not link.review_approval or not _matches(failed, link.review_approval):
                raise Unconfirmed("Missing paid replacement receipt.")
            seventh = digest(["verified-once-v1", sixth, str(link.recovery_of)])
            if link.scoped_of is None:
                return seventh
            predecessor = self.journal / (seventh + ".attempt")
            if not link.recovery_approval or not _matches(
                predecessor, link.recovery_approval
            ):
                raise Unconfirmed("Missing paid recheck predecessor receipt.")
            eighth = digest(["scoped-once-v1", seventh, str(link.scoped_of)])
            if link.sealed_of is None:
                return eighth
            completed = self.journal / (eighth + ".attempt")
            if not link.scoped_approval or not _matches(
                completed, link.scoped_approval
            ):
                raise Unconfirmed("Missing closed scoped decision receipt.")
            ninth = digest(["sealed-pair-once-v1", eighth, str(link.sealed_of)])
            if link.lookup_retry is None:
                return ninth
            attempted = self.journal / (ninth + ".attempt")
            if not link.sealed_approval or not _matches(
                attempted, link.sealed_approval
            ):
                raise Unconfirmed("Missing interrupted pair receipt.")
            # Each approved reason gets one slot per chain across builds.
            tenth = digest(["lookup-retry-once-v1", ninth])
            if link.lookup_retry.observer is None:
                return tenth
            closed = self.journal / (tenth + ".attempt")
            if not link.lookup_approval or not _matches(closed, link.lookup_approval):
                raise Unconfirmed("Missing closed lookup successor receipt.")
            eleventh = digest(["observer-retry-once-v1", tenth])
            if link.lookup_retry.comparison is None:
                return eleventh
            paid = self.journal / (eleventh + ".attempt")
            if not link.observer_approval or not _matches(paid, link.observer_approval):
                raise Unconfirmed("Missing closed observer successor receipt.")
            return digest(["comparison-retry-once-v1", eleventh])
        return digest(["claim-original-v1", str(pin.owner), str(pin.origin)])

    async def settle(
        self,
        *,
        owner: Callable[[], AbstractContextManager[Connection]],
        operator: Callable[[], AbstractContextManager[Connection]],
        review: Callable[[], Observation],
        current: Callable[[], None],
        trace: Trace,
    ) -> Receipt:
        """Read first, consume before SQL, close the writer, then read independently.

        Owner always rolls back. Operator never commits on context exit. A
        consumed slot without an exact committed record is deliberately held.
        """
        evidence = self.evidence
        evidence.check(self.packet)
        evidence.fields()
        if (
            trace.role is not Role.OPERATOR
            or not self.journal.is_dir()
            or not checksum(self.actor)
        ):
            raise PermissionError("No protected journal or operator authority.")
        source = self.source
        key = evidence.approval
        if source is not None:
            if source.authority != evidence:
                raise PermissionError("Unrelated source inspection.")
            key = source.key
            if isinstance(source, drafts.Endorsement):
                source.parameters(self.packet, key)
            else:
                source.parameters(self.packet)
        pids: set[int] = set()

        def session(c: Connection, reader: bool) -> datetime:
            pid, at = _identity(c, reader=reader, actor=self.actor)
            if pid in pids:
                raise PermissionError("Reused reference connection.")
            pids.add(pid)
            return at

        def inspect() -> tuple[bool, datetime]:
            with owner() as c:
                try:
                    at = session(c, True)
                    linked = inspect_receipt(c, evidence, actor=self.actor)
                    if source is None:
                        found = linked
                    else:
                        if not linked:
                            raise PermissionError("No settled reference.")
                        if isinstance(source, drafts.Endorsement):
                            found = drafts.inspect(
                                c, self.packet, source, approved=key, actor=self.actor
                            )
                        else:
                            found = sources.inspect(c, self.packet, source, self.actor)
                finally:
                    c.rollback()
            return found, at

        # Reconciliation does not convey active rights, even on a match.
        try:
            found, at = inspect()
        except Exception:
            raise Unconfirmed("Independent baseline unavailable.") from None
        path = self.journal / (self._key() + ".attempt")

        def original() -> None:
            link = evidence.transfer
            if source is None and (link is None or link.recheck_of is None):
                return
            if path.stem != self._key() or not _matches(path, key):
                raise Unconfirmed("Original approval not corroborated.")

        if found:
            original()
            return Receipt(key, "existing", at, None)
        if path.exists():
            raise Unconfirmed("Prior attempt. Inspect the original receipt.")
        try:
            current()
            approval = review()
            require_utc(approval.observed)
            require_utc(approval.until)
            if approval.transfer != evidence.transfer:
                raise PermissionError("Unrelated predecessor.")
            if source is None:
                if approval.source_approval is not None:
                    raise PermissionError("Unexpected source inspection.")
            elif (
                approval.source_approval != key
                or not (
                    source.receipt.frozen
                    if isinstance(source, drafts.Endorsement)
                    else source.observed
                )
                <= approval.observed
                < approval.until
                <= source.until
            ):
                raise PermissionError("Unrelated source approval.")
        except Exception:
            raise Unconfirmed("No current independent review.") from None
        if approval.observed < max(self.packet.order.opens, at):
            raise PermissionError("Review predates the independent observation.")
        fence = WriteFence(Role.OPERATOR)
        report = None
        try:
            with operator() as c:
                at = session(c, False)
                approval.check(evidence, at)
                current()
                with path.open("xb") as slot:
                    if slot.write(key.encode("ascii")) != 64:
                        raise Unconfirmed("Incomplete review marker.")
                    slot.flush()
                    os.fsync(slot.fileno())

                async def send() -> None:
                    current()
                    original()
                    if source is not None:
                        if isinstance(source, drafts.Endorsement):
                            drafts.endorse(
                                c,
                                self.packet,
                                source,
                                approved=key,
                                observed=approval.observed,
                                audit_until=approval.until,
                            )
                            return
                        sources.endorse(
                            c,
                            self.packet,
                            source,
                            observed=approval.observed,
                            audit_until=approval.until,
                        )
                        return
                    endorse(
                        c,
                        self.packet,
                        evidence,
                        approval.decision,
                        observed=approval.observed,
                        audit_until=approval.until,
                    )

                async def commit() -> None:
                    at_commit = c.exec_driver_sql(
                        "SELECT clock_timestamp()"
                    ).scalar_one()
                    original()
                    approval.check(evidence, at_commit)
                    current()
                    c.commit()

                try:
                    report = await fence.once(Role.OPERATOR, trace, send, commit)
                finally:
                    if c.in_transaction():
                        c.rollback()
        except FileExistsError:
            raise Unconfirmed("Prior attempt. Inspect the original receipt.") from None
        except Exception:
            if fence.state is WriteState.UNUSED:
                raise Unconfirmed("Reference preflight stopped.") from None
        try:
            found, at = inspect()
        except Exception:
            raise Unconfirmed("Independent reference read failed.") from None
        if not found or fence.state is WriteState.UNUSED or at < approval.observed:
            raise Unconfirmed("No exact committed reference.")
        original()
        result: Literal["committed", "reconciled"] = (
            "committed" if fence.state is WriteState.ACKNOWLEDGED else "reconciled"
        )
        return Receipt(key, result, at, report)
