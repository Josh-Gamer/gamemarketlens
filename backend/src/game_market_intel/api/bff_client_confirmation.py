"""Confirm only an existing delivery, with the same authenticated client."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel import igdb_maintenance
from game_market_intel.authentication.business_session import current_authorization
from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.storage.postgresql.password_authorization import (
    bind_transaction_authorization,
)

from . import bff_standing_delivery as delivery
from . import bff_standing_name as names
from .bff_delivery_models import ConfirmDelivery, DeliveryConfirmed
from .bff_standing_connection import StandingConnection
from .bff_standing_exchange import ExchangeTrace

if TYPE_CHECKING:
    from .bff_provider_window import Discovery
    from .bff_trial_runtime import BffTrialResearch

_CONFIRM = text(
    "SELECT gmi.provider_confirm_delivery(:owner,:trial,:build,:scope,:decision,"
    ":challenge,:receipt,:review)"
)


class _ConfirmationTrace(ExchangeTrace):
    # Keep the caller's exception only until rollback and close have returned.
    # The observer receives only the finite fields in ExchangeTrace.first.
    primary: Exception | None = None
    source: Discovery | None = None
    selection_end: datetime | None = None

    def _capture(self, error: Exception) -> None:
        if self.primary is None:
            self.primary = error
        super()._capture(self.primary)
        if isinstance(self.primary, JointStop):
            self.first["reason"] = "admission"


def confirm(
    runtime: BffTrialResearch | None,
    owner: UUID,
    value: ConfirmDelivery,
    *,
    headers: dict[str, str] | None = None,
) -> DeliveryConfirmed:
    """No admission, source queue or automatic retries, even after commit loss."""
    trace = _ConfirmationTrace("client_confirm", "authorize")
    try:
        result = _confirm(runtime, owner, value, trace)
        if trace.selection_end is not None and headers is not None:
            until = int(trace.selection_end.timestamp())
            headers["X-GML-Selection-Until"] = f"z24.{result.challenge}.{until}"
            headers["Cache-Control"] = "no-store"
        return result
    except Exception as error:
        trace.report(error)
        if trace.source is not None:
            trace.source.stop_choice()
        primary, trace.primary = trace.primary, None
        if primary is None or primary is error:
            raise
    # Re-raise outside the cleanup handler without chaining its exception.
    raise primary


def _confirm(
    runtime: BffTrialResearch | None,
    owner: UUID,
    value: ConfirmDelivery,
    trace: _ConfirmationTrace,
) -> DeliveryConfirmed:
    if runtime is None or type(value) is not ConfirmDelivery:
        raise JointStop("identity_admission")
    runtime.require_owner(owner)
    serial = runtime.serial_search
    if (
        not isinstance(serial, StandingConnection)
        or not serial.intake
        or serial.pending is not None
        or not serial.covers(owner)
        or runtime.reviewed_search is not None
        or not runtime.source_gate.scheduled
    ):
        raise JointStop("identity_admission")
    source = serial.controller
    host, window = source.controller, source.window
    auth = current_authorization()
    if (
        host.contract not in delivery.CLIENT_PROFILES
        or value.challenge.startswith(("2", "3"))
        and host.contract not in delivery.COMPANION_PROFILES
        or auth is None
        or auth.owner != owner
        or source.reserved is not None
        or window.purpose != "product"
        or host.trial != runtime.configuration.trial_id
        or not names.direct_session(host.engine)
        or host.engine.echo
        or not host.engine.hide_parameters
    ):
        raise JointStop("identity_admission")

    def check(cutoff: datetime) -> str | None:
        hold = igdb_maintenance.issuance
        if (
            runtime.serial_search is not serial
            or current_authorization() is not auth
            or not hold.matches(names.name_fence(window))
            or hold.audience() != serial.audience
            or source.active() is not True
        ):
            raise JointStop("identity_admission")
        end = min(cutoff, window.ends, auth.admission_deadline)
        key = None
        if value.challenge.startswith("1"):
            saved = runtime.saved_release
            if (
                saved is None
                or saved.review.scope.owner != owner
                or saved.review.scope.study != host.trial
                or saved.review.scope.purpose != "profile"
                or saved.current() != saved.review.key
            ):
                raise JointStop("identity_admission")
            end = min(end, saved.review.scope.closes)
            key = saved.review.key
        if not window.starts <= names._now() < end:
            raise JointStop("identity_admission")
        return key

    review = check(window.ends)
    trace.source = source
    relay = source.choice_relay
    confirm_name = False
    if relay is not None:
        trace.stage = "choice"
        if not relay.matches(owner, host.trial, host.build):
            raise JointStop("identity_admission")
        confirm_name = relay.confirming(
            window, auth.session, value.challenge, value.receipt
        )
    trace.stage = "session"
    with Session(host.engine) as db, trace.observe():
        trace.stage, trace.transaction = "begin", "begin_unconfirmed"
        with db.begin(), trace.observe():
            trace.stage, trace.transaction = "initialize", "entered"
            bind_transaction_authorization(db, owner)
            trace.stage = "confirm_sql"
            accepted = db.scalar(
                _CONFIRM,
                dict(
                    owner=owner,
                    trial=host.trial,
                    build=host.build,
                    scope=window.permission,
                    decision=window.authorization,
                    challenge=value.challenge,
                    receipt=value.receipt,
                    review=review,
                ),
            )
            trace.stage = "result"
            if type(accepted) is not datetime:
                raise JointStop("identity_admission")
            trace.stage = "precommit"
            if check(accepted) != review:
                raise JointStop("identity_admission")
            trace.stage, trace.transaction = "commit", "commit_unknown"
        trace.stage, trace.transaction = "close", "commit_returned"
    if value.challenge.startswith(("2", "3")):
        # Both companion replies can outlive admission during commit.
        trace.stage = "postcommit"
        check(accepted)
        if value.challenge.startswith("3") and runtime.artwork is not None:
            # A lost cache never undoes a durable receipt or triggers acquisition.
            runtime.artwork.confirm_cached(
                owner,
                value.challenge,
                current=lambda: check(accepted) is None,
                expires=min(accepted, window.ends, auth.admission_deadline),
            )
            check(accepted)
    trace.stage = "receipt"
    if relay is not None and confirm_name:
        check(accepted)
        trace.selection_end = relay.confirmed(
            window,
            auth.session,
            value.challenge,
            value.receipt,
            authorization_end=auth.admission_deadline,
        )
    return DeliveryConfirmed(action="confirm_delivery", challenge=value.challenge)
