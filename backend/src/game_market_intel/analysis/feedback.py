"""Deterministic, offline theme analysis for bounded player feedback."""

from dataclasses import dataclass
from typing import Literal

from game_market_intel.models import NormalizedPlayerFeedback, PlayerFeedbackTheme

FEEDBACK_ANALYZER_VERSION = "deterministic-keyword-rules-v1"


@dataclass(frozen=True)
class _ThemeRule:
    title: str
    keywords: tuple[str, ...]
    sentiment: Literal["positive", "mixed", "negative"]
    analysis: str


_THEME_RULES = (
    _ThemeRule(
        title="Combat feel and build variety",
        keywords=("combat", "weapon", "weapons"),
        sentiment="positive",
        analysis=(
            "The supplied feedback suggests that responsive combat and weapon "
            "experimentation support repeat-run variety."
        ),
    ),
    _ThemeRule(
        title="Narrative as run-to-run motivation",
        keywords=("conversation", "conversations", "dialogue", "story progress"),
        sentiment="positive",
        analysis=(
            "The supplied feedback suggests that changing conversations and story "
            "progress help maintain motivation across repeated runs."
        ),
    ),
    _ThemeRule(
        title="Upgrade onboarding clarity",
        keywords=(
            "upgrade choices",
            "difficult to understand",
            "unclear",
            "confusing",
        ),
        sentiment="negative",
        analysis=(
            "The supplied feedback indicates a possible early-run clarity issue "
            "around upgrade choices."
        ),
    ),
    _ThemeRule(
        title="Room repetition",
        keywords=("repeated rooms", "repetition", "became familiar"),
        sentiment="mixed",
        analysis=(
            "The supplied feedback suggests that room familiarity may create "
            "repetition, while other changing elements can partially offset it."
        ),
    ),
)


def analyze_player_feedback(
    feedback: tuple[NormalizedPlayerFeedback, ...],
) -> tuple[PlayerFeedbackTheme, ...]:
    """Apply fixed rules and retain supporting evidence IDs."""

    themes: list[PlayerFeedbackTheme] = []
    for rule in _THEME_RULES:
        evidence_ids = tuple(
            item.evidence_id
            for item in feedback
            if any(keyword in item.text.casefold() for keyword in rule.keywords)
        )
        if evidence_ids:
            themes.append(
                PlayerFeedbackTheme(
                    title=rule.title,
                    sentiment=rule.sentiment,
                    analysis=rule.analysis,
                    evidence_ids=evidence_ids,
                )
            )
    return tuple(themes)
