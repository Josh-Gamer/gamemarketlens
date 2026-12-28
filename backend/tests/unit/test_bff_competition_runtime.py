"""Application composition, lazy source authority and retained cleanup uncertainty."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING
from unittest.mock import Mock
from uuid import UUID

import httpx
import pytest
from pydantic import SecretStr

from game_market_intel.api import bff_application_resources as application
from game_market_intel.api.bff_application_capabilities import application_capabilities
from game_market_intel.api.bff_application_config import (
    BffApplicationConfiguration,
    load_bff_application_configuration,
)
from game_market_intel.api.bff_competition_runtime import build_competition_product
from game_market_intel.api.bff_joint_config import JointKeySource
from game_market_intel.identity.service import IdentityCredentials
from game_market_intel.research_reports.controlled_research import (
    CURRENT_POLICY_VERSION,
    ControlledResearchConfiguration,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.trial_policy import ResearchTrialConfiguration
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.sources.competition_history_source import (
    CompetitiveHistorySource,
)
from game_market_intel.sources.competition_profile_source import (
    CompetitiveProfileSource,
)
from game_market_intel.sources.igdb_game_profile import IgdbGameProfileSourceError

if TYPE_CHECKING:
    from test_bff_application_config import synthetic_configuration
    from test_bff_application_resources import ResourceProbe
    from test_competition_transport import Ledger, Upstream, plan
    from test_strategy_core import NOW
else:
    from tests.unit.test_bff_application_config import synthetic_configuration
    from tests.unit.test_bff_application_resources import ResourceProbe
    from tests.unit.test_competition_transport import Ledger, Upstream, plan
    from tests.unit.test_strategy_core import NOW


def configuration(enabled: bool = True) -> BffApplicationConfiguration:
    values = synthetic_configuration()
    config = load_bff_application_configuration(values)
    assert config is not None
    controlled = (
        ControlledResearchConfiguration(
            mode="joint_trial",
            owner=UUID(int=1),
            policy_version=CURRENT_POLICY_VERSION,
            families=("joint_game_evidence",),
            trial=ResearchTrialConfiguration(
                trial_id=UUID(int=2), owner_user_id=UUID(int=1)
            ),
        )
        if enabled
        else ControlledResearchConfiguration()
    )
    return replace(
        config, controlled_research=controlled, joint_key_source=JointKeySource(values)
    )


@pytest.mark.parametrize(
    "profile",
    [
        "gml-security-v30-bound-completion",
        "gml-security-v31-competition",
        "gml-security-v32-competition-product",
        "gml-security-v33-automatic-research",
        "gml-security-v34-report-custody",
        "gml-security-v35-ordinary-research",
        "gml-security-v36-product-expiry",
        "gml-security-v37-strategy-timing",
        "gml-security-v38-semantic-validation",
    ],
)
@pytest.mark.parametrize("enabled", [False, True])
def test_application_composes_b_only_for_exact_capability_and_open_mode(
    monkeypatch: pytest.MonkeyPatch, profile: str, enabled: bool
) -> None:
    probe = ResourceProbe(monkeypatch)
    config = configuration(enabled)
    # Database admission is covered separately. Exercise these actual runtime
    # capabilities without acquiring unrelated recovery or visual resources.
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
    monkeypatch.setattr(application, "application_capabilities", lambda _: capabilities)
    read_key = Mock(side_effect=AssertionError("Startup must not resolve source keys."))
    monkeypatch.setattr(JointKeySource, "_read", read_key)
    owner = application.BffApplicationResources(config, probe.factories())

    async def run() -> None:
        async with owner.history() as runtime:
            assert runtime.strategy is not None
            competition = runtime.strategy.competition
            assert (competition is not None) == (
                enabled and "competition_product" in capabilities
            )
            assert runtime.products is not None
            assert runtime.products.requests._competition_enabled == (
                competition is not None
            )
            assert runtime.products.requests._automatic_enabled == (
                competition is not None and "automatic_research" in capabilities
            )
            if competition is not None:
                # Shared scheduling and accounting use the composed owners,
                # not an unprotected per-request fallback.
                assert competition._collection._gate is owner._source_gate
                assert owner._source_gate.scheduled
                assert competition._models._queue is runtime.strategy.service._queue
                assert (
                    competition._execution_factory
                    is runtime.strategy.service._execution_factory
                )
            read_key.assert_not_called()
            assert "acquire:model" not in probe.events
        assert not owner._competition_product_schema
        assert not owner._automatic_research_schema
        assert probe.events.count("close:db0") == 1

    asyncio.run(run())


def test_standing_boot_never_supplies_a_report_or_companion_grant(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from unittest.mock import AsyncMock

    from sqlalchemy.engine import Engine

    from game_market_intel import igdb_maintenance
    from game_market_intel.api import bff_lookup_keeper
    from game_market_intel.api.bff_provider_window import Controller, Window
    from game_market_intel.api.bff_standing_connection import StandingConnection
    from game_market_intel.api.bff_standing_name import name_fence, owner_pin
    from game_market_intel.api.bff_study_config import RELEASE
    from game_market_intel.research_reports.model_recovery import (
        canonical_sha256 as digest,
    )
    from game_market_intel.storage.postgresql import visual_catalog
    from game_market_intel.storage.postgresql.intake_catalog import INTAKE_PROFILES

    probe = ResourceProbe(monkeypatch)
    config = configuration()
    controlled = config.controlled_research
    assert controlled is not None and controlled.trial is not None
    trial = controlled.trial.model_copy(update={"version": "private-research-v2"})
    build = "a" * 40
    audience = owner_pin(build, trial.trial_id, trial.owner_user_id)
    window = Window(
        pin=digest("standing"),
        authorization=digest("original"),
        starts=NOW,
        ends=NOW + timedelta(hours=1),
        purpose="product",
        uses=("name", "profile", "identity", "image"),
        identities=(),
        turns=4,
        period_seconds=600,
    )
    stamp = digest(
        [
            "standing-name-boot-v1",
            name_fence(window),
            window.permission,
            audience,
            build,
            str(trial.trial_id),
        ]
    )
    hold = igdb_maintenance.IssuanceHold()
    hold.bind(window.pin, audience=audience)
    monkeypatch.setattr(igdb_maintenance, "issuance", hold)
    for extra in ("discovery", "reference", "ordinary"):
        mixed = window.model_copy(update={"uses": (*window.uses, extra)})
        with pytest.raises(ValueError, match="^Invalid product scope[.]$"):
            Controller.from_product_hold(
                mixed.model_dump_json(), standing=stamp, intake=True
            )
    controller = Controller.from_product_hold(
        window.model_dump_json(), standing=stamp, intake=True
    )
    # Admit the isolated application shape only. No socket or product task.
    from game_market_intel.publication import private_saved_visual

    monkeypatch.setattr(private_saved_visual, "PrivateVisualExpiry", Mock())
    connect = Mock(side_effect=AssertionError("unexpected database access"))
    monkeypatch.setattr(Engine, "connect", connect)
    monkeypatch.setattr(bff_lookup_keeper, "check_admission", Mock())
    monkeypatch.setattr(visual_catalog, "require_visual_schema", Mock())
    monkeypatch.setattr(application, "has_preparation_visual_schema", lambda _: True)
    profile = INTAKE_PROFILES[-1]
    capabilities = application_capabilities(profile) & {
        "strategy",
        "trial",
        "joint",
        "model_execution",
        "model_queue",
        "daily_product",
        "product_queue",
        "source_schedule",
        "competition_product",
        "automatic_research",
    }
    monkeypatch.setattr(application, "application_capabilities", lambda _: capabilities)
    monkeypatch.setattr(application, "admit_application_database", lambda *_: profile)
    build_trial = Mock(return_value=Mock(aclose=AsyncMock()))
    monkeypatch.setattr(application, "build_trial_direct_runtime", build_trial)
    values = {
        key: value.replace("@localhost/", "@127.0.0.1/")
        for key, value in synthetic_configuration().items()
    }
    local = load_bff_application_configuration(values)
    assert local is not None
    config = replace(
        config,
        databases=local.databases,
        product_queue_enabled=True,
        controlled_research=replace(controlled, trial=trial),
        joint_key_source=JointKeySource({**values, RELEASE: build}),
    )
    factories = replace(probe.factories(), standing_controller=controller)
    owner = application.BffApplicationResources(config, factories)

    async def run() -> None:
        async with owner.history() as runtime:
            assert runtime.strategy is not None
            competition = runtime.strategy.competition
            assert competition is not None
            profiles = competition._collection._profiles
            assert profiles is not None and profiles.reviewed is None
            async with owner.research(runtime):
                current = build_trial.call_args.args[0]
                gate = current.serial_search
                assert isinstance(gate, StandingConnection)
                assert gate.intake and gate.covers(trial.owner_user_id)
                assert current.reviewed_search is None
                assert "igdb" in current.resources.configured_streams
                assert current.resources.reviewed_igdb is None
                assert gate.accompanied("identity", owner=trial.owner_user_id) is None
                assert gate.accompanied("image") is None
                assert current.artwork is not None and current.artwork.reviewed is None
        connect.assert_not_called()

    asyncio.run(run())


@pytest.mark.parametrize(
    "missing", ["queue", "execution", "scheduler", "keys", "transport"]
)
def test_incomplete_composition_fails_before_any_external_acquisition(
    missing: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    probe = ResourceProbe(monkeypatch)
    config = configuration()
    factories = probe.factories()
    transport = Mock(
        side_effect=AssertionError("Invalid composition must not acquire IO.")
    )
    if missing == "keys":
        config = replace(config, joint_key_source=None)
    if missing == "transport":
        factories = replace(factories, joint_transport=transport, joint_synthetic=False)
    read_key = Mock(
        side_effect=AssertionError("Invalid composition must not read keys.")
    )
    monkeypatch.setattr(JointKeySource, "_read", read_key)
    gate = SourceAcquisitionGate(scheduler=None if missing == "scheduler" else Mock())
    with pytest.raises(RuntimeError, match="Competition application resources"):
        build_competition_product(
            config,
            factories,
            Mock(),
            None if missing == "execution" else Mock(),
            None if missing == "queue" else Mock(),
            gate,
        )
    read_key.assert_not_called()
    transport.assert_not_called()
    assert not probe.events


@pytest.mark.parametrize("kind", ["profile", "history"])
@pytest.mark.parametrize("blocked", ["cancelled", "expired", "transport"])
def test_source_keys_are_not_resolved_before_current_admission(
    kind: str, blocked: str
) -> None:
    current = plan()
    ledger = Ledger(current)
    now = (
        current.model_plan.expires_at + timedelta(seconds=1)
        if blocked == "expired"
        else NOW
    )
    check = Mock(
        side_effect=ResearchCostUnavailable if blocked == "cancelled" else None
    )
    key = Mock(
        side_effect=AssertionError("Refused source must not resolve credentials.")
    )
    transport = (
        None
        if blocked == "transport"
        else httpx.MockTransport(
            lambda _: pytest.fail("Refused source must not dispatch.")
        )
    )

    async def acquire() -> None:
        if kind == "profile":
            source = CompetitiveProfileSource(
                key, transport=transport, utc_clock=lambda: now
            )
            await source.acquire(current, current.profiles[0], ledger, check=check)
        else:
            history = CompetitiveHistorySource(
                key, transport=transport, utc_clock=lambda: now
            )
            await history.acquire(current, current.histories[0], ledger, check=check)

    with pytest.raises((ResearchCostUnavailable, ValueError)):
        asyncio.run(acquire())
    key.assert_not_called()
    assert not ledger.events


def test_composed_profile_latches_uncertainty_across_distinct_runs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    probe = ResourceProbe(monkeypatch)
    current = plan()
    ledger = Ledger(current)
    upstream = Upstream(ledger, failure="revoke")
    keys = Mock(
        igdb=Mock(
            return_value=IdentityCredentials("synthetic-client", "synthetic-secret")
        ),
        itad=Mock(return_value=SecretStr("synthetic-history")),
    )
    config = replace(configuration(), joint_key_source=keys)
    factories = replace(
        probe.factories(),
        joint_synthetic=True,
        joint_transport=lambda _: httpx.MockTransport(upstream.handle),
        utc_clock=lambda: NOW,
    )
    owner = build_competition_product(
        config,
        factories,
        Mock(),
        Mock(),
        Mock(),
        SourceAcquisitionGate(scheduler=Mock()),
    )
    assert owner is not None
    source = owner._collection._profiles
    assert source is not None
    keys.igdb.assert_not_called()
    with pytest.raises(IgdbGameProfileSourceError):
        asyncio.run(
            source.acquire(current, current.profiles[0], ledger, check=lambda: None)
        )
    keys.igdb.assert_called_once_with()
    prior = list(upstream.stages)
    fresh = Ledger(current)
    upstream.ledger, upstream.failure = fresh, None
    with pytest.raises(IgdbGameProfileSourceError) as error:
        asyncio.run(
            source.acquire(current, current.profiles[0], fresh, check=lambda: None)
        )
    assert error.value.category == "identity_cleanup_uncertain"
    keys.igdb.assert_called_once_with()
    keys.itad.assert_not_called()
    assert upstream.stages == prior
    assert not fresh.events


def test_history_key_is_resolved_only_when_the_admitted_call_runs() -> None:
    current = plan()
    ledger = Ledger(current)
    key = Mock(return_value=SecretStr("original-synthetic-history"))
    source = CompetitiveHistorySource(
        key,
        transport=httpx.MockTransport(lambda _: httpx.Response(200, json=[])),
        utc_clock=lambda: NOW,
    )
    key.assert_not_called()
    result = asyncio.run(
        source.acquire(
            current,
            current.histories[0],
            ledger,
            check=lambda: None,
        )
    )
    key.assert_called_once_with()
    assert (result.events, ledger.rows["history-0"].state) == ((), "settled")


def test_profile_key_failure_never_dispatches_and_does_not_poison_custody() -> None:
    current = plan()
    ledger = Ledger(current)
    upstream = Upstream(ledger)
    key = Mock(side_effect=ValueError("Synthetic missing source credential."))
    source = CompetitiveProfileSource(
        key,
        transport=httpx.MockTransport(upstream.handle),
        utc_clock=lambda: NOW,
    )
    with pytest.raises(ValueError, match="Synthetic missing source credential"):
        asyncio.run(
            source.acquire(current, current.profiles[0], ledger, check=lambda: None)
        )
    assert not upstream.stages and not ledger.events
    key.side_effect = None
    key.return_value = IdentityCredentials("synthetic-client", "synthetic-secret")
    asyncio.run(
        source.acquire(current, current.profiles[0], ledger, check=lambda: None)
    )
    assert upstream.stages == ["token", "validate", "games", "revoke"]
