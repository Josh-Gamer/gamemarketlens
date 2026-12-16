"""A private exact profile review consumes one original preparation.

No auxiliary discovery, media, report, experiment, or model path is entered.
"""

from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING
from uuid import UUID

from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.sources.igdb_game_profile import (
    IgdbProjectionListTruncationEvent,
    ProjectedIgdbGameProfile,
)
from game_market_intel.storage.postgresql.disposition_catalog import (
    CONTRACT as DISPOSITION,
)
from game_market_intel.storage.postgresql.product_observation_catalog import CONTRACT
from game_market_intel.storage.postgresql.standing_catalog import (
    CONTRACT as STANDING,
)

from .bff_http_common import await_worker
from .bff_neutral_identity import admitted
from .bff_profile_models import ProfileRequest, ProfileReview
from .bff_provider_search import AuthorizedSearch
from .bff_standing_connection import StandingConnection

if TYPE_CHECKING:
    from .bff_trial_runtime import BffTrialResearch


def _review(
    request: ProfileRequest, profile: ProjectedIgdbGameProfile
) -> ProfileReview:
    data = profile.structured_projection
    if (
        profile.source_game_id != request.igdb_id
        or data.source_game_id != request.igdb_id
        or profile.title != request.selected_title
        or data.canonical_title != request.selected_title
    ):
        raise JointStop("identity_conflict")
    assessment = profile.release_assessment
    if assessment is None or assessment.retained != len(data.release_dates):
        raise JointStop("identity_conflict")
    # Dates are a retained subset. The decision covers all checked rows.
    return ProfileReview(
        igdb_id=profile.source_game_id,
        title=data.canonical_title,
        game_type=data.game_type,
        game_status=data.game_status,
        release_assessment=assessment,
        windows_dates=tuple(
            date
            for date, _, platform, _, _ in data.release_dates
            if platform == "PC (Microsoft Windows)" and date is not None
        ),
        has_past_windows_full_release_row=assessment.windows_full > 0,
        has_parent_or_version=any(
            item is not None
            for item in (data.version_title, data.version_parent, data.parent_game)
        ),
        truncated=any(
            isinstance(event, IgdbProjectionListTruncationEvent)
            and event.field == "release_dates"
            for event in profile.limitation_events
        ),
    )


async def review_profile(
    runtime: BffTrialResearch,
    owner: UUID,
    request: ProfileRequest,
    *,
    source_deadline: float | None,
) -> ProfileReview:
    runtime.require_owner(owner)
    discovery = runtime.reviewed_search
    contracts: tuple[str, ...] = (CONTRACT,)
    serial = runtime.serial_search
    if isinstance(serial, StandingConnection):
        if discovery is not None or not serial.covers(owner):
            raise JointStop("identity_admission")
        discovery = serial.controller
        contracts = (STANDING, DISPOSITION)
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
    window = await await_worker(partial(runtime.admission.window, owner))
    window.require_configuration(runtime.configuration)
    permissions = await await_worker(partial(runtime.admission.permissions, owner))
    if not window.private_access or not admitted(runtime, permissions, "igdb"):
        raise JointStop("source_permission")
    session = runtime.identity(owner, source_deadline=source_deadline)
    async with session as (_, transport):
        try:
            search = AuthorizedSearch(
                discovery, owner, transport.operation, window.trial_id, source_deadline
            )
            result = await search.selected_read(
                request, window, permissions, private=True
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
    check = runtime.saved_release
    assessment = observed.release_assessment
    if check is None or assessment is None or assessment.verdict != "insufficient":
        return observed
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
    return ProfileReview.model_validate(
        dict(observed.model_dump(), release_assessment=verified)
    )
