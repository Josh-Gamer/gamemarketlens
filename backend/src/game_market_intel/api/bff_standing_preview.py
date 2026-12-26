"""Correlate a single prepared preview without exporting its bytes or URL."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from hashlib import sha256
from uuid import UUID

from pydantic import TypeAdapter
from sqlalchemy import Connection, text

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.publication.assets import (
    MAX_IMAGE_BYTES,
    AssetBundle,
    VisualAdmission,
    _Candidate,
)
from game_market_intel.publication.preparation_visual import prepared_grant
from game_market_intel.publication.web_images import WebImage, WebPresentation
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.storage.postgresql.standing_history import Unsettled

from .bff_provider_query import GameRead


def admission_pin(admission: VisualAdmission) -> str:
    return digest(TypeAdapter(object).dump_python(asdict(admission), mode="json"))


@dataclass(frozen=True, slots=True, repr=False)
class Preview:
    """Product commitment to a new download. No cached or empty result."""

    claim: UUID
    permit: UUID
    game: int
    scope: str
    query: str
    projection: str
    fetched: datetime
    received: int
    wire_digest: str
    safe_bytes: int
    safe_digest: str
    published_bytes: int
    published_digest: str
    kind: str

    @property
    def seal(self) -> str:
        return digest(
            ["standing-preview-v1", TypeAdapter(Preview).dump_python(self, mode="json")]
        )

    @classmethod
    def acquired(
        cls,
        pin: str,
        job: GameRead,
        item: _Candidate,
        bundle: AssetBundle,
        grant: VisualAdmission,
    ) -> Preview:
        permit, scope = job.visual_permit, job.visual_proof
        if (
            job.visual_channel != "prepared"
            or not permit
            or not scope
            or bundle.cleanup != "confirmed"
            or bundle.stopped_after != "complete"
            or bundle.last_http_status != 200
            or len(bundle.images) != 1
            or len(bundle.requests) != 5
            or dict(bundle.requests)
            != dict(
                twitch_token=1, twitch_validate=1, metadata=1, twitch_revoke=1, cdn=1
            )
        ):
            raise Unsettled()
        (image,) = bundle.images
        p = image.provenance
        if (
            p.game_id != job.game
            or (item.kind, item.asset_id, item.image_id)
            != (p.kind, p.asset_id, p.image_id)
            or p.safe_bytes != len(image.data)
            or sha256(image.data).hexdigest() != p.safe_sha256
        ):
            raise Unsettled()
        moment = datetime.fromisoformat(p.fetched_at)
        if job.rights != admission_pin(grant):
            raise Unsettled()
        # Reuse the bounded second decode at the Web boundary. No network,
        # admission consumption or durable cache lookup participates here.
        view = WebPresentation(grant, bundle)
        try:
            delivered = view.select(job.game, scope, moment, job.owner)
        finally:
            view.close()
        if delivered is None or delivered.kind != item.kind:
            raise Unsettled()
        operation = digest(["provider-draw-v1", pin, str(job.request)])
        published = delivered.data
        return cls(
            job.parent,
            permit,
            job.game,
            scope,
            job.key,
            job.receipt(operation, (item,)),
            moment,
            p.received_bytes,
            p.received_sha256,
            p.safe_bytes,
            p.safe_sha256,
            len(published),
            sha256(published).hexdigest(),
            p.kind,
        )


@dataclass(frozen=True, slots=True, repr=False)
class PreviewReadback:
    """The second commitment must come from the authorized receiving path."""

    download: Preview
    receipt: str

    @staticmethod
    def delivered(
        claim: UUID, permit: UUID, scope: str, game: int, image: WebImage, seal: str
    ) -> str:
        """Pin the actual receiver bytes to the separately frozen download."""
        return _delivery(
            seal,
            claim,
            permit,
            scope,
            game,
            image.kind,
            len(image.data),
            sha256(image.data).hexdigest(),
        )


def _delivery(
    seal: str,
    claim: UUID,
    permit: UUID,
    scope: str,
    game: int,
    kind: str,
    size: int,
    pin: str,
) -> str:
    return digest(
        [
            "preview-delivery-v1",
            seal,
            str(claim),
            str(permit),
            scope,
            game,
            kind,
            size,
            pin,
        ]
    )


# Unlike a search, the parent is the one-use image claim. Its proof stays
# inside the read-only snapshot. No call to the mutable admission function.
_CLAIM = text("""
    SELECT m.verified_at, m.expires_at
    FROM gmi.prepared_identity_visual_claims v
    JOIN gmi.joint_identity_manifests m USING(manifest_id)
    JOIN gmi.research_trial_manifests x USING(manifest_id)
    JOIN gmi.provider_draws d ON d.visual_permit=v.manifest_id
    JOIN gmi.research_trial_discovery_runs child ON child.operation_id=d.request
    WHERE d.request=:request AND d.parent=:claim AND d.purpose='image'
      AND d.visual_channel='prepared' AND d.visual_proof=:scope
      AND v.manifest_id=:permit AND v.owner_user_id=:owner AND v.game_id=:game
      AND v.scope_sha256=:scope AND v.proof->>'claim'=CAST(:claim AS text)
      AND v.proof->>'session'=CAST(child.session_id AS text)
      AND v.proof->>'credential'=encode(child.credential_digest,'hex')
      AND d.session_pin=encode(sha256(convert_to(v.proof->>'session','UTF8')),'hex')
      AND x.trial_id=:trial AND m.owner_user_id=:owner
      AND m.scope_sha256=:scope AND NOT m.revoked
      AND m.verified_at<=d.claimed AND d.claimed<=v.claimed_at
      AND v.claimed_at<=:issuing AND :fetched<=statement_timestamp()
      AND NOT row_security_active('gmi.prepared_identity_visual_claims')
      AND NOT row_security_active('gmi.joint_identity_manifests')
""")


# Return only the product's persisted commitments. The Operator supplies the
# delivery key, never the download sizes, digests or receiving product proof.
_PRODUCT = text("""
    SELECT d.parent,d.game,d.binding,b.observation,b.receipt AS projection,
           b.original,b.challenge,b.recorded AS presented,v.recorded AS delivered,
           z.recorded AS confirmed,k.manifest_id,k.scope_sha256,k.fetched,k.kind,
           k.received,k.wire_digest,k.safe_bytes,k.safe_digest,k.published_bytes,
           k.published_digest,k.product_receipt
    FROM gmi.provider_companion_receipts k
    JOIN gmi.provider_presentations b USING(challenge)
    JOIN gmi.provider_confirmations z USING(challenge)
    JOIN gmi.provider_deliveries v USING(execution_permit,ordinal,observation,parent)
    JOIN gmi.provider_draws d USING(execution_permit,ordinal,observation,parent)
    JOIN gmi.provider_tasks t USING(execution_permit,ordinal,parent)
    JOIN gmi.provider_observations o USING(execution_permit,ordinal,observation)
    JOIN gmi.provider_scopes s USING(execution_permit)
    JOIN gmi.provider_intervals i USING(execution_permit)
    JOIN gmi.provider_turn_facts a ON a.request=d.request AND a.stage='observed'
    JOIN gmi.provider_turn_facts f ON f.request=d.request AND f.stage='closed'
    JOIN gmi.joint_identity_manifests m ON m.manifest_id=k.manifest_id
    WHERE b.execution_permit=:scope AND b.ordinal=:ordinal AND b.parent=:parent
      AND m.owner_user_id=s.owner_id AND m.scope_sha256=k.scope_sha256 AND NOT m.revoked
      AND m.verified_at<=k.fetched AND z.recorded<m.expires_at
      AND z.recorded<m.verified_at+interval '15 minutes'
      AND b.receipt=:projection AND v.receipt=b.receipt AND v.recorded=:received
      AND a.proof=b.receipt AND b.review IS NULL AND b.original IS NOT NULL
      AND b.expected=z.received AND b.expected<>b.receipt
      AND t.lane='prepared' AND o.lane=t.lane AND d.visual_channel=t.lane
      AND t.intent=o.intent AND d.rights=t.intent AND t.session_pin=d.session_pin
      AND o.purpose='image' AND d.purpose=o.purpose AND o.recovery IS NULL
      AND d.slot=0 AND d.game=d.target AND d.visual_permit=k.manifest_id
      AND d.visual_proof=k.scope_sha256 AND k.inserted_xid=b.inserted_xid
      AND b.inserted_xid<>d.inserted_xid AND b.inserted_xid<>z.inserted_xid
      AND z.inserted_xid=v.inserted_xid
      AND b.inserted_xid IS DISTINCT FROM pg_current_xact_id_if_assigned()
      AND z.inserted_xid IS DISTINCT FROM pg_current_xact_id_if_assigned()
      AND t.submitted<=o.approved AND o.approved<=o.recorded AND o.recorded<=d.claimed
      AND d.claimed<=a.recorded AND a.recorded<=f.recorded AND f.recorded<=k.fetched
      AND k.fetched<=b.recorded AND b.recorded<=v.recorded AND v.recorded<=z.recorded
      AND z.recorded<least(t.deadline,o.expires,d.valid_until,i.ends,s.deadline)
      AND z.recorded<=statement_timestamp()
      AND NOT row_security_active('gmi.provider_companion_receipts')
      AND NOT EXISTS(SELECT FROM gmi.provider_tasks newer
                     WHERE newer.supersedes=t.parent)
""")


def read_product_preview(
    c: Connection,
    *,
    scope: str,
    ordinal: int,
    parent: UUID,
    projection: str,
    received: datetime,
) -> PreviewReadback:
    """Recover a confirmed receipt in the caller's read-only Owner snapshot.

    The caller still audits the draw, claim, source charges and browser return.
    No missing product evidence can be supplied by that return.
    """
    from .bff_standing_audit import _pin, audit_session
    from .bff_standing_delivery import challenge_pin

    try:
        require_utc(received)
        if (
            type(ordinal) is not int
            or not 1 <= ordinal <= 17
            or type(parent) is not UUID
            or not parent.int
            or not all(type(p) is str and _pin(p) for p in (scope, projection))
            or not audit_session(c)
        ):
            raise Unsettled()
        row = c.execute(
            _PRODUCT,
            dict(
                scope=scope,
                ordinal=ordinal,
                parent=parent,
                projection=projection,
                received=received,
            ),
        ).one()
        for at in (row.fetched, row.presented, row.delivered, row.confirmed):
            require_utc(at)
        pins = (
            row.observation,
            row.challenge,
            row.original,
            row.scope_sha256,
            row.binding,
            row.projection,
            row.wire_digest,
            row.safe_digest,
            row.published_digest,
            row.product_receipt,
        )
        sizes = (row.received, row.safe_bytes, row.published_bytes)
        if (
            type(row.parent) is not UUID
            or row.parent != parent
            or type(row.manifest_id) is not UUID
            or not row.manifest_id.int
            or row.manifest_id == parent
            or type(row.game) is not int
            or not 0 < row.game <= 2_147_483_647
            or type(row.kind) is not str
            or row.kind not in ("artwork", "screenshot", "cover")
            or not all(type(p) is str and _pin(p) for p in pins)
            or not all(type(n) is int and 0 < n <= MAX_IMAGE_BYTES for n in sizes)
            or row.projection != projection
            or row.delivered != received
            or not row.fetched <= row.presented <= received <= row.confirmed
        ):
            raise Unsettled()
        preview = Preview(
            row.parent,
            row.manifest_id,
            row.game,
            row.scope_sha256,
            row.binding,
            row.projection,
            row.fetched,
            row.received,
            row.wire_digest,
            row.safe_bytes,
            row.safe_digest,
            row.published_bytes,
            row.published_digest,
            row.kind,
        )
        pin = challenge_pin(
            scope, ordinal, parent, row.observation, projection, row.original, None
        )
        if (
            row.challenge != "3" + pin[1:]
            or preview.seal != row.original
            or row.product_receipt
            != _delivery(
                row.original,
                parent,
                preview.permit,
                preview.scope,
                preview.game,
                preview.kind,
                preview.published_bytes,
                preview.published_digest,
            )
        ):
            raise Unsettled()
        return PreviewReadback(preview, row.product_receipt)
    except Exception:
        pass
    raise Unsettled()


def verify_preview(
    c: Connection,
    readback: PreviewReadback,
    job: GameRead,
    *,
    issuing: datetime,
    closed: datetime,
    until: datetime,
) -> None:
    p = readback.download
    require_utc(p.fetched)
    if (
        p.claim != job.parent
        or p.game != job.game
        or p.query != job.key
        or p.kind not in ("artwork", "screenshot", "cover")
        or type(p.received) is not int
        or type(p.safe_bytes) is not int
        or not 0 < p.received <= MAX_IMAGE_BYTES
        or not 0 < p.safe_bytes <= MAX_IMAGE_BYTES
        or type(p.published_bytes) is not int
        or not 0 < p.published_bytes <= MAX_IMAGE_BYTES
        or not closed <= p.fetched < until
        or readback.receipt
        != _delivery(
            p.seal,
            p.claim,
            p.permit,
            p.scope,
            p.game,
            p.kind,
            p.published_bytes,
            p.published_digest,
        )
    ):
        raise Unsettled()
    row = c.execute(
        _CLAIM,
        dict(
            request=job.request,
            owner=job.owner,
            trial=job.trial,
            game=p.game,
            claim=p.claim,
            permit=p.permit,
            scope=p.scope,
            issuing=issuing,
            fetched=p.fetched,
        ),
    ).one()
    grant = prepared_grant(
        job.owner,
        p.game,
        p.scope,
        row.verified_at.astimezone(UTC),
        row.expires_at.astimezone(UTC),
    )
    if (
        admission_pin(grant) != job.rights
        or job.until > grant.ends_at
        or not grant.permits(p.game, p.scope, p.fetched, job.owner)
    ):
        raise Unsettled()
