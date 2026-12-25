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
from game_market_intel.storage.postgresql import sealed_pair_upgrade
from game_market_intel.storage.postgresql.evaluation_prefix import BASIS_QUERY
from tools import experiment_sealed_transfer as sealed
from tools import experiment_transfer as handoff
from tools.database_plan import checksum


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
            or (intent.sealed.ticket if intent.sealed else None)
            != (self.transfer.sealed_of if self.transfer else None)
            or packet.frozen != (self.transfer.frozen if self.transfer else None)
            or intent.lookup_retry
            != (self.transfer.lookup_retry if self.transfer else None)
            or intent.sealed is not None
            and (
                self.transfer is None
                or self.transfer.sealed_study != packet.order.rules.study
                or pin.head != intent.sealed.binding(packet.seal)
            )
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


def _virtual_basis(
    reader: Connection, fields: dict[str, object], study: UUID, head: Hash
) -> Hash:
    row = reader.execute(
        text(
            sealed_pair_upgrade.BASIS_QUERY
            + """
            AND current_setting('TimeZone') IN ('UTC','Etc/UTC')
            AND NOT EXISTS (SELECT FROM gmi.evaluation_tickets v
                WHERE v.ticket=:destination OR v.study=:new_study)
            """
        ),
        {**fields, "new_study": study, "new_head": head},
    ).scalar_one_or_none()
    if not isinstance(row, str) or not checksum(row) or row == "0" * 64:
        raise PermissionError("No exact unopened reference basis.")
    return row


def sealed_basis(reader: Connection, packet: Registration) -> Hash:
    """Compute the reviewed basis after registration, before any ticket exists."""
    packet.pack()
    intent = packet.continuation
    if (
        intent is None
        or intent.sealed is None
        or reader.exec_driver_sql("SHOW transaction_read_only").scalar_one() != "on"
    ):
        raise PermissionError("Require a read-only sealed case audit.")
    return _virtual_basis(
        reader,
        {
            "who": packet.order.owner,
            "origin": intent.origin,
            "destination": intent.ticket,
            "first_op": intent.operations[0],
            "second_op": intent.operations[1],
            "trial": packet.trial,
        },
        packet.order.rules.study,
        intent.sealed.binding(packet.seal),
    )


def _plan_citation_inspection(reader: Connection) -> None:
    """Preserve the Owner's SC154 planning profile."""
    sealed.plan_history(reader, dispatch=False)


def inspect_receipt(
    reader: Connection,
    evidence: Evidence,
    *,
    actor: Hash,
) -> bool:
    """Read exact original basis plus unique, committed link. No output bodies."""
    link = evidence.transfer
    if link is not None and link.comparison_approval is not None:
        # SC155 uses the same plan for direct history, preflight and readback.
        # Its dedicated transaction is checked immediately before the query.
        if not isinstance(link.citation_approval, str):
            _plan_citation_inspection(reader)
    elif reader.exec_driver_sql("SHOW transaction_read_only").scalar_one() != "on":
        raise PermissionError("Require a read-only auditor.")
    params = evidence.fields()
    decision = evidence.expected
    if link is not None and link.sealed_of is not None:
        committed, _ = _inspect_sealed(reader, evidence, actor, params, live=False)
        return committed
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


def _inspect_sealed(
    reader: Connection,
    evidence: Evidence,
    actor: Hash,
    params: dict[str, object],
    *,
    live: bool,
) -> tuple[bool, sealed.ComparisonHistory | None]:
    link, decision = evidence.transfer, evidence.expected
    if link is None or link.sealed_study is None:
        raise PermissionError("Missing destination study.")
    committed = handoff.inspect(reader, link, decision, actor)
    if live and not committed:
        raise PermissionError("No committed comparison transfer.")
    proof = sealed.verify(reader, link, decision, evidence.trial, committed)
    # Reconciliation can inspect a closed ticket. Continuing a comparison
    # additionally requires the current study to remain open in this snapshot.
    if committed:
        query = BASIS_QUERY
        if live:
            query += """
                AND n.withdrawn IS NULL AND r.stopped IS NULL
                AND n.deadline=:expires AND r.deadline=n.deadline
                AND r.opens<=clock_timestamp() AND clock_timestamp()<n.deadline
            """
            params = {**params, "expires": decision.expires}
        basis = reader.execute(text(query), params).scalar_one_or_none()
    else:
        basis = _virtual_basis(reader, params, link.sealed_study, decision.head)
    if basis != decision.basis:
        raise PermissionError("Different sealed case basis.")
    return committed, proof


def inspect_live_comparison(
    reader: Connection, packet: Registration, evidence: Evidence, *, actor: Hash
) -> sealed.ComparisonHistory:
    """Require an independent, committed decision and its exact current packet."""
    if (
        not isinstance(evidence, Evidence)
        or not isinstance(evidence.transfer, handoff.Transfer)
        or not isinstance(evidence.expected, Decision)
        or not packet.dispatch_retry
        or not isinstance(actor, str)
        or not checksum(actor)
    ):
        raise PermissionError("Missing registered comparison authority.")
    evidence.check(packet)
    _, proof = _inspect_sealed(reader, evidence, actor, evidence.fields(), live=True)
    if proof is None:
        raise PermissionError("No registered comparison evidence.")
    return proof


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
        link = evidence.transfer
        if link.sealed_of is not None:
            if packet.dispatch_retry is not None:
                sealed.plan_history(operator, dispatch=True, operator=True)
            action = "SELECT gmi.study_sealed_pair("
        elif link.settled:
            action = "SELECT gmi.study_retain("
        else:
            action = "SELECT gmi.study_transfer("
        call = text(
            action
            + """
                :request,:who,:origin,:destination,:first_op,:second_op,
                :old,:seal,:release,:head,:basis,:rights,:carry,:expires,
                :previous,:history)
                WHERE clock_timestamp()<:audit_until"""
        )
        fields.update(previous=link.sealed_of or link.previous, history=link.history)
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
