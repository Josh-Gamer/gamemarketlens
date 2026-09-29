"""Explicit A-only dynamic trial selector; loading it performs no activation."""

import json
from collections.abc import Mapping

from game_market_intel.research_reports.controlled_research import (
    CURRENT_POLICY_VERSION,
    ControlledResearchConfiguration,
)
from game_market_intel.research_reports.cost_policy import LUNA_MODEL
from game_market_intel.research_reports.joint_configuration import FAMILY
from game_market_intel.research_reports.trial_policy import ResearchTrialConfiguration
from game_market_intel.sources.itad_prices import bounded_json

TRIAL_CONFIGURATION_KEY = "GMI_BFF_RESEARCH_TRIAL"


def trial_configuration(source: Mapping[str, str]) -> ControlledResearchConfiguration:
    from game_market_intel.api.bff_application_config import (
        CONTROLLED_RESEARCH_KEYS,
        FEEDBACK_CONFIGURATION_KEY,
        METADATA_CONFIGURATION_KEY,
        STEAM_CONFIGURATION_KEY,
        _invalid,
    )
    from game_market_intel.api.bff_itad_config import ITAD_CONFIGURATION_KEY
    from game_market_intel.api.bff_joint_config import JOINT_CONFIGURATION_KEY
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
                JOINT_CONFIGURATION_KEY,
            )
        ):
            raise ValueError
        raw = source.get(TRIAL_CONFIGURATION_KEY)
        if type(raw) is not str or not 1 <= len(raw.encode("utf-8")) <= 1024:
            raise ValueError
        trial = ResearchTrialConfiguration.model_validate_json(
            json.dumps(bounded_json(raw.encode("utf-8")), allow_nan=False)
        )
        return ControlledResearchConfiguration(
            mode="joint_trial",
            owner=trial.owner_user_id,
            policy_version=CURRENT_POLICY_VERSION,
            families=(FAMILY,),
            trial=trial,
        )
    except Exception:
        raise _invalid(TRIAL_CONFIGURATION_KEY) from None
