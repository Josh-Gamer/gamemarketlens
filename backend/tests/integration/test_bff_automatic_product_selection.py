"""Authenticated selected-game routing with real manifest binding and offline seams."""

from __future__ import annotations

import asyncio
import json
from datetime import timedelta
from functools import partial
from typing import TYPE_CHECKING, Literal
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from starlette.responses import Response

from game_market_intel.api import bff_direct_research_http as direct_http
from game_market_intel.api.bff_product_runtime import (
    BffProductRuntime,
    product_request_context,
)
from game_market_intel.api.bff_strategy_runtime import BffStrategyRuntime
from game_market_intel.api.bff_trial_runtime import BffTrialResearch
from game_market_intel.research_reports.controlled_research import (
    CURRENT_POLICY_VERSION,
    ControlledResearchAdmission,
    ControlledResearchConfiguration,
)
from game_market_intel.research_reports.joint_contract import (
    JointIdentityManifest,
    JointScope,
    JointStop,
)
from game_market_intel.research_reports.joint_selection import selection_for_scope
from game_market_intel.research_reports.trial_policy import (
    ResearchTrialConfiguration,
    ResearchTrialWindow,
)
from game_market_intel.services.owned_product_completion import (
    OwnedProductCompletionService,
)
from game_market_intel.services.owned_product_request import (
    OwnedProductRequestService,
    ProductStart,
)
from game_market_intel.storage.postgresql.research_trial import ResearchTrialAdmission

if TYPE_CHECKING:
    from test_bff_auth_api import ProtocolTransport
    from test_bff_direct_research_api import DirectMemory, direct_client
    from test_bff_direct_research_runtime import SyntheticModel, SyntheticSources
    from test_bff_report_history_api import SAME_ORIGIN, secure, signed_in
    from test_bff_report_history_api import key as key
    from test_daily_product_usage import attempt
    from test_joint_game_evidence import scope
    from test_joint_neutral_identity import neutral_scope
else:
    from tests.integration.test_bff_auth_api import ProtocolTransport
    from tests.integration.test_bff_direct_research_api import (
        DirectMemory,
        direct_client,
    )
    from tests.integration.test_bff_report_history_api import (
        SAME_ORIGIN,
        secure,
        signed_in,
    )
    from tests.integration.test_bff_report_history_api import key as key
    from tests.unit.test_bff_direct_research_runtime import (
        SyntheticModel,
        SyntheticSources,
    )
    from tests.unit.test_daily_product_usage import attempt
    from tests.unit.test_joint_game_evidence import scope
    from tests.unit.test_joint_neutral_identity import neutral_scope

PATH = "/api/v1/research-reports/available-sources"


def install_trial(
    memory: DirectMemory,
    owner: UUID,
    source: Literal["IGDB", "Wikidata", "Steam"],
) -> tuple[JointScope, MagicMock, MagicMock]:
    """Use the real trial resolver; only durable reads and paid execution are seams."""
    assert memory.direct is not None
    value = scope(at=memory.now) if source == "IGDB" else neutral_scope(source)
    value = value.model_copy(
        update={
            "use_versions": tuple(
                use.model_copy(update={"retention_until": None})
                for use in value.use_versions
            )
        }
    )
    configuration = ResearchTrialConfiguration(
        version="private-research-v2",
        trial_id=UUID(int=200),
        owner_user_id=UUID(int=999),
    )
    window = ResearchTrialWindow(
        **{**configuration.model_dump(), "owner_user_id": owner},
        starts_at=memory.now,
        ends_at=memory.now + timedelta(days=1),
        retention_until=None,
    )
    manifest = JointIdentityManifest(
        manifest_id=UUID(int=201),
        scope=value,
        verified_at=memory.now,
        expires_at=memory.now + timedelta(hours=1),
    )
    admission = MagicMock(spec=ResearchTrialAdmission)
    admission.window.return_value = window
    admission.manifest.return_value = manifest
    admission.manifest_selection.return_value = manifest
    trial = MagicMock(spec=BffTrialResearch)
    trial.configuration = configuration
    trial.admission = admission
    trial.supplements = MagicMock()
    trial.clock = lambda: memory.now
    trial.resources = MagicMock()
    trial.resources.configured_streams = value.requested_streams
    trial.require_owner.side_effect = partial(BffTrialResearch.require_owner, trial)
    trial._selection_authority.side_effect = partial(
        BffTrialResearch._selection_authority, trial
    )
    trial.validated_identity.side_effect = partial(
        BffTrialResearch.validated_identity, trial
    )
    trial.controlled_for_selection.side_effect = partial(
        BffTrialResearch.controlled_for_selection,
        trial,
    )
    object.__setattr__(memory.direct, "_trial", trial)
    controlled = ControlledResearchAdmission(
        ControlledResearchConfiguration(
            mode="joint_trial",
            owner=configuration.owner_user_id,
            policy_version=CURRENT_POLICY_VERSION,
            families=("joint_game_evidence",),
            trial=configuration,
        ),
        lambda: memory.now,
    )
    object.__setattr__(memory.direct, "controlled_research", controlled)
    object.__setattr__(
        memory.direct.history,
        "strategy",
        BffStrategyRuntime(MagicMock(), MagicMock()),
    )
    requests = MagicMock(spec=OwnedProductRequestService)
    requests.read.return_value = None
    object.__setattr__(
        memory.direct.history,
        "products",
        BffProductRuntime(requests, MagicMock(spec=OwnedProductCompletionService)),
    )
    return value, trial, requests


@pytest.mark.parametrize("source", ["IGDB", "Wikidata", "Steam"])
def test_normal_selection_binds_server_object_and_replays_without_resolving_again(
    key: rsa.RSAPrivateKey,
    monkeypatch: pytest.MonkeyPatch,
    source: Literal["IGDB", "Wikidata", "Steam"],
) -> None:
    async def run() -> None:
        memory, sources, model = DirectMemory(), SyntheticSources(), SyntheticModel()
        provider = ProtocolTransport(key, memory)
        execute = AsyncMock(return_value=Response("{}", media_type="application/json"))
        monkeypatch.setattr(direct_http, "_authorized_operation", execute)
        async with direct_client(memory, provider, sources, model) as client:
            owner, csrf = await signed_in(client, provider)
            selected, trial, requests = install_trial(memory, owner, source)
            body = {
                "selection": selection_for_scope(selected).model_dump(mode="json"),
                "report_language": "zh-CN",
            }
            parsed = direct_http.validate_json_body(
                json.dumps(body).encode(), "available"
            )
            value = attempt(owner=owner, now=memory.now, expanded=True)
            context = product_request_context(
                owner, value.attempt_id, "available", parsed
            )
            value = value.model_copy(update={"request_sha256": context.request_sha256})
            start = ProductStart(value, False, None)
            requests.begin.return_value = start
            requests.close_unfinished.return_value = value.fail_after_fencing(
                memory.now
            )
            headers = {
                **SAME_ORIGIN,
                "X-GMI-CSRF": csrf,
                "Idempotency-Key": str(value.attempt_id),
            }
            response = await client.post(PATH, headers=headers, json=body)
            assert response.status_code == 200, response.text
            requests.begin.assert_called_once_with(
                context,
                language="zh-CN",
                strategy_enabled=True,
                selected=selected.research_object,
            )
            assert (
                requests.begin.call_args.kwargs["selected"] is selected.research_object
            )
            trial.require_owner.assert_called_once_with(owner)
            trial.admission.window.assert_called_once_with(owner)
            execute.assert_awaited_once()
            assert execute.call_args.args[-1] is start

            # The manifest may disappear after completion. Replay still reads the
            # exact owned product before touching transient selection authority.
            requests.read.return_value = value
            trial.controlled_for_selection.side_effect = JointStop("identity_admission")
            replay = await client.post(PATH, headers=headers, json=body)
            assert replay.status_code == 202, replay.text
            secure(replay)
            assert replay.json()["data"]["request_id"] == str(value.attempt_id)
            trial.controlled_for_selection.assert_called_once()
            requests.begin.assert_called_once()
            execute.assert_awaited_once()
            changed = {**body, "report_language": "zh-TW"}
            conflict = await client.post(PATH, headers=headers, json=changed)
            assert conflict.status_code >= 400
            requests.begin.assert_called_once()
            execute.assert_awaited_once()
            assert not sources.calls and not model.calls and not memory.publications

    asyncio.run(run())


@pytest.mark.parametrize(
    "failure", ["manifest", "foreign_owner", "expired", "selection"]
)
def test_unavailable_or_mismatched_selection_never_reserves_a_product(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, failure: str
) -> None:
    async def run() -> None:
        memory, sources, model = DirectMemory(), SyntheticSources(), SyntheticModel()
        provider = ProtocolTransport(key, memory)
        execute = AsyncMock()
        monkeypatch.setattr(direct_http, "_authorized_operation", execute)
        async with direct_client(memory, provider, sources, model) as client:
            owner, csrf = await signed_in(client, provider)
            selected, trial, requests = install_trial(memory, owner, "IGDB")
            selection = selection_for_scope(selected).model_dump(mode="json")
            body = {"selection": selection, "report_language": "en"}
            if failure == "manifest":
                trial.admission.manifest.side_effect = JointStop("identity_admission")
            elif failure == "foreign_owner":
                window = trial.admission.window.return_value
                trial.admission.window.return_value = window.model_copy(
                    update={"owner_user_id": UUID(int=998)}
                )
            elif failure == "expired":
                trial.clock = lambda: memory.now + timedelta(days=2)
            else:
                selection["research_object_revision"] = 2
            response = await client.post(
                PATH,
                headers={
                    **SAME_ORIGIN,
                    "X-GMI-CSRF": csrf,
                    "Idempotency-Key": str(UUID(int=1)),
                },
                json=body,
            )
            assert response.status_code == 503, response.text
            secure(response)
            requests.read.assert_called_once_with(owner, UUID(int=1))
            trial.controlled_for_selection.assert_called_once()
            requests.begin.assert_not_called()
            requests.close_unfinished.assert_not_called()
            execute.assert_not_awaited()
            assert not sources.calls and not model.calls and not memory.publications

    asyncio.run(run())
