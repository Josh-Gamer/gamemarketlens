"""Default-off composition and controlled deadline boundaries without live IO."""

from __future__ import annotations

import asyncio
import json
from datetime import timedelta
from typing import TYPE_CHECKING

import httpx
import pytest
from fastapi.testclient import TestClient

from game_market_intel.api import bff_application_resources as resources_module
from game_market_intel.api.bff_application_config import (
    load_bff_application_configuration,
)
from game_market_intel.api.protected_app import create_protected_app
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.research_reports.controlled_research import (
    CURRENT_POLICY_VERSION,
)
from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.services.joint_execution import JointExecution
from game_market_intel.sources.joint_transport import JointSourceTransport
from game_market_intel.storage.postgresql.joint_sources import JointRun

if TYPE_CHECKING:
    from test_bff_application_config import synthetic_configuration
    from test_bff_application_resources import ResourceProbe
    from test_joint_game_evidence import (
        GRANT,
        MANIFEST,
        NOW,
        OWNER,
        RUN,
        SyntheticAdmission,
        proof,
        scope,
    )
else:
    from tests.unit.test_bff_application_config import synthetic_configuration
    from tests.unit.test_bff_application_resources import ResourceProbe
    from tests.unit.test_joint_game_evidence import (
        GRANT,
        MANIFEST,
        NOW,
        OWNER,
        RUN,
        SyntheticAdmission,
        proof,
        scope,
    )


def _inactive_v1(*_args: object, issuance_policy: str) -> bool:
    assert issuance_policy == "r5-fresh-auth-300-v1"
    return False


@pytest.mark.parametrize("revision", ["r4oc0019", "r4jg0020", "r5su0021"])
def test_old_and_new_schema_closed_mode_never_activates_joint(
    revision: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    from dataclasses import replace

    from game_market_intel.api.bff_joint_config import JointKeySource

    values = synthetic_configuration()
    values["GMI_BFF_RESEARCH_MODE"] = "closed"
    values["GMI_BFF_OPENCRITIC_API_KEY"] = "synthetic-retained-old-key"
    probe = ResourceProbe(monkeypatch)
    monkeypatch.setattr(
        resources_module, "admit_application_database", lambda *_: revision
    )
    monkeypatch.setattr(resources_module, "require_policy_configuration", _inactive_v1)
    monkeypatch.setattr(
        JointKeySource, "_read", lambda *_: pytest.fail("Disabled joint read a key.")
    )
    factories = replace(
        probe.factories(),
        joint_transport=lambda _: pytest.fail("Disabled joint constructed transport."),
        joint_synthetic=True,
    )
    app = create_protected_app(values, factories=factories)
    with TestClient(app):
        assert "acquire:oidc" in probe.events
    config = load_bff_application_configuration(values)
    assert config is not None and config.joint_key_source is None
    assert config.controlled_research is not None
    assert config.controlled_research.mode == "closed"


def test_enabled_joint_on_old_schema_stops_before_model_or_source_clients(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    values = synthetic_configuration()
    values.update(
        GMI_BFF_REPORT_MODEL="gpt-6-luna",
        GMI_BFF_RESEARCH_MODE="joint_selected",
        GMI_BFF_RESEARCH_JOINT=json.dumps(
            {
                "owner": str(OWNER),
                "start": "2026-09-24T06:00:00Z",
                "end": "2026-09-24T06:30:00Z",
                "policy": CURRENT_POLICY_VERSION,
                "joint": {
                    "manifest_id": str(MANIFEST),
                    "scope": scope(("opencritic",)).model_dump(mode="json"),
                    "configured_streams": ["opencritic"],
                },
            }
        ),
    )
    probe = ResourceProbe(monkeypatch)
    monkeypatch.setattr(
        resources_module, "admit_application_database", lambda *_: "r4oc0019"
    )
    monkeypatch.setattr(resources_module, "require_policy_configuration", _inactive_v1)
    with pytest.raises(RuntimeError):
        with TestClient(create_protected_app(values, factories=probe.factories())):
            pytest.fail("Old schema activated joint.")
    assert not any("acquire:" + name in probe.events for name in ("model", "igdb"))


def test_observed_provider_lock_wait_crosses_deadline_without_permit() -> None:
    selected = scope(("opencritic",))
    admission = SyntheticAdmission(selected)
    stamp = [NOW]

    async def exercise() -> None:
        lock = asyncio.Lock()
        await lock.acquire()
        transport = JointSourceTransport(
            admission,
            JointRun(OWNER, RUN, MANIFEST, selected.sha256),
            GRANT,
            "opencritic",
            selected,
            lock,
            execution=JointExecution(NOW + timedelta(seconds=240), lambda: stamp[0]),
            transport=httpx.MockTransport(lambda _: pytest.fail("Late HTTP dispatch.")),
            clock=lambda: stamp[0],
        )
        task = asyncio.create_task(
            transport.handle_async_request(
                httpx.Request("GET", "https://opencritic-api.p.rapidapi.com/game/42")
            )
        )
        # Scheduling barrier: the lock must remain held and the task pending.
        ready = asyncio.Event()
        asyncio.get_running_loop().call_soon(ready.set)
        await ready.wait()
        assert lock.locked() and not task.done()
        stamp[0] = proof().deadline
        lock.release()
        try:
            with pytest.raises(JointStop, match="deadline"):
                await task
        finally:
            await transport.close_owned()

    with authorization_scope(proof()):
        asyncio.run(exercise())
    assert not admission.actions and not admission.occupations
