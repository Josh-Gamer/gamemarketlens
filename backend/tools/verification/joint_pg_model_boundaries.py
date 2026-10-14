"""Joint expiry and raw-usage failures through real PG and isolated model wire."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from threading import Event
from typing import Any

import pytest
from pydantic import SecretStr
from sqlalchemy import text

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
    authorization_scope,
)
from game_market_intel.llm.base import ProviderExecutionError
from game_market_intel.research_reports.controlled_research import (
    current_cost_policy,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUncertain
from game_market_intel.research_reports.cost_provider import CostBoundOpenAIClient
from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.services.joint_game_evidence import (
    JointCollectorResources,
    JointGameEvidenceService,
)
from game_market_intel.storage.postgresql.joint_sources import (
    JointRun,
    JointSourceAdmission,
)
from game_market_intel.storage.postgresql.research_cost import ResearchCostAdmission
from tools.verification.joint_fixtures import JointFixtures
from tools.verification.joint_pg_admission import make_case
from tools.verification.offline_isolation import installed_offline_cli_guards
from tools.verification.opencritic_fixtures import KEY
from tools.verification.opencritic_pg_flow import ledger
from tools.verification.password_revalidation_joint import MockModel


def verify(admin: Any, runtime: Any, gates: list[str]) -> None:
    with installed_offline_cli_guards():
        asyncio.run(_verify(admin, runtime, gates))


async def _verify(admin: Any, runtime: Any, gates: list[str]) -> None:
    for seed, mode in enumerate(("model_deadline", "publication_expiry", "usage"), 140):
        case = make_case(admin, runtime, seed, 3, 786432)
        fixture, sdk = JointFixtures(), MockModel()
        admission = JointSourceAdmission(case.factory)
        costs = ResearchCostAdmission(case.factory)
        stamp = [datetime.now(UTC)]
        before = ledger(admin)
        original = sdk.create

        def response(**request: Any) -> Any:
            raw = original(**request)
            if mode == "model_deadline":
                stamp[0] = case.proof.deadline
            elif mode == "usage":
                raw["usage"]["input_tokens"] = True
            return raw

        sdk.create = response
        service = JointGameEvidenceService(
            admission,
            JointCollectorResources(
                ("opencritic",),
                critic_key=lambda: SecretStr(KEY),
                synthetic=True,
                transport_factory=fixture.transport,
            ),
            clock=lambda: stamp[0],
        )
        with authorization_scope(case.proof):
            operation = costs.reserve(
                case.owner, current_cost_policy(synthetic=True).model
            )
            run = JointRun(
                case.owner,
                operation.operation_id,
                case.manifest.manifest_id,
                case.manifest.scope.sha256,
            )
            client = CostBoundOpenAIClient(sdk, costs, operation)
            try:
                if mode == "publication_expiry":
                    report = await service.generate(
                        run,
                        case.manifest,
                        {"opencritic": case.grant.grant_id},
                        client,
                        operation.policy.model,
                    )
                    assert isinstance(report, JointReportExport)
                    # Wait for this original proof's actual D, without changing
                    # session evidence, triggers, policy or the authorization proof.
                    remaining = (
                        case.proof.deadline - datetime.now(UTC)
                    ).total_seconds()
                    assert 0 < remaining <= 300
                    print("Waiting for original synthetic session D.", flush=True)
                    await asyncio.to_thread(Event().wait, remaining)
                    with admin.connect() as connection:
                        assert (
                            connection.scalar(
                                text("SELECT clock_timestamp()>=:deadline"),
                                {"deadline": case.proof.deadline},
                            )
                            is True
                        )
                    with pytest.raises(SessionAuthorizationRequired):
                        admission.command(run, "publish")
                else:
                    expected = (
                        JointStop
                        if mode == "model_deadline"
                        else ProviderExecutionError
                    )
                    with pytest.raises(expected):
                        await service.generate(
                            run,
                            case.manifest,
                            {"opencritic": case.grant.grant_id},
                            client,
                            operation.policy.model,
                        )
                    if mode == "usage":
                        assert isinstance(client.failure, ResearchCostUncertain)
            finally:
                admission.command(run, "close")
                costs.close(operation)
                sdk.close()
        after = ledger(admin)
        assert len(fixture.requests) == 3 and sdk.closed
        calls = 2 if mode == "publication_expiry" else 1
        assert len(sdk.requests) == calls
        if mode == "usage":
            assert after[0] == before[0]
            assert after[1] - before[1] == operation.policy.reserve("extraction")
            assert after[2] - before[2] == 1
        else:
            assert after[0] - before[0] == calls * 19850
            assert after[1:3] == before[1:3]
        with admin.connect() as connection:
            assert (
                connection.scalar(
                    text(
                        "SELECT count(*) FROM gmi.automatic_reports "
                        "WHERE owner_user_id=:o"
                    ),
                    {"o": case.owner},
                )
                == 0
            )
        gates.append("joint_" + mode + "_no_publication_no_replay_legal_close")
        print(gates[-1] + ": PASS", flush=True)
