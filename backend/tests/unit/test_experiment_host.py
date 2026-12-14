"""Conditions for exposing the study service in the protected application."""

from __future__ import annotations

import hashlib
from dataclasses import replace
from typing import TYPE_CHECKING
from unittest.mock import Mock
from uuid import UUID, uuid4

import pytest

from game_market_intel.api.bff_study_config import (
    MANIFEST,
    PIN,
    REGISTRATION,
    RELEASE,
    Deployment,
)
from game_market_intel.api.bff_study_host import PROFILE, Host, host_if_adopted
from game_market_intel.services.experiment_control import Command
from game_market_intel.services.experiment_permissions import REQUIRED
from game_market_intel.services.joint_game_evidence import JointCollectorResources

if TYPE_CHECKING:
    from test_experiment_deployment import setup
else:
    from tests.unit.test_experiment_deployment import setup


def test_no_partial_configuration_or_private_debug_output() -> None:
    wanted = "sentinel-private"
    digest = hashlib.sha256(wanted.encode()).hexdigest()
    settings = {MANIFEST: wanted, REGISTRATION: wanted, PIN: digest, RELEASE: "d" * 40}
    config = Deployment.load(settings)
    assert config and config.pin == digest and config.registration == wanted.encode()
    assert wanted not in repr(config)
    for key in settings:
        assert Deployment.load({k: v for k, v in settings.items() if k != key}) is None
    for invalid in (
        {MANIFEST: wanted + " "},
        {RELEASE: "7" * 39},
        {REGISTRATION: ""},
        {REGISTRATION: "界" * 90000},
        {PIN: "A" * 64},
        {REGISTRATION: "\ud800"},
    ):
        assert Deployment.load(settings | invalid) is None


def test_closed_before_catalog_and_no_client_for_wrong_caller_or_cancellation() -> None:
    deployment, manifest, reg, queries = setup()
    raw = manifest.model_dump_json()
    settings = {
        MANIFEST: raw,
        REGISTRATION: reg.pack().decode(),
        PIN: hashlib.sha256(raw.encode()).hexdigest(),
        RELEASE: reg.deployment,
    }
    config = Deployment.load(settings)
    assert config
    credentials = Mock()
    model = Mock()
    sources = JointCollectorResources(
        REQUIRED, igdb_credentials=credentials, itad_key=credentials
    )

    def create(profiles: set[str], resources: JointCollectorResources) -> Host | None:
        return host_if_adopted(
            config,
            profiles=profiles,
            trial=reg.trial,
            factory=deployment.factory,
            clock=deployment.clock,
            resources=resources,
            client=model,
        )

    previous = "gml-security-v125-coverage-editions"
    legacy = "gml-security-v126-controlled-pairs"
    for inactive in (
        set(),
        {previous},
        {previous, PROFILE},
        {legacy},
        {legacy, PROFILE},
    ):
        assert create(inactive, sources) is None
    for bad in (
        replace(sources, synthetic=True),
        replace(sources, transport_factory=Mock()),
        replace(sources, itad_key=None),
        replace(sources, igdb_credentials=None),
        replace(sources, configured_streams=REQUIRED[:-1]),
    ):
        assert create({PROFILE}, bad) is None
    live = create({PROFILE}, sources)
    assert live is not None
    read = Command(
        experiment="controlled-pair-v1", registration=reg.seal, action="read"
    )
    auth = Mock()
    with pytest.raises(PermissionError):
        live.handle(read, reg.order.owner, uuid4(), auth, lambda: True)
    with pytest.raises(PermissionError):
        live.handle(read, reg.order.owner, UUID(int=0), auth, lambda: False)
    auth.assert_not_called()
    with pytest.raises(PermissionError):
        live.handle(read, uuid4(), uuid4(), auth, lambda: False)
    auth.assert_called_once_with()
    credentials.assert_not_called()
    model.assert_not_called()
    assert not queries


def test_per_lane_command_requires_exact_fields() -> None:
    ticket, permission = uuid4(), uuid4()
    base = dict(
        experiment="controlled-pair-v1",
        action="enter",
        registration="1" * 64,
        expected="2" * 64,
        lane="0",
        ticket=str(ticket),
        permission=str(permission),
    )
    assert Command.model_validate(base).permission == permission
    for key in base:
        with pytest.raises(ValueError):
            Command.model_validate({k: v for k, v in base.items() if k != key})
    for bad in (
        dict(lane="65"),
        dict(lane="01"),
        dict(lane=True),
        dict(permission=str(ticket)),
        dict(ticket=str(UUID(int=0))),
        dict(action="advance"),
        dict(approval="a" * 64),
    ):
        with pytest.raises(ValueError):
            Command.model_validate(base | bad)
