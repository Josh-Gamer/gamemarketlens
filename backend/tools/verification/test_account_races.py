"""Restricted synthetic policy/publication races with observed database lock waits."""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from threading import Event
from unittest.mock import patch

from sqlalchemy import text

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    authorization_scope,
)
from game_market_intel.authentication.research_session_policy import V2
from game_market_intel.research_reports.report_history_validation import (
    prepare_automatic_report_publication,
)
from game_market_intel.services.owned_report_history import (
    OwnedAutomaticReportHistoryService,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from game_market_intel.storage.report_history_records import (
    AutomaticReportCapacityFullError,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.issuer_cutover_pg import NEW, gateway_for
from tools.verification.password_revalidation_cases import issue

OPERATION = "research_report_igdb_game_profile_run"
CONFIGURE = text(
    "SELECT gmi.configure_test_account(:action,:slot,:owner,:identity,:issuer,:subject)"
)


def request(index):
    return pg._report_request(OPERATION, f"report-f030{index:08x}")


def service(runtime, started=None, backend=None):
    class ObservedUnit(PostgresqlAuthenticatedPersistenceUnitOfWork):
        def __enter__(self):
            entered = super().__enter__()
            assert self._session is not None
            pg._set_bounded_concurrency_timeouts(self._session)
            if started is not None:
                backend.append(self._session.scalar(text("SELECT pg_backend_pid()")))
                started.set()
            return entered

    return OwnedAutomaticReportHistoryService(
        lambda owner: ObservedUnit(
            runtime.factories.authenticated, owner_user_id=owner
        ),
        clock=lambda: datetime.now(UTC),
    )


def publish(proof, target, index):
    with authorization_scope(proof):
        try:
            return target.publish(proof.owner, request(index)).outcome
        except AutomaticReportCapacityFullError:
            return "capacity_full"


def wait_for_lock(admin, started, backend, future, first_pid):
    assert started.wait(timeout=10) and len(backend) == 1
    assert backend[0] != first_pid
    pg._wait_for_backend_lock_wait(admin, backend[0])
    assert not future.done()


def stage(unit, index):
    return unit.automatic_reports.stage_publication(
        prepare_automatic_report_publication(request(index)), datetime.now(UTC)
    )


def verify_ordinary(resources):
    """A never-enrolled owner has four reports; only one competing fifth wins."""
    admin, runtime, _, _, _, _, owners = resources
    owner = owners[1]
    gateway = gateway_for(resources, NEW, absent_first=False)
    try:
        with admin.connect() as connection:
            identity = connection.scalar(
                text(
                    "SELECT external_identity_id FROM gmi.external_identities "
                    "WHERE user_id=:owner"
                ),
                {"owner": owner},
            )
        with patch("tools.verification.password_revalidation_cases.ISSUER", NEW):
            attempted, signed = issue(
                runtime, owner, identity, 932, V2, revalidate=gateway.ensure
            )
        proof = BusinessSessionAuthorization(
            owner,
            signed.session_id,
            attempted.session_token_hash,
            signed.absolute_expires_at,
            V2,
            signed.idle_expires_at,
        )
        target = service(runtime)
        with authorization_scope(proof):
            capacity = target.capacity(owner)
            assert capacity.active_count == 1 and capacity.limit == 5
            assert not capacity.policy.enrolled_test_account
            original = target.page(owner).reports[0]
            before = target.read(owner, original.report_id)
            for index in range(3):
                assert publish(proof, target, index) == "created"
            started, backend = Event(), []
            waiting = service(runtime, started, backend)
            with ThreadPoolExecutor(max_workers=1) as executor:
                with PostgresqlAuthenticatedPersistenceUnitOfWork(
                    runtime.factories.authenticated, owner_user_id=owner
                ) as unit:
                    assert unit._session is not None
                    pg._set_bounded_concurrency_timeouts(unit._session)
                    first_pid = unit._session.scalar(text("SELECT pg_backend_pid()"))
                    assert stage(unit, 3).outcome == "created"
                    future = executor.submit(publish, proof, waiting, 4)
                    wait_for_lock(admin, started, backend, future, first_pid)
                    unit.commit()
                assert future.result(timeout=15) == "capacity_full"
            assert target.capacity(owner).active_count == 5
            assert target.read(owner, original.report_id) == before
            for index in range(4):
                assert (
                    target.delete(owner, request(index).run_metadata.report_id).outcome
                    == "deleted"
                )
            assert target.capacity(owner).active_count == 1
            assert target.read(owner, original.report_id) == before
        print(
            "Never-enrolled ordinary owner: observed last-slot lock wait, "
            "one fifth report, sixth denied and original preserved.",
            flush=True,
        )
    finally:
        gateway.close()


def verify_policy_races(resources, proofs):
    admin, runtime, _, _, _, _, _ = resources
    target = service(runtime)

    def parameters(proof, action, slot):
        with admin.connect() as connection:
            binding = dict(
                connection.execute(
                    text(
                        "SELECT external_identity_id AS identity,issuer,subject "
                        "FROM gmi.external_identities WHERE user_id=:owner"
                    ),
                    {"owner": proof.owner},
                )
                .mappings()
                .one()
            )
        return dict(binding, owner=proof.owner, action=action, slot=slot)

    # An in-flight revoke wins before the waiting save takes its owner lock.
    # Conversely an in-flight grant allows the waiting sixth report.
    for proof, action, slot, index, expected in (
        (proofs[0], "revoke", 1, 10, "capacity_full"),
        (proofs[1], "grant", 2, 11, "created"),
    ):
        started, backend = Event(), []
        waiting = service(runtime, started, backend)
        args = parameters(proof, action, slot)
        with ThreadPoolExecutor(max_workers=1) as executor:
            with runtime.operator_engine.begin() as connection:
                connection.execute(text("SET LOCAL lock_timeout = '5s'"))
                first_pid = connection.scalar(text("SELECT pg_backend_pid()"))
                connection.scalar(CONFIGURE, args)
                future = executor.submit(publish, proof, waiting, index)
                wait_for_lock(admin, started, backend, future, first_pid)
            assert future.result(timeout=15) == expected

    # The reverse order commits one authorized report, then revokes future saves.
    proof = proofs[1]
    args = parameters(proof, "revoke", 2)
    started, backend = Event(), []

    def revoke():
        with runtime.operator_engine.begin() as connection:
            connection.execute(text("SET LOCAL lock_timeout = '5s'"))
            connection.execute(text("SET LOCAL statement_timeout = '10s'"))
            backend.append(connection.scalar(text("SELECT pg_backend_pid()")))
            started.set()
            return connection.scalar(CONFIGURE, args)

    with ThreadPoolExecutor(max_workers=1) as executor:
        with (
            authorization_scope(proof),
            PostgresqlAuthenticatedPersistenceUnitOfWork(
                runtime.factories.authenticated, owner_user_id=proof.owner
            ) as unit,
        ):
            assert unit._session is not None
            pg._set_bounded_concurrency_timeouts(unit._session)
            first_pid = unit._session.scalar(text("SELECT pg_backend_pid()"))
            assert stage(unit, 12).outcome == "created"
            future = executor.submit(revoke)
            wait_for_lock(admin, started, backend, future, first_pid)
            unit.commit()
        assert future.result(timeout=15)["enabled"] is False
    with authorization_scope(proof):
        capacity = target.capacity(proof.owner)
        assert capacity.active_count == 7 and capacity.limit == 5
        assert target.read(proof.owner, request(12).run_metadata.report_id)
        assert publish(proof, target, 13) == "capacity_full"
    print(
        "Observed grant-before-save, revoke-before-save and save-before-revoke "
        "lock waits passed; committed reports remain readable.",
        flush=True,
    )
