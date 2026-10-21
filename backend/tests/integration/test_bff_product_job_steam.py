"""Authenticated Steam pairing/parser to durable-input seam; no live IO."""

from __future__ import annotations

import asyncio
import json
from dataclasses import replace
from typing import TYPE_CHECKING
from unittest.mock import Mock
from uuid import UUID

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from game_market_intel.api import bff_direct_research_http as direct_http
from game_market_intel.api import bff_product_job_report as queued_http
from game_market_intel.api.bff_direct_research_runtime import BffDirectResearchRuntime
from game_market_intel.authentication.business_session import current_authorization
from game_market_intel.product_job_commands import StoredProductCommand
from game_market_intel.product_jobs import ProductJobAccepted
from game_market_intel.research_reports.joint_selection import (
    JointSelection,
    selection_for_scope,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.services.joint_steam_supplement import (
    JointSteamSupplementRegistry,
    JointSupplementAction,
    JointSupplementCancelled,
    JointSupplementPairing,
    PreparedSteamSupplement,
)
from game_market_intel.services.owned_product_job import OwnedProductJobService
from game_market_intel.storage.persistence_errors import PersistenceConflictError

if TYPE_CHECKING:
    from test_bff_auth_api import ProtocolTransport
    from test_bff_automatic_product_selection import PATH, install_trial
    from test_bff_direct_research_api import DirectMemory, direct_client
    from test_bff_direct_research_runtime import SyntheticModel, SyntheticSources
    from test_bff_product_jobs import REQUEST, job
    from test_bff_report_history_api import SAME_ORIGIN, secure, signed_in
    from test_bff_report_history_api import key as key
    from test_joint_steam_supplement import begin, submit
else:
    from tests.integration.test_bff_auth_api import ProtocolTransport
    from tests.integration.test_bff_automatic_product_selection import (
        PATH,
        install_trial,
    )
    from tests.integration.test_bff_direct_research_api import (
        DirectMemory,
        direct_client,
    )
    from tests.integration.test_bff_product_jobs import REQUEST, job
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
    from tests.unit.test_joint_steam_supplement import begin, submit


def test_consumed_steam_pairing_replays_only_the_original_accepted_task(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def run() -> None:
        memory, sources, model = DirectMemory(), SyntheticSources(), SyntheticModel()
        provider = ProtocolTransport(key, memory)
        async with direct_client(memory, provider, sources, model) as client:
            owner, csrf = await signed_in(client, provider)
            scope, trial, requests = install_trial(memory, owner, "IGDB")
            scope = type(scope).model_validate(
                {
                    **scope.model_dump(),
                    "requested_streams": ("igdb", "steam_store"),
                    "use_versions": (
                        *scope.use_versions,
                        scope.use_versions[0].model_copy(
                            update={"stream": "steam_store"}
                        ),
                    ),
                }
            )
            identity = trial.admission.manifest.return_value.model_copy(
                update={"scope": scope}
            )
            trial.admission.manifest.return_value = identity
            trial.admission.manifest_selection.return_value = identity
            trial.resources.configured_streams = scope.requested_streams
            assert memory.direct is not None
            direct = memory.direct
            assert direct.history.products is not None
            jobs = Mock(spec=OwnedProductJobService)
            object.__setattr__(
                direct.history, "products", replace(direct.history.products, jobs=jobs)
            )
            registry = JointSteamSupplementRegistry(lambda: memory.now, lambda: 0)
            actions: list[str] = []

            async def supplement(
                runtime: BffDirectResearchRuntime,
                user: UUID,
                selected: JointSelection,
                action: JointSupplementAction,
            ) -> (
                JointSupplementPairing
                | JointSupplementCancelled
                | PreparedSteamSupplement
            ):
                proof = current_authorization()
                assert runtime is direct and user == owner
                assert proof is not None and proof.owner == owner
                assert selected == selection_for_scope(scope)
                actions.append(action.handoff.handoff_stage)
                return registry.act(scope, action)

            monkeypatch.setattr(direct_http, "prepare_supplement", supplement)
            monkeypatch.setattr(queued_http, "prepare_supplement", supplement)
            stored: tuple[ProductExecutionContext, StoredProductCommand] | None = None
            status = job(memory.now, "queued")

            def replay(context: ProductExecutionContext) -> ProductJobAccepted | None:
                if stored is None:
                    return None
                if context != stored[0]:
                    raise PersistenceConflictError()
                return ProductJobAccepted(accepted=True, replayed=True, job=status)

            def accept(
                context: ProductExecutionContext, command: StoredProductCommand
            ) -> ProductJobAccepted:
                nonlocal stored
                assert stored is None and command.steam_projection is not None
                stored = context, command
                return ProductJobAccepted(accepted=True, replayed=False, job=status)

            jobs.replay_request.side_effect = replay
            jobs.accept_report.side_effect = accept
            selected = selection_for_scope(scope).model_dump(mode="json")
            headers = {**SAME_ORIGIN, "X-GMI-CSRF": csrf}
            action = begin().model_copy(update={"previous_report_id": None})
            pairing = await client.post(
                PATH,
                headers=headers,
                json={
                    "selection": selected,
                    "steam_supplement": action.model_dump(mode="json"),
                },
            )
            assert pairing.status_code == 200, pairing.text
            pair = JointSupplementPairing.model_validate_json(
                json.dumps(pairing.json()["data"])
            )
            jobs.accept_report.assert_not_called()
            jobs.replay_request.assert_not_called()
            supplied = submit(pair).model_copy(update={"previous_report_id": None})
            body = {
                "selection": selected,
                "report_language": "zh-CN",
                "steam_supplement": supplied.model_dump(mode="json"),
            }
            headers["Idempotency-Key"] = str(REQUEST)
            accepted = await client.post(PATH, headers=headers, json=body)
            assert accepted.status_code == 202, accepted.text
            secure(accepted)
            assert stored is not None
            encoded = stored[1].encoded().decode("utf-8")
            for excluded in (
                pair.pairing_token,
                pair.bridge_nonce,
                "page_html",
                "<html",
                "credential_digest",
            ):
                assert excluded not in encoded
            assert stored[1].steam_projection is not None
            assert (
                stored[1].steam_projection.short_description
                == "Explore a synthetic orchard."
            )
            registry.clear()
            trial.validated_identity.side_effect = AssertionError(
                "Do not reconsume accepted input"
            )
            repeated = await client.post(PATH, headers=headers, json=body)
            assert repeated.status_code == 202 and repeated.json() == accepted.json()
            changed = await client.post(
                PATH, headers=headers, json={**body, "report_language": "zh-TW"}
            )
            assert changed.status_code == 409 and changed.json()["data"] is None
            assert actions == ["begin", "submit"]
            jobs.accept_report.assert_called_once()
            trial.validated_identity.assert_called_once()
            requests.begin.assert_not_called()
            requests.close_unfinished.assert_not_called()
            assert not sources.calls and not model.calls and not memory.publications

    asyncio.run(run())
