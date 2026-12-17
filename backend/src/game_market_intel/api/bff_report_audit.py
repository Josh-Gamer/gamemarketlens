"""Independent accounting of one closed report-owned profile.

The authorized Owner supplies a fresh read-only snapshot after the original
scheduler finishes. This is not authority to start a turn, approve the next
one, charge twice, retry an operation or declare an entire report delivered.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
from typing import Literal
from uuid import UUID, uuid5

from sqlalchemy import Connection, text

from game_market_intel.identity.discovery_recovery import _CAPS
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest

from .bff_product_channel import Offer, witness
from .bff_report_channel import Received, task_key
from .bff_standing_audit import AuditUnconfirmed, audit_session, verify_closure

# The operator supplies the reviewed witness independently. Do not fetch a
# session, credential digest, token, raw query or result body for this check.
_LINK = text("""
    SELECT d.binding,d.request,d.session_pin,d.claimed,u.expires,o.operation,
           EXISTS (SELECT FROM gmi.provider_scope_stops z
                   WHERE z.execution_permit=s.execution_permit) AS stopped
    FROM gmi.provider_product_claims d
    JOIN gmi.provider_product_observations u USING(execution_permit,ordinal)
    JOIN gmi.provider_scopes s USING(execution_permit)
    JOIN gmi.provider_turn_reviews r
      ON r.execution_permit=d.execution_permit AND r.request=d.request
    JOIN gmi.provider_turn_orders o ON o.request=d.request
    JOIN gmi.provider_turn_cells cell ON cell.request=d.request
    JOIN gmi.research_trial_discovery_runs child ON child.operation_id=d.request
    JOIN gmi.source_turns q ON q.request_id=r.queue_id
    WHERE d.execution_permit=:permission AND d.ordinal=:ordinal
      AND u.observation=:observation AND u.actor=s.actor
      AND encode(sha256(convert_to(u.witness,'UTF8')),'hex')=u.observation
      AND u.approved<=u.recorded AND u.recorded<=d.claimed AND d.claimed<u.expires
      AND u.inserted_xid<>d.inserted_xid AND d.inserted_xid<>o.inserted_xid
      AND u.previous=:previous AND u.previous_proof=:previous_proof
      AND r.previous=u.previous AND u.purpose=:purpose AND d.purpose=u.purpose
      AND r.use_case=d.purpose AND d.parent=:parent AND r.operation_id=d.parent
      AND d.report_turn=:turn AND d.report_turn=r.queue_id
      AND d.report_grant IS NOT DISTINCT FROM r.joint_grant
      AND d.game=:game AND d.target=:target AND d.game=o.subject
      AND d.request=:child AND d.slot=:slot
      AND d.valid_until>=u.expires AND s.owner_id=:owner AND o.owner_id=s.owner_id
      AND s.deployment=:build AND o.deployment=s.deployment
      AND s.application=:app AND s.origin=:origin AND o.origin=s.origin
      AND o.application=s.application AND o.authorized=u.approved
      AND o.deadline=u.expires AND cell.envelope IS NULL
      AND q.operation_id=d.parent AND q.purpose='report' AND q.provider='igdb'
      AND q.step=:step AND r.source_step=q.step AND q.state='finished'
      AND q.owner_user_id=:owner AND q.session_id=child.session_id
      AND q.credential_digest=child.credential_digest
      AND child.trial_id=:trial AND child.owner_user_id=:owner
      AND child.closed AND NOT child.failed
      AND d.session_pin=encode(sha256(convert_to(child.session_id::text,'UTF8')),'hex')
""")

# Only four supplier permits count. The parent records are mirrors of them.
_CALLS = text("""
    SELECT d.request_key,d.maximum_bytes,d.received_bytes,f.stage,
      d.completed AND d.response_observed AND d.provider='igdb'
        AND d.trial_id=:trial AND f.request=:child AS complete,
      CASE WHEN r.use_case='ordinary' THEN EXISTS (
        SELECT FROM gmi.joint_source_permits p WHERE p.permit_id=d.permit_id
          AND p.run_id=r.operation_id AND p.grant_id=r.joint_grant
          AND p.owner_user_id=:owner AND p.stream='igdb' AND p.completed
          AND p.response_observed AND p.request_key=d.request_key
          AND p.maximum_bytes=d.maximum_bytes AND p.received_bytes=d.received_bytes)
      ELSE (SELECT count(*)=1 AND bool_and(
            e->>'state'='settled' AND e->>'spent_usd_nano'='0'
            AND e#>>'{observation,body_complete}'='true'
            AND e#>>'{observation,status_code}'='200'
            AND e#>>'{observation,received_bytes}'=d.received_bytes::text
            AND e#>>'{call,response_bytes}'=d.maximum_bytes::text)
        FROM gmi.competition_collection_runs c,
          jsonb_array_elements(c.collection_receipts) e
        WHERE c.run_id=r.operation_id AND c.owner_user_id=:owner
          AND e#>>'{call,call_id}'=substr(r.source_step,13)||'-'||d.request_key)
      END AS mirrored
    FROM gmi.research_trial_discovery d
    JOIN gmi.provider_turn_reviews r ON r.request=d.operation_id
    LEFT JOIN gmi.provider_turn_facts f ON f.permit=d.permit_id
    WHERE d.operation_id=:child ORDER BY f.ordinal
""")


@dataclass(frozen=True, repr=False)
class ReportAudit:
    receipt: str
    closed: datetime
    calls: int
    reserved: int
    received: int
    stopped: bool


@dataclass(frozen=True, repr=False)
class ReportTarget:
    """Expected parent and identity come from the admitted task, not its output."""

    offer: Offer
    trial: UUID
    parent: UUID
    game: int
    target: int

    def check(self, c: Connection, event: Received) -> ReportAudit:
        try:
            return self._check(c, event)
        except Exception:
            pass
        raise AuditUnconfirmed("Report audit incomplete.")

    def _check(self, c: Connection, event: Received) -> ReportAudit:
        item = self.offer
        w, purpose = item.window, item.purpose
        order = item.evidence.manifest.order
        joint = purpose == "ordinary"
        if (
            purpose not in ("ordinary", "discovery", "reference")
            or type(self.game) is not int
            or type(self.target) is not int
            or not self.game > 0
            or not self.target > 0
            or (purpose == "reference") != (self.target != self.game)
            or type(event) is not Received
            or Received.model_validate_json(event.model_dump_json()) != event
            or event.notice.observation != sha256(witness(item).encode()).hexdigest()
            or item.evidence.scope_pin(self.trial) != w.pin
            or not audit_session(c)
        ):
            raise AuditUnconfirmed()
        slot = 0 if joint else self.game
        turn = uuid5(self.parent, "igdb" if joint else f"competition:igdb-{self.game}")
        child = uuid5(self.parent, f"igdb-ordinary-v1/{purpose}/{slot}")
        args = dict(
            owner=order.owner_id,
            trial=self.trial,
            parent=self.parent,
            permission=w.permission,
            ordinal=item.ordinal,
            previous=item.previous,
            previous_proof=item.result,
            observation=event.notice.observation,
            build=order.deployment,
            app=order.application,
            origin=order.origin,
            purpose=purpose,
            turn=turn,
            step="igdb" if joint else f"competition-igdb-{self.game}",
            game=self.game,
            target=self.target,
            slot=slot,
            child=child,
        )
        row = c.execute(_LINK, args).one()
        if (
            row.request != child
            or row.operation != digest(["provider-draw-v1", w.pin, str(child)])
            or type(row.stopped) is not bool
            or event.notice.task.key
            != task_key(
                w.permission,
                order.deployment,
                order.owner_id,
                self.trial,
                row.session_pin,
                self.parent,
                turn,
                child,
                row.binding,
            )
        ):
            raise AuditUnconfirmed()
        closure = verify_closure(c, child, event.proof, row.claimed, row.expires)
        calls = c.execute(_CALLS, args).all()
        reserved = received = 0
        keys: tuple[Literal["token", "validate", "games", "revoke"], ...] = (
            "token",
            "validate",
            "games",
            "revoke",
        )
        for entry, key, stage in zip(
            calls,
            keys,
            ("issuing", "validating", "querying", "revoking"),
            strict=True,
        ):
            cap = 262144 if joint and key == "games" else _CAPS[key][1]
            if (
                entry.request_key != key
                or entry.stage != stage
                or entry.complete is not True
                or entry.mirrored is not True
                or entry.maximum_bytes != cap
                or type(entry.received_bytes) is not int
                or not int(key == "games") <= entry.received_bytes <= cap
            ):
                raise AuditUnconfirmed()
            reserved += cap
            received += entry.received_bytes
        return ReportAudit(
            event.key, closure.closed, len(calls), reserved, received, row.stopped
        )
