"""Independent, body-free readback of a closed, signed pre-arm reservation."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID, uuid5

from sqlalchemy import Connection, text

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_batch import charges
from game_market_intel.research_reports.quality_pair.experiment_journal import (
    Entry,
    Request,
    Ticket,
)
from game_market_intel.research_reports.quality_pair.workflow import review_packet
from game_market_intel.research_reports.strategy_contract import Hash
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
        )
        previous.verify()
        return previous
