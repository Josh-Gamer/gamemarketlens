"""SC175 through SC189 retain product paths while keeping the experiment closed."""

from __future__ import annotations

import asyncio
import json
from typing import TYPE_CHECKING
from unittest.mock import MagicMock, Mock, PropertyMock, patch

import pytest

from game_market_intel.api import bff_application_database as admission
from game_market_intel.api import bff_application_resources as application
from game_market_intel.api.bff_application_capabilities import application_capabilities
from game_market_intel.api.bff_research_observation import BffResearchObservation
from game_market_intel.storage.postgresql import (
    model_queue_budget_catalog,
    observation_validity_catalog,
    position_zero_catalog,
    review_preparation_catalog,
    standing_continuation_catalog,
    standing_eleventh_catalog,
    standing_expired_catalog,
    standing_final_catalog,
    standing_followon_catalog,
    standing_reentry_catalog,
    standing_replacement_catalog,
    standing_resume_catalog,
    standing_return_catalog,
    standing_successions_catalog,
    standing_successor_catalog,
    standing_tenth_catalog,
    standing_twelfth_catalog,
)
from game_market_intel.storage.postgresql.security_roles import (
    ENVIRONMENT_LOGIN_MEMBERSHIPS,
)

if TYPE_CHECKING:
    from test_bff_application_resources import ResourceProbe
    from test_bff_competition_runtime import configuration
else:
    from tests.unit.test_bff_application_resources import ResourceProbe
    from tests.unit.test_bff_competition_runtime import configuration

CATALOGS = {
    "gml-security-v175-review-preparation": (
        review_preparation_catalog,
        standing_followon_catalog,
    ),
    "gml-security-v176-observation-validity": (
        observation_validity_catalog,
        review_preparation_catalog,
    ),
    "gml-security-v177-standing-final": (
        standing_final_catalog,
        observation_validity_catalog,
    ),
    "gml-security-v178-standing-continuation": (
        standing_continuation_catalog,
        standing_final_catalog,
    ),
    "gml-security-v179-standing-successor": (
        standing_successor_catalog,
        standing_continuation_catalog,
    ),
    "gml-security-v180-standing-resume": (
        standing_resume_catalog,
        standing_successor_catalog,
    ),
    "gml-security-v181-standing-reentry": (
        standing_reentry_catalog,
        standing_resume_catalog,
    ),
    "gml-security-v182-standing-return": (
        standing_return_catalog,
        standing_reentry_catalog,
    ),
    "gml-security-v183-position-zero": (
        position_zero_catalog,
        standing_return_catalog,
    ),
    "gml-security-v184-standing-tenth": (
        standing_tenth_catalog,
        position_zero_catalog,
    ),
    "gml-security-v185-standing-eleventh": (
        standing_eleventh_catalog,
        standing_tenth_catalog,
    ),
    "gml-security-v186-standing-twelfth": (
        standing_twelfth_catalog,
        standing_eleventh_catalog,
    ),
    "gml-security-v187-standing-successions": (
        standing_successions_catalog,
        standing_twelfth_catalog,
    ),
    "gml-security-v188-standing-expired": (
        standing_expired_catalog,
        standing_successions_catalog,
    ),
    "gml-security-v189-standing-replacement": (
        standing_replacement_catalog,
        standing_expired_catalog,
    ),
}


@pytest.mark.parametrize("profile", tuple(CATALOGS))
def test_stale_study_is_not_read_when_composing_ordinary_products(
    monkeypatch: pytest.MonkeyPatch, profile: str
) -> None:
    probe = ResourceProbe(monkeypatch)
    config = configuration()
    assert config.controlled_research and config.controlled_research.trial
    stale = PropertyMock(side_effect=AssertionError("Dormant study read"))
    monkeypatch.setattr(type(config), "study_deployment", stale)
    capabilities = application_capabilities(profile) & {
        "strategy",
        "trial",
        "model_execution",
        "model_queue",
        "daily_product",
        "source_schedule",
        "competition_product",
        "automatic_research",
    }
    monkeypatch.setattr(application, "admit_application_database", lambda *_: profile)
    monkeypatch.setattr(application, "application_capabilities", lambda _: capabilities)
    owner = application.BffApplicationResources(config, probe.factories())

    async def run() -> None:
        async with owner.history() as runtime:
            assert runtime.strategy is not None and runtime.products is not None
            assert runtime.strategy.competition is not None
            assert runtime.strategy.controlled_study is None

    asyncio.run(run())
    stale.assert_not_called()


@pytest.mark.parametrize("login", ["authenticated", "pre_auth", "auth"])
@pytest.mark.parametrize("closed", [True, False, None])
@pytest.mark.parametrize("profile", tuple(CATALOGS))
def test_application_requires_closed_registry(
    login: admission.ApplicationLogin, closed: bool | None, profile: str
) -> None:
    role = next(
        item.target
        for item in ENVIRONMENT_LOGIN_MEMBERSHIPS
        if item.login_class == login
    )
    engine = MagicMock()
    engine.url.database, engine.url.username = "task", "app"
    connection = engine.connect.return_value.__enter__.return_value
    identity = ("task", "app", "app", True, False, False, False, False, False)
    membership = (role, "app", False, True, False)
    schema = ("gmi_schema_owner", True, False, False)
    connection.execute.side_effect = [
        None,
        None,
        Mock(**{"one.return_value": identity}),
        Mock(**{"one.return_value": (False,) * 6}),
        Mock(**{"all.return_value": [membership]}),
        Mock(**{"one.return_value": schema}),
        Mock(**{"all.return_value": [("administration_grants",)]}),
        Mock(**{"scalar_one.return_value": f"SELECT '{profile}'::text"}),
    ]
    connection.scalar.return_value = closed
    catalog, _ = CATALOGS[profile]
    with patch.object(catalog, "admit_catalog") as exact:
        if closed is True:
            assert admission.admit_application_database(engine, login) == profile
        else:
            with pytest.raises(admission.BffDatabaseAdmissionError):
                admission.admit_application_database(engine, login)
        exact.assert_called_once_with(connection)
    connection.scalar.assert_called_once()
    assert "register_experiment_sample" in str(connection.scalar.call_args.args[0])
    connection.commit.assert_not_called()


@pytest.mark.parametrize("profile", tuple(CATALOGS))
def test_product_execution_requires_exact_preparation_catalog(profile: str) -> None:
    catalog, prior = CATALOGS[profile]
    connection = MagicMock()
    marker = f"SELECT '{profile}'::text"
    connection.execute.return_value.scalar_one.return_value = marker
    admit = model_queue_budget_catalog.admit_product_execution_catalog
    with (
        patch.object(catalog, "admit_catalog") as exact,
        patch.object(prior, "admit_catalog") as previous,
    ):
        assert admit(connection) == profile
        exact.assert_called_once_with(connection)
        exact.side_effect = ValueError("Catalog mismatch")
        with pytest.raises(ValueError, match="Catalog mismatch"):
            admit(connection)
        previous.assert_not_called()


@pytest.mark.parametrize("profile", tuple(CATALOGS))
def test_review_preparation_observation_only_accepts_closed_adapter(
    profile: str,
) -> None:
    events: list[str] = []
    observation = BffResearchObservation(events.append)
    observation.comparison_adapter(catalog=profile, configured=False)
    with pytest.raises(ValueError, match="Unexpected study capability"):
        observation.comparison_adapter(catalog=profile, configured=True)
    assert len(events) == 1
    receipt = json.loads(events[0])
    assert receipt["catalog"] == profile and receipt["adapter"] == "closed"
