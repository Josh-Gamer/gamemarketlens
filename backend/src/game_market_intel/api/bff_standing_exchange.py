"""Commit a login-bound task and acknowledge actual product projections.

No observer authority, polling or source transport. A failed commit must be
resolved from the independent Operator and Owner views. Neither write retries.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from threading import Lock
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from game_market_intel import igdb_maintenance
from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
    current_authorization,
)
from game_market_intel.daily_product_usage import require_utc
from game_market_intel.identity.discovery_observation import emit_discovery
from game_market_intel.identity.game_match_models import GameIdentityMatchResolveData
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.services.experiment_turn import Unconfirmed
from game_market_intel.sources.database_failure_diagnostics import (
    database_failure_label,
    database_failure_state,
)
from game_market_intel.sources.igdb_game_profile import ProjectedIgdbGameProfile
from game_market_intel.storage.postgresql.intake_catalog import INTAKE_PROFILES
from game_market_intel.storage.postgresql.password_authorization import (
    bind_transaction_authorization,
)

from . import bff_standing_delivery as delivery
from . import bff_standing_name as names
from .bff_choice_qualification import NativeCheck, inspect_list
from .bff_profile_models import ProfileRequest
from .bff_profile_projection import project
from .bff_provider_query import GameRead
from .bff_provider_window import Discovery
from .bff_search_admission import Key
from .bff_standing_audit import _pin
from .bff_standing_lanes import LANES, WRITE_MARGIN, Lane, read_lane
from .bff_standing_preview import PreviewReadback, _delivery
from .bff_standing_result import NameResult
from .bff_standing_selection import Selection

_START = text(
    "SELECT gmi.provider_submit_task(:owner,:trial,:build,:scope,:decision,"
    ":parent,:lane,:intent,:deadline)"
)
_PRESENT = text(
    "SELECT gmi.provider_present_task(:owner,:trial,:build,:scope,:decision,"
    ":parent,:intent,:observation,:receipt,:original,:review,:challenge,:expected)"
)
_PRESENT_COMPANION = text(
    "SELECT gmi.provider_present_companion(:owner,:trial,:build,:scope,:decision,"
    ":parent,:intent,:observation,:receipt,:original,:review,:challenge,:expected,"
    ":manifest,:manifest_digest,:fetched,:kind,:received,:wire,:safe_bytes,:safe,"
    ":published_bytes,:published,:product)"
)
_FINISH = text(
    "SELECT gmi.provider_receive_task(:owner,:trial,:build,:scope,:decision,"
    ":parent,:intent,:observation,:receipt)"
)
type Delivery = NameResult | ProjectedIgdbGameProfile | Selection | PreviewReadback


def _binding(
    display: delivery.IdentityDisplay | delivery.PreviewDisplay,
    result: Delivery,
) -> dict[str, object]:
    """Retain only the original verification inputs from this product receipt."""
    if type(display) is delivery.IdentityDisplay and type(result) is Selection:
        manifest = display.manifest
        image = None
        receipt = None
    elif type(display) is delivery.PreviewDisplay and type(result) is PreviewReadback:
        manifest = display.item.manifest
        image = result.download
        receipt = result.receipt
    else:
        raise Unconfirmed()
    return dict(
        manifest=manifest.manifest_id,
        manifest_digest=manifest.scope.sha256,
        fetched=image.fetched if image else None,
        kind=image.kind if image else None,
        received=image.received if image else None,
        wire=image.wire_digest if image else None,
        safe_bytes=image.safe_bytes if image else None,
        safe=image.safe_digest if image else None,
        published_bytes=image.published_bytes if image else None,
        published=image.published_digest if image else None,
        product=receipt,
    )


@dataclass(slots=True, repr=False)
class ExchangeTrace:
    """Observe local boundaries without inferring server receipt or retry rights."""

    action: str
    stage: str = "bindings"
    transaction: str = "not_started"
    first: dict[str, object] = field(default_factory=dict)

    @contextmanager
    def observe(self) -> Iterator[None]:
        try:
            yield
        except Exception as error:
            try:
                self._capture(error)
            except Exception:
                pass
            raise

    def _capture(self, error: Exception) -> None:
        if self.first:
            return
        reason = "unexpected"
        if isinstance(error, Unconfirmed):
            reason = "unconfirmed"
        elif isinstance(error, SessionAuthorizationRequired):
            reason = "session_required"
        elif isinstance(error, TimeoutError):
            reason = "timeout"
        elif isinstance(error, DBAPIError):
            reason = "database"
        self.first.update(
            {self.action + "_stage": self.stage},
            transaction=self.transaction,
            reason=reason,
        )
        if self.action == "wait" and not isinstance(error, DBAPIError):
            try:
                # The listener uses a driver cursor directly. Keep its codebook
                # identical to that of wrapped database failures.
                from psycopg import Error

                if isinstance(error, Error):
                    self.first["reason"] = "database"
                    error = DBAPIError(None, None, error)
            except Exception:
                pass
        for name, read in (
            ("database", database_failure_label),
            ("sqlstate", database_failure_state),
        ):
            try:
                self.first[name] = read(error)
            except Exception:
                self.first[name] = None

    def report(self, error: Exception) -> None:
        try:
            self._capture(error)
            emit_discovery(self.first)
        except Exception:
            # An unavailable observer cannot reopen a one-shot operation.
            pass


@dataclass(frozen=True, repr=False)
class Job:
    source: Discovery
    request: Key | GameRead
    session: UUID
    deadline: datetime
    current: Callable[[], bool]
    selection: tuple[str, str] | None = None
    qualification: tuple[str, str] | None = None
    selection_end: datetime | None = None
    _start: Lock = field(default_factory=Lock, init=False, compare=False)

    def _bindings(self) -> tuple[Lane, dict[str, object]]:
        host, window = self.source.controller, self.source.window
        proof = current_authorization()
        request = self.request
        hold = igdb_maintenance.issuance
        require_utc(self.deadline)
        now = names._now()
        if (
            host.contract not in INTAKE_PROFILES
            or proof is None
            or proof.session != self.session
            or not proof.session.int
            or host.trial != request.trial
            or not names.direct_session(host.engine)
            or host.engine.echo
            or not host.engine.hide_parameters
            or self.source.reserved is not None
            or not hold.matches(names.name_fence(window))
            or hold.audience() != names.owner_pin(host.build, host.trial, proof.owner)
            or self.source.active() is not True
            or self.current() is not True
            or not window.starts <= now < self.deadline
            or self.deadline
            > min(window.ends, proof.admission_deadline, now + timedelta(minutes=10))
        ):
            raise Unconfirmed()
        lane: Lane
        if type(request) is Key:
            if request.proof is not proof or request.build != host.build:
                raise Unconfirmed()
            lane, parent, intent = "name", request.operation, request.name
        elif type(request) is GameRead:
            lane = read_lane(request)
            if (
                request.owner != proof.owner
                or request.until < self.deadline
                or not window.permits_target(request)
                or GameRead.model_validate_json(request.model_dump_json()) != request
                or lane not in ("profile", "identity", "prepared")
                or lane != "profile"
                and (
                    self.source.companion_current is None
                    or self.source.companion_current(request, self.session) is not True
                    or current_authorization() is not proof
                    or names._now() >= self.deadline
                )
            ):
                raise Unconfirmed()
            parent, intent = request.parent, request.rights
        else:
            raise Unconfirmed()
        if LANES[lane] not in window.uses or not parent.int:
            raise Unconfirmed()
        relay = self.source.choice_relay
        if (self.selection is not None) != (relay is not None and lane == "profile"):
            raise Unconfirmed()
        if (self.qualification is not None) != (
            relay is not None and lane == "profile" and relay.needs_qualification
        ):
            raise Unconfirmed()
        if relay is not None and (
            lane not in ("name", "profile")
            or not delivery.requires_client(host.contract, lane)
            or not relay.matches(proof.owner, host.trial, host.build)
        ):
            raise Unconfirmed()
        if relay is not None and type(request) is Key:
            relay.tenth_name(self.session, request.name)
        return lane, dict(
            owner=proof.owner,
            trial=host.trial,
            build=host.build,
            scope=window.permission,
            decision=window.authorization,
            parent=parent,
            intent=intent,
        )

    def _require_offer_room(self, remaining: Callable[[], float] | None) -> None:
        # Reserve the receiver's full pre-write allowance.
        # Its 54 s in-transaction check applies only once writing has begun.
        if self.source.choice_relay is not None and self.source.controller.contract in (
            "gml-security-v180-standing-resume",
            "gml-security-v181-standing-reentry",
            "gml-security-v182-standing-return",
            "gml-security-v183-position-zero",
            "gml-security-v184-standing-tenth",
            "gml-security-v185-standing-eleventh",
            "gml-security-v186-standing-twelfth",
            "gml-security-v187-standing-successions",
            "gml-security-v188-standing-expired",
            "gml-security-v189-standing-replacement",
        ):
            now = names._now()
            reserve = WRITE_MARGIN
            if (
                remaining is None
                or not remaining() > reserve
                or now + timedelta(seconds=reserve)
                >= min(self.deadline, self.source.window.lease_end(now))
            ):
                raise Unconfirmed()

    def submit(self, *, remaining: Callable[[], float] | None = None) -> Submitted:
        """Use the reserved parent ID after login and rights preflight.

        Names require the independent offer before discovery admission. Keep
        this ID through admission and claim. No source may dispatch here.
        """
        if not self._start.acquire(blocking=False):
            raise Unconfirmed()
        trace = ExchangeTrace("submit")
        try:
            with trace.observe():
                lane, args = self._bindings()
                self._require_offer_room(remaining)
                proof = current_authorization()
                if proof is None:
                    raise Unconfirmed()
                if delivery.requires_client(self.source.controller.contract, lane):
                    delivery.recipient()
                relay = self.source.choice_relay
                if relay is not None and lane == "name":
                    trace.stage = "choice"
                    relay.admit_name(self.source.window, self.session)
                trace.stage = "session"
                # Capture the original failure before rollback or close can replace it.
                with Session(self.source.controller.engine) as db, trace.observe():
                    trace.stage, trace.transaction = "begin", "begin_unconfirmed"
                    with db.begin(), trace.observe():
                        trace.stage, trace.transaction = "initialize", "entered"
                        bind_transaction_authorization(db, proof.owner)
                        item = self.request
                        if relay is not None and lane == "profile":
                            trace.stage = "choice"
                            if type(item) is not GameRead or self.selection is None:
                                raise Unconfirmed()
                            # Observe the authenticated request before the database
                            # assigns its own submission timestamp. Never backdate.
                            seen = db.scalar(
                                text("SELECT pg_catalog.clock_timestamp()")
                            )
                            if type(seen) is not datetime:
                                raise Unconfirmed()
                            self._require_offer_room(remaining)
                            relay.select(
                                self.source.window,
                                self.session,
                                item.parent,
                                item.game,
                                self.selection,
                                seen,
                                self.deadline,
                                qualification=self.qualification,
                            )
                        self._require_offer_room(remaining)
                        trace.stage = "submit_sql"
                        n = db.scalar(
                            _START, dict(args, lane=lane, deadline=self.deadline)
                        )
                        trace.stage = "result"
                        if type(n) is not int or not 1 <= n <= self.source.window.turns:
                            raise Unconfirmed()
                        trace.stage = "precommit"
                        if relay is not None and lane == "name":
                            relay.admit_name(self.source.window, self.session, n)
                        if (lane, args) != self._bindings():
                            raise Unconfirmed()
                        self._require_offer_room(remaining)
                        trace.stage, trace.transaction = "commit", "commit_unknown"
                    trace.stage, trace.transaction = "close", "commit_returned"
                trace.stage = "receipt"
                if relay is not None and lane == "name" and relay.needs_qualification:
                    recipient = delivery.recipient()
                    if type(item) is not Key or recipient.native is not None:
                        raise Unconfirmed()
                    recipient.native = NativeCheck(item.operation, n)
                if relay is not None and lane == "profile":
                    if type(item) is not GameRead or self._bindings() != (lane, args):
                        raise Unconfirmed()
                    relay.committed(n, item.parent)
                return Submitted(self, n)
        except Exception as error:
            trace.report(error)
            if isinstance(self.source, Discovery):
                self.source.stop_choice()
        raise Unconfirmed()


@dataclass(frozen=True, repr=False)
class Submitted:
    job: Job
    ordinal: int
    _finish: Lock = field(default_factory=Lock, init=False, compare=False)

    def _digest(self, result: Delivery) -> str:
        request = self.job.request
        pin = self.job.source.window.pin
        if type(request) is Key and type(result) is NameResult:
            operation = digest(["provider-draw-v1", pin, str(request.draw)])
            return result.proof(operation, request.name)
        if type(request) is GameRead:
            lane = read_lane(request)
            if (
                lane == "profile"
                and type(result) is ProjectedIgdbGameProfile
                and request.game == result.source_game_id
            ):
                operation = digest(["provider-draw-v1", pin, str(request.request)])
                return request.receipt(operation, result)
            if (
                lane == "identity"
                and type(result) is Selection
                and result.parent == request.parent
                and result.game == request.game
                and result.query == request.key
                and result.verified <= names._now() < result.expires
                and _pin(result.scope)
            ):
                return result.projection
            if lane == "prepared" and type(result) is PreviewReadback:
                image = result.download
                if (
                    image.query == request.key
                    and image.game == request.game
                    and image.claim == request.parent
                    and image.permit == request.visual_permit
                    and image.scope == request.visual_proof
                    and result.receipt
                    == _delivery(
                        image.seal,
                        image.claim,
                        image.permit,
                        image.scope,
                        image.game,
                        image.kind,
                        image.published_bytes,
                        image.published_digest,
                    )
                ):
                    return image.projection
        raise Unconfirmed()

    def _companion_plan(
        self,
        observation: str,
        receipt: str,
        result: Delivery,
        display: delivery.IdentityDisplay | delivery.PreviewDisplay,
    ) -> delivery.Expected:
        query = self.job.request
        source = self.job.source
        if not isinstance(query, GameRead) or not source.companion_intake:
            raise Unconfirmed()
        key = (
            source.window.permission,
            self.ordinal,
            query.parent,
            observation,
            receipt,
        )
        if type(display) is delivery.IdentityDisplay and type(result) is Selection:
            return delivery.identity_expected(
                *key,
                request=display.request,
                identity=display.identity,
                result=result,
                query=query,
                manifest=display.manifest,
                owner=query.owner,
                trial=source.controller.trial,
                window=source.window,
                now=names._now(),
            )
        if type(display) is delivery.PreviewDisplay and type(result) is PreviewReadback:
            return delivery.preview_expected(
                *key,
                selection=display.selection,
                image=display.image,
                result=result,
                query=query,
                item=display.item,
                owner=query.owner,
                trial=source.controller.trial,
                window=source.window,
                now=names._now(),
            )
        raise Unconfirmed()

    def receive(
        self,
        observation: str,
        result: Delivery,
        *,
        original: GameIdentityMatchResolveData | None = None,
        display: (
            delivery.Display | delivery.IdentityDisplay | delivery.PreviewDisplay | None
        ) = None,
        authorized: Callable[[], bool] | None = None,
    ) -> None:
        """Only the receiving product calls this after successful processing."""
        if not self._finish.acquire(blocking=False):
            raise Unconfirmed()
        trace = ExchangeTrace("receive")
        try:
            lane, args = self.job._bindings()
            proof = current_authorization()
            if (
                proof is None
                or not _pin(observation)
                or (
                    lane in ("identity", "prepared")
                    and self.job.source.companion_intake
                    and authorized is None
                )
            ):
                raise Unconfirmed()
            trace.stage = "validate"
            receipt = self._digest(result)
            if not _pin(receipt):
                raise Unconfirmed()
            statement = _FINISH
            params = dict(args, observation=observation, receipt=receipt)
            reply = None
            contract = self.job.source.controller.contract
            if isinstance(display, delivery.IdentityDisplay | delivery.PreviewDisplay):
                if (
                    lane not in ("identity", "prepared")
                    or not delivery.requires_client(contract, lane)
                    or authorized is None
                ):
                    raise Unconfirmed()
                reply = delivery.recipient()
                plan = self._companion_plan(observation, receipt, result, display)
            elif delivery.requires_client(contract, lane):
                reply = delivery.recipient()
                parent = args["parent"]
                if not isinstance(parent, UUID):
                    raise Unconfirmed()
                if type(result) is NameResult and lane == "name" and display is None:
                    value: NameResult | delivery.Display = result
                elif (
                    type(result) is ProjectedIgdbGameProfile
                    and lane == "profile"
                    and type(display) is delivery.Display
                    and authorized is not None
                    and display.original
                    == project(
                        ProfileRequest(
                            action="review_profile",
                            igdb_id=result.source_game_id,
                            selected_title=result.title,
                        ),
                        result,
                    )
                ):
                    value = display
                else:
                    raise Unconfirmed()
                plan = delivery.expected(
                    self.job.source.window.permission,
                    self.ordinal,
                    parent,
                    observation,
                    receipt,
                    lane,
                    value,
                )
            if reply is not None:
                if isinstance(
                    display, delivery.IdentityDisplay | delivery.PreviewDisplay
                ):
                    statement = _PRESENT_COMPANION
                    params.update(_binding(display, result))
                else:
                    statement = _PRESENT
                params.update(
                    original=plan.original,
                    review=plan.review,
                    challenge=plan.challenge,
                    expected=plan.receipt,
                )

            def current() -> bool:
                return (
                    (authorized is None or authorized() is True)
                    and self.job.current() is True
                    and self.job.source.active() is True
                    and type(until) is datetime
                    and names._now() < min(self.job.deadline, until)
                )

            trace.stage = "session"
            with Session(self.job.source.controller.engine) as db, trace.observe():
                trace.stage, trace.transaction = "begin", "begin_unconfirmed"
                with db.begin(), trace.observe():
                    trace.stage, trace.transaction = "initialize", "entered"
                    bind_transaction_authorization(db, proof.owner)
                    trace.stage = "authorize"
                    if authorized is not None and authorized() is not True:
                        raise Unconfirmed()
                    trace.stage = "confirm" if reply is None else "present"
                    until = db.scalar(statement, params)
                    trace.stage = "precommit"
                    if (lane, args) != self.job._bindings():
                        raise Unconfirmed()
                    if reply is None:
                        if until is not True or (
                            authorized is not None and authorized() is not True
                        ):
                            raise Unconfirmed()
                    elif not current():
                        raise Unconfirmed()
                    trace.stage, trace.transaction = "commit", "commit_unknown"
                trace.stage, trace.transaction = "close", "commit_returned"
            trace.stage = "receipt"
            if reply is not None:
                if lane in ("identity", "prepared"):
                    # The handoff checks the original lease and task locally.
                    # Do not invoke source.active or open a DB on the event loop.
                    def timely() -> bool:
                        return (
                            authorized is not None
                            and authorized() is True
                            and names._now() < min(self.job.deadline, until)
                        )

                    reply.timely = timely
                reply.bind(plan.challenge, current)
                relay = self.job.source.choice_relay
                if relay is not None:
                    reply.watch(self.job.source.stop_choice)
                    end = min(until, self.job.deadline, self.job.source.window.ends)
                    reply.timely = lambda: not relay.closed and names._now() < end
                if relay is not None and type(result) is NameResult:
                    checked = None
                    if relay.needs_qualification:
                        key = self.job.request
                        if type(key) is not Key or original is None:
                            raise Unconfirmed()
                        checked = inspect_list(
                            original,
                            native=reply.native,
                            ordinal=self.ordinal,
                            name=key.operation,
                            query=key.search.game_name,
                            challenge=plan.challenge,
                            pairs=result._pairs,
                        )
                        reply.qualified_selection = checked is not None
                    relay.present(
                        self.job.source.window,
                        self.job.session,
                        self.ordinal,
                        plan.challenge,
                        result._pairs,
                        min(until, self.job.deadline),
                        checked=checked,
                        selection_end=self.job.selection_end,
                    )
                    reply.ordered_profile_selection = bool(result._pairs)
                elif relay is not None:
                    if lane != "profile" or type(self.job.request) is not GameRead:
                        raise Unconfirmed()
                    relay.profile_presented(
                        self.job.source.window,
                        self.job.session,
                        self.ordinal,
                        self.job.request.parent,
                        plan.challenge,
                        plan.receipt,
                        min(until, self.job.deadline),
                    )
            return
        except Exception as error:
            trace.report(error)
            if isinstance(self.job.source, Discovery):
                self.job.source.stop_choice()
        raise Unconfirmed()
