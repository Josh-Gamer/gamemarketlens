"""Exact A/B dispatch; unknown versions never enter the saved report reader."""

from __future__ import annotations

import json
from typing import Literal

from game_market_intel.research_reports.competition_artifact import SavedCompetition
from game_market_intel.research_reports.competition_bundle import CompetitionBundle
from game_market_intel.research_reports.competition_plan import CompetitionPlan
from game_market_intel.research_reports.competition_receipt import CompetitionReceipt
from game_market_intel.research_reports.strategy_capacity import (
    C_SAVED_BYTES,
    saved_byte_limit,
)
from game_market_intel.research_reports.strategy_contract import (
    StrategyBundle,
)
from game_market_intel.research_reports.strategy_figures import SavedStrategy
from game_market_intel.research_reports.strategy_news_bundle import NewsStrategyBundle
from game_market_intel.research_reports.strategy_plan import StrategyPlan
from game_market_intel.research_reports.strategy_receipt import (
    StrategyAction,
    StrategyReceipt,
)
from game_market_intel.research_reports.strategy_semantic_artifact import (
    SavedSemanticResearch,
)

type ResearchPlan = StrategyPlan | CompetitionPlan
type ResearchReceipt = StrategyReceipt | CompetitionReceipt
type SavedResearch = SavedStrategy | SavedCompetition | SavedSemanticResearch
type CollectionAction = Literal[
    "source_dispatch",
    "source_return",
    "source_settle",
    "source_release",
    "source_timeout",
    "source_failure",
]
type ResearchAction = StrategyAction | CollectionAction


def parse_plan(value: object) -> ResearchPlan:
    if not isinstance(value, dict):
        raise ValueError("Strategic plan is unavailable.")
    raw = json.dumps(value, allow_nan=False)
    if value.get("version") == "strategic-competition-plan-v1":
        return CompetitionPlan.model_validate_json(raw)
    if value.get("version") == "strategic-plan-v1":
        return StrategyPlan.model_validate_json(raw)
    raise ValueError("Strategic plan version is unavailable.")


def model_plan(plan: ResearchPlan) -> StrategyPlan:
    return plan.model_plan if isinstance(plan, CompetitionPlan) else plan


def parse_receipt(value: object) -> ResearchReceipt:
    if not isinstance(value, dict):
        raise ValueError("Strategic receipt is unavailable.")
    raw = json.dumps(value, allow_nan=False)
    plan = value.get("plan")
    if isinstance(plan, dict) and plan.get("version") == (
        "strategic-competition-plan-v1"
    ):
        return CompetitionReceipt.model_validate_json(raw)
    if isinstance(plan, dict) and plan.get("version") == "strategic-plan-v1":
        return StrategyReceipt.model_validate_json(raw)
    raise ValueError("Strategic receipt version is unavailable.")


def parse_saved(payload: bytes) -> SavedResearch:
    if type(payload) is not bytes or not 1 <= len(payload) <= C_SAVED_BYTES:
        raise ValueError("Strategic original is outside the byte boundary.")
    value = json.loads(payload)
    if not isinstance(value, dict) or len(payload) > saved_byte_limit(
        value.get("schema_version")
    ):
        raise ValueError("Strategic version exceeds its saved byte boundary.")
    if isinstance(value, dict) and value.get("schema_version") in {
        "saved_strategic_research_v3",
        "saved_strategic_research_v4",
        "saved_strategic_research_v5",
        "saved_strategic_research_v6",
    }:
        return SavedSemanticResearch.model_validate_json(payload)
    if isinstance(value, dict) and value.get("schema_version") == (
        "saved_strategic_research_v2"
    ):
        return SavedCompetition.model_validate_json(payload)
    if isinstance(value, dict) and value.get("schema_version") == (
        "saved_strategic_research_v1"
    ):
        return SavedStrategy.model_validate_json(payload)
    raise ValueError("Strategic original version is unavailable.")


def original_bundle(saved: SavedResearch) -> StrategyBundle:
    bundle = saved.artifact.bundle
    if isinstance(bundle, NewsStrategyBundle):
        bundle = bundle.base
    return bundle.base if isinstance(bundle, CompetitionBundle) else bundle


def validate_saved_protocol(saved: SavedResearch, plan: StrategyPlan) -> None:
    semantic = isinstance(saved, SavedSemanticResearch)
    if semantic != plan.semantic or (
        plan.version == "strategic-plan-v4"
        and saved.schema_version
        not in {"saved_strategic_research_v5", "saved_strategic_research_v6"}
    ):
        raise ValueError("Saved wording protocol differs from its execution plan.")
