"""One pure mapping from the source profile to the authorized display."""

from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.sources.igdb_game_profile import (
    IgdbProjectionListTruncationEvent,
    ProjectedIgdbGameProfile,
)

from .bff_profile_models import ProfileRequest, ProfileReview


def project(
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
