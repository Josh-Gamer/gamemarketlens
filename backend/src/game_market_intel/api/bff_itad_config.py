"""Explicit finite ITAD profile; server key is optional and never public."""

from __future__ import annotations

import re
from collections.abc import Mapping
from uuid import UUID

from pydantic import SecretStr

from game_market_intel.research_reports.controlled_research import (
    ControlledResearchConfiguration,
)
from game_market_intel.research_reports.cost_policy import LUNA_MODEL
from game_market_intel.research_reports.itad_configuration import (
    ItadSavedParentConfiguration,
)

ITAD_CONFIGURATION_KEY = "GMI_BFF_RESEARCH_ITAD_PRICE_SNAPSHOT"
ITAD_KEY = "GMI_BFF_ITAD_API_KEY"


def itad_key(
    source: Mapping[str, str], config: ControlledResearchConfiguration | None
) -> SecretStr | None:
    if config is None or config.mode != "itad_price_selected":
        return None
    raw = source.get(ITAD_KEY)
    if raw is None or raw == "":
        return None
    if (
        type(raw) is not str
        or not 1 <= len(raw) <= 4096
        or not raw.isascii()
        or any(ord(c) < 33 or ord(c) > 126 for c in raw)
    ):
        from game_market_intel.api.bff_application_config import _invalid

        raise _invalid(ITAD_KEY)
    return SecretStr(raw)


def itad_configuration(source: Mapping[str, str]) -> ControlledResearchConfiguration:
    from game_market_intel.api.bff_application_config import (
        CONTROLLED_RESEARCH_KEYS,
        FEEDBACK_CONFIGURATION_KEY,
        METADATA_CONFIGURATION_KEY,
        STEAM_CONFIGURATION_KEY,
        _invalid,
        _json,
        _object,
        _time,
    )

    try:
        if (
            any(
                key in source
                for key in (
                    *CONTROLLED_RESEARCH_KEYS[1:],
                    FEEDBACK_CONFIGURATION_KEY,
                    METADATA_CONFIGURATION_KEY,
                    STEAM_CONFIGURATION_KEY,
                )
            )
            or source.get("GMI_BFF_REPORT_MODEL") != LUNA_MODEL
        ):
            raise ValueError
        raw = source.get(ITAD_CONFIGURATION_KEY)
        if type(raw) is not str or not 1 <= len(raw.encode("utf-8")) <= 4096:
            raise ValueError
        parsed = _json(raw)
        optional = (
            {"saved_parent"}
            if type(parsed) is dict and "saved_parent" in parsed
            else set()
        )
        data = _object(
            parsed,
            {
                "owner",
                "start",
                "end",
                "policy",
                "query",
                "language",
                "igdb",
                "steam_app_id",
                "country",
                "shops",
                "platform",
                "vouchers",
                "contract",
            }
            | optional,
        )
        saved_parent = None
        if optional:
            parent = _object(
                data["saved_parent"],
                {
                    "report_id",
                    "scope_sha256",
                    "json_sha256",
                    "markdown_sha256",
                },
            )
            saved_parent = ItadSavedParentConfiguration(**parent)
        igdb = _object(data["igdb"], {"id", "title", "revision"})
        for value, digits in (
            (igdb["id"], 16),
            (igdb["revision"], 7),
            (data["steam_app_id"], 10),
        ):
            if re.fullmatch(r"[1-9][0-9]{0," + str(digits - 1) + "}", value) is None:
                raise ValueError
        if (
            data["country"] != "US"
            or data["shops"] != ["61", "35"]
            or data["platform"] != "Windows"
            or data["vouchers"] != "false"
            or data["contract"] != "selected_igdb_itad_price_snapshot_v1"
        ):
            raise ValueError
        owner = UUID(data["owner"])
        if str(owner) != data["owner"]:
            raise ValueError
        return ControlledResearchConfiguration(
            mode="itad_price_selected",
            owner=owner,
            starts_at=_time(data["start"]),
            ends_at=_time(data["end"]),
            policy_version=data["policy"],
            query=data["query"],
            language=data["language"],
            igdb_id=int(igdb["id"]),
            igdb_title=igdb["title"],
            itad_revision=int(igdb["revision"]),
            steam_app_id=int(data["steam_app_id"]),
            families=("igdb_itad_price_snapshot",),
            saved_parent=saved_parent,
        )
    except Exception:
        raise _invalid(ITAD_CONFIGURATION_KEY) from None
