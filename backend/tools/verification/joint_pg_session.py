"""Active-300 session failures through joint collection, real SDK and PG owners."""

from __future__ import annotations

import asyncio
import hashlib
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

import pytest
from pydantic import SecretStr
from sqlalchemy import text

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
    authorization_scope,
)
from game_market_intel.authentication.research_session_policy import V1
from game_market_intel.research_reports.controlled_research import current_cost_policy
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
from tools.verification import postgresql_foundation as pg
from tools.verification.joint_fixtures import JointFixtures
from tools.verification.joint_pg_admission import make_case, occupied
from tools.verification.offline_isolation import installed_offline_cli_guards
from tools.verification.opencritic_fixtures import KEY
from tools.verification.opencritic_pg_flow import ledger
from tools.verification.password_revalidation_joint import MockModel


def verify(admin: Any, runtime: Any, gates: list[str]) -> None:
    with installed_offline_cli_guards():
        asyncio.run(_verify(admin, runtime, gates))


async def _verify(
    admin: Any, runtime: Any, gates: list[str], *, session_policy: str = V1
) -> None:
    for index, (stage, event) in enumerate(
        (stage, event)
        for stage in ("source", "extraction", "publication")
        for event in ("revoke", "rotation")
    ):
        case = make_case(
            admin, runtime, 120 + index, 3, 786432, session_policy=session_policy
        )
        fixture = JointFixtures()
        sdk = MockModel()
        admission = JointSourceAdmission(case.factory)
        costs = ResearchCostAdmission(case.factory)
        invalidated = False
        before = ledger(admin)

        def invalidate() -> None:
            nonlocal invalidated
            assert not invalidated
            invalidated = True
            if event == "rotation":
                result = pg._rotate_application_session(
                    runtime,
                    pg._rotation_request(
                        user_id=case.owner,
                        session_id=case.proof.session,
                        old_digest=case.proof.credential_digest,
                        new_digest=hashlib.sha256(uuid4().bytes).digest(),
                        observed_at=datetime.now(UTC),
                        user_lock_key=800001,
                        digest_lock_key=800002,
                    ),
                )
                assert result[0] == "rotated"
                assert result[5] == case.proof.deadline
            else:
                with admin.begin() as connection:
                    connection.execute(
                        text(
                            "UPDATE gmi.application_sessions SET "
                            "revoked_at=clock_timestamp(),revocation_reason='logout' "
                            "WHERE session_id=:session"
                        ),
                        {"session": case.proof.session},
                    )

        original = sdk.create

        def changed(**request: Any) -> Any:
            raw = original(**request)
            if stage == "extraction":
                invalidate()
            return raw

        if stage == "source":
            fixture.critic.on_request = invalidate
        sdk.create = changed
        service = JointGameEvidenceService(
            admission,
            JointCollectorResources(
                ("opencritic",),
                critic_key=lambda: SecretStr(KEY),
                synthetic=True,
                transport_factory=fixture.transport,
            ),
        )
        with authorization_scope(case.proof):
            operation = costs.reserve(
                case.owner,
                current_cost_policy(synthetic=True).model,
            )
            run = JointRun(
                case.owner,
                operation.operation_id,
                case.manifest.manifest_id,
                case.manifest.scope.sha256,
            )
            client = CostBoundOpenAIClient(sdk, costs, operation)
            try:
                if stage == "publication":
                    value = await service.generate(
                        run,
                        case.manifest,
                        {"opencritic": case.grant.grant_id},
                        client,
                        operation.policy.model,
                    )
                    assert isinstance(value, JointReportExport)
                    invalidate()
                    with pytest.raises(SessionAuthorizationRequired):
                        admission.command(run, "publish")
                else:
                    with pytest.raises(SessionAuthorizationRequired):
                        await service.generate(
                            run,
                            case.manifest,
                            {"opencritic": case.grant.grant_id},
                            client,
                            operation.policy.model,
                        )
                # Original proof can settle/close; it cannot acquire again.
                with pytest.raises(SessionAuthorizationRequired):
                    admission.command(run, "model")
            finally:
                admission.command(run, "close")
                costs.close(operation)
                sdk.close()
        expected_calls = {"source": 0, "extraction": 1, "publication": 2}[stage]
        assert invalidated and sdk.closed
        assert len(sdk.requests) == expected_calls
        assert len(fixture.requests) == (1 if stage == "source" else 3)
        after = ledger(admin)
        assert after[1:3] == (0, 0)
        assert after[0] - before[0] == expected_calls * 19850
        assert occupied(admin, case) == (
            1 if stage == "source" else 3,
            262144 if stage == "source" else 786432,
            1 if stage == "source" else 3,
        )
        with admin.connect() as connection:
            assert (
                connection.scalar(
                    text(
                        "SELECT count(*) FROM gmi.automatic_reports "
                        "WHERE owner_user_id=:owner"
                    ),
                    {"owner": case.owner},
                )
                == 0
            )
            assert (
                connection.scalar(
                    text("SELECT closed FROM gmi.joint_runs WHERE run_id=:run"),
                    {"run": run.run_id},
                )
                is True
            )
        gates.append(
            session_policy + "_joint_" + stage + "_" + event + "_no_replay_settled"
        )
        print(gates[-1] + ": PASS", flush=True)

    # The local deadline is a controlled clock crossing the original session D.
    # PG's real clock and unchanged active policy independently own transaction gates.
    case = make_case(admin, runtime, 126, 3, 786432, session_policy=session_policy)
    fixture = JointFixtures()
    sdk = MockModel()
    stamp = [datetime.now(UTC)]

    def cross_deadline() -> None:
        stamp[0] = case.proof.deadline

    fixture.critic.on_request = cross_deadline
    admission = JointSourceAdmission(case.factory)
    costs = ResearchCostAdmission(case.factory)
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
            case.owner,
            current_cost_policy(synthetic=True).model,
        )
        run = JointRun(
            case.owner,
            operation.operation_id,
            case.manifest.manifest_id,
            case.manifest.scope.sha256,
        )
        try:
            with pytest.raises(JointStop, match="deadline"):
                await service.generate(
                    run,
                    case.manifest,
                    {"opencritic": case.grant.grant_id},
                    CostBoundOpenAIClient(sdk, costs, operation),
                    operation.policy.model,
                )
        finally:
            costs.close(operation)
            sdk.close()
    assert len(fixture.requests) == 1 and not sdk.requests
    gates.append("controlled_source_clock_crosses_D_no_next_dispatch_no_model")
    print(gates[-1] + ": PASS", flush=True)
