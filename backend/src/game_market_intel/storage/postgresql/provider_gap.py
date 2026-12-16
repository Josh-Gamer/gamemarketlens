"""Restricted discovery evidence for a controller assessing two liabilities.

The caller owns the authenticated read-only audit transaction, current schema,
deadline and independent comparison with the approved pins. Ordinary service
roles must not run this query. The historical discovery is trial-scoped. Never
attribute the failed parent to the owner of a different study or read a secret.
"""

from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from pydantic import Field
from sqlalchemy import Connection, text

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.storage.postgresql.evaluation_schedule import groups


class DiscoveryGap(Frozen):
    """Only irreversible references to the failed parent and its token permit."""

    version: Literal["discovery-cleanup-unconfirmed-v1"]
    trial: Hash
    parent: Hash
    permit: Hash
    accounting: Hash
    dispatched: datetime
    recovery_recorded: datetime
    parent_state: Literal["failed-closed"]
    issuance: Literal["unknown"]
    cleanup: Literal["unconfirmed"]
    attribution: Literal["possibly-shared"]
    maximum_nano: int = Field(strict=True, ge=0, le=0)

    @property
    def key(self) -> Hash:
        return digest(self.model_dump(mode="json"))

    @property
    def operation(self) -> Hash:
        return digest([self.version, self.trial, self.parent, self.permit])


# Scope the only unresolved token debit against the original recovery receipt.
# In particular, a receipt for another permit on the same parent cannot qualify.
_DISCOVERY = f"""
WITH gaps AS MATERIALIZED (
    SELECT permit_id,operation_id,trial_id,request_key,dispatched_at,maximum_bytes,
           completed,response_observed,received_bytes
    FROM gmi.research_trial_discovery
    WHERE provider='igdb' AND (NOT completed OR NOT response_observed)
    LIMIT 2
), pending AS MATERIALIZED (
    SELECT c.permit,c.issued,c.sample,c.slot,z.permit IS NULL AS missing
    FROM gmi.evaluation_source_calls c
    JOIN (VALUES {groups()}) g(first_pos,last_pos,supplier,seconds)
      ON c.slot BETWEEN g.first_pos AND g.last_pos AND g.supplier='igdb'
    LEFT JOIN gmi.evaluation_source_results z USING(permit)
    WHERE z.permit IS NULL OR NOT z.complete
       OR (c.slot=g.last_pos AND z.status<>200)
       OR (c.slot=g.first_pos AND NOT EXISTS (
           SELECT FROM gmi.evaluation_source_calls cleanup
           WHERE cleanup.sample=c.sample AND cleanup.slot=g.last_pos))
    LIMIT 2
)
SELECT encode(sha256(convert_to(d.operation_id::text,'UTF8')),'hex') AS parent,
       encode(sha256(convert_to(d.permit_id::text,'UTF8')),'hex') AS permit,
       x.snapshot_sha256 AS accounting,
       d.dispatched_at,x.recorded_at
FROM gaps d
JOIN gmi.research_trial_discovery_runs r USING(operation_id,trial_id)
JOIN gmi.discovery_recovery_receipts x USING(operation_id)
JOIN gmi.evaluation_source_windows w ON w.trial_id=d.trial_id
JOIN pending c ON c.sample=w.sample
JOIN gmi.lookup_orders o ON o.origin=c.permit AND o.owner_id=w.owner_id
WHERE (SELECT count(*) FROM gaps)=1 AND (SELECT count(*) FROM pending)=1
  AND w.owner_id=:owner AND w.trial_id=:trial AND o.application=:app
  AND c.permit=:origin AND c.slot=17 AND c.missing AND c.permit<>d.permit_id
  AND NOT EXISTS (SELECT FROM gmi.evaluation_source_calls later
                  WHERE later.sample=c.sample AND later.slot BETWEEN 18 AND 20)
  AND w.activated_at<=c.issued AND c.issued<=w.stopped_at
  AND d.request_key='token' AND d.completed AND NOT d.response_observed
  AND d.received_bytes IS NULL AND d.dispatched_at<c.issued
  AND r.closed AND r.failed AND r.admitted_at<=d.dispatched_at
  AND x.recorded_at BETWEEN d.dispatched_at AND statement_timestamp()
  AND x.residual='token_cleanup_unproven'
  AND x.snapshot_sha256<>repeat('0',64)
  AND x.snapshot @> jsonb_build_object(
      'version','discovery-recovery-snapshot-v1','trial_id',d.trial_id,
      'operation_id',d.operation_id,'closed',true,'failed',true,
      'permits',jsonb_build_array(jsonb_build_object(
          'permit_id',d.permit_id,'provider','igdb','request_key','token',
          'dispatched_at_us',floor(extract(epoch FROM d.dispatched_at)*1000000)::bigint,
          'maximum_bytes',d.maximum_bytes,'completed',true,
          'response_observed',false,'received_bytes',NULL)))
  AND NOT EXISTS (
      SELECT FROM gmi.research_trial_discovery u
      WHERE u.operation_id=d.operation_id AND u.provider='igdb'
        AND u.permit_id<>d.permit_id)
"""

_TABLES = (
    "research_trial_discovery",
    "research_trial_discovery_runs",
    "discovery_recovery_receipts",
    "evaluation_source_calls",
    "evaluation_source_results",
    "evaluation_source_windows",
    "lookup_orders",
)
_READ = text(
    _DISCOVERY
    + " AND current_setting('transaction_read_only')='on'"
    + " AND current_setting('transaction_isolation')='repeatable read'"
    + "".join(
        f" AND NOT pg_catalog.row_security_active('gmi.{table}'::regclass)"
        for table in _TABLES
    )
)


def discovery_gap(
    connection: Connection,
    *,
    owner: UUID,
    trial: UUID,
    application: str,
    origin: UUID,
) -> DiscoveryGap:
    """Return exactly one non-identifying record, never an authority to send."""
    if not connection.in_transaction():
        raise PermissionError("An independent audit transaction is required.")
    row = connection.execute(
        _READ, dict(owner=owner, trial=trial, app=application, origin=origin)
    ).one_or_none()
    if row is None:
        raise PermissionError("Discovery exposure is not independently bound.")
    return DiscoveryGap(
        version="discovery-cleanup-unconfirmed-v1",
        trial=digest(str(trial)),
        parent=row.parent,
        permit=row.permit,
        accounting=row.accounting,
        dispatched=row.dispatched_at.astimezone(UTC),
        recovery_recorded=row.recorded_at.astimezone(UTC),
        parent_state="failed-closed",
        issuance="unknown",
        cleanup="unconfirmed",
        attribution="possibly-shared",
        maximum_nano=0,
    )
