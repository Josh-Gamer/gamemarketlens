"""Deterministic G10B review limitations over collected aggregate projections."""

from __future__ import annotations

from game_market_intel.research_reports.fact_budgets import OwnedFactDraft
from game_market_intel.research_reports.models import FactDraft, SourceReference
from game_market_intel.research_reports.source_projection import (
    STEAM_REVIEW_COUNTS_LOCATOR,
    ValidatedProjectedSourceMaterial,
)
from game_market_intel.sources.steam_user_reviews import SteamUserReviewsCollection


class SteamUserReviewLimitationProjector:
    def project(
        self,
        collection: SteamUserReviewsCollection,
        sources: tuple[ValidatedProjectedSourceMaterial, ...],
    ) -> tuple[OwnedFactDraft, ...]:
        if not sources:
            return ()
        references = tuple(
            SourceReference(
                source_id=source.material.source_record.source_id,
                locator=STEAM_REVIEW_COUNTS_LOCATOR,
            )
            for source in sources
        )
        statuses = {
            pair.language_code: pair.status for pair in collection.language_pairs
        }
        sampling = FactDraft(
            fact_type="limitation",
            subject="Bounded Steam review sample method",
            statement=(
                "The player-feedback evidence is a fixed recent bounded sample and "
                "does not estimate prevalence. Exact-text deduplication does not "
                "detect translated or semantically equivalent reviews, and provider "
                "moderation plus local hygiene does not eliminate manipulation or "
                "selection bias."
            ),
            classification="observation",
            source_references=references,
            conflict_group=None,
            limitation=None,
        )
        language = FactDraft(
            fact_type="limitation",
            subject="Steam review language and privacy scope",
            statement=(
                f"English was {statuses['english'].replace('_', ' ')} and Simplified "
                f"Chinese was {statuses['schinese'].replace('_', ' ')}. Language is "
                "not nationality, residence, or market. Deterministic pattern "
                "filtering cannot guarantee removal of every personal name or "
                "identity-like phrase."
            ),
            classification="observation",
            source_references=references,
            conflict_group=None,
            limitation=None,
        )
        return (
            OwnedFactDraft(
                "structured_projector", "review.sampling_limitation", sampling
            ),
            OwnedFactDraft(
                "structured_projector",
                "review.language_privacy_limitation",
                language,
            ),
        )
