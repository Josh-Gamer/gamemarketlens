"""Server-owned numeric facts from validated A/B and saved C source projections.

No arbitrary prose quantities or model-supplied values. Closed dimensional
terms retain their source-copy role. Saved proofs must be rebound with this
projector, not merely checked against an evidence hash.
"""

from __future__ import annotations

import json
import re
from datetime import UTC, date, datetime
from decimal import Decimal, InvalidOperation

from game_market_intel.research_reports.competition_bundle import CompetitionBundle
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.strategy_contract import (
    StrategyBundle,
    StrategyEvidence,
)
from game_market_intel.research_reports.strategy_news_bundle import NewsStrategyBundle
from game_market_intel.research_reports.strategy_news_numeric import news_numeric_facts
from game_market_intel.research_reports.strategy_numeric_facts import (
    NumericCatalog,
    NumericFact,
    NumericMeaning,
    NumericQualification,
    SubjectName,
)
from game_market_intel.research_reports.strategy_play_numbers import play_numeric_facts
from game_market_intel.sources.itad_projection import ItadOffer

# Closed projection emitted by joint_projection for these exact retained fields.
# This parses a known source-owned representation, never arbitrary narrative digits.
_CRITIC_FIELDS: dict[str, tuple[NumericMeaning, str, str]] = {
    "/top_critic_average": (
        "top_critic_average",
        "Top Critic Average / 100",
        "score_100",
    ),
    "/all_numeric_review_average": (
        "all_numeric_review_average",
        "All numeric review average / 100",
        "score_100",
    ),
    "/critics_recommend_percent": (
        "recommend_percent",
        "Critics recommend percent",
        "percent",
    ),
}


def _critic_fact(original: StrategyEvidence, title: str) -> NumericFact | None:
    field = _CRITIC_FIELDS.get(original.locator)
    if field is None or not original.source_url.startswith(
        "https://opencritic.com/game/"
    ):
        return None
    meaning, label, unit = field
    prefix = f"OpenCritic {label}: "
    suffix = "; denominator unknown; mixed-platform aggregate."
    if (
        original.nature != "source_fact"
        or original.section != "professional_critic_evaluation"
        or original.time_basis != "retrieved_snapshot"
        or not original.statement.startswith(prefix)
        or not original.statement.endswith(suffix)
    ):
        raise ValueError("Critic numeric projection differs from its source field.")
    raw = original.statement[len(prefix) : -len(suffix)]
    try:
        value = Decimal(raw)
    except InvalidOperation:
        raise ValueError("Critic numeric projection is not a source decimal.") from None
    if str(value) != raw:
        raise ValueError("Critic numeric projection is not canonical.")
    return NumericFact(
        subject_id=original.subject_id,
        subject_title=title,
        evidence_id=original.evidence_id,
        evidence_sha256=original.content_sha256,
        meaning=meaning,
        value=value,
        unit=unit,
        observed_at=original.observed_at,
        scope="OpenCritic / mixed platforms",
        qualification="critic_denominator_unknown",
    )


def _release_fact(original: StrategyEvidence, title: str) -> NumericFact | None:
    """Only two existing, source-owned IGDB first-release representations."""
    if not original.source_url.startswith("https://www.igdb.com/games/"):
        return None
    locator = original.locator
    if locator not in {
        "json:igdb_game_profile_source_v1#/first_release_date",
        "/profile/first_release_date",
    }:
        # Edition-base and contextual release rows are different subjects/scopes.
        return None
    if (
        original.nature != "source_fact"
        or original.time_basis != "retrieved_snapshot"
        or original.reading_extent != "retained_fact"
    ):
        raise ValueError("Release date projection differs from its source field.")
    if locator == "/profile/first_release_date":
        timestamp = json.loads(original.statement)
        if type(timestamp) is not int:
            raise ValueError("Profile release date is not an exact timestamp.")
        try:
            value = datetime.fromtimestamp(timestamp, tz=UTC).date()
        except (OSError, OverflowError, ValueError):
            raise ValueError(
                "Profile release timestamp is outside the date range."
            ) from None
    else:
        prefix, suffix = "IGDB reports the first release date as ", " UTC."
        if not original.statement.startswith(prefix) or not original.statement.endswith(
            suffix
        ):
            raise ValueError("Release date projection is not canonical.")
        raw = original.statement[len(prefix) : -len(suffix)]
        value = date.fromisoformat(raw)
        if value.isoformat() != raw:
            raise ValueError("Release date projection is not canonical.")
    return NumericFact(
        subject_id=original.subject_id,
        subject_title=title,
        evidence_id=original.evidence_id,
        evidence_sha256=original.content_sha256,
        meaning="release_date",
        value=value,
        unit="calendar_date",
        observed_at=original.observed_at,
        scope="IGDB / first release",
        qualification="source_release_date",
    )


def _description_terms(
    original: StrategyEvidence, title: str
) -> tuple[NumericFact, ...]:
    """Bind a closed lexical category, never infer dimensions from a number.

    A source may contrast or negate a term. The label deliberately asserts only
    its presence in the copy; the original context and independent review still
    decide whether an interpretation is supported.
    """
    if (
        original.nature != "source_fact"
        or original.time_basis != "retrieved_snapshot"
        or original.reading_extent != "retained_fact"
    ):
        return ()
    if original.source_url.startswith("https://www.igdb.com/games/"):
        locators = {
            "/summary",
            "/storyline",
            "/profile/summary",
            "json:igdb_game_profile_source_v1#/summary",
            "json:igdb_game_profile_source_v1#/storyline",
        }
        scope = "IGDB / description"
    elif original.source_url.startswith("https://store.steampowered.com/app/"):
        locators = {"/short_description", "/about_text"}
        scope = "Steam / first-party description"
    else:
        return ()
    if original.locator not in locators:
        return ()
    terms = sorted(
        set(
            re.findall(
                r"(?<![A-Za-z0-9_.])([23])D(?![A-Za-z0-9_])",
                original.statement,
                flags=re.IGNORECASE,
            )
        )
    )
    return tuple(
        NumericFact(
            subject_id=original.subject_id,
            subject_title=title,
            evidence_id=original.evidence_id,
            evidence_sha256=original.content_sha256,
            meaning="description_dimension",
            value=Decimal(term),
            unit="dimension_term",
            observed_at=original.observed_at,
            scope=scope,
            qualification="source_term_only",
        )
        for term in terms
    )


def build_numeric_catalog(
    bundle: StrategyBundle | CompetitionBundle | NewsStrategyBundle, *, now: datetime
) -> NumericCatalog:
    """Project only exact permitted facts; missing values never become zero."""
    utc(now)
    # Revalidate the retained graph, including metric/source equality, even when
    # a caller obtained a Pydantic model through model_copy/model_construct.
    source = type(bundle).model_validate_json(bundle.model_dump_json())
    if isinstance(source, NewsStrategyBundle):
        source.require_retained(now)
        base = build_numeric_catalog(source.base, now=now)
        commercial = source.commercial_materials(now=now, check=lambda: None)
        catalog = NumericCatalog(
            version=(
                "semantic-numeric-catalog-v4"
                if base.version == "semantic-numeric-catalog-v4"
                else "semantic-numeric-catalog-v3"
                if source.commercial is not None
                else "semantic-numeric-catalog-v2"
            ),
            facts=(
                *base.facts,
                *news_numeric_facts(source, now=now),
                *(fact for material in commercial for fact in material.catalog.facts),
            ),
            subject_names=base.subject_names,
        )
        catalog.require_authority(
            evidence={
                row.evidence_id: (row.subject_id, row.content_sha256)
                for row in source.evidence
                if row.model_allowed
            },
            subjects={
                row.subject_id: row.title for row in source.scope_for("model").subjects
            },
        )
        return catalog
    if now < source.scope.as_of:
        raise ValueError("Numeric source cutoff is in the future.")
    if isinstance(source, CompetitionBundle):
        source.require_retained(now)
    scope = (
        source.scope_for("model")
        if isinstance(source, CompetitionBundle)
        else source.scope
    )
    subjects = {row.subject_id: row.title for row in scope.subjects}
    evidence = {row.evidence_id: row for row in source.evidence if row.model_allowed}
    facts: list[NumericFact] = []
    for candidate in evidence.values():
        title = subjects[candidate.subject_id]
        facts.extend(_description_terms(candidate, title))
        for projected in (
            _critic_fact(candidate, title),
            _release_fact(candidate, title),
        ):
            if projected is not None:
                facts.append(projected)
    for metric in source.metrics:
        original = evidence.get(metric.evidence_id)
        if original is None or metric.value is None:
            continue
        payload = json.loads(original.statement)
        payload.pop("country")
        offer = ItadOffer.model_validate_json(json.dumps(payload))
        prices: tuple[tuple[NumericMeaning, Decimal, str], ...] = (
            ("price", metric.value, metric.currency),
            ("regular_price", offer.regular.amount, offer.regular.currency),
            ("discount_percent", Decimal(offer.cut), "percent"),
        )
        for meaning, value, unit in prices:
            facts.append(
                NumericFact(
                    subject_id=metric.subject_id,
                    subject_title=subjects[metric.subject_id],
                    evidence_id=original.evidence_id,
                    evidence_sha256=original.content_sha256,
                    meaning=meaning,
                    value=value,
                    unit=unit,
                    observed_at=metric.observed_at,
                    scope=f"{metric.platform} / {metric.region} / {metric.shop}",
                    qualification="snapshot_not_availability",
                )
            )
    if isinstance(source, CompetitionBundle):
        for row in source.histories:
            original = evidence.get(row.evidence_id)
            if original is None:
                continue
            snapshot = row.snapshot
            request = snapshot.request
            events = [
                event
                for event in snapshot.events
                if request.window_start <= event.timestamp <= request.window_end
            ]
            amounts = [
                event.deal.price.amount for event in events if event.deal is not None
            ]
            values: list[tuple[NumericMeaning, Decimal, str, NumericQualification]] = [
                ("observations", Decimal(len(events)), "count", "events_not_days"),
                (
                    "missing_observations",
                    Decimal(len(events) - len(amounts)),
                    "count",
                    "missing_not_zero",
                ),
            ]
            if amounts:
                values.extend(
                    (
                        (
                            "minimum_price",
                            min(amounts),
                            request.currency,
                            "extrema_not_continuous",
                        ),
                        (
                            "maximum_price",
                            max(amounts),
                            request.currency,
                            "extrema_not_continuous",
                        ),
                    )
                )
            for meaning, value, unit, qualification in values:
                facts.append(
                    NumericFact(
                        subject_id=row.subject_id,
                        subject_title=subjects[row.subject_id],
                        evidence_id=original.evidence_id,
                        evidence_sha256=original.content_sha256,
                        meaning=meaning,
                        value=value,
                        unit=unit,
                        observed_at=snapshot.retrieved_at,
                        window_start=request.window_start,
                        window_end=request.window_end,
                        scope=(
                            f"{request.platform} / {request.country} / "
                            f"itad-shop-{request.shop}"
                        ),
                        qualification=qualification,
                    )
                )
        for material in source.play_materials():
            if material.permitted("model"):
                facts.extend(
                    play_numeric_facts(material, subjects[material.subject_id])
                )
    catalog = NumericCatalog(
        version=(
            "semantic-numeric-catalog-v4"
            if isinstance(source, CompetitionBundle)
            and source.schema_version == "strategy_evidence_v7"
            else "semantic-numeric-catalog-v1"
        ),
        facts=tuple(facts),
        subject_names=tuple(
            SubjectName(subject_id=key, title=title) for key, title in subjects.items()
        ),
    )
    catalog.require_authority(
        evidence={
            key: (row.subject_id, row.content_sha256) for key, row in evidence.items()
        },
        subjects=subjects,
    )
    return catalog


def validate_numeric_catalog(
    catalog: NumericCatalog,
    bundle: StrategyBundle | CompetitionBundle | NewsStrategyBundle,
    *,
    now: datetime,
) -> None:
    """Recompute values, units, dates, meanings and custody at the read boundary."""
    if catalog != build_numeric_catalog(bundle, now=now):
        raise ValueError("Numeric facts differ from their exact retained source.")
