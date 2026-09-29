"""Real source, model and publication transaction owners under stale safety."""

from __future__ import annotations

from datetime import timedelta
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    authorization_scope,
)
from game_market_intel.research_reports.controlled_research import current_cost_policy
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.joint_contract import (
    JointIdentityManifest,
    JointStop,
)
from game_market_intel.storage.postgresql.joint_registry import (
    JointPermissionSnapshot,
    JointRegistryConfiguration,
    JointSourceGrant,
    configure_joint_registry,
)
from game_market_intel.storage.postgresql.joint_sources import (
    JointRun,
    JointSourceAdmission,
)
from game_market_intel.storage.postgresql.research_cost import ResearchCostAdmission
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from tests.unit.test_joint_game_evidence import scope
from tools.verification.opencritic_pg_flow import configure
from tools.verification.password_session_scenarios import rejected


def verify(
    admin,
    runtime,
    gateway,
    owner,
    issue_new,
    expire,
    mode,
    calls,
    passed,
    *,
    source_errors=(JointStop,),
    unbound_errors=None,
    account_reference="synthetic-independent-account",
):
    request, session = issue_new()
    proof = BusinessSessionAuthorization(
        owner,
        session.session_id,
        request.session_token_hash,
        session.absolute_expires_at,
        session.session_policy_version,
        session.idle_expires_at,
    )
    configure(runtime, None)
    configure(runtime, owner)
    # PostgreSQL owns manifest admission time; avoid a host/DB clock race.
    with admin.connect() as connection:
        now = connection.execute(text("SELECT clock_timestamp()")).scalar_one()
    selected = scope(("opencritic",), at=now)
    manifest = JointIdentityManifest(
        manifest_id=uuid4(),
        scope=selected,
        verified_at=now,
        expires_at=now + timedelta(hours=1),
    )
    grant = JointSourceGrant(
        grant_id=uuid4(),
        owner_user_id=owner,
        provider="opencritic",
        account_reference=account_reference,
        window_reference=uuid4(),
        starts_at=now - timedelta(seconds=1),
        ends_at=now + timedelta(hours=1),
        scope_sha256=selected.sha256,
        request_limit=3,
        byte_limit=786432,
        permission_snapshot=JointPermissionSnapshot(
            entitlement="prepaid_allowance",
            plan="synthetic-plan",
            approval_reference="synthetic:independent-revalidation",
            incremental_spend_ceiling=0,
            overage_exposure=False,
            use_versions={"opencritic": "synthetic:use-v1"},
        ),
    )
    with Session(runtime.operator_engine) as database:
        configure_joint_registry(
            database,
            JointRegistryConfiguration(
                owner_user_id=owner, manifest=manifest, grants=(grant,)
            ),
        )
        database.commit()

    def factory(bound_owner):
        return PostgresqlAuthenticatedPersistenceUnitOfWork(
            runtime.factories.authenticated,
            owner_user_id=bound_owner,
            revalidate=gateway.ensure,
        )

    costs = ResearchCostAdmission(factory)
    sources = JointSourceAdmission(factory)
    with authorization_scope(proof):
        costs.authorize_source(owner)
        operation = costs.reserve(owner, current_cost_policy(synthetic=True).model)
        run = JointRun(
            owner, operation.operation_id, manifest.manifest_id, selected.sha256
        )
        assert sources.command(run, "admit")["outcome"] == "admitted"
        permit, remaining = sources.permit(
            run, grant.grant_id, "opencritic", "detail", 262144
        )
        assert remaining == 2
        costs.dispatch(operation, "extraction")
        expire()
        mode["status"] = 429
        before = len(calls)
        rejected(lambda: costs.authorize_source(owner), (ResearchCostUnavailable,))
        assert len(calls) == before + 1
        for action in ("renew", "model", "publish"):
            rejected(lambda: sources.command(run, action), source_errors)
        rejected(
            lambda: sources.permit(
                run, grant.grant_id, "opencritic", "reviews:0", 262144
            ),
            source_errors,
        )
        rejected(
            lambda: costs.dispatch(operation, "synthesis"),
            (ResearchCostUnavailable,),
        )
        assert len(calls) == before + 1
        passed("expired_429_blocks_source_model_and_publication_without_retry")

        # An old resource graph without the callback still meets the SQL gate.
        with PostgresqlAuthenticatedPersistenceUnitOfWork(
            runtime.factories.authenticated, owner_user_id=owner
        ) as unit:
            from sqlalchemy.exc import SQLAlchemyError

            rejected(
                unit.research_cost.authorize_source,
                unbound_errors or (SQLAlchemyError,),
            )
        passed("old_resource_graph_cannot_bypass_persisted_freshness_gate")

        # Settling a real prior dispatch does not need an observation or supplier.
        sources.command(run, "observe", permit=permit, maximum_bytes=23)
        costs.settle(operation, "extraction", 440)
        sources.command(run, "close")
        costs.close(operation)
        assert len(calls) == before + 1
    with admin.connect() as connection:
        row = connection.execute(
            text(
                "SELECT extraction_state,synthesis_state,extraction_spent,closed "
                "FROM gmi.research_cost_operations WHERE operation_id=:op"
            ),
            {"op": operation.operation_id},
        ).one()
        assert tuple(row) == ("settled", "released", 440, True)
        assert (
            connection.scalar(
                text("SELECT closed FROM gmi.joint_runs WHERE run_id=:r"),
                {"r": run.run_id},
            )
            is True
        )
        assert (
            connection.scalar(
                text(
                    "SELECT requests_occupied FROM gmi.joint_source_grants "
                    "WHERE grant_id=:g"
                ),
                {"g": grant.grant_id},
            )
            == 1
        )
    passed("provider_outage_preserves_observation_actual_cost_settle_and_joint_close")
    mode["status"] = 200
    expire()
