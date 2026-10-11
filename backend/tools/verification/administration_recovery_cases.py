"""Native request/CAS/lock proof on a fresh isolated database, without provider IO."""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from time import monotonic, sleep
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.administration_recovery import (
    ManualRecoveryRequest,
    ManualRecoveryTarget,
)
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.storage.persistence_errors import PersistenceConflictError
from game_market_intel.storage.postgresql import (
    administration_admission_upgrade,
    administration_allowance_upgrade,
    administration_identity_upgrade,
    administration_incident_upgrade,
    administration_recovery_schema,
    administration_recovery_upgrade,
    public_product_risk_upgrade,
)
from game_market_intel.storage.postgresql.administration import (
    AdministrationAccessDenied,
    PostgresqlAdministration,
)
from game_market_intel.storage.postgresql.session_idle60_catalog import (
    admit_session_idle60_catalog,
)
from tools.verification import administration_identity_cases as identity
from tools.verification import administration_principal_cases as principals
from tools.verification import administration_recovery_boundaries as boundaries
from tools.verification import administration_recovery_execution_cases as execution
from tools.verification import administration_recovery_http_cases as recovery_http
from tools.verification import postgresql_foundation as pg
from tools.verification.administration_incident_cases import (
    incident,
    isolate,
    seed_product,
)
from tools.verification.administration_operation_state_cases import seed_records
from tools.verification.daily_product_pg import verify as bootstrap
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.publication_fixtures import canonical

REQUEST = text(
    "SELECT gmi.request_administration_recovery"
    "(:owner,:request,:incident,:kind,:operation,:stage,:snapshot,:reason)"
)


def install(c):
    administration_identity_upgrade.install(c)
    public_product_risk_upgrade.install(c)
    administration_allowance_upgrade.install(c)
    administration_incident_upgrade.install(c)
    administration_admission_upgrade.install(c)
    administration_recovery_upgrade.install(c)


def parameters(actor, target, request):
    return dict(
        owner=actor.owner,
        request=request.request_id,
        incident=target.incident_id,
        kind=target.operation_kind,
        operation=target.operation_id,
        stage=target.stage,
        snapshot=request.snapshot_sha256,
        reason=request.reason,
    )


def denied(call, error=PersistenceConflictError):
    try:
        call()
    except error:
        return
    raise AssertionError("Prohibited manual recovery request succeeded.")


def lock_order(admin, engine, actor, values):
    started, worker_pid = Event(), []

    def submit():
        with engine.connect() as c:
            c.execute(text("SET LOCAL statement_timeout='10s'"))
            c.execute(text("SET LOCAL lock_timeout='8s'"))
            worker_pid.append(c.scalar(text("SELECT pg_backend_pid()")))
            started.set()
            return identity.invoke(c, actor, REQUEST, values)

    with ThreadPoolExecutor(max_workers=1) as pool, admin.connect() as held:
        transaction = held.begin()
        held.execute(text("SELECT singleton FROM gmi.research_cost_control FOR UPDATE"))
        holder = held.scalar(text("SELECT pg_backend_pid()"))
        pending = pool.submit(submit)
        assert started.wait(3), "Manual request worker not started."
        with admin.connect() as observer:
            until = monotonic() + 3
            while not observer.scalar(
                text("SELECT :holder=ANY(pg_blocking_pids(:worker))"),
                dict(holder=holder, worker=worker_pid[0]),
            ):
                assert monotonic() < until, "Expected global lock wait not observed."
                sleep(0.01)
            # The waiter must not hold an administrator/target lock first.
            observer.execute(
                text("SELECT user_id FROM gmi.users ORDER BY user_id FOR UPDATE NOWAIT")
            )
            observer.rollback()
        assert not pending.done()
        transaction.commit()
        result = pending.result(timeout=10)
        # invoke's Session does not own this outer Connection transaction.
        assert result["request_id"] == str(values["request"])
    return result


def seed_target(admin, ordinary, *, reuse_saved=False):
    product, research, translation = (uuid4() for _ in range(3))
    with admin.begin() as c:
        seed_product(c, ordinary.owner, product)
        isolate(c, ordinary.owner, "research", research, product)
        isolate(c, ordinary.owner, "translation", translation, product)
    original = JointReportExport.model_validate_json(canonical("bilingual-no-image"))
    seed_records(
        admin,
        ordinary.owner,
        product,
        ordinary.session,
        original,
        reuse_saved=reuse_saved,
    )
    execution.seed(admin, ordinary.owner, translation)
    item, _ = incident(admin, ordinary.owner, "product", product)
    target = ManualRecoveryTarget(
        incident_id=item,
        operation_kind="translation",
        operation_id=translation,
        stage="translation",
    )
    with admin.begin() as c:
        c.execute(
            text(
                "INSERT INTO gmi.model_recovery_jobs(kind,operation_id,stage,"
                "owner_user_id,held_units,isolated_at,deadline,next_at,state,attempts,"
                "provisioned_at,provisioned_units) VALUES('translation',:op,"
                "'translation',:o,300,current_timestamp-interval '2 days',"
                "current_timestamp-interval '1 day',current_timestamp-interval '1 day',"
                "'provisioned',4,clock_timestamp(),300)"
            ),
            dict(op=translation, o=ordinary.owner),
        )
    return target


def exercise(resources, actors, ordinary):
    admin, runtime, *_ = resources
    actor, other = actors
    store = PostgresqlAdministration(runtime.factories.operator)
    target = seed_target(admin, ordinary)
    translation = target.operation_id
    with authorization_scope(ordinary):
        denied(lambda: store.read_recovery(target), AdministrationAccessDenied)
    with authorization_scope(actor):
        disabled = store.read_recovery(target)
        assert disabled.refusal == "disabled"
        request = ManualRecoveryRequest(
            request_id=uuid4(),
            target=target,
            snapshot_sha256=disabled.snapshot_sha256,
            reason="support_review",
        )
        denied(lambda: store.request_recovery(request))
    with admin.begin() as c:
        c.execute(text("UPDATE gmi.administration_recovery_control SET enabled=true"))
    with authorization_scope(actor):
        state = store.read_recovery(target)
        assert state.refusal is None
        assert "resp_" not in state.model_dump_json()
        assert "DO_NOT_PROJECT" not in state.model_dump_json()
        stale = request.model_copy(update={"snapshot_sha256": state.snapshot_sha256})
    # A provider binding change invalidates an otherwise identical browser preview.
    with admin.begin() as c:
        c.execute(
            text(
                "UPDATE gmi.model_executions SET response_id=:r WHERE operation_id=:op"
            ),
            dict(op=translation, r="resp_new_synthetic_binding"),
        )
    with authorization_scope(actor):
        denied(lambda: store.request_recovery(stale))
        state = store.read_recovery(target)
        current = ManualRecoveryRequest(
            request_id=uuid4(),
            target=target,
            snapshot_sha256=state.snapshot_sha256,
            reason="support_review",
        )
    values = parameters(actor, target, current)
    before = snapshot_data(admin)
    # The first invocation rolls back with its outer connection. Prove no receipt.
    lock_order(admin, runtime.operator_engine, actor, values)
    assert snapshot_data(admin) == before

    def submit():
        with authorization_scope(actor):
            return store.request_recovery(current)

    with ThreadPoolExecutor(max_workers=2) as pool:
        created = list(pool.map(lambda _: submit(), range(2)))
    receipt = created[0]
    assert created == [receipt, receipt]
    with authorization_scope(actor):
        assert receipt.held_units == 300 and receipt.attempt == 1
        assert store.request_recovery(current) == receipt
        denied(
            lambda: store.request_recovery(
                current.model_copy(update={"reason": "provider_recovered"})
            )
        )
        assert store.read_recovery(target).refusal == "already_requested"
        denied(
            lambda: store.request_recovery(
                current.model_copy(update={"request_id": uuid4()})
            )
        )
    with authorization_scope(other):
        denied(lambda: store.request_recovery(current))
    after = snapshot_data(admin)
    mutable = {"administration_recovery_requests", "administration_recovery_checks"}
    assert {k: v for k, v in before.items() if k not in mutable} == {
        k: v for k, v in after.items() if k not in mutable
    }
    assert len(after["administration_recovery_requests"]) == 1
    assert len(after["administration_recovery_checks"]) == 1

    # Same id through separate transactions remains one immutable authority.
    def replay():
        with authorization_scope(actor):
            return store.request_recovery(current)

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: replay(), range(2)))
    assert results == [receipt, receipt]
    assert snapshot_data(admin) == after
    identity.changed_state_refuses(
        admin,
        actor,
        REQUEST,
        values,
        [
            (
                "expired sensitive reauthentication",
                "UPDATE gmi.administration_assurances SET authenticated_at="
                "clock_timestamp()-interval '5 minutes' WHERE session_id=:s",
                dict(s=actor.session),
            ),
            (
                "revoked grant",
                "UPDATE gmi.administration_grants SET capabilities=ARRAY['observe'] "
                "WHERE user_id=:o",
                dict(o=actor.owner),
            ),
        ],
    )
    # Direct runtime table access is still denied, even for a valid administrator.
    denials = 0
    for engine in (runtime.authenticated_engine, runtime.operator_engine):
        for table in administration_recovery_schema.TABLES:
            with engine.connect() as c:
                try:
                    c.execute(text(f"SELECT * FROM gmi.{table}"))
                except DBAPIError as error:
                    assert error.orig.sqlstate == "42501"
                    denials += 1
                else:
                    raise AssertionError("Manual recovery table access was exposed.")
    return dict(
        manual_review_disabled_default=True,
        manual_review_private_binding_cas=True,
        manual_review_capability_and_fresh_assurance=True,
        manual_review_exact_replay_and_conflicting_replay=True,
        manual_review_observed_global_before_owner_lock=True,
        manual_review_transaction_rollback=True,
        manual_review_fee_slot_and_source_unchanged=True,
        manual_review_direct_table_denials=denials,
        manual_review_native_refusal_boundaries=boundaries.verify(admin, actor, values),
        **execution.verify(admin, actor, other, ordinary, store, receipt),
    )


def verify(resources, output):
    proofs, _ = bootstrap(resources, output / "predecessor", catalog_only=True)
    admin, _, url, roles, *_ = resources
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", "r5si0056")
            admit_session_idle60_catalog(c)
        before = snapshot_data(admin)
        with migration.connect() as c:
            transaction = c.begin()
            install(c)
            transaction.rollback()
            admit_session_idle60_catalog(c)
        assert snapshot_data(admin) == before
        with migration.begin() as c:
            install(c)
        actors = identity.verify(resources, proofs)
        execution_result = exercise(resources, actors, proofs[2])
        with principals.web_resources(resources, migration) as (web, principal_result):
            target = seed_target(admin, proofs[2], reuse_saved=True)
            http_result = recovery_http.verify(web, actors, proofs[2], target)
        result = dict(
            **execution_result,
            **principal_result,
            **http_result,
            scope="manual HTTP and web principal; final catalog/pool/UI pending",
            migration_rollback=True,
            live_provider_calls=0,
            production_sql=0,
        )
        (output / "administration-recovery-result.json").write_text(
            json.dumps(result, indent=2) + "\n", encoding="utf-8"
        )
        print(json.dumps(result), flush=True)
    finally:
        migration.dispose()
