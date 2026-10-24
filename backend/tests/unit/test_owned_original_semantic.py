"""Semantic original-only completion keeps valid single-source analysis."""

from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any
from unittest.mock import patch

import pytest

from game_market_intel.research_reports.strategy_semantic_artifact import (
    SavedSemanticResearch,
)
from game_market_intel.research_reports.strategy_semantic_units import DraftSynthesis
from game_market_intel.storage.report_extension_snapshot import StoredStrategyPayload

if TYPE_CHECKING:
    import test_owned_automatic_original as original_owner
    from test_automatic_original import selected_policy
    from test_strategy_semantic_generation import SemanticResponses
    from test_strategy_semantic_units import draft, word
else:
    import tests.unit.test_owned_automatic_original as original_owner
    from tests.unit.test_automatic_original import selected_policy
    from tests.unit.test_strategy_semantic_generation import SemanticResponses
    from tests.unit.test_strategy_semantic_units import draft, word


class OriginalResponses(SemanticResponses):
    def parse(self, **kwargs: Any) -> SimpleNamespace:
        if kwargs["text_format"] is not DraftSynthesis:
            return super().parse(**kwargs)
        self.calls.append(kwargs)
        evidence = json.loads(kwargs["input"])["evidence"][0]
        value = draft().model_dump()
        for index, row in enumerate(value["findings"]):
            row["supports"] = (evidence["evidence_id"],)
            row["subject_ids"] = (evidence["subject_id"],)
            row["text"] = word(
                "Unbound 999"
                if self.fault and not index
                else "The retained description supports a limited product comparison."
            )
        return SimpleNamespace(output_parsed=DraftSynthesis.model_validate(value))


@pytest.mark.parametrize("game", [0, 2])
@pytest.mark.parametrize("fault", [None, "one_invalid"])
def test_original_only_semantic_result_survives_return_and_saved_readback(
    game: int, fault: str | None
) -> None:
    async def run() -> None:
        with patch.object(
            original_owner,
            "selected_policy",
            side_effect=lambda: selected_policy(version="uniform-research-policy-v6"),
        ):
            owner = original_owner.OriginalOwner(game=game)
        owner.transport.fake = OriginalResponses(fault)
        result = await owner.run()
        assert isinstance(result.saved, SavedSemanticResearch)
        assert result.saved.artifact.partial is (fault is not None)
        assert len(result.saved.artifact.accepted) == (1 if fault else 2)
        assert len(result.saved.artifact.bundle.scope.subjects) == 1
        assert owner.saved_bytes is not None
        payload = StoredStrategyPayload.capture(owner.saved_bytes)
        assert (
            payload.validate(result.model_receipt.report_id, result.model_receipt)
            == result.saved
        )
        assert result.model_receipt.state == "completed"
        assert result.model_receipt.slot_released
        assert result.model_receipt.synthesis_spent == 440
        assert result.model_receipt.review_spent == 440
        assert len(owner.transport.requests) == 2
        assert owner.daily_products.settle_bound.call_count == 2
        owner.daily_products.finish.assert_not_called()
        owner.assert_no_collection()

    asyncio.run(run())
