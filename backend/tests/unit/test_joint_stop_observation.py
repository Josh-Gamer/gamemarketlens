"""Source-stop diagnostics keep the original refusal and exclude private content."""

from __future__ import annotations

import asyncio
import json
from typing import TYPE_CHECKING, Any, cast

import pytest

from game_market_intel.api.bff_research_observation import BffResearchObservation
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.research_reports.joint_contract import (
    JointStop,
    StopReason,
    Stream,
)
from game_market_intel.services import joint_game_evidence as joint
from game_market_intel.storage.postgresql.joint_sources import JointRun

if TYPE_CHECKING:
    import test_joint_game_evidence as fixtures
else:
    from tests.unit import test_joint_game_evidence as fixtures


@pytest.mark.parametrize("phase", ["collection", "projection"])
def test_stop_observation_preserves_refusal_cleanup_and_zero_models(
    monkeypatch: pytest.MonkeyPatch, phase: str
) -> None:
    selected = fixtures.scope()
    admission = fixtures.SyntheticAdmission(selected)
    model = fixtures.Model()
    receipt: list[str] = []
    observation = BffResearchObservation(receipt.append)

    async def collect(*args: Any, **kwargs: Any) -> object:
        if phase == "collection":
            raise ValueError("PRIVATE_RESPONSE_CANARY")
        return object()

    def project(*args: Any, **kwargs: Any) -> object:
        raise JointStop("identity_conflict")

    monkeypatch.setattr(joint.JointCollectorResources, "collect", collect)
    monkeypatch.setattr(joint, "project_joint_source", project)
    service = joint.JointGameEvidenceService(
        admission,
        joint.JointCollectorResources(configured_streams=("igdb",), synthetic=True),
        clock=lambda: fixtures.NOW,
        source_stop=observation.joint_source_stop,
    )
    expected = "internal_contract" if phase == "collection" else "identity_conflict"
    with authorization_scope(fixtures.proof()), pytest.raises(JointStop) as error:
        asyncio.run(
            service.generate(
                JointRun(
                    fixtures.OWNER, fixtures.RUN, fixtures.MANIFEST, selected.sha256
                ),
                fixtures.manifest(selected),
                {"igdb": fixtures.GRANT},
                model,
                "synthetic-model",
            )
        )
    assert error.value.reason == expected
    assert admission.actions[-1] == "close" and model.calls == []
    assert len(receipt) == 1
    value = json.loads(receipt[0])
    assert value["event"] == "joint_source_stop"
    assert (value["stream"], value["phase"], value["reason"]) == (
        "igdb",
        phase,
        expected,
    )
    assert set(value) == {
        "receipt",
        "boot",
        "sequence",
        "utc",
        "event",
        "stream",
        "phase",
        "reason",
    }
    assert "PRIVATE_RESPONSE_CANARY" not in receipt[0]


@pytest.mark.parametrize("field", ["stream", "phase", "reason"])
def test_stop_receipt_rejects_unbounded_strings(field: str) -> None:
    receipt: list[str] = []
    values = {"stream": "igdb", "phase": "projection", "reason": "internal_contract"}
    values[field] = "PRIVATE_HEADER_CANARY"
    with pytest.raises(ValueError, match="Invalid joint stop receipt"):
        BffResearchObservation(receipt.append).joint_source_stop(
            cast(Stream, values["stream"]),
            values["phase"],
            cast(StopReason, values["reason"]),
        )
    assert receipt == []
