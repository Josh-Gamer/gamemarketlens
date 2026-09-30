"""Synthetic multi-owner authorization, shared accounting and revocation."""

from __future__ import annotations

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
from game_market_intel.storage.postgresql.research_cost import ResearchCostAdmission
from game_market_intel.storage.postgresql.research_trial import ResearchTrialAdmission
from game_market_intel.storage.postgresql.research_trial_configuration import (
    arm_research_trial,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from tools.verification.password_revalidation_cases import MANAGEMENT, issue
from tools.verification.password_session_scenarios import rejected
from tools.verification.research_trial_cases import verify as verify_trial


def verify(resources):
    admin, runtime, _, _, _, checker, owners = resources
    predecessor, original_handler, original_gateway, database_clock = verify_trial(
        resources
    )
    owner, other = owners
    document = predecessor.model_copy(update={"trial_id": uuid4()})
    with Session(runtime.operator_engine) as transaction:
        arm_research_trial(transaction, document)
        transaction.commit()
    with admin.begin() as c:
        c.execute(
            text(
                "UPDATE gmi.external_identities SET subject='auth0|independent-932' "
                "WHERE user_id=:owner"
            ),
            {"owner": other},
        )
    reset = (
        (datetime.now(UTC) - timedelta(minutes=10)).isoformat().replace("+00:00", "Z")
    )

    def handler(request):
        if request.method == "POST":
            return original_handler(request)
        subject = request.url.path.split("/")[-1]
        assert subject in {"auth0|independent-931", "auth0|independent-932"}
        return httpx.Response(
            200,
            json={
                "user_id": subject,
                "last_password_reset": reset,
                "identities": [
                    {
                        "connection": MANAGEMENT.connection,
                        "provider": "auth0",
                        "user_id": subject.split("|")[1],
                        "isSocial": False,
                    }
                ],
            },
        )

    class TaskManagementClient(ManagementPasswordClient):
        async def observe(self, *args, **kwargs):
            result = await super().observe(*args, **kwargs)
            delay = max(0, (result.received_at - database_clock()).total_seconds())
            assert delay <= 0.5
            if delay:
                await asyncio.sleep(delay + 0.02)
            return result

    client = TaskManagementClient(MANAGEMENT, transport=httpx.MockTransport(handler))
    gateway = PasswordRevalidationGateway(
        SecretStr(checker.url.render_as_string(hide_password=False)), MANAGEMENT, client
    )
    proofs = []
    for account, seed in zip(owners, (931, 932), strict=True):
        with admin.connect() as c:
            identity = c.scalar(
                text(
                    "SELECT external_identity_id FROM gmi.external_identities "
                    "WHERE user_id=:u"
                ),
                {"u": account},
            )
        request, signed = issue(
            runtime, account, identity, seed, V2, revalidate=gateway.ensure
        )
        proofs.append(
            BusinessSessionAuthorization(
                account,
                signed.session_id,
                request.session_token_hash,
                signed.absolute_expires_at,
                V2,
                signed.idle_expires_at,
            )
        )
    factory = partial(
        PostgresqlAuthenticatedPersistenceUnitOfWork, runtime.factories.authenticated
    )

    def uow(account):
        return factory(owner_user_id=account)

    trial = ResearchTrialAdmission(uow, document.trial_id, clock=database_clock)
    costs = ResearchCostAdmission(uow)
    with authorization_scope(proofs[0]):
        original = trial.window(owner, start=True)
    with authorization_scope(proofs[1]):
        rejected(lambda: trial.window(other), (JointStop,))

    def configure(action, account):
        with runtime.operator_engine.begin() as c:
            return c.scalar(
                text("SELECT gmi.configure_private_research(:a,:t,:u)"),
                {"a": action, "t": document.trial_id, "u": account},
            )

    assert configure("grant", owner)["outcome"] == "authorized"
    with authorization_scope(proofs[1]):
        rejected(lambda: trial.window(other), (JointStop,))
    assert configure("grant", other)["outcome"] == "authorized"
    # The old fixed deadline has elapsed; no historical deadline is refreshed.
    expired = database_clock() - timedelta(seconds=1)
    with admin.begin() as c:
        c.execute(
            text(
                "UPDATE gmi.research_trials SET starts_at=:start,ends_at=:end,"
                "retention_until=:retention WHERE trial_id=:trial"
            ),
            {
                "start": expired - timedelta(days=1),
                "end": expired,
                "retention": expired + timedelta(days=7),
                "trial": document.trial_id,
            },
        )
    policy = current_cost_policy(synthetic=True)
    for account, proof in zip(owners, proofs, strict=True):
        with authorization_scope(proof):
            receipt = trial.window(account)
            assert receipt.private_access and receipt.owner_user_id == account
            assert receipt.retention_until is None
            assert receipt.starts_at > original.starts_at
            operation = costs.reserve(account, policy.model)
            costs.dispatch(operation, "extraction")
            costs.settle(operation, "extraction", 123)
            costs.close(operation)
            discovery, permit = uuid4(), uuid4()
            assert trial.discovery(account, discovery, "begin") == {
                "outcome": "admitted"
            }
            assert (
                trial.discovery(
                    account,
                    discovery,
                    "permit",
                    permit=permit,
                    key="games",
                    maximum_bytes=524288,
                )["outcome"]
                == "permitted"
            )
            assert trial.discovery(
                account, discovery, "observe", permit=permit, maximum_bytes=10
            ) == {"outcome": "completed"}
            assert trial.discovery(account, discovery, "close", failed=False) == {
                "outcome": "completed"
            }
    with admin.connect() as c:
        balances = dict(
            c.execute(
                text("SELECT owner_user_id,spent_units FROM gmi.research_cost_owners")
            ).all()
        )
        assert balances[owner] == 2091 + 123 and balances[other] == 123
        assert (
            c.scalar(
                text(
                    "SELECT requests_occupied FROM gmi.research_trial_sources "
                    "WHERE trial_id=:t"
                ),
                {"t": document.trial_id},
            )
            == 2
        )
        assert (
            c.scalar(
                text("SELECT ends_at FROM gmi.research_trials WHERE trial_id=:t"),
                {"t": document.trial_id},
            )
            == expired
        )
    assert configure("revoke", other) == {"outcome": "revoked"}
    with authorization_scope(proofs[1]):
        rejected(lambda: trial.window(other), (JointStop,))
        rejected(lambda: costs.reserve(other, policy.model), (ResearchCostUnavailable,))
    with authorization_scope(proofs[0]):
        assert trial.window(owner).private_access
    assert configure("grant", other)["outcome"] == "authorized"
    with admin.begin() as c:
        c.execute(
            text("UPDATE gmi.users SET status='disabled' WHERE user_id=:u"),
            {"u": other},
        )
    assert configure("inspect", other)["authorized"] is False
    print(
        "Private membership: explicit A/B grants, no login-only admission, old cutoff, "
        "owner costs, shared quota and revocation PASS",
        flush=True,
    )
    return document, handler, gateway, database_clock
