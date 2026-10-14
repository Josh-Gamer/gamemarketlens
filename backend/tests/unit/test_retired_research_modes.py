"""Retired deployment profiles fail closed; local composition remains explicit."""

from collections.abc import Iterator, Mapping
from typing import TYPE_CHECKING, Any

import pytest

from game_market_intel.api.bff_application_config import (
    BFF_CONFIGURATION_KEYS,
    load_bff_application_configuration,
    load_controlled_research,
)
from game_market_intel.api.bff_configuration_snapshot import BffInputSnapshot
from game_market_intel.api.render_entry import RenderFreeIngress, RenderPreparationError
from game_market_intel.research_reports.controlled_modes import RETIRED_RESEARCH_KEYS
from game_market_intel.research_reports.controlled_research import (
    ControlledResearchConfiguration,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable

if TYPE_CHECKING:
    from test_bff_application_config import synthetic_configuration
else:
    from tests.unit.test_bff_application_config import synthetic_configuration

RETIRED = (
    "search_only",
    "igdb_only",
    "metadata_search",
    "metadata_selected",
    "steam_store_selected",
    "steam_feedback_selected",
    "itad_price_selected",
    "opencritic_selected",
)


class GuardedInputs(Mapping[str, str]):
    """Only public switches can be read; stale payloads and secrets are sealed."""

    def __init__(self, values: dict[str, Any]) -> None:
        self._items = values
        self.reads: list[str] = []

    def __getitem__(self, key: str) -> Any:
        self.reads.append(key)
        if key not in self._items:
            raise KeyError(key)
        assert key in {
            "GMI_BFF_MODE",
            "GMI_BFF_PUBLIC_SIGNUP_ENABLED",
            "GMI_BFF_RESEARCH_MODE",
            "GMI_BFF_REPORT_MODEL",
        }, f"Must reject before reading {key}"
        return self._items[key]

    def __contains__(self, key: object) -> bool:
        return key in self._items

    def __iter__(self) -> Iterator[str]:
        raise AssertionError("Do not enumerate secrets to reject an old profile.")

    def __len__(self) -> int:
        return len(self._items)


@pytest.mark.parametrize(
    "mode", [*RETIRED, "", "JOINT_TRIAL", " joint_trial", None, True]
)
def test_retired_and_invalid_modes_reject_before_private_input(mode: Any) -> None:
    for loader in (
        load_controlled_research,
        load_bff_application_configuration,
        lambda source: BffInputSnapshot(source, BFF_CONFIGURATION_KEYS),
    ):
        source = GuardedInputs(
            {
                "GMI_BFF_MODE": "auth0",
                "GMI_BFF_RESEARCH_MODE": mode,
                "GMI_BFF_OPENAI_API_KEY": "sealed-canary",
            }
        )
        with pytest.raises(ValueError) as error:
            loader(source)
        assert "sealed-canary" not in str(error.value)


@pytest.mark.parametrize("field", RETIRED_RESEARCH_KEYS)
@pytest.mark.parametrize("mode", ["absent", "closed", "joint_selected", "joint_trial"])
def test_stale_fields_never_fall_back_or_mix_with_current_profiles(
    field: str,
    mode: str,
) -> None:
    values = {"GMI_BFF_MODE": "auth0", field: "sealed-stale-payload"}
    if mode != "absent":
        values["GMI_BFF_RESEARCH_MODE"] = mode
    for loader in (
        load_controlled_research,
        load_bff_application_configuration,
        lambda source: BffInputSnapshot(source, BFF_CONFIGURATION_KEYS),
    ):
        with pytest.raises(ValueError) as error:
            loader(GuardedInputs(values))
        assert "sealed-stale-payload" not in str(error.value)


@pytest.mark.parametrize("mode", RETIRED)
def test_direct_composition_cannot_reintroduce_retired_mode(mode: Any) -> None:
    with pytest.raises(ResearchCostUnavailable):
        ControlledResearchConfiguration(mode=mode)

    async def no_application(*args: Any) -> None:
        raise AssertionError("Retired ingress must not start an application.")

    with pytest.raises(RenderPreparationError):
        RenderFreeIngress(
            no_application,
            host="synthetic.example",
            research_mode=mode,
        )


def test_absent_local_mode_and_closed_reading_are_still_distinct() -> None:
    local = load_bff_application_configuration(synthetic_configuration())
    assert local is not None and local.controlled_research is None
    closed = load_bff_application_configuration(
        {
            **synthetic_configuration(),
            "GMI_BFF_RESEARCH_MODE": "closed",
        }
    )
    assert closed is not None
    assert closed.controlled_research == ControlledResearchConfiguration()
    disabled = GuardedInputs(
        {
            "GMI_BFF_MODE": "disabled",
            "GMI_BFF_RESEARCH_MODE": "igdb_only",
            "GMI_BFF_OPENAI_API_KEY": "sealed-canary",
        }
    )
    assert load_bff_application_configuration(disabled) is None
    assert disabled.reads == ["GMI_BFF_MODE"]
