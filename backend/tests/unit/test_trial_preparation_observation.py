"""Preparation diagnostics retain refusal semantics and contain no private values."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, cast

import pytest

from game_market_intel.api import bff_trial_runtime as runtime_module
from game_market_intel.api.bff_research_observation import BffResearchObservation
from game_market_intel.api.bff_trial_runtime import BffTrialResearch
from game_market_intel.research_reports.joint_contract import JointStop, StopReason
from game_market_intel.research_reports.trial_policy import (
    ResearchTrialConfiguration,
    TrialSelection,
)
from game_market_intel.services.source_acquisition import SourceAcquisitionGate

if TYPE_CHECKING:
    import test_research_trial_policy as fixtures
else:
    from tests.unit import test_research_trial_policy as fixtures


@pytest.mark.parametrize(
    "phase", ["admission", "identity", "scope", "bindings", "manifest"]
)
@pytest.mark.parametrize("known", [True, False])
def test_prepare_retains_error_and_emits_only_finite_context(
    monkeypatch: pytest.MonkeyPatch, phase: str, known: bool
) -> None:
    error = JointStop("identity_conflict") if known else RuntimeError("PRIVATE_CANARY")
    receipts: list[str] = []
    stages: list[str] = []

    def enter(value: str) -> None:
        stages.append(value)
        if value == phase:
            raise error

    def window(*args: Any) -> object:
        enter("admission")
        return fixtures.window()

    async def resolve(*args: Any) -> object:
        enter("identity")
        return SimpleNamespace(data=SimpleNamespace(candidates=[fixtures.candidate()]))

    @asynccontextmanager
    async def identity(*args: Any) -> AsyncIterator[tuple[object, object]]:
        yield SimpleNamespace(resolve=resolve), SimpleNamespace(requests=4)

    def revision(*args: Any) -> int:
        enter("scope")
        return 1

    async def bindings(
        *args: Any, **kwargs: Any
    ) -> tuple[tuple[()], int, tuple[()], None]:
        enter("bindings")
        return (), 0, (), None

    def prepare(*args: Any) -> None:
        enter("manifest")

    async def worker(call: Any) -> Any:
        return call()

    monkeypatch.setattr(runtime_module, "await_worker", worker)
    monkeypatch.setattr(runtime_module, "discover_bindings", bindings)
    runtime = cast(
        BffTrialResearch,
        SimpleNamespace(
            require_owner=lambda owner: None,
            reviewed_search=None,
            serial_search=None,
            configuration=ResearchTrialConfiguration(
                trial_id=fixtures.TRIAL, owner_user_id=fixtures.OWNER
            ),
            admission=SimpleNamespace(
                window=window,
                permissions=lambda owner: SimpleNamespace(use_versions=()),
                revision=revision,
                prepare=prepare,
            ),
            identity=identity,
            source_gate=SourceAcquisitionGate(),
            clock=lambda: fixtures.NOW,
            resources=object(),
            observation=BffResearchObservation(receipts.append),
        ),
    )
    selection = TrialSelection(
        igdb_id=1950, selected_title="Clockwork Orchard", language="en"
    )
    with pytest.raises(type(error)) as caught:
        asyncio.run(BffTrialResearch.prepare(runtime, fixtures.OWNER, selection))
    assert caught.value is error
    assert stages[-1] == phase
    assert len(receipts) == 1
    row = json.loads(receipts[0])
    assert set(row) == {
        "receipt",
        "boot",
        "sequence",
        "utc",
        "event",
        "phase",
        "reason",
    }
    assert row["event"] == "trial_preparation_stop"
    assert row["phase"] == phase
    assert row["reason"] == ("identity_conflict" if known else "internal_contract")
    assert "PRIVATE_CANARY" not in receipts[0]
    assert "Clockwork" not in receipts[0] and str(fixtures.OWNER) not in receipts[0]


@pytest.mark.parametrize("field", ["phase", "reason"])
def test_preparation_receipt_rejects_private_strings(field: str) -> None:
    receipts: list[str] = []
    values = {"phase": "bindings", "reason": "identity_conflict"}
    values[field] = "PRIVATE_CANARY"
    with pytest.raises(ValueError, match="Invalid trial preparation receipt"):
        BffResearchObservation(receipts.append).trial_preparation_stop(
            values["phase"], cast(StopReason, values["reason"])
        )
    assert receipts == []
