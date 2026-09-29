"""Real restricted sessions and trial commands on the synthetic task database."""

import asyncio
from datetime import UTC, datetime, timedelta
from functools import partial
from uuid import uuid4

import httpx
from pydantic import SecretStr
from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    SessionAuthorizationRequired,
    authorization_scope,
)
from game_market_intel.authentication.password_revalidation import (
    ManagementPasswordClient,
)
from game_market_intel.authentication.research_session_policy import V2
from game_market_intel.research_reports.controlled_research import current_cost_policy
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.storage.postgresql.password_revalidation_gateway import (
    PasswordRevalidationGateway,
)
from game_market_intel.storage.postgresql.research_cost import (
    ResearchCostAdmission,
    configure_synthetic_cost,
)
from game_market_intel.storage.postgresql.research_trial import ResearchTrialAdmission
from game_market_intel.storage.postgresql.research_trial_configuration import (
    TrialArmDocument,
    arm_research_trial,
    close_research_trial,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from tools.verification.password_revalidation_cases import MANAGEMENT, issue
from tools.verification.password_session_scenarios import rejected


def verify(resources):
    admin, runtime, _, _, _, checker, owners = resources
    owner, other = owners

    def database_clock():
        with admin.connect() as connection:
            return connection.scalar(text("SELECT clock_timestamp()")).astimezone(UTC)

    reset = (
        (datetime.now(UTC) - timedelta(minutes=10)).isoformat().replace("+00:00", "Z")
    )

    def handler(request):
        if request.method == "POST":
            return httpx.Response(
                200,
                json={
                    "access_token": "synthetic-trial-management",
                    "token_type": "Bearer",
                    "expires_in": 86400,
                    "scope": "read:users",
                },
            )
        return httpx.Response(
            200,
            json={
                "user_id": "auth0|independent-931",
                "last_password_reset": reset,
                "identities": [
                    {
                        "connection": MANAGEMENT.connection,
                        "provider": "auth0",
                        "user_id": "independent-931",
                        "isSocial": False,
                    }
                ],
            },
        )

    with admin.begin() as c:
        identity = c.scalar(
            text(
                "UPDATE gmi.external_identities SET subject='auth0|independent-931' "
                "WHERE user_id=:owner RETURNING external_identity_id"
            ),
            {"owner": owner},
        )

    class TaskManagementClient(ManagementPasswordClient):
        async def observe(self, *args, **kwargs):
            observed = await super().observe(*args, **kwargs)
            with admin.connect() as connection:
                server = connection.scalar(text("SELECT clock_timestamp()"))
            delay = max(0, (observed.received_at - server).total_seconds())
            assert delay <= 0.5, "Task VM clock skew exceeds the fixture budget."
            if delay:
                # Measured Windows/VM skew; emulate completion delivery latency.
                # Keep the actual parsed receipt and every database time assertion.
                await asyncio.sleep(delay + 0.02)
            return observed

    client = TaskManagementClient(MANAGEMENT, transport=httpx.MockTransport(handler))
    gateway = PasswordRevalidationGateway(
        SecretStr(checker.url.render_as_string(hide_password=False)), MANAGEMENT, client
    )
    request, signed = issue(
        runtime, owner, identity, 931, V2, revalidate=gateway.ensure
    )
    proof = BusinessSessionAuthorization(
        owner,
        signed.session_id,
        request.session_token_hash,
        signed.absolute_expires_at,
        V2,
        signed.idle_expires_at,
    )
    policy = current_cost_policy(synthetic=True)
    with Session(runtime.operator_engine) as transaction:
        configure_synthetic_cost(
            transaction, policy, limit=1000, concurrent=1, enabled=False
        )
        configure_synthetic_cost(
            transaction,
            policy,
            limit=1000,
            concurrent=1,
            enabled=False,
            owner=owner,
            owner_limit=1000,
            owner_concurrent=1,
            eligible=False,
        )
        transaction.commit()
    document = TrialArmDocument.model_validate(
        {
            "trial_id": uuid4(),
            "owner_user_id": owner,
            "use_versions": (
                {
                    "stream": "igdb",
                    "version": "synthetic:trial",
                    "storage": True,
                    "model_text": True,
                    "model_metrics": True,
                    "display": True,
                    "export": True,
                },
            ),
            "sources": (
                {
                    "provider": "igdb",
                    "account_reference": "synthetic:igdb",
                    "permission_snapshot": {
                        "entitlement": "free_allowance",
                        "plan": "synthetic:free",
                        "approval_reference": "synthetic:trial",
                        "incremental_spend_ceiling": 0,
                        "overage_exposure": False,
                        "use_versions": {"igdb": "synthetic:trial"},
                    },
                    "request_limit": 1000,
                    "byte_limit": 10000000,
                },
            ),
        }
    )
    with Session(runtime.operator_engine) as transaction:
        arm_research_trial(transaction, document)
        transaction.commit()
    factory = partial(
        PostgresqlAuthenticatedPersistenceUnitOfWork, runtime.factories.authenticated
    )

    def uow(account):
        return factory(owner_user_id=account)

    trial = ResearchTrialAdmission(uow, document.trial_id, clock=database_clock)
    rejected(lambda: trial.window(owner, start=True), (SessionAuthorizationRequired,))
    with authorization_scope(proof):
        assert trial.command(owner, "window", "read", {}) == {"outcome": "armed"}
        window = trial.window(owner, start=True)
        assert window.ends_at - window.starts_at == timedelta(hours=24)
        assert window.retention_until - window.ends_at == timedelta(days=7)
        assert trial.window(owner, start=True) == window
        restarted = ResearchTrialAdmission(uow, document.trial_id, clock=database_clock)
        assert restarted.window(owner) == window
        rejected(
            lambda: trial.window(other, start=True), (SessionAuthorizationRequired,)
        )
        assert [trial.revision(owner) for _ in range(8)] == list(range(1, 9))
        costs = ResearchCostAdmission(uow)
        first = costs.reserve(owner, policy.model)
        rejected(lambda: costs.reserve(owner, policy.model), (ResearchCostUnavailable,))
        costs.close(first)
        for _ in range(8):
            operation = costs.reserve(owner, policy.model)
            for stage in ("extraction", "synthesis"):
                costs.dispatch(operation, stage)
                costs.settle(operation, stage, 123)
            costs.close(operation)
        with admin.connect() as c:
            state = c.execute(
                text(
                    "SELECT limit_units,spent_units,held_units,active_count "
                    "FROM gmi.research_cost_control"
                )
            ).one()
            assert tuple(state) == (None, 1968, 0, 0)
        pending = costs.reserve(owner, policy.model)
        costs.dispatch(pending, "extraction")
        # Advance only the synthetic database's window to its exact closed interval.
        expired = datetime.now(UTC) - timedelta(seconds=1)
        with admin.begin() as c:
            c.execute(
                text(
                    "UPDATE gmi.research_trials SET starts_at=:start,ends_at=:end,"
                    "retention_until=:retention WHERE trial_id=:trial"
                ),
                {
                    "start": expired - timedelta(hours=24),
                    "end": expired,
                    "retention": expired + timedelta(days=7),
                    "trial": document.trial_id,
                },
            )
        rejected(lambda: trial.window(owner, start=True), (JointStop,))
        rejected(lambda: costs.reserve(owner, policy.model), (ResearchCostUnavailable,))
        rejected(
            lambda: costs.dispatch(pending, "synthesis"), (ResearchCostUnavailable,)
        )
        costs.settle(pending, "extraction", 123)
        costs.close(pending)
        with Session(runtime.operator_engine) as transaction:
            close_research_trial(transaction, document.trial_id)
            transaction.commit()
        rejected(lambda: trial.window(owner), (JointStop,))
        rejected(lambda: costs.reserve(owner, policy.model), (ResearchCostUnavailable,))
        with admin.connect() as c:
            state = c.execute(
                text(
                    "SELECT enabled,limit_units,spent_units,held_units,active_count "
                    "FROM gmi.research_cost_control"
                )
            ).one()
            assert tuple(state) == (False, 2091, 2091, 0, 0)
            assert (
                c.scalar(text("SELECT count(*) FROM gmi.research_cost_operations"))
                == 10
            )
    return document, handler, gateway, database_clock
