"""Actual protected preparation persists the catalog title before supplement use."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import timedelta
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, cast

import pytest
from pydantic import SecretStr

from game_market_intel.api.bff_trial_runtime import BffTrialResearch
from game_market_intel.research_reports.joint_contract import JointScope
from game_market_intel.research_reports.trial_policy import (
    ResearchTrialConfiguration,
    TrialSelection,
)
from game_market_intel.services.joint_game_evidence import JointCollectorResources
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.storage.postgresql.research_trial import TrialPermissions
from game_market_intel.storage.postgresql.research_trial_configuration import (
    TrialSourceUse,
)
from tools.verification.itad_fixtures import KEY

if TYPE_CHECKING:
    import test_research_trial_policy as policy
    from test_research_trial_transport import Admission
    from test_source_binding_diagnostics import DiscoveryFixtures
    from test_steam_catalog_binding import TITLE
else:
    from tests.unit import test_research_trial_policy as policy
    from tests.unit.test_research_trial_transport import Admission
    from tests.unit.test_source_binding_diagnostics import DiscoveryFixtures
    from tests.unit.test_steam_catalog_binding import TITLE


@pytest.mark.parametrize("case", ["valid", "appid", "type", "lookup", "permission"])
def test_prepare_retains_only_accounted_verified_native_title(case: str) -> None:
    fixture, calls = DiscoveryFixtures(), Admission()
    fixture.itad.lookup["game"]["title"] = fixture.itad.info["title"] = TITLE
    if case == "appid":
        fixture.itad.info["appid"] += 1
    elif case == "type":
        fixture.itad.info["type"] = "dlc"
    elif case == "lookup":
        fixture.itad.lookup["game"]["title"] = "Different product"
    saved: list[JointScope] = []
    window = policy.window().model_copy(
        update={"version": "private-research-v2", "retention_until": None}
    )
    permissions = TrialPermissions(
        outcome="available",
        retention_until=None,
        providers=("itad",),
        use_versions=(
            TrialSourceUse(
                stream="itad",
                version="synthetic-v1",
                storage=case != "permission",
                display=True,
                export=True,
                model_text=True,
                model_metrics=True,
            ),
        ),
    )

    async def resolve(*args: Any) -> object:
        return SimpleNamespace(
            data=SimpleNamespace(
                candidates=[policy.candidate(external=(("Steam", "123456"),))]
            )
        )

    @asynccontextmanager
    async def identity(
        *args: Any, **kwargs: Any
    ) -> AsyncIterator[tuple[object, object]]:
        yield SimpleNamespace(resolve=resolve), SimpleNamespace(requests=0)

    runtime = cast(
        BffTrialResearch,
        SimpleNamespace(
            require_owner=lambda owner: None,
            reviewed_search=None,
            serial_search=None,
            configuration=ResearchTrialConfiguration(
                version="private-research-v2",
                trial_id=policy.TRIAL,
                owner_user_id=policy.OWNER,
            ),
            admission=SimpleNamespace(
                discovery=calls.discovery,
                window=lambda owner: window,
                permissions=lambda owner: permissions,
                revision=lambda owner: 1,
                prepare=lambda owner, scope: saved.append(scope),
                manifest=lambda *args, **kwargs: SimpleNamespace(
                    verified_at=policy.NOW,
                    expires_at=policy.NOW + timedelta(hours=1),
                ),
            ),
            identity=identity,
            clock=lambda: policy.NOW,
            resources=JointCollectorResources(
                ("itad",),
                itad_key=lambda: SecretStr(KEY),
                synthetic=True,
                transport_factory=fixture.transport,
            ),
            observation=None,
            source_gate=SourceAcquisitionGate(),
        ),
    )
    result = asyncio.run(
        BffTrialResearch.prepare(
            runtime,
            policy.OWNER,
            TrialSelection(
                igdb_id=1950, selected_title="Clockwork Orchard", language="en"
            ),
        )
    )
    assert len(saved) == 1 and result.report_generated is False
    store = next(b for b in saved[0].bindings if b.stream == "steam_store")
    assert store.verified_title_aliases == ((TITLE,) if case == "valid" else ())
    assert ("itad" in (result.bound_streams or ())) == (case == "valid")
    assert len(fixture.requests) == (
        0 if case == "permission" else 3 if case == "valid" else 2
    )
    assert JointScope.model_validate_json(saved[0].model_dump_json()) == saved[0]
