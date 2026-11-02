"""Commercial construction requires admitted resources without provider IO."""

from dataclasses import replace
from typing import TYPE_CHECKING
from unittest.mock import Mock

import pytest

from game_market_intel.api.bff_application_config import BFF_CONFIGURATION_KEYS
from game_market_intel.api.bff_commercial_runtime import build_commercial_phase
from game_market_intel.api.bff_configuration_snapshot import BffInputSnapshot
from game_market_intel.api.bff_joint_config import JointKeySource
from game_market_intel.services.source_acquisition import SourceAcquisitionGate

if TYPE_CHECKING:
    from test_bff_application_resources import ResourceProbe
    from test_bff_competition_runtime import configuration
else:
    from tests.unit.test_bff_application_resources import ResourceProbe
    from tests.unit.test_bff_competition_runtime import configuration


@pytest.mark.parametrize("mode", ["closed", "joint_trial", "joint_selected"])
def test_startup_snapshot_does_not_read_commercial_credentials(mode: str) -> None:
    name = "GMI_BFF_GAMALYTIC_API_KEY"
    reads: list[str] = []

    class Inputs(dict[str, str]):
        def __getitem__(self, key: str) -> str:
            reads.append(key)
            return super().__getitem__(key)

    source = Inputs({"GMI_BFF_RESEARCH_MODE": mode, name: "synthetic-initial"})
    selected = BffInputSnapshot(source, BFF_CONFIGURATION_KEYS)
    assert name not in reads
    source[name] = "synthetic-current"
    key = JointKeySource(selected).gamalytic()
    assert key.get_secret_value() == "synthetic-current"
    assert reads.count(name) == 1
    assert "synthetic-current" not in repr(key)


@pytest.mark.parametrize("missing", ["keys", "scheduler", "synthetic", "transport"])
def test_incomplete_commercial_resources_refuse_before_io(
    monkeypatch: pytest.MonkeyPatch, missing: str
) -> None:
    probe = ResourceProbe(monkeypatch)
    config = configuration()
    if missing == "keys":
        config = replace(config, joint_key_source=None)
    transport = Mock(side_effect=AssertionError("Invalid setup acquired transport."))
    keys = Mock(side_effect=AssertionError("Invalid setup read keys."))
    monkeypatch.setattr(JointKeySource, "_read", keys)
    factory = Mock(side_effect=AssertionError("Construction opened a transaction."))
    factories = replace(
        probe.factories(),
        joint_synthetic=missing != "synthetic",
        gamalytic_transport=None if missing == "transport" else transport,
    )
    with pytest.raises(RuntimeError, match="Commercial application resources"):
        build_commercial_phase(
            config,
            factories,
            factory,
            Mock(),
            SourceAcquisitionGate(scheduler=None if missing == "scheduler" else Mock()),
        )
    transport.assert_not_called()
    keys.assert_not_called()
    factory.assert_not_called()
