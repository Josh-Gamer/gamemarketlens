"""Body-free checks for a closed SC147 case and a new SC149 reference.

The previous permit IDs are used only for exclusion and cumulative accounting.
Their results, proposals and signatures confer no current authority.
"""

from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import Connection, text

from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.services.experiment_native_capacity import inventory
from game_market_intel.services.experiment_prefix_decision import Decision
from game_market_intel.storage.postgresql.sealed_pair_upgrade import HISTORY_QUERY
from tools.database_plan import checksum

if TYPE_CHECKING:
    from tools.experiment_transfer import Transfer


# All eight original approvals share the third answer and predecessor. Do not
# require any previous permission to still be live or query its expired product.
_CHAIN = """
WHERE current_setting('TimeZone') IN ('UTC','Etc/UTC')
  AND current_setting('transaction_read_only')='on'
  AND (SELECT array_agg(d.ticket ORDER BY d.rechecked19,d.verified12,d.reviewed,
           d.rebound,d.revisited,d.resumed,d.recheck)
       FROM gmi.evaluation_drafts d
       WHERE d.predecessor=:root AND NOT d.sealed_pair
       HAVING count(DISTINCT d.third_op)=1)=CAST(:chain AS uuid[])
"""


def history(
    reader: Connection,
    previous: UUID,
    decision: Decision,
    chain: tuple[UUID | None, ...],
) -> Hash:
    """Match the gateway's immutable fingerprint to the ordered local chain."""
    row = reader.execute(
        text(HISTORY_QUERY + _CHAIN),
        {
            "root": previous,
            "chain": list(chain),
            "previous": chain[-1],
            "owner": decision.owner,
            "task": decision.ticket,
            "head": decision.head,
            "seal": decision.seal,
            "rights": decision.rights,
            "carry": decision.carry,
            "basis": decision.basis,
        },
    ).scalar_one_or_none()
    if not isinstance(row, str) or not checksum(row) or row == "0" * 64:
        raise PermissionError("No closed first case and interrupted second sample.")
    return row


# Also usable to size the allocation before an SC149 registration exists.
# Never return earlier packets, source responses or model texts.
_PREVIOUS = """
SELECT d.consent,p.owner_id,x.original,t.ticket,x.first_op,x.second_op,a.seal,
       p.seal,convert_from(k.packet,'UTF8')::jsonb->>'deployment',t.binding,
       d.basis,d.rights,d.carry,d.expires,r.study,r.samples[2],calls.permits
FROM gmi.evaluation_tickets t
JOIN gmi.evaluation_plans p ON p.study=t.study
JOIN gmi.evaluation_rosters r ON r.study=t.study AND r.stopped=p.withdrawn
JOIN gmi.evaluation_packets k ON k.study=t.study
  AND encode(sha256(k.packet),'hex')=p.seal
JOIN gmi.evaluation_drafts d ON d.ticket=t.ticket AND d.rechecked19
  AND NOT coalesce((to_jsonb(d)->>'sealed_pair')::boolean,false)
JOIN gmi.evaluation_transfers prior ON prior.ticket=d.predecessor
JOIN gmi.evaluation_prefixes x ON x.ticket=prior.predecessor
JOIN gmi.evaluation_tickets original ON original.ticket=x.original
JOIN gmi.evaluation_plans a ON a.study=original.study
JOIN gmi.evaluation_tickets second_lane ON second_lane.study=t.study
  AND second_lane.lane=2 AND second_lane.stopped=p.withdrawn
JOIN gmi.evaluation_source_windows w ON w.study=r.study AND w.sample=r.samples[2]
  AND w.owner_id=p.owner_id AND w.trial_id=p.trial_id AND w.stopped_at=p.withdrawn
  AND w.approval=r.approval AND w.activated_at>=second_lane.opens
JOIN LATERAL (
    SELECT array_agg(c.permit ORDER BY c.permit) permits
    FROM gmi.evaluation_source_calls c
    LEFT JOIN gmi.evaluation_source_results j USING(permit)
    WHERE c.sample=w.sample
    HAVING array_agg(c.slot ORDER BY c.slot)=ARRAY[42,43,44,45,46,47,48,49]
       AND bool_and((j.status=200 AND j.complete AND j.cost_nano=0
           AND c.issued>=w.activated_at AND j.observed BETWEEN c.issued AND p.withdrawn)
           IS TRUE)
) calls ON true
WHERE t.ticket=:task AND t.lane=1 AND t.stopped<=second_lane.opens
  AND p.owner_id=:owner AND r.owner_id=p.owner_id AND a.owner_id=p.owner_id
  AND p.trial_id=:trial AND r.trial_id=p.trial_id AND a.trial_id=p.trial_id
  AND cardinality(r.samples)=2 AND current_setting('transaction_read_only')='on'
"""


def _previous(
    reader: Connection, ticket: UUID, owner: UUID, trial: UUID
) -> tuple[Decision, UUID, UUID, frozenset[UUID]]:
    row = reader.execute(
        text(_PREVIOUS), {"task": ticket, "owner": owner, "trial": trial}
    ).one_or_none()
    if row is None:
        raise PermissionError("No settled case and interrupted source inventory.")
    decision = Decision(
        request=row[0],
        owner=row[1],
        origin=row[2],
        ticket=row[3],
        operations=(row[4], row[5]),
        old=row[6],
        seal=row[7],
        release=row[8],
        head=row[9],
        basis=row[10],
        rights=row[11],
        carry=row[12],
        expires=row[13],
    )
    permits = frozenset(row[16])
    if len(permits) != 8 or len(row[16]) != 8 or inventory(permits) == "0" * 64:
        raise PermissionError("Incomplete or duplicate prior permits.")
    return decision, row[14], row[15], permits


def sealed_inventory(reader: Connection, previous: Registration) -> frozenset[UUID]:
    """Owner-only read of the second sample's historical permit identities."""
    previous.pack()
    link = previous.continuation
    if (
        link is None
        or link.recheck is None
        or link.sealed is not None
        or len(previous.targets) != 2
        or reader.exec_driver_sql("SHOW transaction_read_only").scalar_one() != "on"
    ):
        raise PermissionError("Require a read-only scoped predecessor audit.")
    decision, study, sample, permits = _previous(
        reader, link.ticket, previous.order.owner, previous.trial
    )
    if (
        study != previous.order.rules.study
        or sample != previous.targets[1].sample
        or decision.seal != previous.seal
        or decision.release != previous.deployment
        or decision.expires != previous.order.closes
        or decision.origin != link.origin
        or decision.operations != link.operations
        or decision.old != link.original_seal
    ):
        raise PermissionError("Different prior registration or sample.")
    return permits


# A first sample is born closed without any executable admission or new call.
_MARKER = """
SELECT t.study=:study AND t.lane=1 AND t.stopped=d.approved
  AND t.opens=r.opens AND t.stopped<t.deadline AND w.stopped_at=t.stopped
  AND w.activated_at IS NULL AND w.opens=t.opens AND w.deadline=t.deadline
  AND w.approval=r.approval AND w.owner_id=:owner AND w.trial_id=:trial
  AND NOT EXISTS (SELECT FROM gmi.evaluation_decisions a
      WHERE a.study=t.study AND a.lane=1)
  AND NOT EXISTS (SELECT FROM gmi.model_queue q WHERE q.operation_id=t.ticket)
  AND NOT EXISTS (SELECT FROM gmi.evaluation_leases l WHERE l.ticket=t.ticket)
  AND NOT EXISTS (SELECT FROM gmi.evaluation_positions v WHERE v.ticket=t.ticket)
  AND NOT EXISTS (SELECT FROM gmi.evaluation_entries e WHERE e.ticket=t.ticket)
  AND NOT EXISTS (SELECT FROM gmi.evaluation_attestations a WHERE a.ticket=t.ticket)
  AND NOT EXISTS (SELECT FROM gmi.evaluation_risk_checks h WHERE h.ticket=t.ticket)
  AND NOT EXISTS (SELECT FROM gmi.evaluation_source_calls c WHERE c.sample=w.sample)
FROM gmi.evaluation_tickets t
LEFT JOIN gmi.evaluation_drafts d ON d.ticket=t.ticket AND d.sealed_pair
LEFT JOIN gmi.evaluation_rosters r ON r.study=t.study
LEFT JOIN gmi.evaluation_source_windows w ON w.study=t.study AND w.sample=r.samples[1]
WHERE t.ticket=:task OR (t.study=:study AND t.lane=1)
"""


def verify(
    reader: Connection, link: Transfer, decision: Decision, trial: UUID, found: bool
) -> None:
    """Compare the original approval and permit keys before and after the write."""
    if link.sealed_of is None or link.sealed_study is None:
        raise PermissionError("Missing sealed predecessor.")
    old, study, _, permits = _previous(reader, link.sealed_of, decision.owner, trial)
    if (
        old.key != link.scoped_approval
        or old.origin != decision.origin
        or old.operations != decision.operations
        or old.old != decision.old
        or study == link.sealed_study
        or inventory(permits) != link.sealed_inventory
    ):
        raise PermissionError("Different original decision or permit inventory.")
    row = reader.execute(
        text(_MARKER),
        {
            "task": decision.ticket,
            "study": link.sealed_study,
            "owner": decision.owner,
            "trial": trial,
        },
    ).one_or_none()
    if (row is None) == found or (row is not None and row[0] is not True):
        raise PermissionError("Different or executable first sample.")
