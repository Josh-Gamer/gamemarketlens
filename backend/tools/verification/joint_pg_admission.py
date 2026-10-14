"""Observed concurrent and uncertain source occupations on task-owned PostgreSQL."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from threading import Barrier
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    authorization_scope,
)
from game_market_intel.authentication.research_session_policy import V1
from game_market_intel.research_reports.controlled_research import current_cost_policy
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
from tools.verification import postgresql_foundation as pg
from tools.verification.opencritic_pg_flow import configure, issue


@dataclass
class Case:
    runtime: Any
    owner: UUID
    proof: BusinessSessionAuthorization
    manifest: JointIdentityManifest
    grant: JointSourceGrant

    def factory(self, owner: UUID) -> PostgresqlAuthenticatedPersistenceUnitOfWork:
        return PostgresqlAuthenticatedPersistenceUnitOfWork(
            self.runtime.factories.authenticated,
            owner_user_id=owner,
        )

    def start(self) -> tuple[Any, JointRun]:
        costs = ResearchCostAdmission(self.factory)
        with authorization_scope(self.proof):
            operation = costs.reserve(
                self.owner,
                current_cost_policy(synthetic=True).model,
            )
            run = JointRun(
                self.owner,
                operation.operation_id,
                self.manifest.manifest_id,
                self.manifest.scope.sha256,
            )
            assert (
                JointSourceAdmission(self.factory).command(
                    run,
                    "admit",
                )["outcome"]
                == "admitted"
            )
        return operation, run

    def close(self, operation: Any, run: JointRun) -> None:
        with authorization_scope(self.proof):
            JointSourceAdmission(self.factory).command(run, "close")
        ResearchCostAdmission(self.factory).close(operation)


def make_case(
    admin: Any,
    runtime: Any,
    seed: int,
    requests: int,
    byte_limit: int,
    *,
    session_policy: str = V1,
) -> Case:
    now = datetime.now(UTC)
    owner, identity = pg._seed_sign_in_identity(
        admin,
        seed=seed,
        now=now - timedelta(hours=1),
    )
    configure(runtime, owner)
    request, issued = issue(
        runtime,
        owner,
        identity,
        seed,
        uuid4().bytes * 2,
        session_policy=session_policy,
    )
    proof = BusinessSessionAuthorization(
        owner,
        request.session_id,
        request.session_token_hash,
        issued.absolute_expires_at,
        issued.session_policy_version,
        issued.idle_expires_at,
    )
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
        account_reference="synthetic-account-" + uuid4().hex,
        window_reference=uuid4(),
        starts_at=now - timedelta(seconds=1),
        ends_at=now + timedelta(hours=1),
        scope_sha256=selected.sha256,
        request_limit=requests,
        byte_limit=byte_limit,
        permission_snapshot=JointPermissionSnapshot(
            entitlement="prepaid_allowance",
            plan="synthetic-plan",
            approval_reference="synthetic:joint-atomic",
            incremental_spend_ceiling=0,
            overage_exposure=False,
            use_versions={"opencritic": "synthetic:use-v1"},
        ),
    )
    with Session(runtime.operator_engine) as session:
        configure_joint_registry(
            session,
            JointRegistryConfiguration(
                owner_user_id=owner,
                manifest=manifest,
                grants=(grant,),
            ),
        )
        session.commit()
    return Case(runtime, owner, proof, manifest, grant)


def occupied(admin: Any, case: Case) -> tuple[int, int, int]:
    with admin.connect() as connection:
        row = connection.execute(
            text(
                "SELECT requests_occupied,bytes_occupied,"
                "(SELECT count(*) FROM gmi.joint_source_permits p "
                "WHERE p.grant_id=g.grant_id) FROM gmi.joint_source_grants g "
                "WHERE grant_id=:grant"
            ),
            {"grant": case.grant.grant_id},
        ).one()
    return int(row[0]), int(row[1]), int(row[2])


def verify(admin: Any, runtime: Any, gates: list[str]) -> None:
    def passed(name: str) -> None:
        gates.append(name)
        print(name + ": PASS", flush=True)

    case = make_case(admin, runtime, 101, 1, 262144)
    operations = [case.start(), case.start()]
    barrier = Barrier(2, timeout=5)

    def compete(run: JointRun) -> tuple[str, UUID | None]:
        with authorization_scope(case.proof):
            admission = JointSourceAdmission(case.factory)
            barrier.wait()
            try:
                permit, remaining = admission.permit(
                    run,
                    case.grant.grant_id,
                    "opencritic",
                    "detail",
                    262144,
                )
                assert remaining == 0
                return "permitted", permit
            except JointStop as error:
                return error.reason, None

    try:
        with ThreadPoolExecutor(max_workers=2) as workers:
            futures = [workers.submit(compete, run) for _, run in operations]
            results = [future.result(timeout=10) for future in futures]
        assert sum(kind == "permitted" for kind, _ in results) == 1
        assert {kind for kind, _ in results} <= {"permitted", "dispatch_unknown"}
        assert occupied(admin, case) == (1, 262144, 1)
        index = next(i for i, (kind, _) in enumerate(results) if kind == "permitted")
        run, permit = operations[index][1], results[index][1]
        with authorization_scope(case.proof):
            fresh = JointSourceAdmission(case.factory)
            fresh.command(run, "observe", permit=permit, maximum_bytes=9)
            for _, candidate in operations:
                try:
                    fresh.permit(
                        candidate,
                        case.grant.grant_id,
                        "opencritic",
                        "detail",
                        262144,
                    )
                except JointStop as error:
                    assert error.reason == "quota_exhausted"
                else:
                    raise AssertionError("Rebuilt worker obtained an extra permit.")
        assert occupied(admin, case) == (1, 262144, 1)
    finally:
        for operation, run in operations:
            case.close(operation, run)
    passed("two_observed_workers_one_grant_one_atomic_nonrefundable_last_permit")

    case = make_case(admin, runtime, 102, 2, 524287)
    operation, run = case.start()
    try:
        with authorization_scope(case.proof):
            admission = JointSourceAdmission(case.factory)
            permit, _ = admission.permit(
                run,
                case.grant.grant_id,
                "opencritic",
                "detail",
                262144,
            )
            admission.command(run, "finish", permit=permit)
            try:
                admission.permit(
                    run,
                    case.grant.grant_id,
                    "opencritic",
                    "score_desc",
                    262144,
                )
            except JointStop as error:
                assert error.reason == "quota_exhausted"
            else:
                raise AssertionError("One missing byte was silently borrowed.")
        assert occupied(admin, case) == (1, 262144, 1)
    finally:
        case.close(operation, run)
    passed("failed_request_keeps_occupation_and_one_byte_short_refuses_dispatch")

    case = make_case(admin, runtime, 103, 3, 786432)
    operation, run = case.start()

    class UncertainUnit(PostgresqlAuthenticatedPersistenceUnitOfWork):
        def commit(self) -> None:
            super().commit()
            raise RuntimeError("Synthetic acknowledgement lost after commit.")

    def uncertain(owner: UUID) -> PostgresqlAuthenticatedPersistenceUnitOfWork:
        return UncertainUnit(runtime.factories.authenticated, owner_user_id=owner)

    try:
        with authorization_scope(case.proof):
            try:
                JointSourceAdmission(uncertain).permit(
                    run,
                    case.grant.grant_id,
                    "opencritic",
                    "detail",
                    262144,
                )
            except JointStop as error:
                assert error.reason == "dispatch_unknown"
            else:
                raise AssertionError("Uncertain occupation returned a dispatch permit.")
        assert occupied(admin, case) == (1, 262144, 1)
    finally:
        case.close(operation, run)
    next_operation, next_run = case.start()
    try:
        with authorization_scope(case.proof):
            try:
                JointSourceAdmission(case.factory).permit(
                    next_run,
                    case.grant.grant_id,
                    "opencritic",
                    "detail",
                    262144,
                )
            except JointStop as error:
                assert error.reason == "dispatch_unknown"
            else:
                raise AssertionError(
                    "An unfinished occupation was refunded on restart."
                )
        assert occupied(admin, case) == (1, 262144, 1)
    finally:
        case.close(next_operation, next_run)
    passed("commit_acknowledgement_unknown_returns_no_permit_and_survives_new_run")

    case = make_case(admin, runtime, 104, 3, 786432)
    operation, run = case.start()
    try:
        with authorization_scope(case.proof):
            admission = JointSourceAdmission(case.factory)
            permit, _ = admission.permit(
                run,
                case.grant.grant_id,
                "opencritic",
                "detail",
                262144,
            )
            admission.command(run, "observe", permit=permit, maximum_bytes=10)
            try:
                admission.permit(
                    run,
                    case.grant.grant_id,
                    "opencritic",
                    "detail",
                    262144,
                )
            except JointStop as error:
                assert error.reason == "internal_contract"
            else:
                raise AssertionError("The same request key was issued twice.")
        assert occupied(admin, case) == (1, 262144, 1)
    finally:
        case.close(operation, run)
    passed("duplicate_request_key_rolls_back_without_second_permit_or_occupation")
