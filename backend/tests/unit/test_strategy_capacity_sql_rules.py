"""Versioned capacity successors retain guards and reject repeated installation."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

import pytest

from game_market_intel.storage.postgresql import (
    competition_collection_authority as base,
)
from game_market_intel.storage.postgresql import language_collection_rules as language
from game_market_intel.storage.postgresql import language_plan_rules as language_plan
from game_market_intel.storage.postgresql import news_competition_rules as news
from game_market_intel.storage.postgresql import (
    product_job_commercial_checkpoint as checkpoint,
)
from game_market_intel.storage.postgresql import product_job_phase_schema as phase
from game_market_intel.storage.postgresql import report_retention_rules as retention
from game_market_intel.storage.postgresql import (
    semantic_validation_collection_rules as semantic,
)
from game_market_intel.storage.postgresql import (
    semantic_validation_policy_rules as policy,
)
from game_market_intel.storage.postgresql import strategy_capacity_rules as capacity
from game_market_intel.storage.postgresql import strategy_commands as command
from game_market_intel.storage.postgresql import (
    strategy_timing_collection_rules as timing,
)
from game_market_intel.storage.postgresql import strategy_timing_policy_rules as clock
from game_market_intel.storage.postgresql import uniform_research_authority as authority
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

if TYPE_CHECKING:
    from test_commercial_policy_admission import PREDECESSORS as ADMISSION
    from test_commercial_strategy_publication import PREDECESSORS as PUBLICATION
else:
    from tests.unit.test_commercial_policy_admission import PREDECESSORS as ADMISSION
    from tests.unit.test_commercial_strategy_publication import (
        PREDECESSORS as PUBLICATION,
    )

# Reproduce the actual cost-input migration's validation branch before extracting
# the read-only authority. This test does not install or modify old migrations.
_INPUT_CALIBRATION = """AND (
                (cost->>'version'='strategic-core-gpt6-v1'
                 AND cost->>'bound_method'='responses-full-context-v1')
                OR (cost->>'version'='strategic-core-gpt6-v2'
                 AND cost->>'bound_method'='responses-max-input-v1'))"""
_VALIDATOR = policy.strategy_validator(
    clock.strategy_validator(
        authority.strategy_validator(
            replace_once(
                command.CONFIGURE,
                "AND cost->>'version'='strategic-core-gpt6-v1'",
                _INPUT_CALIBRATION,
            )
        )
    )
)
_COLLECTION = language_plan.validator(
    news.validator(
        semantic.validator(
            timing.validator(retention.collection_validator(base.VALIDATE))
        )
    )
)
_PREDECESSORS = (
    (capacity.strategy_validator, _VALIDATOR),
    (capacity.uniform_validator, language.policy(ADMISSION[0][0](ADMISSION[0][1]))),
    (capacity.strategy_plan, ADMISSION[1][0](ADMISSION[1][1])),
    (capacity.collection_validator, _COLLECTION),
    (capacity.checkpoint, checkpoint.validation(phase.VALIDATE)),
    (capacity.competition, PUBLICATION[0][0](PUBLICATION[0][1])),
    (capacity.command, PUBLICATION[2][0](PUBLICATION[2][1])),
)


@pytest.mark.parametrize("transform,previous", _PREDECESSORS)
def test_capacity_requires_exact_unexpanded_predecessor(
    transform: Callable[[str], str], previous: str
) -> None:
    updated = transform(previous)
    assert updated != previous
    with pytest.raises(ValueError):
        transform(updated)
    with pytest.raises(ValueError):
        transform("SELECT true")


def test_new_byte_envelope_keeps_token_fee_owner_and_source_checks() -> None:
    updated = capacity.strategy_validator(_VALIDATOR)
    for guard in (
        "p_plan->>'owner_user_id' IS DISTINCT FROM p_owner::text",
        "p_plan->'model_calls' IS DISTINCT FROM '2'::jsonb",
        "p_plan->'correction_calls' IS DISTINCT FROM '0'::jsonb",
        "cost->'extraction_output'='16384'::jsonb",
        "cost->'synthesis_output'='8192'::jsonb",
        "control.policy-ARRAY",
        "Strategic source authorization unavailable.",
        "Ambiguous strategic source authorization.",
    ):
        assert guard in updated
    assert "GRANT " not in updated
    assert "UPDATE " not in updated
    assert "INSERT " not in updated


def test_expanded_publication_keeps_independent_parent_and_fee_authority() -> None:
    competition = capacity.competition(PUBLICATION[0][0](PUBLICATION[0][1]))
    command_body = capacity.command(PUBLICATION[2][0](PUBLICATION[2][1]))
    for guard in (
        "gmi.require_product_job_model_phase",
        "gmi.password_business_guard",
        "Expanded strategy requires its commercial parent.",
    ):
        assert guard in competition
    for guard in (
        "gmi.automatic_strategy_allowed",
        "gmi.require_product_job_model_phase",
        "Expanded strategy requires saved commercial custody.",
        "p_action IN ('reserve','dispatch','complete')",
    ):
        assert guard in command_body


def test_capacity_does_not_raise_collection_or_legacy_caps() -> None:
    updated = capacity.collection_validator(_COLLECTION)
    assert "synthesis_input_bytes" not in updated
    assert "8388608" not in updated
    for transform, prior in _PREDECESSORS[-2:]:
        assert "ELSE 1048576 END)" in transform(prior)
