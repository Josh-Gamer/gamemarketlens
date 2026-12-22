"""SC135 operator decision and independent audit for a settled reference.

No role selection, commit, credential or transport. The host owns independent
approvals and the single-use transaction. An uncertain call must be inspected
on a fresh read-only connection, never retried here.
"""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.services.experiment_prefix_decision import Decision, confirm
from game_market_intel.storage.postgresql.evaluation_prefix import BASIS_QUERY
from tools import experiment_transfer as handoff


@dataclass(frozen=True, repr=False)
class Evidence:
    expected: Decision
    approval: Hash
    trial: UUID
    transfer: handoff.Transfer | None = None

    def fields(self) -> dict[str, object]:
        pin = self.expected
        if not self.trial.int or self.approval != pin.key:
            raise PermissionError("No reviewed reference.")
        if self.transfer is not None:
            self.transfer.check(pin)
        return {
            "who": pin.owner,
            "origin": pin.origin,
            "destination": pin.ticket,
            "first_op": pin.operations[0],
            "second_op": pin.operations[1],
            "trial": self.trial,
        }

    def check(self, packet: Registration) -> None:
        packet.pack()
        intent = packet.continuation
        pin = self.expected
        if (
            intent is None
            or self.trial != packet.trial
            or (intent.acquisition_seconds is not None and self.transfer is None)
            or (intent.draft is not None)
            != (self.transfer is not None and self.transfer.settled)
            or intent.draft is not None
            and (not self.transfer or intent.draft.previous != self.transfer.previous)
            or (intent.review.ticket if intent.review else None)
            != (self.transfer.review_of if self.transfer else None)
            or (intent.recovery.ticket if intent.recovery else None)
            != (self.transfer.recovery_of if self.transfer else None)
            or (intent.recheck.ticket if intent.recheck else None)
            != (self.transfer.scoped_of if self.transfer else None)
            or pin.seal != packet.seal
            or pin.owner != packet.order.owner
            or pin.release != packet.deployment
            or pin.expires != packet.order.closes
            or pin.origin != intent.origin
            or pin.old != intent.original_seal
            or pin.operations != intent.operations
            or pin.ticket != intent.ticket
        ):
            raise PermissionError("Wrong authority, account or registration.")


def inspect_receipt(
    reader: Connection,
    evidence: Evidence,
    *,
    actor: Hash,
) -> bool:
    """Read exact original basis plus unique, committed link. No output bodies."""
    if reader.exec_driver_sql("SHOW transaction_read_only").scalar_one() != "on":
        raise PermissionError("Require a read-only auditor.")
    params = evidence.fields()
    decision = evidence.expected
    if reader.execute(text(BASIS_QUERY), params).scalar_one_or_none() != decision.basis:
        raise PermissionError("Different origin or destination.")
    if evidence.transfer is not None:
        return handoff.inspect(reader, evidence.transfer, decision, actor)
    found = reader.execute(
        text(
            """SELECT ticket,original,first_op,second_op,consent,basis,rights,
                      carry,actor,expires,
                      (SELECT binding FROM gmi.evaluation_tickets
                       WHERE ticket=:destination),
                      approved<=clock_timestamp(),
                      approved_tx IS DISTINCT FROM pg_current_xact_id_if_assigned()
               FROM gmi.evaluation_prefixes
               WHERE ticket=:destination OR original=:origin OR consent=:request
                 OR first_op IN (:first_op,:second_op)
                 OR second_op IN (:first_op,:second_op)
                 OR basis=:basis"""
        ),
        {**params, "request": decision.request, "basis": decision.basis},
    ).one_or_none()
    if found is None:
        return False
    if tuple(found) != (
        decision.ticket,
        decision.origin,
        *decision.operations,
        decision.request,
        decision.basis,
        decision.rights,
        decision.carry,
        actor,
        decision.expires,
        decision.head,
        True,
        True,
    ):
        raise PermissionError("Conflicting or unconfirmed reference.")
    return True


def endorse(
    operator: Connection,
    packet: Registration,
    evidence: Evidence,
    live: Decision,
    *,
    observed: datetime,
    audit_until: datetime,
) -> None:
    """Make one fixed operator call. Success still requires independent readback."""
    require_utc(observed)
    require_utc(audit_until)
    evidence.check(packet)
    evidence.fields()
    now = operator.exec_driver_sql("SELECT clock_timestamp()").scalar_one()
    require_utc(now)
    if not packet.order.opens <= observed <= now < audit_until:
        raise PermissionError("Outside the authorized observation.")
    confirm(
        evidence.expected,
        live,
        approved=evidence.approval,
        observed=now,
        audit_until=audit_until,
    )
    call = text(
        """SELECT gmi.study_prefix(
            :request,:who,:origin,:destination,:first_op,:second_op,
            :old,:seal,:release,:head,:basis,:rights,:carry,:expires)
            WHERE clock_timestamp()<:audit_until"""
    )
    fields = evidence.fields()
    if evidence.transfer is not None:
        call = text(
            (
                "SELECT gmi.study_retain("
                if evidence.transfer.settled
                else "SELECT gmi.study_transfer("
            )
            + """
                :request,:who,:origin,:destination,:first_op,:second_op,
                :old,:seal,:release,:head,:basis,:rights,:carry,:expires,
                :previous,:history)
                WHERE clock_timestamp()<:audit_until"""
        )
        fields.update(
            previous=evidence.transfer.previous, history=evidence.transfer.history
        )
    ok = operator.execute(
        call,
        {
            **fields,
            "request": live.request,
            "old": live.old,
            "seal": live.seal,
            "release": live.release,
            "head": live.head,
            "basis": live.basis,
            "rights": live.rights,
            "carry": live.carry,
            "expires": live.expires,
            "audit_until": audit_until,
        },
    ).scalar_one()
    if ok is not True:
        raise PermissionError("Unconfirmed endorsement.")
    stamp = operator.exec_driver_sql("SELECT clock_timestamp()").scalar_one()
    if not now <= stamp < min(live.expires, audit_until):
        raise PermissionError("Expired observation before commit.")
