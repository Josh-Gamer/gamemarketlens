"""Reconstitute one closed, paid candidate request in authorized memory.

Only the independent read-only process uses this module. It neither retrieves
a provider response nor writes an answer. Its caller enforces the current
authorization, frozen versions, custody, clock and one-use read limit.
"""

from __future__ import annotations

import json

from sqlalchemy import Connection, text

from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.quality_pair import experiment_inventory as inv
from game_market_intel.research_reports.quality_pair.experiment_accounting import Record
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import (
    Entry,
    Journal,
    Ticket,
)
from game_market_intel.research_reports.quality_pair.experiment_risk import (
    Check,
    reconcile,
)
from game_market_intel.services.experiment_key_order_recovery import PaidReview
from game_market_intel.services.experiment_witness import Receipt
from game_market_intel.storage.postgresql.evaluation_statement import PROJECTION
from tools.experiment_inventory_transfer import Signed
from tools.experiment_reference_operator import Evidence, inspect_receipt

# Both tickets must be closed. The first answer at 12 is deliberately absent.
_ENTRIES = text("""
SELECT e.ticket,e.seq,e.kind,e.position,e.prior,e.evidence,e.checksum,e.head,
       e.recorded,e.worker,e.generation,e.content
FROM gmi.evaluation_entries e
JOIN gmi.evaluation_tickets t ON t.ticket=e.ticket AND t.lane=1
JOIN gmi.evaluation_plans p ON p.study=t.study
JOIN gmi.evaluation_drafts d ON d.ticket=t.ticket
WHERE p.owner_id=:owner AND p.trial_id=:trial AND t.stopped=p.withdrawn
    AND t.stopped<=clock_timestamp() AND d.rebound
    AND NOT coalesce((to_jsonb(d)->>'verified12')::boolean,false)
    AND ((e.ticket=:former AND p.seal=:original AND NOT d.reviewed
          AND e.seq BETWEEN 1 AND 24 AND e.position<=11)
      OR (e.ticket=:paid AND p.seal=:replacement AND d.reviewed
          AND e.seq BETWEEN 1 AND 7 AND e.position<=12))
ORDER BY d.reviewed,e.seq
LIMIT 32
""")

_BOUND = text("""
SELECT t.opens,t.deadline,t.stopped,a.pin,a.document,b.day_receipt,
    (SELECT jsonb_agg(to_jsonb(r) ORDER BY
        CASE r.reason WHEN 'reserve' THEN 1 WHEN 'dispatch' THEN 2
                      WHEN 'confirm' THEN 3 ELSE 0 END)
        FROM gmi.evaluation_risk_checks r WHERE r.ticket=t.ticket) AS gates
FROM gmi.evaluation_tickets t
JOIN gmi.evaluation_plans b USING(study)
JOIN gmi.evaluation_rosters s USING(study)
JOIN gmi.evaluation_attestations a ON a.ticket=t.ticket
JOIN gmi.evaluation_positions v ON v.ticket=t.ticket AND v.position=12 AND v.slot=12
JOIN gmi.evaluation_contacts c ON c.operation=v.operation AND c.ordinal=1
JOIN gmi.evaluation_entries i ON i.ticket=t.ticket AND i.seq=3 AND i.kind='inventory'
JOIN gmi.evaluation_entries last_event ON last_event.ticket=t.ticket
    AND last_event.seq=7
WHERE t.ticket=:paid AND t.lane=1 AND t.study=:study AND t.binding=:binding
    AND b.owner_id=:owner AND b.trial_id=:trial AND b.seal=:replacement
    AND t.stopped=b.withdrawn AND s.stopped=b.withdrawn
    AND s.owner_id=b.owner_id AND s.approval=:approval
    AND s.budget=CAST(:budget AS jsonb)
    AND a.pin=encode(sha256(a.document),'hex')
    AND a.approved<=i.recorded AND a.checksum=i.checksum AND a.proof=i.evidence
    AND a.prior=i.prior AND c.checked IS NOT NULL AND c.received<=b.withdrawn
    AND c.status='completed' AND c.fingerprint=:remote AND v.request=:request
    AND last_event.evidence=:response AND last_event.recorded<=b.withdrawn
    AND (SELECT array_agg(h.ordinal ORDER BY h.ordinal) FROM gmi.evaluation_contacts h
         WHERE h.operation=v.operation AND h.received IS NOT NULL)=ARRAY[0,1]
    AND NOT EXISTS (SELECT FROM gmi.evaluation_contacts h WHERE h.operation=v.operation
                    AND (h.ordinal>1 OR h.received IS NULL))
    AND NOT EXISTS (SELECT FROM gmi.evaluation_entries WHERE ticket=t.ticket AND seq>7)
    AND NOT EXISTS (SELECT FROM gmi.evaluation_tickets
                    WHERE study=t.study AND ticket<>t.ticket)
    AND NOT EXISTS (SELECT FROM gmi.evaluation_leases
                    WHERE ticket=t.ticket AND until_at>clock_timestamp())
""")


def prepare(
    c: Connection,
    packet: Registration,
    evidence: Evidence,
    ancestor: Signed,
    policy: ResearchCostPolicy,
    *,
    actor: str,
    request: str,
    response: str,
    remote: str,
) -> PaidReview:
    """Confirm scope and exact accounting before loading bounded entries."""
    if (
        c.exec_driver_sql("SHOW transaction_read_only").scalar_one() != "on"
        or c.exec_driver_sql("SHOW transaction_isolation").scalar_one()
        != "repeatable read"
        or c.exec_driver_sql("SHOW TimeZone").scalar_one() not in ("UTC", "Etc/UTC")
    ):
        raise PermissionError("No independent snapshot.")
    evidence.check(packet)
    books = ancestor.review_books
    decision = evidence.expected
    if (
        not books
        or not packet.continuation
        or books.transfer() != packet.continuation.review
        or packet.continuation.recovery
        or not inspect_receipt(c, evidence, actor=actor)
    ):
        raise PermissionError("Different prior transfer.")
    ancestor.successor(packet, evidence)
    previous = ancestor.verify()
    books.audit(policy)
    scope = dict(
        owner=packet.order.owner,
        study=packet.order.rules.study,
        approval=packet.order.approval,
        trial=packet.trial,
        paid=decision.ticket,
        former=books.ticket.ticket,
        binding=decision.head,
        replacement=packet.seal,
        original=books.registration.seal,
        budget=packet.budget.model_dump_json(),
        remote=remote,
        request=request,
        response=response,
    )
    row = c.execute(_BOUND, scope).mappings().one()
    ticket = Ticket(
        ticket=decision.ticket,
        binding=decision.head,
        lane=1,
        opens=row["opens"],
        deadline=row["deadline"],
        stopped=row["stopped"],
    )
    receipt = Receipt.read(row["document"], row["pin"])
    schedule = receipt.schedule
    if (
        not schedule
        or receipt.inherited_from != ancestor.pin
        or receipt.registration != packet.seal
        or receipt.ticket != decision.ticket
        or len(schedule.items) != 39
    ):
        raise PermissionError("Unconfirmed original inventory.")
    records = tuple(
        Record.model_validate_json(json.dumps(item, allow_nan=False))
        for item in c.execute(text(PROJECTION), scope).scalars()
    )
    checks = tuple(
        Check.model_validate_json(json.dumps(gate, allow_nan=False))
        for gate in row["gates"]
    )
    ordinary = reconcile(
        packet.order,
        packet.budget,
        ticket,
        records,
        checks,
        seal=packet.budget.key,
        day_receipt=row["day_receipt"],
        registration=packet,
    )
    (record,) = records
    if (
        set(ordinary) != {record.operation}
        or record.state != "invalid"
        or record.request != request
        or record.evidence != response
        or record.operation in {r.operation for r in books.records}
        or record.response in {r.response for r in books.records}
    ):
        raise PermissionError("Conflicting recording.")
    items = tuple(
        Entry.model_validate(dict(entry))
        for entry in c.execute(_ENTRIES, scope).mappings()
    )
    if len(items) != 31:
        raise PermissionError("Missing ordered journal.")
    inventory = items[26]
    approved = inv.sealed_approval(
        inventory,
        expected=receipt.approval,
        batch=packet.scope,
        rights=packet.order.selections[0].evidence_rights,
        collection=schedule.collection,
        strategy=schedule.strategy,
    )
    if receipt != ancestor._carried(
        packet,
        evidence,
        ticket,
        inventory.prior,
        receipt.frozen,
        approved.evidence,
        previous,
    ):
        raise PermissionError("Different authority or signed denominator.")
    prior = Journal.read(
        books.registration.order,
        books.ticket,
        items[:24],
        books.records[:-1],
        expected=books.registration.scope,
        head=items[23].head,
        policy=policy,
        registration=books.registration,
    )
    paid = Journal.read(
        packet.order,
        ticket,
        items[24:],
        records,
        expected=packet.scope,
        head=items[-1].head,
        policy=policy,
        registration=packet,
    )
    return PaidReview.prepare(paid, packet, books, prior, policy)
