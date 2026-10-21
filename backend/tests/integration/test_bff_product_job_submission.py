"""Real auth/HTTP for queued extensions; all model and queue IO is synthetic."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from typing import TYPE_CHECKING, Literal
from unittest.mock import Mock
from uuid import UUID

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from game_market_intel.api.bff_product_runtime import BffProductRuntime
from game_market_intel.api.bff_report_translation_runtime import (
    BffReportTranslationRuntime,
)
from game_market_intel.api.bff_strategy_runtime import BffStrategyRuntime
from game_market_intel.authentication.business_session import current_authorization
from game_market_intel.product_job_commands import (
    StoredProductCommand,
    StrategyJobCommand,
    TranslationJobCommand,
)
from game_market_intel.product_jobs import (
    ProductJobAccepted,
    ProductJobRejected,
    PublicProductJob,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.services.owned_product_job import OwnedProductJobService
from game_market_intel.services.owned_report_translation import TranslationView
from game_market_intel.services.owned_strategy import StrategyView
from game_market_intel.storage.persistence_errors import (
    PersistenceConflictError,
    PersistenceUnavailableError,
)
from tools.verification.publication_fixtures import canonical

if TYPE_CHECKING:
    from test_bff_auth_api import ProtocolTransport
    from test_bff_report_history_api import (
        BASE,
        SAME_ORIGIN,
        ReportMemory,
        report_client,
        secure,
        signed_in,
    )
    from test_bff_report_history_api import key as key
    from test_bff_report_pdf import saved_joint
else:
    from tests.integration.test_bff_auth_api import ProtocolTransport
    from tests.integration.test_bff_report_history_api import (
        BASE,
        SAME_ORIGIN,
        ReportMemory,
        report_client,
        secure,
        signed_in,
    )
    from tests.integration.test_bff_report_history_api import key as key
    from tests.integration.test_bff_report_pdf import saved_joint


@pytest.mark.parametrize("kind", ["translation", "strategy"])
@pytest.mark.parametrize(
    "outcome", ["accepted", "replay", "full", "unknown", "conflict"]
)
def test_queued_extension_response_never_starts_inline_work(
    key: rsa.RSAPrivateKey, kind: Literal["translation", "strategy"], outcome: str
) -> None:
    exported = JointReportExport.model_validate_json(canonical("bilingual-no-image"))

    async def run() -> None:
        memory = ReportMemory()
        provider = ProtocolTransport(key, memory)
        async with report_client(memory, provider) as client:
            owner, csrf = await signed_in(client, provider)
            detail = memory.add(
                owner,
                saved_joint(owner, exported),
            )
            report = detail.report.report_id
            history = memory.report_runtime
            assert history is not None
            jobs, requests, completion = (
                Mock(spec=OwnedProductJobService),
                Mock(),
                Mock(),
            )
            object.__setattr__(
                history, "products", BffProductRuntime(requests, completion, jobs)
            )
            translator, strategist, competition = Mock(), Mock(), Mock()
            translation_client, strategy_client = Mock(), Mock()
            translation = BffReportTranslationRuntime(
                translator, translation_client, True
            )
            strategy = BffStrategyRuntime(strategist, strategy_client, competition)

            def read_translation(
                user: UUID, identity: str, *_args: object, **_kwargs: object
            ) -> TranslationView:
                original = history.reports.read(user, identity)
                return TranslationView(
                    original.report_json_bytes,
                    JointReportExport.model_validate_json(original.report_json_bytes),
                    None,
                    None,
                )

            def read_strategy(user: UUID, identity: str) -> StrategyView:
                original = history.reports.read(user, identity)
                return StrategyView(original.report_json_bytes, None, None, None)

            translator.read_language.side_effect = read_translation
            strategist.read.side_effect = read_strategy
            object.__setattr__(history, "translation", translation)
            object.__setattr__(history, "strategy", strategy)
            identity = UUID(int=967)
            path = BASE + "/" + report + "/" + kind
            body: dict[str, object] = (
                {
                    "request": {
                        "purpose": "Synthetic queued strategy",
                        "platform": "Windows",
                        "region": "US",
                        "as_of": memory.now.isoformat(),
                        "selections": [
                            {
                                "report_id": report,
                                "original_sha256": detail.json_sha256,
                                "role": "target",
                                "selection_reason": "Synthetic target",
                            }
                        ],
                    },
                    "prior_attempt": None,
                }
                if kind == "strategy"
                else {"mode": "add", "prior_attempt": None}
            )
            if kind == "translation":
                path += "?language=zh-CN"
            headers = {
                **SAME_ORIGIN,
                "X-GMI-CSRF": csrf,
                "Idempotency-Key": str(identity),
            }

            def accept(
                context: ProductExecutionContext, command: StoredProductCommand
            ) -> ProductJobAccepted | ProductJobRejected:
                proof = current_authorization()
                assert proof is not None and proof.owner == owner
                assert context.owner_user_id == owner and context.attempt_id == identity
                assert command.command.kind == kind
                if isinstance(command.command, TranslationJobCommand):
                    assert command.command.original_sha256 == detail.json_sha256
                    assert (
                        command.command.language == "zh-CN"
                        and command.command.mode == "add"
                    )
                else:
                    assert isinstance(command.command, StrategyJobCommand)
                    assert command.command.request.selections[0].report_id == report
                if outcome == "unknown":
                    raise PersistenceUnavailableError()
                if outcome == "conflict":
                    raise PersistenceConflictError()
                if outcome == "full":
                    return ProductJobRejected(accepted=False, reason="queue_full")
                return ProductJobAccepted(
                    accepted=True,
                    replayed=outcome == "replay",
                    job=PublicProductJob(
                        request_id=identity,
                        kind=kind,
                        state="queued",
                        phase=None,
                        revision=1,
                        accepted_at=memory.now,
                        wait_deadline=memory.now + timedelta(minutes=15),
                        execution_started_at=None,
                        execution_deadline=None,
                        closed_at=None,
                        cancellation_requested_at=None,
                        report_id=None,
                    ),
                )

            jobs.accept_extension.side_effect = accept
            for malformed in (
                {k: v for k, v in headers.items() if k != "X-GMI-CSRF"},
                {**headers, "Origin": "https://foreign.test"},
                {k: v for k, v in headers.items() if k != "Idempotency-Key"},
            ):
                rejected = await client.post(path, headers=malformed, json=body)
                assert rejected.status_code in {400, 403}
            jobs.accept_extension.assert_not_called()
            response = await client.post(path, headers=headers, json=body)
            secure(response)
            jobs.accept_extension.assert_called_once()
            assert response.status_code == (
                202
                if outcome in {"accepted", "replay"}
                else 429
                if outcome == "full"
                else 409
                if outcome == "conflict"
                else 503
            )
            if outcome in {"accepted", "replay"}:
                data = response.json()["data"]
                assert data["request_id"] == str(identity) and data["state"] == "queued"
                assert data["execution_started_at"] is None
                assert response.headers["Location"] == data["status_url"]
                assert (
                    report not in response.text
                    and detail.json_sha256 not in response.text
                )
            elif outcome == "full":
                assert response.json()["data"] == {
                    "operation": "research_job_rejected",
                    "accepted": False,
                    "reason": "queue_full",
                }
                assert "Location" not in response.headers
            else:
                assert response.json()["data"] is None
                assert "accepted" not in response.text and "state" not in response.text
            requests.begin_extension.assert_not_called()
            requests.close_unfinished.assert_not_called()
            completion.finish.assert_not_called()
            translator.execute.assert_not_called()
            strategist.execute.assert_not_called()
            competition.execute.assert_not_called()
            translation_client.assert_not_called()
            strategy_client.assert_not_called()
            previous = jobs.accept_extension.call_count
            other, other_csrf = await signed_in(client, provider, "synthetic-b")
            assert other != owner
            denied = await client.post(
                path, headers={**headers, "X-GMI-CSRF": other_csrf}, json=body
            )
            assert denied.status_code == 404
            assert jobs.accept_extension.call_count == previous
            assert memory.saved[(owner, report)] == detail

    asyncio.run(run())
