"""Independent, body-free readback of a closed, signed pre-arm reservation."""

from __future__ import annotations

import json
from dataclasses import dataclass
from uuid import UUID, uuid5

from sqlalchemy import Connection, text

from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_accounting import Record
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_batch import charges
from game_market_intel.research_reports.quality_pair.experiment_journal import (
    Entry,
    Request,
    Ticket,
)
from game_market_intel.research_reports.quality_pair.experiment_risk import (
    Check,
    reconcile,
)
from game_market_intel.research_reports.quality_pair.workflow import review_packet
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.services.experiment_review_books import ReviewBooks
from game_market_intel.services.experiment_sequence import Statement
from game_market_intel.storage.postgresql import review_transfer_upgrade as schema
from game_market_intel.storage.postgresql.evaluation_statement import PROJECTION
from tools.database_plan import checksum
from tools.experiment_inventory_transfer import Signed
from tools.experiment_reference_operator import Evidence

# Return the signed scoring schedule (IDs, hashes and fixed rubric only).
# Neither request input nor provider material leaves PostgreSQL. Compose the
# candidate using the production schema, the exact stored input and its sealed
# wire fingerprint. A probe ticket is not an approval, a claim or a reservation.
_READ = text("""
WITH scoped AS MATERIALIZED (
    SELECT t.opens,t.deadline,t.stopped,a.pin,a.document,i.seq,i.kind,i.position,
           i.prior,i.evidence,i.checksum,i.head,i.recorded,i.worker,i.generation,
           i.content,y.recorded AS released,v.pin AS binding,
           convert_from(r.content,'UTF8')::jsonb AS previous
    FROM gmi.evaluation_tickets t
    JOIN gmi.evaluation_plans p USING(study)
    JOIN gmi.evaluation_attestations a ON a.ticket=t.ticket
    JOIN gmi.evaluation_entries i ON i.ticket=t.ticket AND i.seq=3
    JOIN gmi.evaluation_entries r ON r.ticket=t.ticket AND r.seq=4
    JOIN gmi.evaluation_positions v ON v.ticket=t.ticket AND v.slot=4
    JOIN gmi.evaluation_holds h ON h.operation=v.operation
    JOIN gmi.evaluation_results y ON y.operation=v.operation
    JOIN gmi.evaluation_postings d ON d.operation=v.operation AND d.reason='reserve'
    JOIN gmi.evaluation_postings f ON f.operation=v.operation AND f.reason='release'
    WHERE p.owner_id=:owner AND p.trial_id=:trial AND p.study=:study AND p.seal=:seal
      AND t.ticket=:ticket AND t.lane=1 AND t.binding=:root AND t.stopped=p.withdrawn
      AND i.kind='inventory' AND i.position=3 AND i.prior=a.prior
      AND i.evidence=a.proof AND i.checksum=a.checksum AND i.head=:inventory
      AND a.approved<=i.recorded AND i.recorded<=r.recorded
      AND r.kind='request' AND r.position=4 AND r.prior=i.head AND r.head=:tip
      AND r.checksum=:body_hash AND r.checksum=encode(sha256(r.content),'hex')
      AND v.request=r.checksum AND v.pin=r.evidence AND v.position=4
      AND v.sample=:sample AND v.operation=:operation
      AND h.dispatched IS NULL AND h.response_id IS NULL
      AND h.issued BETWEEN r.recorded AND p.withdrawn
      AND y.state='released' AND y.recorded>=p.withdrawn AND y.evidence=v.pin
      AND y.consumed=0 AND y.bill IS NULL
      AND d.account_day=h.account_day AND f.account_day=h.account_day
      AND d.held_change=:amount AND f.held_change=-d.held_change
      AND d.spent_change=0 AND f.spent_change=0
      AND (SELECT count(*) FROM gmi.evaluation_positions WHERE ticket=t.ticket)=1
      AND (SELECT count(*) FROM gmi.evaluation_postings WHERE operation=v.operation)=2
      AND NOT EXISTS (SELECT FROM gmi.evaluation_contacts WHERE operation=v.operation)
      AND NOT EXISTS (SELECT FROM gmi.evaluation_risk_checks
                      WHERE operation=v.operation AND reason IN ('dispatch','confirm'))
      AND NOT EXISTS (SELECT FROM gmi.evaluation_entries
                      WHERE ticket=t.ticket AND seq>4)
), rebuilt AS (
    SELECT scoped.*,
      jsonb_set(jsonb_set(CAST(:template AS jsonb),'{envelope,input}',
                previous#>'{envelope,input}',false),
                '{envelope,metadata,gml_request_sha256}',
                previous#>'{envelope,metadata,gml_request_sha256}',false) AS candidate
    FROM scoped
)
SELECT opens,deadline,stopped,pin,document,seq,kind,position,prior,evidence,
       checksum,head,recorded,worker,generation,content,released,binding,
       previous#>>'{envelope,metadata,gml_request_sha256}' AS fingerprint
FROM rebuilt
WHERE previous#>>'{envelope,metadata,gml_operation_id}'=CAST(:operation AS text)
  AND jsonb_typeof(previous#>'{envelope,input}')='string'
  AND length(previous#>>'{envelope,input}')>0
  AND candidate=jsonb_set(previous,'{envelope,metadata,gml_operation_id}',
       to_jsonb(CAST(:incoming AS text)),false)
""")


@dataclass(frozen=True, repr=False)
class Predecessor:
    tip: Hash
    inventory: Hash
    body_hash: Hash

    def verify(
        self,
        c: Connection,
        packet: Registration,
        grant: Evidence,
        destination: UUID,
    ) -> Signed:
        grant.check(packet)
        prior = grant.expected
        ticket = prior.ticket
        old = uuid5(ticket, "control-v1/4")
        new = uuid5(destination, "control-v1/4")
        sample = packet.targets[0].sample
        if (
            not destination.int
            or destination == ticket
            or new == old
            or c.exec_driver_sql("SHOW transaction_read_only").scalar_one() != "on"
            or c.exec_driver_sql("SHOW transaction_isolation").scalar_one()
            != "repeatable read"
        ):
            raise PermissionError("Invalid readback context.")
        shape = Request.research(review_packet(""), new, 4)
        result = c.execute(
            _READ,
            dict(
                owner=packet.order.owner,
                trial=packet.trial,
                study=packet.order.rules.study,
                seal=packet.seal,
                ticket=ticket,
                root=prior.head,
                inventory=self.inventory,
                tip=self.tip,
                body_hash=self.body_hash,
                sample=sample,
                operation=old,
                amount=charges()[3],
                incoming=new,
                template=shape.model_dump_json(),
            ),
        )
        row = result.mappings().one_or_none()
        if row is None:
            raise PermissionError("No exact closed reservation or compatible packet.")
        fingerprint = row["fingerprint"]
        if not checksum(fingerprint) or row["binding"] != digest(
            ["control-v1", str(ticket), str(sample), 4, fingerprint, charges()[3]]
        ):
            raise PermissionError("Incorrect prior request binding.")
        retired = Ticket(
            ticket=ticket,
            binding=prior.head,
            lane=1,
            opens=row["opens"],
            deadline=row["deadline"],
            stopped=row["stopped"],
        )
        event = Entry.model_validate(
            {k: ticket if k == "ticket" else row[k] for k in Entry.model_fields}
        )
        previous = Signed(
            packet,
            grant,
            retired,
            row["pin"],
            row["document"],
            event,
            old,
            row["released"],
            review_books=None,
        )
        previous.verify()
        return previous


# Keep the terminal response and all paid prompts in the database. The
# controller sees the inventory, the signed rubric and the ledger projection.
_SETTLED = text(
    """
SELECT n.opens,n.deadline,n.stopped,a.pin,a.document,i.seq,i.kind,i.position,
       i.prior,i.evidence,i.checksum,i.head,i.recorded,i.worker,i.generation,
       i.content,books.spent,books.ops,failed_op.operation AS failed,b.day_receipt,
       (SELECT jsonb_agg(to_jsonb(r) ORDER BY coalesce(v.position,0),
                    CASE r.reason WHEN 'reserve' THEN 1 WHEN 'dispatch' THEN 2
                                  WHEN 'confirm' THEN 3 ELSE 0 END)
          FROM gmi.evaluation_risk_checks r
          LEFT JOIN gmi.evaluation_positions v ON v.operation=r.operation
          WHERE r.ticket=n.ticket) AS gates
FROM gmi.evaluation_tickets n
JOIN gmi.evaluation_plans b USING(study)
JOIN gmi.evaluation_rosters s USING(study)
JOIN gmi.evaluation_packets k USING(study)
JOIN gmi.evaluation_drafts d ON d.ticket=n.ticket AND d.rebound
    AND NOT coalesce((to_jsonb(d)->>'reviewed')::boolean,false)
JOIN gmi.model_queue cancelled ON cancelled.kind='experiment'
    AND cancelled.operation_id=n.ticket AND cancelled.state='cancelled'
    AND cancelled.finished_at=b.withdrawn AND cancelled.owner_user_id=:owner
JOIN gmi.evaluation_attestations a ON a.ticket=n.ticket
JOIN gmi.evaluation_entries i ON i.ticket=n.ticket AND i.seq=3
JOIN gmi.evaluation_attestations ancestor ON ancestor.ticket=:signed
    AND ancestor.pin=:inherited
"""
    + schema._BOOKS
    + schema._FAILURE
    + """
WHERE n.ticket=:ticket AND n.binding=:root AND n.study=:study AND n.lane=1
  AND b.seal=:seal AND b.owner_id=:owner AND b.trial_id=:trial
  AND b.seal=encode(sha256(k.packet),'hex')
  AND s.owner_id=b.owner_id AND s.trial_id=b.trial_id AND s.approval=:approval
  AND s.budget=CAST(:budget AS jsonb)
  AND d.predecessor=:previous AND d.history=:history AND d.consent=:consent
  AND d.basis=:basis AND d.rights=:rights AND d.carry=:carry AND d.expires=:expires
  AND d.approved<=a.approved AND a.approved<=i.recorded
  AND n.stopped=b.withdrawn AND s.stopped=b.withdrawn AND b.withdrawn<=clock_timestamp()
  AND i.kind='inventory' AND i.position=3 AND i.prior=a.prior
  AND i.evidence=a.proof AND i.checksum=a.checksum AND i.head=:inventory
  AND last_reply.head=:tip AND last_reply.seq=27 AND last_reply.recorded<=b.withdrawn
  AND NOT EXISTS (SELECT FROM gmi.evaluation_entries
                  WHERE ticket=n.ticket AND seq>27)
  AND NOT EXISTS (SELECT FROM gmi.evaluation_tickets
                  WHERE study=n.study AND ticket<>n.ticket)
  AND NOT EXISTS (SELECT FROM gmi.evaluation_leases
                  WHERE ticket=n.ticket AND until_at>clock_timestamp())
"""
    + schema._NULL_REPLY
)


@dataclass(frozen=True, repr=False)
class ReviewedPredecessor:
    """The SC144 closed lane, its inventory head and the earlier human pin."""

    tip: Hash
    inventory: Hash
    inherited: Hash

    def verify(
        self,
        c: Connection,
        packet: Registration,
        grant: Evidence,
        destination: UUID,
        policy: ResearchCostPolicy,
    ) -> Signed:
        grant.check(packet)
        grant.fields()
        chain, prior = grant.transfer, grant.expected
        if (
            chain is None
            or chain.rebound_of is None
            or chain.review_of is not None
            or not destination.int
            or destination in (prior.ticket, prior.origin, chain.previous)
            or c.exec_driver_sql("SHOW transaction_read_only").scalar_one() != "on"
            or c.exec_driver_sql("SHOW transaction_isolation").scalar_one()
            != "repeatable read"
            or c.exec_driver_sql("SHOW TimeZone").scalar_one() not in ("UTC", "Etc/UTC")
        ):
            raise PermissionError("No independent closed review snapshot.")
        scoped = dict(
            owner=packet.order.owner,
            study=packet.order.rules.study,
            approval=packet.order.approval,
        )
        row = (
            c.execute(
                _SETTLED,
                dict(
                    **scoped,
                    trial=packet.trial,
                    seal=packet.seal,
                    ticket=prior.ticket,
                    root=prior.head,
                    inventory=self.inventory,
                    inherited=self.inherited,
                    signed=chain.rebound_of,
                    tip=self.tip,
                    budget=packet.budget.model_dump_json(),
                    previous=chain.previous,
                    history=chain.history,
                    consent=prior.request,
                    basis=prior.basis,
                    rights=prior.rights,
                    carry=prior.carry,
                    expires=prior.expires,
                ),
            )
            .mappings()
            .one_or_none()
        )
        if row is None:
            raise PermissionError("No matching settled predecessor.")
        ticket = Ticket(
            ticket=prior.ticket,
            binding=prior.head,
            lane=1,
            opens=row["opens"],
            deadline=row["deadline"],
            stopped=row["stopped"],
        )
        records = tuple(
            Record.model_validate_json(json.dumps(item, allow_nan=False))
            for item in c.execute(text(PROJECTION), scoped).scalars()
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
        statement = Statement(
            packet.seal,
            packet.budget.key,
            row["day_receipt"],
            ordinary,
            tuple(r.binding() for r in records),
        )
        books = ReviewBooks.from_ledger(
            packet, ticket, self.tip, records, statement, policy
        )
        if (
            books.consumed != row["spent"]
            or [str(r.operation) for r in books.records[:-1]] != row["ops"]
            or books.records[-1].operation != row["failed"]
        ):
            raise PermissionError("Disagreement between ledger projections.")
        entry = Entry.model_validate(
            {k: prior.ticket if k == "ticket" else row[k] for k in Entry.model_fields}
        )
        previous = Signed(
            packet,
            grant,
            ticket,
            row["pin"],
            row["document"],
            entry,
            books.records[0].operation,
            None,
            books,
            self.inherited,
        )
        previous.verify()
        return previous
