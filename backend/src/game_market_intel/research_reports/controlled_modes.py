"""Current controlled startup support and rejected legacy setting names."""

from collections.abc import Mapping
from typing import Literal

type ControlledMode = Literal["closed", "joint_selected", "joint_trial"]
CONTROLLED_MODES = frozenset({"closed", "joint_selected", "joint_trial"})
# Tombstones prevent removed profiles from silently becoming generic research.
# Values are never read: they may contain obsolete private configuration.
RETIRED_RESEARCH_KEYS = (
    "GMI_BFF_RESEARCH_OWNER",
    "GMI_BFF_RESEARCH_START",
    "GMI_BFF_RESEARCH_END",
    "GMI_BFF_RESEARCH_POLICY",
    "GMI_BFF_RESEARCH_QUERY",
    "GMI_BFF_RESEARCH_LANGUAGE",
    "GMI_BFF_RESEARCH_IGDB_ID",
    "GMI_BFF_RESEARCH_METADATA",
    "GMI_BFF_RESEARCH_STEAM_STORE",
    "GMI_BFF_RESEARCH_STEAM_FEEDBACK",
    "GMI_BFF_RESEARCH_ITAD_PRICE_SNAPSHOT",
    "GMI_BFF_RESEARCH_OPENCRITIC",
)


def require_current_research_inputs(source: Mapping[str, str], mode: object) -> None:
    """Reject obsolete support before any credential or profile value is read."""
    if "GMI_BFF_RESEARCH_MODE" in source and (
        type(mode) is not str or mode not in CONTROLLED_MODES
    ):
        raise ValueError("BFF configuration invalid: GMI_BFF_RESEARCH_MODE.")
    for key in RETIRED_RESEARCH_KEYS:
        if key in source:
            raise ValueError(f"BFF configuration invalid: {key}.")
