"""Body-free checks for a closed SC147 case and its sealed successors.

The previous permit IDs are used only for exclusion and cumulative accounting.
Their results, proposals and signatures confer no current authority.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any
from uuid import UUID

from psycopg.pq import TransactionStatus
from sqlalchemy import Connection, Row, text

from game_market_intel.research_reports.controlled_research import (
    calibrated_cost_policy,
)
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_accounting import (
    Record,
)
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    ComparisonPrefix,
    LookupRetry,
    ObserverRetry,
    Registration,
    SealedTransfer,
    SettledComparison,
)
from game_market_intel.research_reports.quality_pair.experiment_frozen_prefix import (
    FrozenTransfer,
)
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.services.experiment_native_capacity import inventory
from game_market_intel.services.experiment_prefix_decision import Decision
from game_market_intel.storage.postgresql import (
    citation_history,
    dispatch_history,
    frozen_history,
    operator_history,
    registered_history,
    seal_history,
    third_history,
)
from game_market_intel.storage.postgresql.comparison_resume_upgrade import HISTORY_QUERY
from game_market_intel.storage.postgresql.evaluation_statement import PROJECTION
from game_market_intel.storage.postgresql.observer_history import CLOSED
from tools import experiment_comparison_transfer as comparison
from tools.database_plan import checksum

if TYPE_CHECKING:
    from tools.experiment_reference_operator import Evidence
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


def plan_history(
    connection: Connection, *, dispatch: bool, operator: bool = False
) -> None:
    """Plan a bounded history read or link in its original dedicated transaction."""
    raw = connection.connection.driver_connection
    if (
        not connection.in_transaction()
        or connection.in_nested_transaction()
        or raw is None
        or raw.autocommit is not False
        or raw.info.transaction_status is not TransactionStatus.INTRANS
        or type(dispatch) is not bool
        or type(operator) is not bool
        or (operator and not dispatch)
    ):
        raise PermissionError("Require a dedicated audit transaction.")
    bound = "1" if dispatch else "4"
    mode, isolation = (
        ("off", "read committed") if operator else ("on", "repeatable read")
    )
    settings = connection.exec_driver_sql(
        f"""SELECT pg_catalog.set_config('join_collapse_limit','{bound}',true),
                   pg_catalog.set_config('from_collapse_limit','{bound}',true),
                   pg_catalog.set_config('jit','off',true)
            WHERE pg_catalog.current_setting('transaction_read_only')='{mode}'
              AND pg_catalog.current_setting('transaction_isolation')='{isolation}'
        """
    ).one_or_none()
    if settings is None or tuple(settings) != (bound, bound, "off"):
        if operator:
            raise PermissionError("Require a dedicated Operator transaction and plan.")
        raise PermissionError("Require a read-only snapshot with local planner limits.")


def history(
    reader: Connection,
    previous: UUID,
    decision: Decision,
    chain: tuple[UUID | None, ...],
    *,
    citation_retry: bool = False,
    dispatch_retry: bool = False,
    registered_retry: bool = False,
    operator_retry: bool = False,
    seal_retry: bool = False,
    third_retry: bool = False,
    frozen_retry: bool = False,
) -> Hash:
    """Match the gateway's immutable fingerprint to the ordered local chain."""
    if (
        type(frozen_retry) is not bool
        or (frozen_retry and not third_retry)
        or type(third_retry) is not bool
        or (third_retry and not seal_retry)
        or type(seal_retry) is not bool
        or (seal_retry and not operator_retry)
        or type(operator_retry) is not bool
        or type(registered_retry) is not bool
        or (operator_retry and not registered_retry)
        or type(dispatch_retry) is not bool
        or type(citation_retry) is not bool
        or (registered_retry and not dispatch_retry)
        or (dispatch_retry and not citation_retry)
    ):
        raise PermissionError("Invalid sealed history mode.")
    if dispatch_retry:
        plan_history(reader, dispatch=True)
        if frozen_retry:
            query = frozen_history.HISTORY_QUERY
        elif third_retry:
            query = third_history.HISTORY_QUERY
        elif seal_retry:
            query = seal_history.HISTORY_QUERY
        elif operator_retry:
            query = operator_history.HISTORY_QUERY
        elif registered_retry:
            query = registered_history.HISTORY_QUERY
        else:
            query = dispatch_history.HISTORY_QUERY
    else:
        query = citation_history.HISTORY_QUERY if citation_retry else HISTORY_QUERY
    row = reader.execute(
        text(query + _CHAIN),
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
    if row is None or row[1] != owner or row[3] != ticket:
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
    return _sealed(reader, previous)[1]


def _sealed(
    reader: Connection, previous: Registration, proof: ComparisonHistory | None = None
) -> tuple[Decision, frozenset[UUID]]:
    previous.pack()
    link = previous.continuation
    if (
        link is None
        or link.recheck is None
        or link.sealed is not None
        or len(previous.targets) != 2
        or (
            proof is None
            and reader.exec_driver_sql("SHOW transaction_read_only").scalar_one()
            != "on"
        )
    ):
        raise PermissionError("Require a read-only scoped predecessor audit.")
    decision, study, sample, permits = (
        proof.original
        if proof
        else _previous(reader, link.ticket, previous.order.owner, previous.trial)
    )
    if (
        decision.ticket != link.ticket
        or decision.owner != previous.order.owner
        or study != previous.order.rules.study
        or sample != previous.targets[1].sample
        or decision.seal != previous.seal
        or decision.release != previous.deployment
        or decision.expires != previous.order.closes
        or decision.origin != link.origin
        or decision.operations != link.operations
        or decision.old != link.original_seal
    ):
        raise PermissionError("Different prior registration or sample.")
    return decision, permits


# Before any new registration, bind the interrupted case to the same SC147
# receipt. Only the first five calls have answers. The sixth retains its
# permit even though no status, usage or provider response can be inferred.
_LOOKUP = """
SELECT d.consent,t.ticket,doc->>'deployment',t.binding,d.basis,d.rights,d.carry,
       d.expires,p.study,w.sample,s.ticket,calls.permits,gap.permit
FROM gmi.evaluation_plans p
JOIN gmi.evaluation_rosters r ON r.study=p.study AND r.stopped=p.withdrawn
    AND r.owner_id=p.owner_id AND r.trial_id=p.trial_id AND cardinality(r.samples)=2
JOIN gmi.evaluation_packets k ON k.study=p.study
    AND encode(sha256(k.packet),'hex')=p.seal
CROSS JOIN LATERAL (SELECT convert_from(k.packet,'UTF8')::jsonb doc) packet
JOIN gmi.evaluation_decisions wd ON wd.study=p.study AND wd.lane=-2
    AND wd.decided=p.withdrawn
JOIN gmi.evaluation_tickets t ON t.study=p.study AND t.lane=1
    AND t.ticket::text=doc#>>'{continuation,ticket}'
JOIN gmi.evaluation_drafts d ON d.ticket=t.ticket AND d.sealed_pair
    AND NOT coalesce((to_jsonb(d)->>'lookup_retry')::boolean,false)
    AND d.approved=t.stopped AND d.expires=p.deadline
JOIN gmi.evaluation_drafts orig ON orig.ticket=:previous AND NOT orig.sealed_pair
    AND orig.rechecked19 AND orig.predecessor=d.predecessor AND orig.third_op=d.third_op
JOIN gmi.evaluation_tickets s ON s.study=p.study AND s.lane=2
    AND s.stopped=p.withdrawn AND s.opens>=t.stopped
JOIN gmi.model_queue q ON q.operation_id=s.ticket AND q.kind='experiment'
    AND q.owner_user_id=p.owner_id AND q.state='cancelled' AND q.finished_at=p.withdrawn
JOIN gmi.evaluation_source_windows w ON w.study=p.study AND w.sample=r.samples[2]
    AND w.owner_id=p.owner_id AND w.trial_id=p.trial_id AND w.approval=r.approval
    AND w.target=doc#>>'{order,selections,1,target}'
    AND w.activated_at>=s.opens AND w.stopped_at=p.withdrawn
JOIN gmi.evaluation_source_calls gap ON gap.sample=w.sample AND gap.slot=47
JOIN gmi.source_turns tr ON tr.operation_id=s.ticket AND tr.owner_user_id=p.owner_id
    AND tr.purpose='experiment' AND tr.provider='itad' AND tr.step='study-47'
    AND tr.state='cancelled' AND tr.granted_at<=gap.issued AND gap.issued<tr.lease_until
    AND tr.finished_at BETWEEN gap.issued AND p.withdrawn
    AND tr.lease_until<=clock_timestamp()
JOIN LATERAL (
    SELECT array_agg(c.permit ORDER BY c.slot) permits
    FROM gmi.evaluation_source_calls c
    LEFT JOIN gmi.evaluation_source_results j USING(permit)
    WHERE c.sample=w.sample
    HAVING array_agg(c.slot ORDER BY c.slot)=ARRAY[42,43,44,45,46,47]
       AND bool_and(c.issued BETWEEN w.activated_at AND gap.issued
           AND CASE WHEN c.slot=47 THEN j.permit IS NULL
               ELSE (j.complete AND j.status=200 AND j.cost_nano=0
                 AND j.observed BETWEEN c.issued AND gap.issued) IS TRUE END)
) calls ON true
WHERE p.owner_id=:owner AND p.trial_id=:trial AND p.seal=:prior_seal
  AND current_setting('transaction_read_only')='on'
  AND NOT (doc->'continuation' ? 'lookup_retry')
  AND doc#>>'{continuation,sealed,ticket}'=orig.ticket::text
  AND doc#>>'{continuation,sealed,seal}'=:original_seal
  AND doc#>>'{targets,1,sample}'=w.sample::text
  AND NOT EXISTS (SELECT FROM gmi.source_turns z WHERE z.operation_id=s.ticket
      AND z.state IN ('waiting','running'))
  AND NOT EXISTS (SELECT FROM gmi.evaluation_leases z
      WHERE z.ticket IN (s.ticket,t.ticket) AND z.until_at>clock_timestamp())
  AND NOT EXISTS (SELECT FROM gmi.evaluation_tickets z
      WHERE z.study=p.study AND z.lane NOT IN (1,2))
  AND NOT EXISTS (SELECT FROM gmi.evaluation_positions z
      WHERE z.ticket IN (s.ticket,t.ticket))
  AND NOT EXISTS (SELECT FROM gmi.evaluation_entries z
      WHERE z.ticket IN (s.ticket,t.ticket))
  AND NOT EXISTS (SELECT FROM gmi.evaluation_source_proposals z WHERE z.ticket=s.ticket)
  AND NOT EXISTS (SELECT FROM gmi.evaluation_source_endorsements z
      WHERE z.prior=s.binding)
  AND EXISTS (
      SELECT FROM gmi.evaluation_projections z
      WHERE z.ticket=s.ticket OR z.sample=w.sample
      HAVING array_agg(z.slot ORDER BY z.slot)=ARRAY[42,43]
         AND bool_and(z.ticket=s.ticket AND z.sample=w.sample AND z.prior=s.binding
           AND z.recorded BETWEEN w.activated_at AND gap.issued))
  AND NOT EXISTS (SELECT FROM gmi.evaluation_drafts z
      WHERE z.predecessor=d.predecessor
        AND coalesce((to_jsonb(z)->>'lookup_retry')::boolean,false)
        AND NOT coalesce((to_jsonb(z)->>'observer_retry')::boolean,false)
        AND z.ticket IS DISTINCT FROM CAST(:destination AS uuid))
  AND (CAST(:destination AS uuid) IS NULL OR EXISTS (
      SELECT FROM gmi.evaluation_plans n
      JOIN gmi.evaluation_packets nk ON nk.study=n.study
          AND encode(sha256(nk.packet),'hex')=n.seal
      WHERE n.seal=:fresh AND n.owner_id=p.owner_id AND n.trial_id=p.trial_id
        AND convert_from(nk.packet,'UTF8')::jsonb#>'{continuation,lookup_retry}'
            =CAST(:retry AS jsonb)))
"""


def _decision(old: Decision, prior_seal: Hash, row: Row[Any]) -> Decision:
    return Decision(
        request=row[0],
        owner=old.owner,
        origin=old.origin,
        ticket=row[1],
        operations=old.operations,
        old=old.old,
        seal=prior_seal,
        release=row[2],
        head=row[3],
        basis=row[4],
        rights=row[5],
        carry=row[6],
        expires=row[7],
    )


def _interrupted(
    reader: Connection,
    old: Decision,
    trial: UUID,
    permits: frozenset[UUID],
    prior_seal: Hash,
    authority: Hash,
    *,
    current: Decision | None = None,
    retry: LookupRetry | None = None,
) -> tuple[Decision, UUID, LookupRetry, frozenset[UUID]]:
    """Rebuild the exact historical decision without renewing its use or lease."""
    row = reader.execute(
        text(_LOOKUP),
        {
            "owner": old.owner,
            "trial": trial,
            "previous": old.ticket,
            "original_seal": old.seal,
            "prior_seal": prior_seal,
            "destination": current.ticket if current else None,
            "fresh": current.seal if current else None,
            "retry": retry.model_dump_json() if retry else None,
        },
    ).one_or_none()
    if row is None:
        raise PermissionError("No closed interrupted lookup.")
    decision = _decision(old, prior_seal, row)
    calls = row[11]
    all_permits = permits.union(calls)
    if (
        len(calls) != 6
        or len(all_permits) != 14
        or calls[-1] != row[12]
        or {row[9], row[10]} & all_permits
        or not checksum(authority)
        or authority in (old.key, decision.key)
    ):
        raise PermissionError("Different unresolved permit or authority.")
    observed = LookupRetry(
        prior_seal=prior_seal,
        ticket=row[10],
        sample=row[9],
        permit=row[12],
        authority=authority,
        history=inventory(all_permits),
    )
    return decision, row[8], observed, all_permits


def retry_inventory(
    reader: Connection,
    previous: Registration,
    interrupted: Registration,
    authority: Hash,
) -> tuple[LookupRetry, frozenset[UUID]]:
    """Pin all fourteen prior permits before constructing any successor."""
    interrupted.pack()
    link = interrupted.continuation
    parent = previous.continuation
    if (
        link is None
        or link.sealed is None
        or link.lookup_retry is not None
        or parent is None
        or link.sealed.ticket != parent.ticket
        or link.sealed.seal != previous.seal
        or link.paths != parent.paths
        or link.origin != parent.origin
        or link.original_seal != parent.original_seal
        or link.operations != parent.operations
        or interrupted.trial != previous.trial
        or interrupted.order.owner != previous.order.owner
        or interrupted.order.rules.study == previous.order.rules.study
        or set(interrupted.budget.samples) & set(previous.budget.samples)
        or not isinstance(authority, str)
        or not checksum(authority)
    ):
        raise PermissionError("Wrong interrupted study or missing risk decision.")
    old, permits = _sealed(reader, previous)
    decision, study, retry, total = _interrupted(
        reader, old, interrupted.trial, permits, interrupted.seal, authority
    )
    if (
        study != interrupted.order.rules.study
        or retry.sample != interrupted.targets[1].sample
        or decision.ticket != link.ticket
        or decision.release != interrupted.deployment
        or decision.head != link.sealed.binding(interrupted.seal)
        or decision.expires != interrupted.order.closes
    ):
        raise PermissionError("Different closed interrupted registration.")
    return retry, total


# Only closed proposal metadata may cross this boundary. The candidate must
# cite the old signed packet and its exact fourteen-permit lookup decision.
_UNSIGNED = """
SELECT completed.consent,n.ticket,doc->>'deployment',n.binding,completed.basis,
       completed.rights,completed.carry,completed.expires,b.study,w.sample,
       other.ticket,calls.permits,z.proof
"""
# Only a registered citation needs the three original fingerprints. The
# inspection receipt pins the capture time, which the ledger can only bound.
_CITED = """
       ,z.rights,z.prior,z.checked,z.scope,z.receipt,z.review,z.inventory,
       ARRAY(SELECT encode(d.checksum,'hex') FROM gmi.evaluation_projections d
             WHERE d.ticket=other.ticket AND d.sample=w.sample AND d.prior=z.prior
               AND d.recorded<=z.checked ORDER BY d.slot),
       (SELECT max(c.issued) FROM gmi.evaluation_source_calls c
        WHERE c.sample=w.sample),
       (SELECT d.recorded FROM gmi.evaluation_projections d
        WHERE d.ticket=other.ticket AND d.slot=47)
"""
_BINDING = (
    CLOSED
    + """
  AND b.withdrawn<=clock_timestamp() AND released<=clock_timestamp()
  AND b.owner_id=:owner AND b.trial_id=:trial AND b.seal=:prior_seal
  AND current_setting('transaction_read_only')='on'
  AND doc#>>'{continuation,sealed,seal}'=:original_seal
  AND doc#>'{continuation,lookup_retry}'=CAST(:lookup AS jsonb)
  AND EXISTS (SELECT FROM gmi.evaluation_drafts orig
      WHERE orig.ticket=:previous AND orig.rechecked19 AND NOT orig.sealed_pair
        AND doc#>>'{continuation,sealed,ticket}'=orig.ticket::text
        AND orig.predecessor=completed.predecessor AND orig.third_op=completed.third_op)
  AND NOT EXISTS (SELECT FROM gmi.evaluation_drafts x
      WHERE x.predecessor=completed.predecessor
        AND coalesce((to_jsonb(x)->>'observer_retry')::boolean,false)
        AND NOT coalesce((to_jsonb(x)->>'comparison_retry')::boolean,false)
        AND x.ticket IS DISTINCT FROM CAST(:destination AS uuid))
  AND (CAST(:destination AS uuid) IS NULL OR EXISTS (
      SELECT FROM gmi.evaluation_plans fresh
      JOIN gmi.evaluation_packets k ON k.study=fresh.study
        AND encode(sha256(k.packet),'hex')=fresh.seal
      JOIN gmi.evaluation_rosters r ON r.study=fresh.study
        AND b.withdrawn<=r.opens AND released<=r.opens
      WHERE fresh.seal=:fresh AND fresh.owner_id=b.owner_id
        AND fresh.trial_id=b.trial_id
        AND convert_from(k.packet,'UTF8')::jsonb#>'{continuation,lookup_retry}'
            =CAST(:retry AS jsonb)
        AND (CAST(:retry AS jsonb)#>'{observer,citation}' IS NULL OR (
            fresh.deadline=r.deadline AND z.checked<r.opens
            AND (CAST(:retry AS jsonb)#>>'{observer,citation,until}')::timestamptz
                =fresh.deadline
            AND convert_from(k.packet,'UTF8')::jsonb#>>'{continuation,ticket}'
                =CAST(:destination AS uuid)::text))))
"""
)


def _unsigned(
    reader: Connection,
    old: Decision,
    trial: UUID,
    permits: frozenset[UUID],
    lookup: LookupRetry,
    prior_seal: Hash,
    authority: Hash,
    *,
    current: Decision | None = None,
    retry: LookupRetry | None = None,
) -> tuple[Decision, UUID, Decision, UUID, LookupRetry, frozenset[UUID]]:
    """Independently corroborate both interruptions in one read-only snapshot."""
    observer = retry.observer if retry else None
    item = observer.citation if observer else None
    if item is not None and (current is None or item.until != current.expires):
        raise PermissionError("No matching registered citation interval.")
    row = reader.execute(
        text(_UNSIGNED + (_CITED if item else "") + _BINDING),
        {
            "owner": old.owner,
            "trial": trial,
            "previous": old.ticket,
            "original_seal": old.seal,
            "prior_seal": prior_seal,
            "lookup": lookup.model_dump_json(),
            "destination": current.ticket if current else None,
            "fresh": current.seal if current else None,
            "retry": retry.model_dump_json() if retry else None,
        },
    ).one_or_none()
    if row is None or len(row) != (23 if item else 13):
        raise PermissionError("No closed unsigned collection.")
    closed = _decision(old, prior_seal, row)
    if item is not None:
        # Compare the old rights with the original decision, not the new grant.
        # The sealed registration binds check, cutoff and the new use interval.
        if (
            tuple(row[12:21])
            != (
                item.proof,
                closed.rights,
                item.prior,
                item.checked,
                item.scope,
                item.receipt,
                item.review,
                item.inventory,
                list(item.checksums),
            )
            or row[21] is None
            or row[22] is None
            or not row[21] <= item.cutoff <= row[22] <= item.checked
        ):
            raise PermissionError("Different registered source evidence.")
    earlier, study, observed, charged = _interrupted(
        reader,
        old,
        trial,
        permits,
        lookup.prior_seal,
        lookup.authority,
        current=closed,
        retry=lookup,
    )
    total = charged.union(row[11])
    if (
        observed != lookup
        or len(row[11]) != 8
        or len(total) != 22
        or study == row[8]
        or len({old.ticket, earlier.ticket, closed.ticket}) != 3
        or {row[9], row[10], lookup.sample, lookup.ticket} & total
        or not checksum(authority)
        or authority in (old.key, earlier.key, closed.key)
    ):
        raise PermissionError("Different unsigned collection or permit inventory.")
    successor = LookupRetry(
        prior_seal=lookup.prior_seal,
        ticket=lookup.ticket,
        sample=lookup.sample,
        permit=lookup.permit,
        authority=lookup.authority,
        history=inventory(total),
        observer=ObserverRetry(
            prior_seal=prior_seal,
            ticket=row[10],
            sample=row[9],
            proposal=row[12],
            history=lookup.history,
            authority=authority,
            citation=item,
        ),
    )
    return closed, row[8], earlier, study, successor, total


def observer_inventory(
    reader: Connection,
    previous: Registration,
    interrupted: Registration,
    expired: Registration,
    authority: Hash,
) -> tuple[LookupRetry, frozenset[UUID]]:
    """Bind SC147, SC149 and SC151 before allocating the one new source route."""
    expired.pack()
    interrupted.pack()
    link, prior = expired.continuation, interrupted.continuation
    if (
        link is None
        or link.sealed is None
        or link.lookup_retry is None
        or link.lookup_retry.observer is not None
        or link.lookup_retry.prior_seal != interrupted.seal
        or prior is None
        or prior.sealed is None
        or prior.lookup_retry is not None
        or link.sealed.seal != previous.seal
        or prior.sealed.seal != previous.seal
        or link.sealed.ticket != prior.sealed.ticket
        or link.paths != prior.paths
        or link.origin != prior.origin
        or link.original_seal != prior.original_seal
        or link.operations != prior.operations
        or not expired.trial == interrupted.trial == previous.trial
        or not expired.order.owner == interrupted.order.owner == previous.order.owner
        or expired.order.approval == interrupted.order.approval
        or len({p.order.rules.study for p in (previous, interrupted, expired)}) != 3
        or len({i for p in (previous, interrupted, expired) for i in p.budget.samples})
        != 6
        or not isinstance(authority, str)
        or not checksum(authority)
        or authority in link.lookup_retry.pins
    ):
        raise PermissionError("Wrong closed study or missing independent authority.")
    old, permits = _sealed(reader, previous)
    closed, study, earlier, stopped, retry, total = _unsigned(
        reader, old, expired.trial, permits, link.lookup_retry, expired.seal, authority
    )
    if (
        old.ticket != link.sealed.ticket
        or stopped != interrupted.order.rules.study
        or retry.sample != interrupted.targets[1].sample
        or earlier.ticket != prior.ticket
        or earlier.release != interrupted.deployment
        or earlier.head != prior.sealed.binding(interrupted.seal)
        or earlier.expires != interrupted.order.closes
        or study != expired.order.rules.study
        or retry.observer is None
        or retry.observer.sample != expired.targets[1].sample
        or closed.ticket != link.ticket
        or closed.release != expired.deployment
        or closed.head != link.sealed.binding(expired.seal)
        or closed.expires != expired.order.closes
    ):
        raise PermissionError("Different closed observer registration.")
    return retry, total


# Inherited lane one is born closed without any execution or spending authority.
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


@dataclass(frozen=True, repr=False)
class Retired:
    """SC154 metadata for independent comparison with the retained strategy."""

    decision: Decision
    history: Hash
    permits: frozenset[UUID]
    scope: Hash
    receipt: Hash


def retired_inventory(
    reader: Connection, old: Decision, trial: UUID, retry: LookupRetry
) -> Retired:
    """Check the exact closed SC154 registration in a dedicated Owner snapshot."""
    retry = _before_operator(reader, old, trial, retry)
    if retry.registered_retry is not None:
        _registered(reader, old, trial, retry)
        retry = retry.model_copy(update={"registered_retry": None})
    return _retired(reader, old, trial, retry)


def _retired(
    reader: Connection, old: Decision, trial: UUID, retry: LookupRetry
) -> Retired:
    if not retry.dispatch_retry or not retry.citation_retry:
        raise PermissionError("Missing dispatch predecessor.")
    row = reader.execute(
        text(
            """
            SELECT prior_record.*
            FROM (SELECT CAST(:retry AS jsonb) pins, CAST(:owner AS uuid) who,
                CAST(:trial AS uuid) trial,transaction_timestamp() opens) replacement
            CROSS JOIN LATERAL (SELECT link155.consent,first155.ticket,
                oldpage.page->>'deployment' release,first155.binding,
                link155.basis,link155.rights,link155.carry,link155.expires,
                original155.pins->>'history',pages155.scope,pages155.receipt,
                ARRAY(SELECT c.permit FROM gmi.evaluation_source_calls c
                    WHERE c.sample=win155.sample ORDER BY c.slot)
            """
            + dispatch_history.CLOSED
            + """
              AND current_setting('transaction_read_only')='on'
              AND current_setting('transaction_isolation')='repeatable read'
              AND oldpage.page#>>'{continuation,sealed,seal}'=:original
              AND oldpage.page#>>'{continuation,sealed,ticket}'=CAST(:task AS text)
              AND EXISTS (SELECT FROM gmi.evaluation_drafts t
                  WHERE t.ticket=:task AND t.predecessor=link155.predecessor
                    AND t.third_op=link155.third_op)
            ) prior_record
            """
        ),
        dict(
            retry=retry.model_dump_json(),
            owner=old.owner,
            trial=trial,
            original=old.seal,
            task=old.ticket,
        ),
    ).one_or_none()
    if (
        row is None
        or len(row) != 12
        or any(not isinstance(pin, str) or not checksum(pin) for pin in row[8:11])
        or "0" * 64 in row[8:11]
        or not isinstance(row[11], list)
        or len(row[11]) != 4
        or any(not isinstance(p, UUID) or not p.int for p in row[11])
        or len(set(row[11])) != 4
        or retry.identities.intersection(row[11])
    ):
        raise PermissionError("No exact retired citation predecessor.")
    return Retired(
        _decision(old, retry.dispatch_retry, row),
        row[8],
        frozenset(row[11]),
        row[9],
        row[10],
    )


def _abandoned(
    reader: Connection, old: Decision, trial: UUID, retry: LookupRetry
) -> Decision:
    """Independently identify the unsigned predecessor before excluding it."""
    row = reader.execute(
        text(
            """
            SELECT prior_record.*
            FROM (SELECT CAST(:retry AS jsonb) pins, CAST(:owner AS uuid) who,
                CAST(:trial AS uuid) trial,transaction_timestamp() opens) replacement
            CROSS JOIN LATERAL (SELECT prior154.consent,inherited154.ticket,
                archived.doc->>'deployment' release,inherited154.binding,
                prior154.basis,prior154.rights,prior154.carry,prior154.expires
            """
            + citation_history.CLOSED
            + """
              AND current_setting('transaction_read_only')='on'
              AND current_setting('transaction_isolation')='repeatable read'
              AND archived.doc#>>'{continuation,sealed,seal}'=:original
              AND archived.doc#>>'{continuation,sealed,ticket}'=CAST(:task AS text)
              AND EXISTS (SELECT FROM gmi.evaluation_drafts t
                  WHERE t.ticket=:task AND t.predecessor=prior154.predecessor
                    AND t.third_op=prior154.third_op)
            ) prior_record
            """
        ),
        dict(
            retry=retry.model_dump_json(),
            owner=old.owner,
            trial=trial,
            original=old.seal,
            task=old.ticket,
        ),
    ).one_or_none()
    if row is None or not retry.citation_retry:
        raise PermissionError("No exact unsigned citation predecessor.")
    return _decision(old, retry.citation_retry, row)


def registered_inventory(
    reader: Connection, old: Decision, trial: UUID, retry: LookupRetry
) -> Decision:
    """Check the stopped registration separately before pinning its approval."""
    retry = _before_operator(reader, old, trial, retry)
    return _registered(reader, old, trial, retry)


def operator_inventory(
    reader: Connection, old: Decision, trial: UUID, retry: LookupRetry
) -> Decision:
    """Identify the one withdrawn SC156 decision without reading its payloads."""
    retry = _before_seal(reader, old, trial, retry)
    return _registered(reader, old, trial, retry, operator=True)


def seal_inventory(
    reader: Connection, old: Decision, trial: UUID, retry: LookupRetry
) -> Decision:
    """Identify SC158's signed but unsealed comparison without reading payloads."""
    retry = _before_third(reader, old, trial, retry)
    return _registered(reader, old, trial, retry, sealing=True)


def third_inventory(
    reader: Connection, old: Decision, trial: UUID, retry: LookupRetry
) -> Decision:
    """Check SC159 with the third settlement still on its original ticket."""
    plan_history(reader, dispatch=True)
    return _registered(reader, old, trial, retry, third=True)


def _frozen_ledger(
    reader: Connection, owner: UUID, approval: Hash, frozen: FrozenTransfer
) -> None:
    """Include the paid rejection in the old book, never in the executable prefix."""
    scope = {"owner": owner, "study": frozen.study, "approval": approval}
    policy = calibrated_cost_policy()
    operations = (*frozen.operations, frozen.failed)
    try:
        records = tuple(
            Record.model_validate_json(json.dumps(item, allow_nan=False))
            for item in reader.execute(text(PROJECTION), scope).scalars()
        )
        if (
            tuple(r.slot for r in records) != (4, 5, 6, 7, 8)
            or tuple(r.operation for r in records) != operations
            or tuple(r.request for r in records) != frozen.requests
            or tuple(r.response for r in records) != frozen.responses
            or any(
                r.owner != owner
                or r.study != frozen.study
                or r.approval != approval
                or r.sample != frozen.sample
                or r.state != ("invalid" if r.slot == 8 else "answered")
                or r.reconcile(policy) != (0, frozen.amounts[i])
                for i, r in enumerate(records)
            )
            or digest([frozen.seal, frozen.head, [r.binding() for r in records]])
            != frozen.ledger
        ):
            raise PermissionError("Different frozen comparison ledger.")
    except (TypeError, ValueError):
        raise PermissionError("Invalid frozen comparison charges.") from None


def frozen_inventory(
    reader: Connection,
    old: Decision,
    trial: UUID,
    retry: LookupRetry,
    frozen: FrozenTransfer,
    *,
    current: Decision | None = None,
) -> Decision:
    """Bind the closed first-lane approval and separate second-lane settlements."""
    if (
        not retry.third
        or not retry.comparison
        or not isinstance(frozen, FrozenTransfer)
        or FrozenTransfer.model_validate_json(frozen.model_dump_json()) != frozen
        or frozen.completed <= retry.third.completed
        or frozen.identities & retry.identities
        or frozen.pins & retry.pins
        or old.ticket in frozen.identities
        or (current and current.ticket in frozen.identities)
    ):
        raise PermissionError("Missing or unrelated frozen predecessor.")
    plan_history(reader, dispatch=True)
    row = reader.execute(
        text(
            """
            SELECT prior_record.*
            FROM (SELECT CAST(:retry AS jsonb) pins, CAST(:frozen AS jsonb) item,
                CAST(:owner AS uuid) who, CAST(:trial AS uuid) trial, nr.opens
                FROM (
                    SELECT transaction_timestamp() opens
                    WHERE CAST(:destination AS uuid) IS NULL
                    UNION ALL
                    SELECT roster.opens FROM gmi.evaluation_plans n
                    JOIN gmi.evaluation_packets nk ON nk.study=n.study
                        AND encode(sha256(nk.packet),'hex')=n.seal
                    JOIN gmi.evaluation_rosters roster ON roster.study=n.study
                        AND roster.deadline=n.deadline
                    WHERE n.owner_id=:owner AND n.trial_id=:trial AND n.seal=:fresh
                        AND convert_from(nk.packet,'UTF8')::jsonb->'frozen'
                            =CAST(:frozen AS jsonb)
                        AND convert_from(nk.packet,'UTF8')::jsonb#>>
                            '{continuation,ticket}'=CAST(:destination AS uuid)::text
                ) nr) replacement
            CROSS JOIN LATERAL (SELECT d.consent,first_lane.ticket,
                archived.page->>'deployment' release,first_lane.binding,
                d.basis,d.rights,d.carry,d.expires,r.approval,
                archived.page#>>'{continuation,sealed}' sealed
            """
            + frozen_history.CLOSED
            + """
              AND current_setting('transaction_read_only')='on'
              AND current_setting('transaction_isolation')='repeatable read'
              AND current_setting('TimeZone') IN ('UTC','Etc/UTC')
              AND archived.page#>>'{continuation,sealed,seal}'=:original
              AND archived.page#>>'{continuation,sealed,ticket}'=CAST(:task AS text)
              AND EXISTS (SELECT FROM gmi.evaluation_drafts t
                  WHERE t.ticket=:task AND t.predecessor=d.predecessor
                    AND t.third_op=d.third_op)
            ) prior_record
            """
        ),
        dict(
            retry=retry.model_dump_json(),
            frozen=frozen.model_dump_json(),
            owner=old.owner,
            trial=trial,
            original=old.seal,
            task=old.ticket,
            fresh=current.seal if current else None,
            destination=current.ticket if current else None,
        ),
    ).one_or_none()
    if row is None:
        raise PermissionError("No exact frozen comparison predecessor.")
    decision = _decision(old, frozen.seal, row)
    sealed = SealedTransfer.model_validate_json(row[9])
    if (
        sealed.ticket != old.ticket
        or sealed.seal != old.seal
        or decision.head != sealed.binding(frozen.seal)
        or decision.ticket in frozen.identities | retry.identities
        or decision.ticket == old.ticket
        or (current and decision.ticket == current.ticket)
    ):
        raise PermissionError("Different frozen first-lane binding.")
    _frozen_ledger(reader, old.owner, row[8], frozen)
    return decision


def _before_third(
    reader: Connection, old: Decision, trial: UUID, retry: LookupRetry
) -> LookupRetry:
    plan_history(reader, dispatch=True)
    if retry.third is not None:
        _registered(reader, old, trial, retry, third=True)
        retry = retry.model_copy(update={"third": None})
    return retry


def _before_seal(
    reader: Connection, old: Decision, trial: UUID, retry: LookupRetry
) -> LookupRetry:
    retry = _before_third(reader, old, trial, retry)
    if retry.seal_retry is not None:
        _registered(reader, old, trial, retry, sealing=True)
        retry = retry.model_copy(update={"seal_retry": None})
    return retry


def _before_operator(
    reader: Connection, old: Decision, trial: UUID, retry: LookupRetry
) -> LookupRetry:
    retry = _before_seal(reader, old, trial, retry)
    if retry.operator_retry is not None:
        _registered(reader, old, trial, retry, operator=True)
        retry = retry.model_copy(update={"operator_retry": None})
    return retry


def _registered(
    reader: Connection,
    old: Decision,
    trial: UUID,
    retry: LookupRetry,
    *,
    operator: bool = False,
    sealing: bool = False,
    third: bool = False,
) -> Decision:
    if not retry.registered_retry or not retry.dispatch_retry:
        raise PermissionError("Missing stopped registration.")
    if (
        sum((operator, sealing, third)) > 1
        or third != (retry.third is not None)
        or (third or sealing) != (retry.seal_retry is not None)
        or (operator or sealing or third) != (retry.operator_retry is not None)
    ):
        raise PermissionError("Wrong operator predecessor mode.")
    # Each frozen SQL fragment sees only its own version of the retry pins.
    seal: str | None
    if third and retry.third:
        suffix, closed, seal = "160", third_history.CLOSED, retry.third.prior_seal
    elif sealing:
        suffix, closed, seal = "159", seal_history.CLOSED, retry.seal_retry
    elif operator:
        suffix, closed, seal = "158", operator_history.CLOSED, retry.operator_retry
    else:
        suffix, closed, seal = "156", registered_history.CLOSED, retry.registered_retry
    if not seal:
        raise PermissionError("Missing operator predecessor seal.")
    row = reader.execute(
        text(
            f"""
            SELECT prior_record.*
            FROM (SELECT CAST(:retry AS jsonb) pins, CAST(:owner AS uuid) who,
                CAST(:trial AS uuid) trial,transaction_timestamp() opens) replacement
            CROSS JOIN LATERAL (SELECT link{suffix}.consent,first{suffix}.ticket,
                oldpage{suffix}.page->>'deployment' release,first{suffix}.binding,
                link{suffix}.basis,link{suffix}.rights,link{suffix}.carry,
                link{suffix}.expires
            """
            + closed
            + f"""
              AND current_setting('transaction_read_only')='on'
              AND current_setting('transaction_isolation')='repeatable read'
              AND oldpage{suffix}.page#>>'{{continuation,sealed,seal}}'=:original
              AND oldpage{suffix}.page#>>'{{continuation,sealed,ticket}}'
                  =CAST(:task AS text)
              AND EXISTS (SELECT FROM gmi.evaluation_drafts t
                  WHERE t.ticket=:task AND t.predecessor=link{suffix}.predecessor
                    AND t.third_op=link{suffix}.third_op)
            ) prior_record
            """
        ),
        dict(
            retry=retry.model_dump_json(),
            owner=old.owner,
            trial=trial,
            original=old.seal,
            task=old.ticket,
        ),
    ).one_or_none()
    if row is None:
        raise PermissionError("No exact stopped registration.")
    return _decision(old, seal, row)


type _Comparison = tuple[
    Decision, UUID, Decision, UUID, Decision, UUID, LookupRetry, frozenset[UUID]
]


@dataclass(frozen=True, repr=False)
class ComparisonHistory:
    """Committed metadata from a single Owner read. It grants no authority."""

    original: tuple[Decision, UUID, UUID, frozenset[UUID]]
    abandoned: Decision
    retired: Retired
    registered: Decision | None
    rows: _Comparison
    operator: Decision | None = None
    sealing: Decision | None = None
    third: Decision | None = None
    frozen: Decision | None = None


def _comparison(
    reader: Connection,
    old: Decision,
    trial: UUID,
    permits: frozenset[UUID],
    retry: LookupRetry,
    prefix: ComparisonPrefix,
    *,
    abandoned: Decision | None = None,
    retired: Retired | None = None,
    registered: Decision | None = None,
    operator: Decision | None = None,
    sealing: Decision | None = None,
    third: Decision | None = None,
    frozen: Decision | None = None,
    reference: SettledComparison | None = None,
    current: Decision | None = None,
) -> _Comparison:
    """Check SC152 on its own clock, then bind only the newly reviewed use."""
    observer = retry.observer
    if (
        not observer
        or not observer.citation
        or observer.citation.checked >= prefix.completed
        or prefix.collection == observer.citation.scope
        or (current and current.expires != prefix.until)
    ):
        raise PermissionError("Missing original citation or current comparison term.")
    row = comparison.read(
        reader,
        old,
        trial,
        prefix,
        current,
        retry,
        abandoned=abandoned.ticket if abandoned else None,
        retired=retired.decision.ticket if retired else None,
        **({"registered": registered.ticket} if registered else {}),
        **({"operator": operator.ticket} if operator else {}),
        **({"sealing": sealing.ticket} if sealing else {}),
        **({"third": third.ticket} if third else {}),
        **({"frozen": frozen.ticket} if frozen else {}),
    )
    paid = _decision(old, prefix.prior_seal, row)
    study = row[8]
    marker = reader.execute(
        text(_MARKER),
        {"task": paid.ticket, "study": study, "owner": old.owner, "trial": trial},
    ).one_or_none()
    if marker is None or marker[0] is not True:
        raise PermissionError("Executable or missing prior first sample.")
    # The sealed SC152 registration preserved its original deadline and 22
    # permits. Neither the new interval nor the next two calls belonged to it.
    citation = observer.citation.model_copy(update={"until": paid.expires})
    previous = retry.model_copy(
        update={
            "comparison": None,
            "citation_retry": None,
            "dispatch_retry": None,
            "registered_retry": None,
            "operator_retry": None,
            "seal_retry": None,
            "third": None,
            "history": prefix.history,
            "observer": observer.model_copy(update={"citation": citation}),
        }
    )
    lookup = previous.model_copy(update={"history": observer.history, "observer": None})
    closed, expired, earlier, stopped, observed, charged = _unsigned(
        reader,
        old,
        trial,
        permits,
        lookup,
        observer.prior_seal,
        observer.authority,
        current=paid,
        retry=previous,
    )
    total = charged.union(prefix.permits)
    if (
        observed != previous
        or (current is None and retry != previous)
        or study in (expired, stopped)
        or paid.ticket in (old.ticket, closed.ticket, earlier.ticket)
        or prefix.authority in (old.key, earlier.key, closed.key, paid.key)
        or len(total) != 24
        or total & (prefix.identities | observed.identities)
        != {retry.permit, *prefix.permits}
    ):
        raise PermissionError("Different paid predecessor or spent permits.")
    if retired is not None:
        if (
            not abandoned
            or retired.history != inventory(total)
            or retired.decision.ticket in (closed.ticket, earlier.ticket, paid.ticket)
            or retired.permits & (total | prefix.identities | observed.identities)
            or len(retired.permits) != 4
        ):
            raise PermissionError("Different retired inventory or duplicate permit.")
        total = total.union(retired.permits)
    seen = {old.ticket, earlier.ticket, closed.ticket, paid.ticket}
    if retired and abandoned:
        seen.update((abandoned.ticket, retired.decision.ticket))
    for entry, previous_link, kind in (
        (registered, retired, "comparison"),
        (operator, registered, "operator"),
        (sealing, operator, "signed"),
        (third, sealing, "paid third"),
        (frozen, third, "frozen comparison"),
    ):
        if entry:
            if not previous_link or not abandoned or entry.ticket in seen:
                raise PermissionError(f"Different stopped {kind} registration.")
            seen.add(entry.ticket)
    use = citation.model_copy(update={"until": prefix.until})
    successor = observed.model_copy(
        update={
            "history": inventory(total),
            "observer": observer.model_copy(update={"citation": use}),
            "comparison": prefix,
            "citation_retry": abandoned.seal if abandoned else None,
            "dispatch_retry": retired.decision.seal if retired else None,
            "registered_retry": registered.seal if registered else None,
            "operator_retry": operator.seal if operator else None,
            "seal_retry": sealing.seal if sealing else None,
            "third": (retry.third if current else reference) if third else None,
        }
    )
    verified = LookupRetry.model_validate_json(successor.model_dump_json())
    return paid, study, closed, expired, earlier, stopped, verified, total


def comparison_inventory(
    reader: Connection,
    previous: Registration,
    interrupted: Registration,
    expired: Registration,
    paid: Registration,
    prefix: ComparisonPrefix,
    *,
    withdrawn: Registration | None = None,
    retired: Registration | None = None,
    registered: Registration | None = None,
    operator: Registration | None = None,
    sealing: Registration | None = None,
    settled: Registration | None = None,
    third: SettledComparison | None = None,
    frozen: FrozenTransfer | None = None,
) -> tuple[LookupRetry, frozenset[UUID]]:
    """Count retained turns before linking. No current draft may exist."""
    return _inventory(
        reader,
        (previous, interrupted, expired, paid),
        prefix,
        withdrawn,
        retired,
        registered,
        operator,
        sealing,
        settled,
        third,
        frozen,
        None,
    )


def registered_comparison_inventory(
    reader: Connection,
    previous: Registration,
    interrupted: Registration,
    expired: Registration,
    paid: Registration,
    prefix: ComparisonPrefix,
    *,
    withdrawn: Registration,
    retired: Registration,
    registered: Registration | None = None,
    operator: Registration | None = None,
    sealing: Registration | None = None,
    settled: Registration | None = None,
    current: Registration,
    evidence: Evidence,
    actor: Hash,
) -> tuple[LookupRetry, frozenset[UUID]]:
    """Reconstruct the historical view only for the exact committed successor."""
    from tools.experiment_reference_operator import inspect_live_comparison

    bound = current.comparison
    if (
        not bound
        or not current.dispatch_retry
        or current.trial != paid.trial
        or current.order.owner != paid.order.owner
        or bound.model_dump(exclude={"authority", "until"})
        != prefix.model_dump(exclude={"authority", "until"})
    ):
        raise PermissionError("Different registered comparison.")
    proof = inspect_live_comparison(reader, current, evidence, actor=actor)
    return _inventory(
        reader,
        (previous, interrupted, expired, paid),
        prefix,
        withdrawn,
        retired,
        registered,
        operator,
        sealing,
        settled,
        current.third,
        current.frozen,
        proof,
    )


def _inventory(
    reader: Connection,
    packets: tuple[Registration, Registration, Registration, Registration],
    prefix: ComparisonPrefix,
    withdrawn: Registration | None,
    retired: Registration | None,
    registered: Registration | None,
    operator: Registration | None,
    sealing: Registration | None,
    settled: Registration | None,
    third: SettledComparison | None,
    frozen: FrozenTransfer | None,
    proof: ComparisonHistory | None,
) -> tuple[LookupRetry, frozenset[UUID]]:
    previous, interrupted, expired, paid = packets
    for packet in packets[1:]:
        packet.pack()
    link = paid.continuation
    if (
        not link
        or not link.sealed
        or not link.lookup_retry
        or paid.comparison is not None
        or paid.seal != prefix.prior_seal
        or paid.targets[1].sample != prefix.sample
        or link.sealed.seal != previous.seal
        or len({p.trial for p in packets}) != 1
        or len({p.order.owner for p in packets}) != 1
        or len({p.order.rules.study for p in packets}) != 4
        or len({i for p in packets for i in p.budget.samples}) != 8
    ):
        raise PermissionError("Wrong closed comparison study.")
    old, permits = _sealed(reader, previous, proof)
    if proof and (
        not withdrawn
        or not retired
        or (registered is None) != (proof.registered is None)
        or (operator is None) != (proof.operator is None)
        or (sealing is None) != (proof.sealing is None)
        or (settled is None) != (proof.third is None)
        or (frozen is None) != (proof.frozen is None)
    ):
        raise PermissionError("Incomplete registered comparison chain.")
    if not proof and retired is not None:
        plan_history(reader, dispatch=True)
    abandoned = None
    if withdrawn is not None:
        withdrawn.pack()
        closed_link = withdrawn.continuation
        if (
            not closed_link
            or not closed_link.lookup_retry
            or not withdrawn.comparison
            or closed_link.lookup_retry.citation_retry is not None
            or withdrawn.order.owner != old.owner
            or withdrawn.trial != paid.trial
            or withdrawn.comparison.model_dump(exclude={"authority", "until"})
            != prefix.model_dump(exclude={"authority", "until"})
        ):
            raise PermissionError("Unrelated unsigned citation window.")
        if proof:
            abandoned = proof.abandoned
        else:
            candidate = closed_link.lookup_retry.model_copy(
                update={"citation_retry": withdrawn.seal}
            )
            abandoned = _abandoned(reader, old, paid.trial, candidate)
        if abandoned.ticket != closed_link.ticket or abandoned.seal != withdrawn.seal:
            raise PermissionError("Different closed citation receipt.")
    spent = None
    if retired is not None:
        retired.pack()
        citation = retired.continuation
        if (
            not withdrawn
            or not abandoned
            or not citation
            or not citation.lookup_retry
            or not citation.sealed
            or citation.lookup_retry.citation_retry != withdrawn.seal
            or retired.dispatch_retry is not None
            or retired.order.owner != old.owner
            or retired.trial != paid.trial
            or not retired.comparison
            or retired.comparison.model_dump(exclude={"authority", "until"})
            != prefix.model_dump(exclude={"authority", "until"})
        ):
            raise PermissionError("Unrelated retired citation window.")
        bound = citation.lookup_retry.model_copy(
            update={"dispatch_retry": retired.seal}
        )
        spent = proof.retired if proof else _retired(reader, old, paid.trial, bound)
        if (
            spent.decision.ticket != citation.ticket
            or spent.decision.seal != retired.seal
            or spent.decision.head != citation.sealed.binding(retired.seal)
            or spent.decision.release != retired.deployment
            or spent.decision.expires != retired.order.closes
            or spent.history != citation.lookup_retry.history
        ):
            raise PermissionError("Different retired citation receipt.")
    closed_links: list[Decision] = []
    for field, entry, checked in (
        ("registered_retry", registered, proof.registered if proof else None),
        ("operator_retry", operator, proof.operator if proof else None),
        ("seal_retry", sealing, proof.sealing if proof else None),
    ):
        if entry is None:
            continue
        entry.pack()
        prior_link = entry.continuation
        if (
            not retired
            or not withdrawn
            or not prior_link
            or not prior_link.sealed
            or not prior_link.lookup_retry
            or prior_link.sealed.ticket != old.ticket
            or prior_link.sealed.seal != old.seal
            or entry.seal_retry is not None
            or (field == "seal_retry" and not operator)
            or entry.operator_retry
            != (operator.seal if field == "seal_retry" and operator else None)
            or (field != "registered_retry" and not registered)
            or entry.registered_retry
            != (registered.seal if field != "registered_retry" and registered else None)
            or entry.dispatch_retry != retired.seal
            or prior_link.lookup_retry.citation_retry != withdrawn.seal
            or entry.order.owner != old.owner
            or entry.trial != paid.trial
            or not entry.comparison
            or entry.comparison.model_dump(exclude={"authority", "until"})
            != prefix.model_dump(exclude={"authority", "until"})
        ):
            raise PermissionError("Unrelated stopped registration.")
        if proof:
            stopped_link = checked
        else:
            stopped_link = _registered(
                reader,
                old,
                paid.trial,
                prior_link.lookup_retry.model_copy(update={field: entry.seal}),
                operator=field == "operator_retry",
                sealing=field == "seal_retry",
            )
        if (
            not stopped_link
            or stopped_link.ticket != prior_link.ticket
            or stopped_link.seal != entry.seal
            or stopped_link.head != prior_link.sealed.binding(entry.seal)
            or stopped_link.release != entry.deployment
            or stopped_link.expires != entry.order.closes
        ):
            raise PermissionError("Different stopped registration receipt.")
        closed_links.append(stopped_link)
    if (settled is None) != (third is None) or (frozen and not third):
        raise PermissionError("Missing paid comparison reference.")
    frozen_decision = None
    third_decision = None
    if settled and third:
        settled.pack()
        parent = settled.continuation
        if (
            not sealing
            or not parent
            or not parent.lookup_retry
            or not parent.sealed
            or parent.sealed.ticket != old.ticket
            or parent.sealed.seal != old.seal
            or settled.third is not None
            or settled.seal_retry != sealing.seal
            or settled.seal != third.prior_seal
            or settled.targets[1].sample != third.sample
            or settled.trial != paid.trial
            or settled.order.owner != old.owner
            or not settled.comparison
            or settled.comparison.model_dump(exclude={"authority", "until"})
            != prefix.model_dump(exclude={"authority", "until"})
        ):
            raise PermissionError("Unrelated paid comparison.")
        paid_retry = parent.lookup_retry.model_copy(update={"third": third})
        third_decision = (
            proof.third
            if proof
            else third_inventory(reader, old, paid.trial, paid_retry)
        )
        if (
            not third_decision
            or third_decision.ticket != parent.ticket
            or third_decision.seal != settled.seal
            or third_decision.head != parent.sealed.binding(settled.seal)
            or third_decision.release != settled.deployment
            or third_decision.expires != settled.order.closes
        ):
            raise PermissionError("Different paid comparison receipt.")
        if frozen is not None:
            frozen_decision = (
                proof.frozen
                if proof
                else frozen_inventory(reader, old, paid.trial, paid_retry, frozen)
            )
            if (
                not frozen_decision
                or frozen_decision.seal != frozen.seal
                or frozen_decision.ticket == third_decision.ticket
            ):
                raise PermissionError("Different frozen comparison receipt.")
    rows = (
        proof.rows
        if proof
        else _comparison(
            reader,
            old,
            paid.trial,
            permits,
            link.lookup_retry,
            prefix,
            abandoned=abandoned,
            retired=spent,
            registered=closed_links[0] if registered else None,
            operator=closed_links[1] if operator else None,
            sealing=closed_links[2] if sealing else None,
            third=third_decision,
            frozen=frozen_decision,
            reference=third,
        )
    )
    saved, study, closed, earlier, gap, stopped, retry, total = rows
    for entry in (registered, operator, sealing, settled):
        if entry and (
            not entry.continuation
            or not entry.continuation.lookup_retry
            or entry.continuation.lookup_retry.history != retry.history
        ):
            raise PermissionError("Different stopped permit inventory.")
    if old.ticket != link.sealed.ticket or not retry.observer:
        raise PermissionError("Different original sealed decision.")
    for packet, decision, key, sample in (
        (interrupted, gap, stopped, retry.sample),
        (expired, closed, earlier, retry.observer.sample),
        (paid, saved, study, prefix.sample),
    ):
        prior = packet.continuation
        if (
            not prior
            or not prior.sealed
            or prior.sealed.ticket != old.ticket
            or prior.sealed.seal != previous.seal
            or prior.paths != link.paths
            or prior.origin != old.origin
            or prior.original_seal != old.old
            or prior.operations != old.operations
            or prior.ticket != decision.ticket
            or decision.seal != packet.seal
            or decision.release != packet.deployment
            or decision.head != prior.sealed.binding(packet.seal)
            or decision.expires != packet.order.closes
            or key != packet.order.rules.study
            or sample != packet.targets[1].sample
        ):
            raise PermissionError("Different historical comparison decision.")
    if proof:
        # The caller rechecks the original inspection under its old interval.
        # Keep every pin except the two explicitly scoped use fields.
        item = retry.observer.citation
        if not item or prefix.authority in (old.key, gap.key, closed.key, saved.key):
            raise PermissionError("Different historical comparison authority.")
        historical = retry.model_copy(
            update={
                "comparison": prefix,
                "observer": retry.observer.model_copy(
                    update={"citation": item.model_copy(update={"until": prefix.until})}
                ),
            }
        )
        retry = LookupRetry.model_validate_json(historical.model_dump_json())
        if retry != historical:
            raise PermissionError("Invalid comparison metadata.")
    return retry, total


def verify(
    reader: Connection, link: Transfer, decision: Decision, trial: UUID, found: bool
) -> ComparisonHistory | None:
    """Compare the original approval and permit keys before and after the write."""
    if link.sealed_of is None or link.sealed_study is None:
        raise PermissionError("Missing sealed predecessor.")
    proof = None
    original = _previous(reader, link.sealed_of, decision.owner, trial)
    old, study, _, permits = original
    if (
        old.key != link.scoped_approval
        or old.origin != decision.origin
        or old.operations != decision.operations
        or old.old != decision.old
        or study == link.sealed_study
    ):
        raise PermissionError("Different original decision.")
    retry = link.lookup_retry
    if (link.frozen is None) != (link.frozen_approval is None) or (
        link.frozen is not None
        and (not retry or not retry.comparison or not retry.third)
    ):
        raise PermissionError("Incomplete frozen comparison approval.")
    if retry is not None:
        if prefix := retry.comparison:
            sealing = None
            operator = None
            registered = None
            retired = None
            third = None
            frozen = None
            citation = retry
            if retry.third is not None:
                third = third_inventory(reader, old, trial, retry)
                if third.key != link.third_approval or third.ticket == decision.ticket:
                    raise PermissionError("Changed paid third answer approval.")
                if link.frozen is not None:
                    frozen = frozen_inventory(
                        reader, old, trial, retry, link.frozen, current=decision
                    )
                    if (
                        frozen.key != link.frozen_approval
                        or frozen.ticket in (third.ticket, decision.ticket)
                        or link.frozen.study in (study, link.sealed_study)
                    ):
                        raise PermissionError("Changed frozen comparison approval.")
                citation = citation.model_copy(update={"third": None})
            if retry.seal_retry is not None:
                sealing = _registered(reader, old, trial, citation, sealing=True)
                if (
                    sealing.key != link.seal_approval
                    or sealing.ticket == decision.ticket
                ):
                    raise PermissionError("Changed signed predecessor approval.")
                citation = citation.model_copy(update={"seal_retry": None})
            if retry.operator_retry is not None:
                operator = _registered(reader, old, trial, citation, operator=True)
                if (
                    operator.key != link.operator_approval
                    or operator.ticket == decision.ticket
                ):
                    raise PermissionError("Changed operator predecessor approval.")
                citation = citation.model_copy(update={"operator_retry": None})
            if retry.registered_retry is not None:
                registered = _registered(reader, old, trial, citation)
                if (
                    registered.key != link.registered_approval
                    or registered.ticket == decision.ticket
                ):
                    raise PermissionError("Changed stopped registration approval.")
                citation = citation.model_copy(update={"registered_retry": None})
            if retry.dispatch_retry is not None:
                retired = _retired(reader, old, trial, citation)
                if (
                    retired.decision.key != link.citation_approval
                    or retired.decision.ticket == decision.ticket
                ):
                    raise PermissionError("Changed retired citation approval.")
                # SC153 and SC154 saw only the first 24 permits. Reconstruct
                # that snapshot and verify its digest before admitting all 28.
                citation = citation.model_copy(
                    update={"history": retired.history, "dispatch_retry": None}
                )
            abandoned = None
            if retry.citation_retry is not None:
                abandoned = _abandoned(reader, old, trial, citation)
                if (
                    abandoned.key != link.comparison_approval
                    or abandoned.ticket == decision.ticket
                ):
                    raise PermissionError("Changed unsigned predecessor approval.")
            rows = _comparison(
                reader,
                old,
                trial,
                permits,
                retry,
                prefix,
                current=decision,
                abandoned=abandoned,
                retired=retired,
                registered=registered,
                operator=operator,
                sealing=sealing,
                third=third,
                frozen=frozen,
            )
            paid, prior, closed, expired, earlier, stopped, observed, permits = rows
            if found and retired and abandoned:
                proof = ComparisonHistory(
                    original,
                    abandoned,
                    retired,
                    registered,
                    rows,
                    operator,
                    sealing,
                    third,
                    frozen,
                )
            if (
                paid.key != link.observer_approval
                or closed.key != link.lookup_approval
                or prior in (study, link.sealed_study)
                or expired in (study, link.sealed_study)
                or decision.ticket in (closed.ticket, paid.ticket)
            ):
                raise PermissionError("Different paid comparison decision.")
        elif observer := retry.observer:
            lookup = retry.model_copy(
                update={"history": observer.history, "observer": None}
            )
            closed, expired, earlier, stopped, observed, permits = _unsigned(
                reader,
                old,
                trial,
                permits,
                lookup,
                observer.prior_seal,
                observer.authority,
                current=decision,
                retry=retry,
            )
            if (
                closed.key != link.lookup_approval
                or expired in (study, link.sealed_study)
                or closed.ticket == decision.ticket
            ):
                raise PermissionError("Different unsigned collection decision.")
        else:
            earlier, stopped, observed, permits = _interrupted(
                reader,
                old,
                trial,
                permits,
                retry.prior_seal,
                retry.authority,
                current=decision,
                retry=retry,
            )
        if (
            observed != retry
            or earlier.key != link.sealed_approval
            or stopped in (study, link.sealed_study)
            or earlier.ticket in (old.ticket, decision.ticket)
        ):
            raise PermissionError("Different interrupted lookup or decision.")
    if inventory(permits) != link.sealed_inventory:
        raise PermissionError("Different historical permit inventory.")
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
    return proof
