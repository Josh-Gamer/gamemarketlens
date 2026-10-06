"""Cancellation, revocation, concurrent admission and reviewed recovery over PG."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.services.owned_strategy import (
    OwnedStrategyService,
    StrategyExecutionFailed,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from tools.verification.strategy_cases import prepare
from tools.verification.strategy_fixtures import request_for
from tools.verification.strategy_wire import Wire


def verify(resources, output):
    admin, runtime, *_ = resources
    proofs, retained, plan, _ = prepare(resources)
    proof, owner = proofs[0], proofs[0].owner
    request = request_for(retained, datetime.now(UTC))
    report = request.selections[0].report_id

    def factory(target):
        return PostgresqlAuthenticatedPersistenceUnitOfWork(
            runtime.factories.authenticated, owner_user_id=target
        )

    service = OwnedStrategyService(factory)

    def counters():
        with admin.connect() as c:
            return tuple(
                c.execute(
                    text(
                        "SELECT spent_units,held_units,active_count "
                        "FROM gmi.research_cost_control WHERE singleton=1"
                    )
                ).one()
            )

    def admission(enabled):
        with runtime.operator_engine.begin() as c:
            assert c.scalar(
                text("SELECT gmi.configure_strategy(:o,CAST(:p AS jsonb),:e)"),
                dict(o=owner, p=plan.model_dump_json(), e=enabled),
            )

    # A committed reservation with no dispatch simulates a stopped worker.
    run = uuid4()
    with authorization_scope(proof):
        with factory(owner) as uow:
            reserved = uow.strategy.command(
                report,
                run,
                "reserve",
                binding=fingerprint([str(owner), request.model_dump(mode="json")]),
                plan=plan,
                request=request,
            )
            uow.commit()
        assert reserved is not None
        assert counters() == (0, plan.cost.reserve("extraction") * 2, 1)
        wire = Wire(admin)
        try:
            service.execute(owner, report, request, client=wire, prior=run)
        except DBAPIError as error:
            assert error.orig.sqlstate == "P0001"
        else:
            raise AssertionError("Concurrent admission bypassed the held owner slot.")
        assert not wire.requests
    admission(False)
    with runtime.operator_engine.begin() as c:
        recovered = c.scalar(
            text("SELECT gmi.recover_strategy(:r,:u)"),
            dict(r=run, u=reserved.updated_at),
        )
    with runtime.operator_engine.begin() as c:
        assert (
            c.scalar(
                text("SELECT gmi.recover_strategy(:r,:u)"),
                dict(r=run, u=reserved.updated_at),
            )
            == recovered
        )
    try:
        with runtime.operator_engine.begin() as c:
            c.scalar(
                text("SELECT gmi.recover_strategy(:r,:u)"),
                dict(r=run, u=reserved.updated_at + timedelta(microseconds=1)),
            )
    except DBAPIError as error:
        assert error.orig.sqlstate == "P0001"
    else:
        raise AssertionError("Stale operator review was accepted.")
    assert counters() == (0, 0, 0)
    admission(True)
    with authorization_scope(proof):
        saved = service.execute(owner, report, request, client=wire, prior=run)
        assert saved.saved is not None and counters() == (880, 0, 0)
        prior = saved.latest_attempt.run_id
        for mode in ("cancel", "admission", "session"):
            interrupted = False
            current = Wire(admin)

            def observed(_metadata):
                nonlocal interrupted
                interrupted = True
                if mode == "admission":
                    admission(False)
                elif mode == "session":
                    with admin.begin() as c:
                        c.execute(
                            text(
                                "UPDATE gmi.application_sessions SET "
                                "revoked_at=clock_timestamp(),"
                                "revocation_reason='logout' "
                                "WHERE session_id=:s"
                            ),
                            dict(s=proof.session),
                        )

            try:
                service.execute(
                    owner,
                    report,
                    request,
                    client=current,
                    prior=prior,
                    cancelled=lambda: mode == "cancel" and interrupted,
                    on_response=observed,
                )
            except StrategyExecutionFailed as error:
                stopped = error.receipt
            else:
                raise AssertionError("Revoked or cancelled work was published.")
            assert interrupted and len(current.requests) == 1
            assert stopped is not None and stopped.state == "failed"
            assert stopped.synthesis_spent == 440 and stopped.review_spent is None
            assert stopped.slot_released
            prior = stopped.run_id
            if mode == "admission":
                admission(True)
            if mode != "session":
                assert service.read(owner, report).saved == saved.saved
        assert counters() == (2200, 0, 0)
    with admin.connect() as c:
        assert c.scalar(text("SELECT count(*) FROM gmi.strategy_artifacts")) == 1
        assert c.scalar(text("SELECT count(*) FROM gmi.strategy_recoveries")) == 1
    (output / "safety.json").write_text(
        '{"concurrent_admission":true,"cancel":true,"plan_revocation":true,'
        '"session_revocation":true,"known_recovery":true,"spent_units":2200,'
        '"held_units":0,"real_provider_calls":0}',
        encoding="utf-8",
    )
    print(
        "Strategic cancellation, revocation, concurrency and recovery PASS", flush=True
    )
