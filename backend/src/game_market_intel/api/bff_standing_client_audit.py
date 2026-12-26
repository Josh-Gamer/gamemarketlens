"""Independently reconcile a browser observation without retrieving its payload."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Connection, text

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.services.experiment_turn import Unconfirmed

from .bff_standing_delivery import challenge_pin

if TYPE_CHECKING:
    from .bff_standing_audit import AuditTarget
    from .bff_standing_preview import Preview, PreviewReadback
    from .bff_standing_selection import Selection


@dataclass(frozen=True, slots=True, repr=False)
class ClientResult:
    """Committed Operator readback. It cannot attest to itself."""

    projection: str
    received: datetime


@dataclass(frozen=True, slots=True, repr=False)
class ClientPreview:
    """The browser return and the product's original download are both required."""

    client: ClientResult
    product: PreviewReadback


_RETURN = text("""
    SELECT b.challenge,b.original,b.review,z.received,
           b.recorded AS presented,z.recorded AS confirmed
    FROM gmi.provider_presentations b
    JOIN gmi.provider_confirmations z USING(challenge)
    JOIN gmi.provider_deliveries v USING(execution_permit,ordinal,observation,parent)
    JOIN gmi.provider_tasks t USING(execution_permit,ordinal,parent)
    JOIN gmi.provider_draws d USING(execution_permit,ordinal,observation,parent)
    JOIN gmi.provider_observations o USING(execution_permit,ordinal,observation)
    JOIN gmi.provider_scopes s USING(execution_permit)
    JOIN gmi.provider_intervals i USING(execution_permit)
    WHERE b.execution_permit=:scope AND b.ordinal=:ordinal AND b.parent=:parent
      AND b.observation=:observation AND t.session_pin=d.session_pin
      AND t.lane=:lane AND t.lane=o.lane AND t.intent=:intent AND o.intent=t.intent
      AND b.receipt=:projection AND v.receipt=b.receipt AND v.recorded=:received
      AND b.expected=z.received AND b.expected<>b.receipt
      AND b.inserted_xid<>z.inserted_xid AND v.inserted_xid=z.inserted_xid
      AND b.inserted_xid<>d.inserted_xid AND z.inserted_xid IS DISTINCT FROM
          pg_current_xact_id_if_assigned()
      AND t.submitted<=o.approved AND :closed<=b.recorded
      AND b.recorded<=v.recorded AND v.recorded<=z.recorded
      AND z.recorded<least(t.deadline,o.expires,d.valid_until,i.ends,s.deadline)
      AND NOT EXISTS(SELECT FROM gmi.provider_tasks newer
                     WHERE newer.supersedes=t.parent)
""")
# Keep the installed name/profile query independent of the candidate table.
_COMPANION = text(
    _RETURN.text
    + """
      AND EXISTS(SELECT FROM gmi.provider_companion_receipts k
        WHERE k.challenge=b.challenge AND k.inserted_xid=b.inserted_xid
          AND k.manifest_id=:manifest AND k.scope_sha256=:digest
          AND NOT row_security_active('gmi.provider_companion_receipts'))
"""
)


def verify(
    conn: Connection,
    target: AuditTarget,
    result: ClientResult,
    closed: datetime,
    *,
    selection: Selection | None = None,
    preview: Preview | None = None,
) -> str:
    """Reconcile after validating the product in the same Owner snapshot."""
    if (
        (selection is not None) != target.selection
        or (preview is not None) != target.prepared
        or selection is not None
        and preview is not None
    ):
        raise Unconfirmed()
    extra: dict[str, object] = {}
    if selection is not None:
        from game_market_intel.storage.postgresql.research_trial import (
            selection_manifest,
        )

        extra.update(manifest=selection_manifest(target.parent), digest=selection.scope)
    elif preview is not None:
        extra.update(manifest=preview.permit, digest=preview.scope)
    row = conn.execute(
        _COMPANION if extra else _RETURN,
        dict(
            **extra,
            scope=target.window.permission,
            ordinal=target.ordinal,
            parent=target.parent,
            observation=target.observation,
            lane=target.lane,
            intent=target.intent,
            projection=result.projection,
            received=result.received,
            closed=closed,
        ),
    ).one()
    pin = challenge_pin(
        target.window.permission,
        target.ordinal,
        target.parent,
        target.observation,
        result.projection,
        row.original,
        row.review,
    )
    if selection is not None:
        if (
            row.review is not None
            or row.original != selection.seal
            or not selection.verified
            <= row.presented
            <= result.received
            <= row.confirmed
            < selection.expires
        ):
            raise Unconfirmed()
        pin = "2" + pin[1:]
    elif preview is not None:
        if (
            row.review is not None
            or row.original != preview.seal
            or result.projection != preview.projection
            or not preview.fetched <= row.presented <= result.received <= row.confirmed
        ):
            raise Unconfirmed()
        pin = "3" + pin[1:]
    elif (row.original is None) != (target.lane == "name") or (
        row.original is None and row.review is not None
    ):
        raise Unconfirmed()
    if pin != row.challenge:
        raise Unconfirmed()
    return digest(["standing-client-receipt-v1", row.challenge, row.received])
