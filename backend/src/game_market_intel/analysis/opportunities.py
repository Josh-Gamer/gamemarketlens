"""Deterministic opportunity and risk analysis over normalized evidence."""

from dataclasses import dataclass
from typing import Literal

from game_market_intel.models import (
    NormalizedProject,
    OpportunityRiskItem,
    PlayerFeedbackTheme,
)

OPPORTUNITY_RISK_ANALYZER_VERSION = "deterministic-opportunity-risk-rules-v1"


@dataclass(frozen=True)
class _FindingRule:
    theme_title: str
    kind: Literal["opportunity", "risk"]
    title: str
    analysis: str
    competitor_keywords: tuple[str, ...] = ()
    competitor_supported_analysis: str | None = None


_FINDING_RULES = (
    _FindingRule(
        theme_title="Combat feel and build variety",
        kind="opportunity",
        title="Combat feel as a replayability signal",
        analysis=(
            "The supplied feedback links responsive combat and weapon "
            "experimentation with repeat-run interest, making combat feel and "
            "build variety a supported opportunity signal."
        ),
        competitor_keywords=("combat", "weapon", "weapons", "variation"),
        competitor_supported_analysis=(
            "The supplied feedback links responsive combat and weapon "
            "experimentation with repeat-run interest. Supplied competitor "
            "records also emphasize combat, weapons, or run variation, making "
            "combat feel and build variety a supported opportunity signal."
        ),
    ),
    _FindingRule(
        theme_title="Narrative as run-to-run motivation",
        kind="opportunity",
        title="Narrative progress as a run-motivation signal",
        analysis=(
            "The supplied feedback suggests conversations and story progress "
            "can make failed runs feel productive, making narrative continuity "
            "a supported opportunity signal."
        ),
    ),
    _FindingRule(
        theme_title="Upgrade onboarding clarity",
        kind="risk",
        title="Upgrade clarity friction",
        analysis=(
            "The supplied feedback identifies difficulty understanding upgrade "
            "choices in early runs, making onboarding clarity a supported risk "
            "signal."
        ),
    ),
    _FindingRule(
        theme_title="Room repetition",
        kind="risk",
        title="Room repetition fatigue",
        analysis=(
            "The supplied feedback describes room familiarity as repetition, "
            "making run-environment fatigue a supported risk signal."
        ),
        competitor_keywords=("route variation", "variation"),
        competitor_supported_analysis=(
            "The supplied feedback describes room familiarity as repetition. At "
            "least one supplied competitor record also foregrounds route or run "
            "variation, making room repetition a supported risk signal."
        ),
    ),
)


def _matching_competitor_ids(
    project: NormalizedProject, keywords: tuple[str, ...]
) -> tuple[str, ...]:
    if not keywords:
        return ()

    matching_ids: list[str] = []
    for competitor in project.competitors:
        searchable_text = " ".join(
            (
                competitor.name,
                competitor.genre,
                " ".join(competitor.platforms),
                competitor.positioning,
                " ".join(competitor.differentiators),
            )
        ).casefold()
        if any(keyword in searchable_text for keyword in keywords):
            matching_ids.append(competitor.evidence_id)
    return tuple(matching_ids)


def _dedupe_evidence_ids(*groups: tuple[str, ...]) -> tuple[str, ...]:
    seen: set[str] = set()
    deduped: list[str] = []
    for group in groups:
        for evidence_id in group:
            if evidence_id not in seen:
                seen.add(evidence_id)
                deduped.append(evidence_id)
    return tuple(deduped)


def analyze_opportunities_and_risks(
    project: NormalizedProject,
    themes: tuple[PlayerFeedbackTheme, ...],
) -> tuple[OpportunityRiskItem, ...]:
    """Derive bounded opportunity/risk findings without provider calls."""

    themes_by_title = {theme.title: theme for theme in themes}
    findings: list[OpportunityRiskItem] = []
    for rule in _FINDING_RULES:
        theme = themes_by_title.get(rule.theme_title)
        if theme is None:
            continue

        competitor_ids = _matching_competitor_ids(project, rule.competitor_keywords)
        evidence_ids = _dedupe_evidence_ids(theme.evidence_ids, competitor_ids)
        analysis = rule.analysis
        if competitor_ids and rule.competitor_supported_analysis is not None:
            analysis = rule.competitor_supported_analysis

        findings.append(
            OpportunityRiskItem(
                kind=rule.kind,
                title=rule.title,
                analysis=analysis,
                evidence_ids=evidence_ids,
            )
        )
    return tuple(findings)
