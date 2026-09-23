"""Explicit critic configuration and schema-gated, deferred server key access."""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from uuid import UUID

from pydantic import SecretStr

from game_market_intel.research_reports.controlled_research import (
    ControlledResearchConfiguration,
)
from game_market_intel.research_reports.cost_policy import LUNA_MODEL
from game_market_intel.research_reports.opencritic_configuration import (
    FAMILY,
    OpenCriticConfiguration,
)
from game_market_intel.sources.itad_prices import bounded_json

OPENCRITIC_CONFIGURATION_KEY = "GMI_BFF_RESEARCH_OPENCRITIC"
OPENCRITIC_KEY = "GMI_BFF_OPENCRITIC_API_KEY"


@dataclass(frozen=True, slots=True, repr=False)
class OpenCriticKeySource:
    """Creating this holder does not read a key or construct a provider client."""

    source: Mapping[str, str]

    def read(self) -> SecretStr | None:
        raw = self.source.get(OPENCRITIC_KEY)
        if raw is None or raw == "":
            return None
        if (
            type(raw) is not str
            or not 1 <= len(raw) <= 4096
            or not raw.isascii()
            or any(ord(c) < 33 or ord(c) > 126 for c in raw)
        ):
            from game_market_intel.api.bff_application_config import _invalid

            raise _invalid(OPENCRITIC_KEY)
        return SecretStr(raw)


def opencritic_configuration(
    source: Mapping[str, str],
) -> ControlledResearchConfiguration:
    from game_market_intel.api.bff_application_config import (
        CONTROLLED_RESEARCH_KEYS,
        FEEDBACK_CONFIGURATION_KEY,
        METADATA_CONFIGURATION_KEY,
        STEAM_CONFIGURATION_KEY,
        _invalid,
        _object,
        _time,
    )
    from game_market_intel.api.bff_itad_config import ITAD_CONFIGURATION_KEY

    try:
        if (
            any(
                key in source
                for key in (
                    *CONTROLLED_RESEARCH_KEYS[1:],
                    FEEDBACK_CONFIGURATION_KEY,
                    METADATA_CONFIGURATION_KEY,
                    STEAM_CONFIGURATION_KEY,
                    ITAD_CONFIGURATION_KEY,
                )
            )
            or source.get("GMI_BFF_REPORT_MODEL") != LUNA_MODEL
        ):
            raise ValueError
        raw = source.get(OPENCRITIC_CONFIGURATION_KEY)
        if type(raw) is not str or not 1 <= len(raw.encode("utf-8")) <= 4096:
            raise ValueError
        data = _object(
            bounded_json(raw.encode("utf-8")),
            {
                "owner",
                "start",
                "end",
                "policy",
                "query",
                "language",
                "selected_title",
                "critic",
            },
        )
        critic = OpenCriticConfiguration.model_validate_json(
            json.dumps(data["critic"], allow_nan=False),
            strict=True,
        )
        owner = UUID(data["owner"])
        if str(owner) != data["owner"]:
            raise ValueError
        return ControlledResearchConfiguration(
            mode="opencritic_selected",
            owner=owner,
            starts_at=_time(data["start"]),
            ends_at=_time(data["end"]),
            policy_version=data["policy"],
            query=data["query"],
            language=data["language"],
            igdb_id=critic.binding.igdb_id,
            igdb_title=data["selected_title"],
            families=(FAMILY,),
            steam_app_id=critic.binding.steam_app_id,
            opencritic=critic,
        )
    except Exception:
        raise _invalid(OPENCRITIC_CONFIGURATION_KEY) from None
