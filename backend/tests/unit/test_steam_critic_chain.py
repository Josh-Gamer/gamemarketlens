"""Independent cross-ID proof cannot be replaced by weaker or conflicting inputs."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from game_market_intel.research_reports.critic_cross_id import (
    verified_base_steam_cross_id,
)
from game_market_intel.research_reports.joint_contract import BindingExclusion

if TYPE_CHECKING:
    from test_steam_critic_missing_type import exact_scope
else:
    from tests.unit.test_steam_critic_missing_type import exact_scope


@pytest.mark.parametrize("field", ["provider_id", "method", "edition"])
def test_additional_binding_cannot_override_selected_proof(field: str) -> None:
    scope = exact_scope()
    selected = next(row for row in scope.bindings if row.stream == "steam_store")
    assert verified_base_steam_cross_id(scope, (selected,))
    other = selected.model_copy(update={field: "different"})
    assert not verified_base_steam_cross_id(scope, (other,))


@pytest.mark.parametrize("stream", ["igdb", "steam_store", "steam_reviews"])
def test_recorded_conflict_never_becomes_verified(stream: str) -> None:
    scope = exact_scope()
    conflict = BindingExclusion.model_validate(
        {"stream": stream, "reason": "identity_conflict"}
    )
    assert not verified_base_steam_cross_id(
        scope.model_copy(update={"binding_exclusions": (conflict,)})
    )
