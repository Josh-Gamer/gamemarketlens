"""A private exact profile review consumes one original preparation.

No auxiliary discovery, media, report, experiment, or model path is entered.
"""

from __future__ import annotations

import asyncio
from datetime import timedelta
from functools import partial
from threading import Event
from typing import TYPE_CHECKING
from uuid import UUID

from game_market_intel.authentication.business_session import current_authorization
from game_market_intel.identity.discovery_observation import emit_discovery
from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.sources.igdb_game_profile import ProjectedIgdbGameProfile
from game_market_intel.storage.postgresql.intake_catalog import DUAL_RISK
from game_market_intel.storage.postgresql.product_observation_catalog import CONTRACT
from game_market_intel.storage.postgresql.standing_catalog import (
    CONTRACT as STANDING,
)

from . import bff_standing_delivery as delivery
from . import bff_standing_name as names
from .bff_choice_qualification import title_pin
from .bff_http_common import await_worker
from .bff_neutral_identity import admitted
from .bff_profile_models import ProfileRequest, ProfileReview
from .bff_profile_projection import project as _review
from .bff_provider_search import AuthorizedSearch
from .bff_standing_connection import StandingConnection
from .bff_standing_exchange import Job
from .bff_standing_wait import Handoff, WaitBudget, await_offer, profile_claim
from .bff_trial_identity import IGDB_SOURCE_SECONDS

if TYPE_CHECKING:
    from .bff_trial_runtime import BffTrialResearch


async def review_profile(
    runtime: BffTrialResearch,
    owner: UUID,
    request: ProfileRequest,
    *,
    source_deadline: float | None,
    abandoned: Event | None = None,
) -> ProfileReview:
    runtime.require_owner(owner)
    discovery = runtime.reviewed_search
    contracts: tuple[str, ...] = (CONTRACT,)
    serial = runtime.serial_search
    if isinstance(serial, StandingConnection):
        if discovery is not None or not serial.covers(owner):
            raise JointStop("identity_admission")
        discovery = serial.controller
        contracts = (STANDING, *DUAL_RISK)
    if (
        discovery is None
        or discovery.controller.contract not in contracts
        or discovery.window.purpose != "product"
        or "profile" not in discovery.window.uses
        or not discovery.active()
        or not runtime.source_gate.scheduled
        or source_deadline is None
    ):
        raise JointStop("identity_admission")
    selection = request.selection
    if selection is not None or (
        isinstance(serial, StandingConnection) and discovery.choice_relay is not None
    ):
        if (
            not isinstance(serial, StandingConnection)
            or not serial.intake
            or selection is None
            or discovery.choice_relay is None
        ):
            raise JointStop("identity_admission")
    window = await await_worker(partial(runtime.admission.window, owner))
    window.require_configuration(runtime.configuration)
    permissions = await await_worker(partial(runtime.admission.permissions, owner))
    if not window.private_access or not admitted(runtime, permissions, "igdb"):
        raise JointStop("source_permission")
    session = runtime.identity(owner, source_deadline=source_deadline)
    search = AuthorizedSearch(
        discovery, owner, session.transport.operation, window.trial_id, source_deadline
    )
    handoff: Handoff | None = None
    if isinstance(serial, StandingConnection) and serial.intake:
        proof = current_authorization()
        if proof is None or serial.pending is not None:
            raise JointStop("identity_admission")
        item = search.selected_query(request, window, permissions, private=True)
        loop = asyncio.get_running_loop()
        cancelled = abandoned if abandoned is not None else Event()
        waiting = True

        remaining = WaitBudget(
            lambda: source_deadline - loop.time(),
            lambda: waiting and cancelled.is_set(),
        )

        deadline = min(
            item.until,
            discovery.window.ends,
            names._now() + timedelta(seconds=remaining()),
        )

        def current() -> bool:
            return (
                remaining() > 0
                and remaining.check(names._now() < deadline, "task_deadline")
                and remaining.check(
                    current_authorization() is proof, "authorization_lost"
                )
            )

        try:
            stage = "offer"
            job = Job(
                discovery,
                item,
                proof.session,
                deadline,
                current,
                None
                if selection is None
                else (selection.challenge, selection.candidate),
                qualification=None
                if selection is None or selection.qualification is None
                else (
                    selection.qualification,
                    title_pin(request.igdb_id, request.selected_title),
                ),
            )
            handoff = await await_worker(
                partial(await_offer, job, remaining), on_cancel=cancelled.set
            )
            # A private receipt is dated anew by PostgreSQL on every read.
            # Check both receipts now, but never move this job to the new cutoff.
            stage = "window_recheck"
            refreshed = await await_worker(partial(runtime.admission.window, owner))
            refreshed.require_configuration(runtime.configuration)
            now = runtime.clock()
            window.require_active(owner, now)
            refreshed.require_active(owner, now)
            if handoff.task.job is not job:
                stage = "handoff_binding"
                raise JointStop("identity_admission")
            if (
                not refreshed.private_access
                or refreshed.trial_id != window.trial_id
                or refreshed.spend_policy != window.spend_policy
                or refreshed.retention_until != window.retention_until
                or refreshed.starts_at < window.starts_at
                or refreshed.ends_at < window.ends_at
            ):
                raise JointStop("identity_admission")
            stage = "permissions_recheck"
            if (
                await await_worker(partial(runtime.admission.permissions, owner))
                != permissions
            ):
                raise JointStop("identity_admission")
            stage = "source_budget"
            if remaining() <= IGDB_SOURCE_SECONDS:
                raise JointStop("identity_admission")
            stage = "task_deadline"
            if names._now() + timedelta(seconds=IGDB_SOURCE_SECONDS) >= deadline:
                raise JointStop("identity_admission")
            stage = "task_inactive"
            if not current():
                raise JointStop("identity_admission")
            stage = "receiver_unavailable"
            if not handoff.receiver_available():
                raise JointStop("identity_admission")
        except asyncio.CancelledError:
            emit_discovery({"profile_stage": "cancelled_before_admission"})
            raise
        except Exception:
            if cancelled.is_set():
                emit_discovery({"profile_stage": "cancelled_before_admission"})
                raise asyncio.CancelledError() from None
            emit_discovery({"profile_stage": stage, **remaining.detail()})
            raise JointStop("identity_admission") from None
        waiting = False
    async with session as (_, transport):
        try:
            if search.operation != transport.operation:
                raise JointStop("identity_admission")
            with profile_claim(handoff) as capture:
                result = await search.selected_read(
                    request, window, permissions, private=True, profile_claim=capture
                )
            if not isinstance(result, ProjectedIgdbGameProfile):
                raise JointStop("identity_conflict")
            observed = _review(request, result)
        except BaseException:
            # Completed debits and independent cleanup stay intact.
            transport.failed = True
            raise

    # The IGDB operation is closed. Only an independently retained, local
    # finding can supplement this observation. Never enter web discovery here.
    original = observed
    check = runtime.saved_release
    assessment = observed.release_assessment
    if (
        check is not None
        and assessment is not None
        and assessment.verdict == "insufficient"
    ):
        verified = await await_worker(
            partial(
                check.profile,
                owner,
                window.trial_id,
                observed.igdb_id,
                observed.title,
                result.structured_projection.first_release_date,
                assessment,
                runtime.clock,
            )
        )
        observed = ProfileReview.model_validate(
            dict(observed.model_dump(), release_assessment=verified)
        )
    if handoff is not None:
        # Acknowledge the approved source projection, never a supplemented
        # finding. Owner independently verifies the draw and its closure.
        if handoff.observation is None:
            raise JointStop("identity_admission")
        try:
            receive = partial(handoff.task.receive, handoff.observation, result)
            if discovery.controller.contract in delivery.CLIENT_PROFILES:
                review = None
                if original != observed:
                    if (
                        check is None
                        or check.current() != check.review.key
                        or runtime.clock() >= check.review.scope.closes
                    ):
                        raise JointStop("identity_admission")
                    review = check.review.key

                def authorized() -> bool:
                    return review is None or (
                        check is not None
                        and runtime.saved_release is check
                        and check.current() == review
                        and runtime.clock() < check.review.scope.closes
                    )

                display = delivery.Display(original, observed, review)
                await await_worker(
                    partial(receive, display=display, authorized=authorized)
                )
            else:
                await await_worker(receive)
        except Exception:
            raise JointStop("identity_admission") from None
    return observed
