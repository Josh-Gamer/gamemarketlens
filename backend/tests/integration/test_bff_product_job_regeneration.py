"""Authenticated parent intents become short queued tasks without paid execution."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from typing import TYPE_CHECKING
from unittest.mock import Mock
from uuid import UUID

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from game_market_intel.authentication.business_session import current_authorization
from game_market_intel.product_job_commands import (
    ReportJobCommand,
    StoredProductCommand,
)
from game_market_intel.product_jobs import ProductJobAccepted, ProductJobRejected
from game_market_intel.research_reports.joint_publication import joint_run_metadata
from game_market_intel.research_reports.joint_report import (
    JointOperationMetadata,
    JointReportExport,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.published_results import (
    AutomaticReportHistorySaveRequest,
)
from game_market_intel.research_reports.report_history_validation import (
    prepare_automatic_report_publication,
)
from game_market_intel.services.owned_product_job import OwnedProductJobService
from game_market_intel.storage.persistence_errors import (
    PersistenceConflictError,
    PersistenceUnavailableError,
)
from game_market_intel.storage.report_history_snapshot import (
    StoredAutomaticReportSnapshot,
)
from tools.verification.strategy_fixtures import originals

if TYPE_CHECKING:
    from test_bff_auth_api import ProtocolTransport
    from test_bff_automatic_product_selection import install_trial
    from test_bff_direct_research_runtime import SyntheticModel, SyntheticSources
    from test_bff_product_jobs import REQUEST, job
    from test_bff_report_continuation_api import (
        CREATE,
        RUN,
        ContinuationMemory,
        continuation_client,
    )
    from test_bff_report_history_api import SAME_ORIGIN, secure, signed_in
    from test_bff_report_history_api import key as key
    from test_product_job_extension import saved as saved
else:
    from tests.integration.test_bff_auth_api import ProtocolTransport
    from tests.integration.test_bff_automatic_product_selection import install_trial
    from tests.integration.test_bff_product_jobs import REQUEST, job
    from tests.integration.test_bff_report_continuation_api import (
        CREATE,
        RUN,
        ContinuationMemory,
        continuation_client,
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
    from tests.unit.test_product_job_extension import saved as saved


@pytest.mark.parametrize(
    "outcome", ["accepted", "full", "unknown", "deleted_parent", "expired_intent"]
)
def test_queued_regeneration_consumes_intent_and_replays_committed_request(
    key: rsa.RSAPrivateKey,
    saved: tuple[StoredAutomaticReportSnapshot, ...],
    outcome: str,
) -> None:
    async def run() -> None:
        memory, sources, model = (
            ContinuationMemory(),
            SyntheticSources(),
            SyntheticModel(),
        )
        original = saved[0].validate()
        memory.now = original.report.saved_at
        provider = ProtocolTransport(key, memory)
        async with continuation_client(memory, provider, sources, model) as client:
            owner, csrf = await signed_in(client, provider)
            _, trial, requests = install_trial(memory, owner, "IGDB")
            assert memory.direct is not None and memory.continuation is not None
            current = JointReportExport.model_validate_json(
                originals(memory.now, manual_retention=True)[0]
            )
            published = prepare_automatic_report_publication(
                AutomaticReportHistorySaveRequest(
                    operation=current.descriptor.operation,
                    rendered_markdown=current.markdown,
                    json_export=current,
                    run_metadata=joint_run_metadata(current),
                    operation_metadata=JointOperationMetadata(
                        run_id=UUID(int=4300),
                        manifest_id=UUID(int=171),
                        scope_sha256=current.descriptor.scope.sha256,
                    ),
                    regeneration_descriptor=current.descriptor,
                )
            )
            report = replace(
                original,
                report=replace(
                    original.report,
                    owner_user_id=owner,
                    report_id=published.report_id,
                    root_report_id=published.report_id,
                ),
                scope_sha256=published.scope_sha256,
                projection_json=published.projection_json,
                regeneration_descriptor_json=published.regeneration_descriptor_json,
                report_json_bytes=published.report_json_bytes,
                report_markdown_bytes=published.report_markdown_bytes,
                json_sha256=published.json_sha256,
                markdown_sha256=published.markdown_sha256,
            )
            parent_id = report.report.report_id
            memory.saved[owner, parent_id] = report
            descriptor = JointReportExport.model_validate_json(
                report.report_json_bytes
            ).descriptor
            manifest = trial.admission.manifest.return_value.model_copy(
                update={"scope": descriptor.scope}
            )
            trial.admission.manifest.return_value = manifest
            trial.admission.manifest_selection.return_value = manifest
            trial.resources.configured_streams = descriptor.scope.requested_streams
            history = memory.direct.history
            assert history.products is not None
            jobs = Mock(spec=OwnedProductJobService)
            completion = Mock()
            object.__setattr__(
                history,
                "products",
                replace(history.products, jobs=jobs, completion=completion),
            )
            headers = {**SAME_ORIGIN, "X-GMI-CSRF": csrf}
            intent = await client.post(
                CREATE.replace("{report_id}", parent_id), headers=headers, json={}
            )
            assert intent.status_code == 200, intent.text
            body = {
                "regeneration_intent_id": intent.json()["data"][
                    "regeneration_intent_id"
                ]
            }
            headers["Idempotency-Key"] = str(REQUEST)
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
            ) -> ProductJobAccepted | ProductJobRejected:
                nonlocal stored
                proof = current_authorization()
                assert proof is not None and proof.owner == owner
                assert isinstance(command.command, ReportJobCommand)
                assert command.command.parent is not None
                assert command.command.parent.report_id == parent_id
                assert command.command.parent.original_sha256 == report.json_sha256
                assert command.command.identity.scope == descriptor.scope
                assert command.command.report_language == descriptor.report_language
                assert body["regeneration_intent_id"] not in command.encoded().decode()
                if outcome == "full":
                    return ProductJobRejected(accepted=False, reason="queue_full")
                stored = context, command
                if outcome == "unknown":
                    raise PersistenceUnavailableError()
                return ProductJobAccepted(accepted=True, replayed=False, job=status)

            jobs.replay_request.side_effect = replay
            jobs.accept_report.side_effect = accept
            if outcome == "deleted_parent":
                memory.retired.add((owner, parent_id))
            if outcome == "expired_intent":
                memory.monotonic = memory.continuation.registry._records[0].expires + 1
            reply = await client.post(RUN, headers=headers, json=body)
            assert (
                reply.status_code
                == {
                    "accepted": 202,
                    "full": 429,
                    "unknown": 503,
                    "deleted_parent": 409,
                    "expired_intent": 409,
                }[outcome]
            ), reply.text
            secure(reply)
            if stored is not None:
                memory.continuation.registry._records.clear()
                memory.retired.add((owner, parent_id))
                trial.validated_identity.side_effect = AssertionError(
                    "Replay must not need consumed parent intent."
                )
                repeated = await client.post(RUN, headers=headers, json=body)
                assert repeated.status_code == 202, repeated.text
                assert repeated.json()["data"]["request_id"] == str(REQUEST)
                changed = await client.post(
                    RUN,
                    headers=headers,
                    json={**body, "steam_access_decision": "continue_without_store"},
                )
                assert changed.status_code == 409
                jobs.accept_report.assert_called_once()
            elif outcome == "full":
                repeated = await client.post(RUN, headers=headers, json=body)
                assert repeated.status_code == 409
                jobs.accept_report.assert_called_once()
            else:
                jobs.accept_report.assert_not_called()
            requests.begin.assert_not_called()
            requests.close_unfinished.assert_not_called()
            completion.finish.assert_not_called()
            trial.direct.assert_not_called()
            assert not sources.calls and not model.calls and not memory.publications
            assert memory.active == 0

    asyncio.run(run())
