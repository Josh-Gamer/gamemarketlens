"""Closed joint settings and source keys deferred until durable source admission."""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from uuid import UUID

from pydantic import SecretStr

from game_market_intel.identity.service import IdentityCredentials
from game_market_intel.research_reports.controlled_research import (
    ControlledResearchConfiguration,
)
from game_market_intel.research_reports.cost_policy import LUNA_MODEL
from game_market_intel.research_reports.joint_configuration import (
    FAMILY,
    JointConfiguration,
)
from game_market_intel.research_reports.joint_contract import JointStop, Stream
from game_market_intel.sources.itad_prices import bounded_json

JOINT_CONFIGURATION_KEY = "GMI_BFF_RESEARCH_JOINT"
IGDB_KEYS = ("GMI_BFF_IGDB_CLIENT_ID", "GMI_BFF_IGDB_CLIENT_SECRET")


@dataclass(frozen=True, slots=True, repr=False)
class JointKeySource:
    source: Mapping[str, str]

    def configured(self, stream: Stream) -> bool:
        names = {
            "igdb": IGDB_KEYS,
            "opencritic": ("GMI_BFF_OPENCRITIC_API_KEY",),
            "itad": ("GMI_BFF_ITAD_API_KEY",),
        }.get(stream, ())
        try:
            for name in names:
                self._read(name, 255 if name == IGDB_KEYS[0] else 4096)
        except JointStop:
            return False
        return True

    def _read(self, name: str, maximum: int = 4096) -> str:
        value = self.source.get(name)
        if (
            type(value) is not str
            or not 1 <= len(value) <= maximum
            or not value.isascii()
            or any(ord(c) < 33 or ord(c) > 126 for c in value)
        ):
            raise JointStop("source_permission")
        return value

    def igdb(self) -> IdentityCredentials:
        return IdentityCredentials(
            self._read(IGDB_KEYS[0], 255),
            self._read(IGDB_KEYS[1]),
        )

    def critic(self) -> SecretStr:
        return SecretStr(self._read("GMI_BFF_OPENCRITIC_API_KEY"))

    def itad(self) -> SecretStr:
        return SecretStr(self._read("GMI_BFF_ITAD_API_KEY"))


def joint_configuration(source: Mapping[str, str]) -> ControlledResearchConfiguration:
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
    from game_market_intel.api.bff_opencritic_config import OPENCRITIC_CONFIGURATION_KEY

    try:
        if source.get("GMI_BFF_REPORT_MODEL") != LUNA_MODEL or any(
            key in source
            for key in (
                *CONTROLLED_RESEARCH_KEYS[1:],
                FEEDBACK_CONFIGURATION_KEY,
                METADATA_CONFIGURATION_KEY,
                STEAM_CONFIGURATION_KEY,
                ITAD_CONFIGURATION_KEY,
                OPENCRITIC_CONFIGURATION_KEY,
            )
        ):
            raise ValueError
        raw = source.get(JOINT_CONFIGURATION_KEY)
        if type(raw) is not str or not 1 <= len(raw.encode("utf-8")) <= 65536:
            raise ValueError
        data = _object(
            bounded_json(raw.encode("utf-8")),
            {"owner", "start", "end", "policy", "joint"},
        )
        joint = JointConfiguration.model_validate_json(
            json.dumps(data["joint"], allow_nan=False),
            strict=True,
        )
        owner = UUID(data["owner"])
        if joint.trial_window is not None or str(owner) != data["owner"]:
            raise ValueError
        selected = joint.scope.research_object
        return ControlledResearchConfiguration(
            mode="joint_selected",
            owner=owner,
            starts_at=_time(data["start"]),
            ends_at=_time(data["end"]),
            policy_version=data["policy"],
            query=selected.title,
            language=joint.scope.locale,
            igdb_id=int(selected.canonical_source_id),
            igdb_title=selected.title,
            families=(FAMILY,),
            joint=joint,
        )
    except Exception:
        raise _invalid(JOINT_CONFIGURATION_KEY) from None
