"""Check selection and original companion charges in the same Owner snapshot."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID, uuid5

from sqlalchemy import Connection, text

from game_market_intel.identity.discovery_recovery import DiscoveryPermitReceipt
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.storage.postgresql.research_trial import selection_manifest
from game_market_intel.storage.postgresql.standing_history import Unsettled

from .bff_standing_preparation import COMPANIONS, STEPS, companion_id


# Only commitments and public product metadata. No raw query, title, projection
# or session proof can be returned by this audit.
@dataclass(frozen=True, slots=True, repr=False)
class Selection:
    parent: UUID
    game: int
    query: str
    projection: str
    revision: int
    scope: str
    verified: datetime
    expires: datetime
    calls: int

    @property
    def seal(self) -> str:
        return digest(
            [
                "standing-selection-v1",
                str(self.parent),
                self.game,
                self.query,
                self.projection,
                self.revision,
                self.scope,
                self.verified.isoformat(),
                self.expires.isoformat(),
                self.calls,
            ]
        )


# Read commitments directly. The product manifest reader can renew a grant.
_MANIFEST = text("""
    SELECT a.revision,m.scope_sha256 AS scope,m.verified_at,m.expires_at
    FROM gmi.joint_identity_manifests m
    JOIN gmi.research_trial_manifests a USING(manifest_id)
    WHERE a.trial_id=:trial AND m.manifest_id=:manifest AND m.owner_user_id=:owner
      AND NOT m.revoked AND a.revision>0
      AND m.scope#>>'{research_object,canonical_source}'='IGDB'
      AND m.scope#>>'{research_object,canonical_source_id}'=:game
      AND m.scope#>>'{research_object,revision}'=CAST(a.revision AS text)
      AND m.verified_at>=:closed AND m.verified_at<:until
      AND m.verified_at<=statement_timestamp() AND m.expires_at>m.verified_at
""")

# A scheduled source can close before dispatch. Reject an unfinished child
# even if there is no permit. An absent operation grants no successful call.
_AUX = text("""
    WITH requested(operation_id,provider,turn) AS (
        VALUES (CAST(:wiki AS uuid),'wikidata',CAST(:wiki_turn AS uuid)),
               (CAST(:critic AS uuid),'opencritic',CAST(:critic AS uuid)),
               (CAST(:prices AS uuid),'itad',CAST(:prices AS uuid))
    )
    SELECT x.operation_id,x.provider,d.permit_id,d.request_key,d.maximum_bytes,
           d.completed,d.response_observed,d.received_bytes,
           CAST(extract(epoch FROM d.dispatched_at)*1000000 AS bigint) AS at_us,
           (r.trial_id=:trial AND r.owner_user_id=:owner AND r.closed AND NOT r.failed
            AND r.session_id=p.session_id AND r.credential_digest=p.credential_digest
            AND r.admitted_at BETWEEN :closed AND :verified
            AND (q.request_id IS NULL OR (
                q.owner_user_id=:owner AND q.purpose='prepare' AND q.step='primary'
                AND q.provider=x.provider AND q.request_id=x.turn
                AND q.session_id=p.session_id
                AND q.credential_digest=p.credential_digest
                AND q.finished_at BETWEEN r.admitted_at AND :verified
                AND ((q.state='finished' AND q.granted_at IS NOT NULL)
                     OR (d.permit_id IS NULL AND (
                         (q.state IN ('expired','cancelled') AND q.granted_at IS NULL)
                         OR (q.state='cancelled' AND q.finished_at
                             BETWEEN q.granted_at AND q.lease_until))))))
            AND (d.permit_id IS NULL OR (d.trial_id=:trial AND d.provider=x.provider
                AND q.request_id IS NOT NULL AND d.dispatched_at>=q.granted_at
                AND d.dispatched_at<=q.finished_at))) AS confirmed
    FROM requested x
    JOIN gmi.research_trial_discovery_runs r USING(operation_id)
    JOIN gmi.research_trial_discovery_runs p ON p.operation_id=:parent
    LEFT JOIN gmi.source_turns q ON q.operation_id=x.operation_id
    LEFT JOIN gmi.research_trial_discovery d ON d.operation_id=x.operation_id
    ORDER BY x.provider,d.dispatched_at
""")


def read_selection(
    c: Connection,
    *,
    parent: UUID,
    trial: UUID,
    owner: UUID,
    game: int,
    query: str,
    projection: str,
    closed: datetime,
    until: datetime,
) -> tuple[Selection, int, int]:
    """Rebuild the commitment from the draw, manifest and actual permits.

    Caller must compare the returned seal with the original before use.
    A reissued manifest is not evidence of the prior delivery.
    """
    record = c.execute(
        _MANIFEST,
        dict(
            trial=trial,
            owner=owner,
            manifest=selection_manifest(parent),
            game=str(game),
            closed=closed,
            until=until,
        ),
    ).one()
    verified = record.verified_at.astimezone(UTC)
    expires = record.expires_at.astimezone(UTC)
    if (
        type(record.revision) is not int
        or record.revision <= 0
        or not closed <= verified < until
        or expires <= verified
    ):
        raise Unsettled()
    wiki = companion_id(parent, "wikidata")
    rows = c.execute(
        _AUX,
        dict(
            wiki=wiki,
            wiki_turn=uuid5(wiki, "wikidata:primary"),
            critic=companion_id(parent, "opencritic"),
            prices=companion_id(parent, "itad"),
            parent=parent,
            owner=owner,
            trial=trial,
            closed=closed,
            verified=verified,
        ),
    ).all()
    seen: set[str] = set()
    permits: set[UUID] = set()
    reserved = received = 0
    for row in rows:
        if (
            row.confirmed is not True
            or row.provider not in COMPANIONS
            or row.operation_id != companion_id(parent, row.provider)
        ):
            raise Unsettled()
        if row.permit_id is None:
            continue
        call = DiscoveryPermitReceipt(
            permit_id=row.permit_id,
            provider=row.provider,
            request_key=row.request_key,
            maximum_bytes=row.maximum_bytes,
            dispatched_at_us=row.at_us,
            completed=row.completed,
            response_observed=row.response_observed,
            received_bytes=row.received_bytes,
        )
        if (
            call.permit_id in permits
            or call.request_key in seen
            or call.request_key not in STEPS
            or not call.response_observed
            or call.received_bytes is None
        ):
            raise Unsettled()
        permits.add(call.permit_id)
        seen.add(call.request_key)
        reserved += call.maximum_bytes
        received += call.received_bytes
    selection = Selection(
        parent,
        game,
        query,
        projection,
        record.revision,
        record.scope,
        verified,
        expires,
        4 + len(seen),
    )
    return selection, reserved, received
