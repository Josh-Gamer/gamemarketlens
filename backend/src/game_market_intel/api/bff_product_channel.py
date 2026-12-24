"""One committed operator observation per non-name product draw."""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import UTC, datetime
from hashlib import sha256
from uuid import UUID

from pydantic import Field
from sqlalchemy import Connection, text
from sqlalchemy.orm import Session

from game_market_intel import igdb_maintenance
from game_market_intel.authentication.business_session import current_authorization
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.services.experiment_quiescence import supports_feature
from game_market_intel.services.experiment_turn import Unconfirmed
from game_market_intel.storage.postgresql.intake_catalog import (
    DUAL_RISK,
    INTAKE_PROFILES,
)
from game_market_intel.storage.postgresql.password_authorization import (
    bind_transaction_authorization,
)
from game_market_intel.storage.postgresql.product_observation_catalog import CONTRACT
from game_market_intel.storage.postgresql.standing_catalog import (
    CONTRACT as STANDING,
)

from . import bff_standing_name as standing
from .bff_lookup_host import Host, Packet
from .bff_lookup_store import bind_report
from .bff_provider_query import GameRead, Purpose
from .bff_provider_window import Window
from .bff_standing_lanes import CompanionCheck, read_lane

_LIMIT = 98304
_ZERO = "0" * 64


class Unavailable(Unconfirmed):
    """Local expiry before SQL or a committed refusal with no prior draw."""


class Offer(Frozen):
    """The template cannot select a game. The original product must supply it."""

    window: Window
    purpose: Purpose
    ordinal: int = Field(strict=True, ge=1, le=2_147_483_647)
    previous: UUID
    result: Hash
    evidence: Packet = Field(repr=False)


def _fence(window: Window) -> str:
    if (
        window.purpose != "product"
        or window.names
        or _ZERO in (window.pin, window.authorization)
    ):
        raise Unconfirmed()
    return sha256(b"igdb-hold-v1:" + window.pin.encode("ascii")).hexdigest()


def witness(item: Offer) -> str:
    """Validate the exact approved projection without needing a live service."""
    try:
        checked = Offer.model_validate_json(item.model_dump_json(warnings="error"))
        packet = checked.evidence
        spec = packet.manifest
        spec.verify()
        scope = checked.window
        release = spec.clearance
        decision = release.decision
        ticket = spec.assignment.ticket
        if (
            type(item) is not Offer
            or checked != item
            or release.joint is not None
            or not checked.previous.int
            or checked.previous in (spec.order.request, spec.order.origin)
            or checked.result == _ZERO
            or checked.ordinal > scope.turns
            or checked.purpose not in scope.uses
            or not supports_feature(
                release.population,
                release.observation,
                release.case.request,
                checked.purpose,
            )
            or packet.search is not None
            or packet.product is not None
            or decision.purpose != "exact-windows-base-lookup-v1"
            or spec.order.subject is None
            or spec.assignment.generation != _fence(scope)
            or decision.generation != spec.assignment.generation
            or ticket.review != packet.review.key
            or decision.permission != scope.permission
            or decision.until != spec.order.deadline
            or decision.until > scope.lease_end(decision.approved)
        ):
            raise Unconfirmed()
        release.check(release.baseline, ticket, packet.review, ticket.opens, 25, 4)
        raw = checked.model_dump_json(
            exclude={"evidence": {"title", "search", "product"}}
        )
        if len(raw.encode()) > _LIMIT:
            raise Unconfirmed()
        return raw
    except Exception:
        raise Unconfirmed() from None


def register_observation(
    connection: Connection, item: Offer, *, command: UUID, approved_sha256: str
) -> None:
    """Operator only. The caller owns commit and independent readback."""
    try:
        raw = witness(item)
        if (
            not command.int
            or not connection.in_transaction()
            or sha256(raw.encode()).hexdigest() != approved_sha256
        ):
            raise Unconfirmed()
        accepted = connection.scalar(
            text(
                "SELECT gmi.provider_product_offer("
                ":command,:scope,:ordinal,:previous,:result,:pin,:wire)"
            ),
            dict(
                command=command,
                scope=item.window.permission,
                ordinal=item.ordinal,
                previous=item.previous,
                result=item.result,
                pin=approved_sha256,
                wire=raw,
            ),
        )
        if accepted is not True:
            raise Unconfirmed()
    except Exception:
        raise Unconfirmed() from None


def take(
    host: Host,
    window: Window,
    query: GameRead,
    session: UUID,
    *,
    companion_current: CompanionCheck | None = None,
    report_observation: str | None = None,
    profile_claim: Callable[[GameRead, str], None] | None = None,
    companion_claim: Callable[[GameRead, str], None] | None = None,
) -> Packet:
    """Validate a task before commit and its committed witness before dispatch."""
    try:
        proof = current_authorization()
        hold = igdb_maintenance.issuance
        serial = host.contract in (STANDING, *DUAL_RISK)
        lane = read_lane(query) if serial else None
        capture = companion_claim if companion_claim is not None else profile_claim
        if capture is not None and (
            host.contract not in INTAKE_PROFILES
            or (profile_claim is not None and lane != "profile")
            or (companion_claim is not None and lane not in ("identity", "prepared"))
        ):
            raise Unconfirmed()
        if serial:
            fence = standing.name_fence(window)
            if (
                (lane != "profile" and host.contract not in DUAL_RISK)
                or not standing.direct_session(host.engine)
                or hold.audience()
                != standing.owner_pin(host.build, host.trial, query.owner)
            ):
                raise Unconfirmed()
        else:
            fence = _fence(window)
            if hold.audience() is not None:
                raise Unconfirmed()
        now = standing._now() if serial else datetime.now(UTC)
        if (
            host.contract not in (CONTRACT, STANDING, *DUAL_RISK)
            or host.engine.echo
            or not host.engine.hide_parameters
            or host.engine.dialect.name != "postgresql"
            or "-pooler" in (host.engine.url.host or "")
            or proof is None
            or proof.owner != query.owner
            or proof.session != session
            or not session.int
            or query.trial != host.trial
            or query.purpose not in window.uses
            or not window.permits_target(query)
            or now < window.starts
            or now >= min(query.until, proof.admission_deadline)
            or not hold.matches(fence)
            or not query.parent.int
            or Window.model_validate_json(window.model_dump_json(warnings="error"))
            != window
            or GameRead.model_validate_json(query.model_dump_json(warnings="error"))
            != query
        ):
            raise Unconfirmed()
        turn = query.report_turn()
        if report_observation is not None and (serial or turn is None):
            raise Unconfirmed()

        def companion_ready() -> bool:
            return (
                lane in (None, "profile")
                or companion_current is not None
                and companion_current(query, session) is True
            )

        def checked(raw: object) -> Packet:
            if lane is None:
                raise Unconfirmed()
            return standing.checked_template(
                raw,
                window,
                fence,
                proof,
                query.trial,
                host.build,
                query.parent,
                query.request,
                lane,
                query.rights,
            )

        if not companion_ready():
            raise Unconfirmed()
        if (standing._now() if serial else now) >= window.ends:
            raise Unavailable()
        with Session(host.engine) as db, db.begin():
            bind_transaction_authorization(db, proof.owner)
            if turn is not None:
                bind_report(db, query)
                db.execute(
                    text(
                        "SELECT set_config('app.source_turn_id',:turn,true),"
                        "set_config('app.provider_use',:purpose,true)"
                    ),
                    {"turn": str(turn), "purpose": query.purpose},
                )
            function = (
                "SELECT gmi.provider_draw("
                if serial
                else "SELECT gmi.provider_product_claim("
            )
            raw = db.scalar(
                text(
                    function
                    + ":owner,:trial,:build,:fence,:scope,:parent,:request,:use_case,"
                    ":slot,:game,:target,:rights,:binding,:until,"
                    ":visual_permit,:visual_channel,:visual_proof)"
                ),
                dict(
                    owner=proof.owner,
                    trial=query.trial,
                    build=host.build,
                    fence=fence,
                    scope=window.permission,
                    parent=query.parent,
                    request=query.request,
                    use_case=query.purpose,
                    slot=query.slot,
                    game=query.game,
                    target=query.target,
                    rights=query.rights,
                    binding=query.key,
                    until=min(query.until, proof.admission_deadline),
                    visual_permit=query.visual_permit,
                    visual_channel=query.visual_channel,
                    visual_proof=query.visual_proof,
                ),
            )
            # A stale signal must not consume another job's observation.
            if report_observation is not None and raw != "no-unclaimed-offer":
                if (
                    type(raw) is not str
                    or len(raw.encode()) > _LIMIT
                    or sha256(raw.encode()).hexdigest() != report_observation
                ):
                    raise Unconfirmed()
            # Keep ill-formed offers from spending the draw. A callback alone
            # never proves that the transaction committed.
            if capture is not None and raw != "no-unclaimed-offer":
                if type(raw) is not str:
                    raise Unconfirmed()
                checked(raw)
                capture(query, raw)
        # An invalid witness or lost commit acknowledgement never authorizes
        # a second attempt. Reconcile the original claim independently.
        if type(raw) is str and raw == "no-unclaimed-offer":
            raise Unavailable()
        if current_authorization() is not proof or not hold.matches(fence):
            raise Unconfirmed()
        if lane is not None:
            item_packet = checked(raw)
            if (
                not companion_ready()
                or hold.audience()
                != standing.owner_pin(host.build, host.trial, proof.owner)
                or item_packet.manifest.order.deadline > query.until
            ):
                raise Unconfirmed()
            return item_packet
        if type(raw) is not str or len(raw.encode()) > _LIMIT:
            raise Unconfirmed()
        data = json.loads(raw)
        data["evidence"]["title"] = query.purpose
        item = Offer.model_validate_json(json.dumps(data))
        packet = item.evidence
        order = packet.manifest.order
        if (
            item.window != window
            or item.purpose != query.purpose
            or order.owner_id != proof.owner
            or order.deployment != host.build
            or order.deadline > min(query.until, proof.admission_deadline)
            or packet.scope_pin(host.trial) != window.pin
            or witness(item) != raw
            or current_authorization() is not proof
        ):
            raise Unconfirmed()
        packet.check(host.trial, datetime.now(UTC), scoped=True)
        return packet
    except Unavailable:
        raise
    except Exception:
        raise Unconfirmed() from None
