"""Check later readings of the same target before any dependent operation."""

from __future__ import annotations

from typing import TYPE_CHECKING

from game_market_intel.identity.platform_release import WINDOWS, ReleaseAssessment
from game_market_intel.sources.competitive_snapshots import CompetitiveProfileContent
from game_market_intel.sources.igdb_game_profile import IgdbGameProfileProjectionV1

from ..joint_contract import JointStop
from ..model_recovery import canonical_sha256 as digest

if TYPE_CHECKING:
    from .experiment_fresh import Collection
    from .experiment_target import Intake


def _dates(profile: IgdbGameProfileProjectionV1) -> tuple[int, ...]:
    return tuple(
        t
        for t, _, platform, _, status in profile.release_dates
        if platform == WINDOWS and status == "Full Release" and t is not None
    )


def _verify(
    intake: Intake,
    igdb: int,
    assessment: ReleaseAssessment | None,
    first: int | None,
    dates: tuple[int, ...],
    prior: IgdbGameProfileProjectionV1 | None = None,
) -> None:
    matches = [
        c
        for c in intake.found.candidates
        if c.source_game_id == igdb
        and digest(c.model_dump(mode="json")) == intake.decision.candidate
    ]
    if len(matches) != 1 or assessment is None:
        raise JointStop("identity_admission")
    item = matches[0]
    ctx = item.release_context
    checked = ctx.assessment
    if checked is None or assessment.source == "official":
        raise JointStop("identity_admission")
    if assessment.verdict in ("conflict", "different-edition"):
        raise JointStop("identity_conflict")
    original = tuple(
        r.date
        for r in ctx.releases
        if r.platform == WINDOWS and r.status == "Full Release" and r.date is not None
    )
    # Distinct regions can have different release days. No global debut can be
    # later than a confirmed Windows release in any of the matching readings.
    debuts = [x for x in (ctx.first_release_date, first) if x is not None]
    known = [*original, *dates]
    if prior is not None:
        if prior.source_game_id != igdb:
            raise JointStop("identity_conflict")
        if prior.first_release_date is not None:
            debuts.append(prior.first_release_date)
        known.extend(_dates(prior))
    if debuts and known and max(debuts) // 86400 > min(known) // 86400:
        raise JointStop("identity_conflict")
    # Later discovery may supply a first date. A reduced proof that omits
    # a Windows release cannot establish consistency for a fixed-input pair.
    if len(original) < checked.windows_full or len(dates) < assessment.windows_full:
        raise JointStop("identity_admission")
    if intake.target.notice:
        try:
            intake.target.notice.check_windows_dates(
                dates, assessment.windows_full, first
            )
        except ValueError as exc:
            raise JointStop("identity_conflict") from exc


def check_profile(
    intake: Intake,
    profile: IgdbGameProfileProjectionV1,
    assessment: ReleaseAssessment | None,
) -> None:
    _verify(
        intake,
        profile.source_game_id,
        assessment,
        profile.first_release_date,
        _dates(profile),
    )


def check_discovery(
    intake: Intake, data: Collection, discovery: CompetitiveProfileContent
) -> None:
    earlier = [row.igdb for row in data.sources if row.igdb is not None]
    if len(earlier) != 1:
        raise JointStop("identity_admission")
    profile = discovery.profile
    _verify(
        intake,
        profile.source_game_id,
        discovery.release_assessment,
        profile.first_release_date,
        tuple(
            r.date
            for r in profile.release_dates
            if r.platform == WINDOWS
            and r.status == "Full Release"
            and r.date is not None
        ),
        earlier[0],
    )
