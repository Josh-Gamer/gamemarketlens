"""One serial bounded source graph; no comparator-report or model recursion."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import datetime
from typing import Protocol
from uuid import UUID

from game_market_intel import igdb_maintenance
from game_market_intel.research_reports.competition_bundle import (
    CandidateDecision,
    CompetitionBundle,
    SubjectHistory,
    automatic_candidate_decision,
)
from game_market_intel.research_reports.competition_inputs import (
    CompetitionRequest,
)
from game_market_intel.research_reports.competition_language import (
    CompetitionLanguageProfile,
)
from game_market_intel.research_reports.competition_plan import CompetitionPlan
from game_market_intel.research_reports.cost_policy import ResearchCostUncertain
from game_market_intel.research_reports.strategy_contract import StrategyBundle
from game_market_intel.services.competition_source_turns import CompetitionSourceTurns
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.sources.competition_history_source import (
    CompetitiveHistorySource,
)
from game_market_intel.sources.competition_profile_source import (
    CompetitiveProfileSource,
    ProfileUnavailable,
)
from game_market_intel.sources.competition_transport import CollectionAccounting
from game_market_intel.sources.competitive_snapshots import RetainedCompetitiveProfile
from game_market_intel.sources.igdb_game_profile import IgdbGameProfileSourceError
from game_market_intel.sources.igdb_news_identity import RetainedNewsIdentity
from game_market_intel.sources.itad_prices import ItadSourceError


class CandidateExpansion(Protocol):
    """Commit one bounded append after target cleanup, before candidate calls.

    Implementations must atomically bind the observed target, derived plan and
    unchanged prior receipts. Return only after an acknowledged commit; a lost
    acknowledgement or cancellation must stop dispatch and retain recovery state.
    The fixed-plan path does not use this interface.
    """

    async def freeze(
        self, discovery: RetainedCompetitiveProfile | None
    ) -> CompetitionPlan: ...


class CollectionRun(CollectionAccounting, Protocol):
    async def require_known(self) -> None: ...
    async def release_reserved(self) -> None: ...
    async def close(self) -> object: ...


async def collect_competition(
    request: CompetitionRequest,
    base: StrategyBundle,
    plan: CompetitionPlan,
    accounting: CollectionRun,
    *,
    profiles: CompetitiveProfileSource | None,
    history: CompetitiveHistorySource | None,
    history_subjects: dict[str, str],
    source_gate: SourceAcquisitionGate,
    operation: UUID,
    source_deadline: float,
    clock: Callable[[], datetime],
    check: Callable[[], None],
    candidate_expansion: CandidateExpansion | None = None,
) -> CompetitionBundle:
    """Collect for an already registered source run and own failure closure.

    Provider cleanup and queue release unwind before the source run closes.
    Success returns a validated bundle; it does not publish or authorize models.
    """
    try:
        return await _collect_competition(
            request,
            base,
            plan,
            accounting,
            profiles=profiles,
            history=history,
            history_subjects=history_subjects,
            source_gate=source_gate,
            operation=operation,
            source_deadline=source_deadline,
            clock=clock,
            check=check,
            candidate_expansion=candidate_expansion,
        )
    except (Exception, asyncio.CancelledError) as failure:
        # Own one cleanup task even when cancellation arrives before the
        # accounting executor starts, or repeatedly while its worker commits.
        closing = asyncio.create_task(accounting.close())
        cancelled = isinstance(failure, asyncio.CancelledError)
        while True:
            try:
                await asyncio.shield(closing)
                break
            except asyncio.CancelledError:
                cancelled = True
                if closing.cancelled():
                    raise
            except Exception as close_error:
                if cancelled:
                    raise asyncio.CancelledError(
                        "Source collection closure requires recovery."
                    ) from close_error
                raise ResearchCostUncertain() from close_error
        if cancelled:
            raise asyncio.CancelledError() from failure
        raise


async def _collect_competition(
    request: CompetitionRequest,
    base: StrategyBundle,
    plan: CompetitionPlan,
    accounting: CollectionRun,
    *,
    profiles: CompetitiveProfileSource | None,
    history: CompetitiveHistorySource | None,
    history_subjects: dict[str, str],
    source_gate: SourceAcquisitionGate,
    operation: UUID,
    source_deadline: float,
    clock: Callable[[], datetime],
    check: Callable[[], None],
    candidate_expansion: CandidateExpansion | None,
) -> CompetitionBundle:
    check()
    plan.require_current(plan.model_plan.owner_user_id, clock())
    uses = {row.igdb_id: row for row in plan.profiles}
    target = base.scope.subjects[0].identity
    target_id = (
        int(target.removeprefix("IGDB:")) if target.startswith("IGDB:") else None
    )
    turns = CompetitionSourceTurns(
        source_gate,
        plan,
        operation,
        source_deadline,
        accounting,
        check,
        target=target_id,
    )
    reviewed = (
        profiles.reviewed if isinstance(profiles, CompetitiveProfileSource) else None
    )
    discovery: RetainedCompetitiveProfile | None = None
    retained: list[RetainedCompetitiveProfile] = []
    news_identities: list[RetainedNewsIdentity] = []
    language_profiles: list[CompetitionLanguageProfile] = []
    decisions: list[CandidateDecision] = []
    histories: list[SubjectHistory] = []
    limitations: list[str] = []
    if plan.profiles and (profiles is None or target_id not in uses):
        raise ValueError("Competitive discovery lacks exact target authority.")
    if plan.histories and history is None:
        raise ValueError("Planned history service is unavailable.")
    if candidate_expansion is not None and (
        not plan.supports_collection_lifecycle
        or len(plan.profiles) > 1
        or request.choices
    ):
        raise ValueError(
            "Automatic expansion permits at most one target and no fixed choices."
        )

    declined = False

    async def acquire_profile(igdb_id: int) -> RetainedCompetitiveProfile | None:
        nonlocal declined
        if profiles is None:
            raise ValueError("Competitive profile service is unavailable.")
        check()
        try:
            if plan.supports_language_profile:
                language = await turns.language_profile(profiles, uses[igdb_id])
                language_profiles.append(
                    CompetitionLanguageProfile.from_retained(language)
                )
                news_identities.append(language.identity)
                return language.identity.profile
            elif plan.supports_news_identity:
                identity = await turns.news_identity(profiles, uses[igdb_id])
                news_identities.append(identity)
                return identity.profile
            return await turns.profile(profiles, uses[igdb_id])
        except ProfileUnavailable:
            await accounting.require_known()
            declined = True
            limitations.append(f"IGDB:{igdb_id}: no observation; no request made.")
            return None
        except IgdbGameProfileSourceError as error:
            await accounting.require_known()
            if error.category not in {"source_rate_limited", "source_upstream"}:
                raise
            declined = reviewed is not None
            limitations.append(f"IGDB:{igdb_id}: {error.category}; no retry.")
            return None

    if target_id in uses:
        assert target_id is not None
        if (
            igdb_maintenance.issuance.held()
            if reviewed is None
            else not reviewed.available(reference=False)
        ):
            await accounting.require_known()
            if candidate_expansion is not None:
                await turns.skip_target(target_id)
            limitations.append("IGDB maintenance prevented competitive discovery.")
        else:
            discovery = await acquire_profile(target_id)
    if candidate_expansion is not None:
        await accounting.require_known()
        expanded = await candidate_expansion.freeze(discovery)
        check()
        expanded.require_current(expanded.model_plan.owner_user_id, clock())
        expected_ids = (
            tuple(
                row.igdb_id
                for row in discovery.content.candidates[: request.maximum_comparisons]
            )
            if discovery is not None
            else ()
        )
        if tuple(use.igdb_id for use in expanded.profiles[1:]) != expected_ids:
            raise ValueError("Candidate inventory differs from bounded discovery.")
        if plan.profiles:
            turns.append_profiles(expanded)
        elif expanded != plan:
            raise ValueError("An empty discovery phase cannot add source authority.")
        plan = expanded
        uses = {row.igdb_id: row for row in plan.profiles}
    if discovery is not None:
        choices = {row.igdb_id: row for row in request.choices}
        candidates = discovery.content.candidates
        if not set(choices) <= {row.igdb_id for row in candidates}:
            raise ValueError("An explicit choice is absent from current discovery.")
        existing = {row.identity for row in base.scope.subjects}
        capacity = min(request.maximum_comparisons, 6 - len(existing))
        selected_count = 0
        for candidate in candidates:
            number = candidate.igdb_id
            choice = choices.get(number)
            role = None
            reason = "Not selected in this bounded comparison."
            profile = None
            if f"IGDB:{number}" in existing:
                reason = "Already represented by an immutable selected original."
            elif number not in uses:
                reason = "Current exact-profile collection permission is unavailable."
            elif choices and (choice is None or choice.role is None):
                reason = choice.reason if choice else "Not among the explicit choices."
            elif selected_count >= capacity:
                reason = "The selected comparison limit has been reached."
            elif declined or (
                reviewed is not None and not reviewed.available(reference=True)
            ):
                await accounting.require_known()
                reason = "No active permission for this IGDB comparison profile."
            else:
                profile = await acquire_profile(number)
                if reviewed is not None:
                    await accounting.require_known()
                if profile is None:
                    reason = (
                        "The exact profile was unavailable; no facts were inferred."
                    )
                elif choice is not None:
                    role, reason = choice.role, choice.reason
                else:
                    decision = automatic_candidate_decision(discovery, profile)
                    role, reason = decision.role, decision.reason
            if profile is not None:
                retained.append(profile)
            if role is not None:
                selected_count += 1
            decisions.append(
                CandidateDecision(igdb_id=number, role=role, reason=reason)
            )
        if selected_count < capacity:
            limitations.append(
                "Fewer qualified, authorized comparisons than requested."
            )
    elif request.choices:
        raise ValueError("Explicit choices require retained current discovery.")
    if not plan.profiles:
        limitations.append("New competitive profiles were not authorized for this run.")
    if any(row.role is not None for row in decisions):
        limitations.append(
            "New profile-only subjects have no independently verified price binding; "
            "their prices remain unknown."
        )
    turns.finish_profiles()
    for planned in plan.histories:
        assert history is not None
        check()
        try:
            snapshot = await turns.history(history, planned)
        except ItadSourceError as error:
            await accounting.require_known()
            if error.category not in {
                "itad_rate_limited",
                "itad_unavailable",
                "itad_request_rejected",
                "itad_upstream",
                "itad_timeout",
                "itad_response_invalid",
            }:
                raise
            limitations.append(
                f"{history_subjects[planned.request.sha256]}: {error.category}; "
                "price history was not collected."
            )
        else:
            histories.append(
                SubjectHistory(
                    subject_id=history_subjects[planned.request.sha256],
                    snapshot=snapshot,
                )
            )
    await accounting.require_known()
    await accounting.release_reserved()
    check()
    return CompetitionBundle(
        schema_version=plan.collection_schema_version,
        news_identities=tuple(news_identities) if plan.supports_news_identity else None,
        base=base,
        language_profiles=tuple(language_profiles)
        if plan.supports_language_profile
        else None,
        collected_at=clock(),
        discovery=discovery,
        decisions=tuple(decisions),
        profiles=tuple(retained),
        histories=tuple(histories),
        collection_limitations=tuple(limitations),
    )
