"""C queue proof through retained input and the real restricted operations."""

import json
from uuid import uuid4

from sqlalchemy import text

from tools.verification.c_phase_handoff_cases import ACCOUNTING, denied
from tools.verification.product_job_execution_cases import LEASE

FENCED = text("SELECT gmi.daily_product_operations_fenced(:owner,:request)")
INPUT = text("SELECT gmi.require_news_model_input(:owner,:request,:seconds)")
BIND = text(
    "SELECT gmi.daily_product_operation(:owner,:request,:hash,'news',:operation,:bind)"
)
QUEUE = text("SELECT gmi.model_queue_command(:owner,'news',:operation,:action)")
TICKET = text(
    "SELECT state FROM gmi.model_queue WHERE kind='news' AND operation_id=:operation"
)
LINKS = text(
    "SELECT count(*) FROM gmi.daily_product_operations "
    "WHERE owner_user_id=:owner AND attempt_id=:request AND kind='news'"
)


def prepare_controls(c):
    """Configure the existing synthetic queue before admitting any product job."""
    c.exec_driver_sql("SET LOCAL ROLE gmi_operator_runtime")
    assert c.scalar(text("SELECT enabled FROM gmi.research_cost_control")) is False
    digest = c.scalar(
        text(
            "SELECT encode(sha256(convert_to(coalesce("
            "(SELECT to_jsonb(t)::text FROM gmi.model_risk_control t "
            "WHERE singleton=1),'null'),'UTF8')),'hex')"
        )
    )
    assert c.scalar(
        text("SELECT gmi.configure_model_risk(:digest,true,2,3,1000000)"),
        dict(digest=digest),
    )
    # Isolated recovery-control fixture only. The migration session is not an
    # operator login, so it cannot prove the separate configure interface.
    c.exec_driver_sql("RESET ROLE")
    assert (
        c.execute(
            text("UPDATE gmi.model_recovery_control SET enabled=true WHERE singleton=1")
        ).rowcount
        == 1
    )
    c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")


def verify(c, p, prepared):
    args = p | dict(
        operation=uuid4(),
        hash=prepared.journal.request_sha256,
        bind=True,
        seconds=630,
        action="enter",
    )
    accounting = c.execute(ACCOUNTING, p).one()
    assert c.scalar(FENCED, args) is True
    expected = json.dumps(
        [r.model_dump(mode="json") for r in prepared.records],
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode()
    assert bytes(c.scalar(INPUT, args)) == expected
    assert bytes(c.scalar(INPUT, args | dict(seconds=300))) == expected
    from tools.verification.c_news_time_cases import verify as verify_time

    clock_checks = verify_time(c, p, prepared, expected)
    denied(c, INPUT, args | dict(seconds=0), "phase unavailable")
    denied(c, INPUT, args | dict(owner=uuid4()), "execution context")
    denied(c, QUEUE, args, "bound product operation")
    denied(c, BIND, args | dict(hash="0" * 64), "request unavailable")
    assert c.scalar(LINKS, args) == 0
    for worker, fence in ((uuid4(), p["fence"]), (p["worker"], p["fence"] + 1)):
        with c.begin_nested() as stale:
            c.execute(text(LEASE), dict(worker=str(worker), fence=str(fence)))
            denied(c, BIND, args, "execution lease")
            stale.rollback()
    with c.begin_nested() as revoked:
        c.execute(text("UPDATE gmi.uniform_research_control SET enabled=false"))
        denied(c, BIND, args, "policy unavailable")
        revoked.rollback()
    # Stored input may not be replaced by application-prepared text. A missing
    # projection blocks admission and is not converted into source absence.
    with c.begin_nested() as missing:
        # Isolated fault injection only; no grant is added to runtime roles.
        c.exec_driver_sql("RESET ROLE")
        c.execute(
            text("DELETE FROM gmi.news_collection_projections WHERE run_id=:run"),
            dict(run=prepared.journal.run_id),
        )
        c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
        denied(c, BIND, args, "projection inventory differs")
        missing.rollback()
    from tools.verification.c_news_reservation_cases import verify as reserve_models

    reservation_checks = reserve_models(c, args, prepared)
    with c.begin_nested() as bound:
        c.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
        assert c.scalar(BIND, args) is True
        assert c.scalar(BIND, args | dict(bind=False)) is True
        denied(c, BIND, args, "already bound")
        denied(c, BIND, args | dict(operation=uuid4()), "already bound")
        with c.begin_nested() as disabled:
            c.exec_driver_sql("RESET ROLE")
            c.execute(text("UPDATE gmi.research_cost_control SET enabled=false"))
            c.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
            assert c.scalar(QUEUE, args) == "disabled"
            disabled.rollback()
        outcome = c.scalar(QUEUE, args)
        assert outcome == "ready", outcome
        assert c.scalar(QUEUE, args | dict(action="claim")) == "ready"
        assert c.scalar(QUEUE, args) == "queue_duplicate"
        c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
        assert c.scalar(TICKET, args) == "ready"
        assert c.scalar(FENCED, args) is False
        assert c.scalar(LINKS, args) == 1
        assert c.execute(ACCOUNTING, p).one() == accounting
        from tools.verification.c_news_model_cost_cases import verify as verify_cost

        cost_checks = verify_cost(c, args, prepared)
        assert (
            c.scalar(
                text(
                    "SELECT count(*) FROM gmi.model_executions "
                    "WHERE kind='news' AND operation_id=:operation"
                ),
                args,
            )
            == 0
        )
        with c.begin_nested() as revoked:
            c.execute(text("UPDATE gmi.uniform_research_control SET enabled=false"))
            c.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
            denied(c, QUEUE, args | dict(action="claim"), "policy unavailable")
            revoked.rollback()
        with c.begin_nested() as stale:
            c.execute(text(LEASE), dict(worker=str(uuid4()), fence=str(p["fence"])))
            denied(c, QUEUE, args | dict(action="claim"), "execution lease")
            assert c.scalar(TICKET, args) == "ready"
            stale.rollback()
        with c.begin_nested() as expired:
            # Synthetic past deadline, not a natural wall-clock expiry claim.
            c.exec_driver_sql("RESET ROLE")
            c.execute(
                text(
                    "UPDATE gmi.model_queue SET "
                    "created_at=clock_timestamp()-interval '2 seconds',"
                    "deadline=clock_timestamp()-interval '1 second' "
                    "WHERE kind='news' AND operation_id=:operation"
                ),
                args,
            )
            c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
            assert c.scalar(text("SELECT gmi.reap_model_queue()")) >= 1
            assert c.scalar(TICKET, args) == "expired"
            assert c.scalar(FENCED, args) is True
            assert tuple(
                c.execute(
                    text(
                        "SELECT released_undispatched,retained_unknown "
                        "FROM gmi.model_queue_recoveries "
                        "WHERE kind='news' AND operation_id=:operation"
                    ),
                    args,
                ).one()
            ) == (0, 0)
            assert c.execute(ACCOUNTING, p).one() == accounting
            c.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
            assert c.scalar(QUEUE, args | dict(action="claim")) == "queue_expired"
            expired.rollback()
        c.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
        assert c.scalar(QUEUE, args | dict(action="cancel")) == "cancelled"
        c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
        assert c.scalar(TICKET, args) == "cancelled"
        assert c.scalar(FENCED, args) is True
        assert c.execute(ACCOUNTING, p).one() == accounting
        bound.rollback()
    assert c.scalar(LINKS, args) == 0
    assert c.scalar(TICKET, args) is None
    assert c.execute(ACCOUNTING, p).one() == accounting
    clock_checks.extend(cost_checks)
    clock_checks.extend(reservation_checks)
    return clock_checks + [
        "C model input recaptured byte-exact from saved projection and permissions",
        "single substantive source admits a distinct bound C queue operation",
        "wrong owner/request/fence/revoked policy/missing custody reject admission",
        "C bind cannot replay or use an unbound legacy operation",
        "C queue ready/claim/cancel preserve product, success, fee and execution state",
        "closed C queue fencing uses its own kind; injected expiry preserves all fees",
    ]


def verify_absent(c, p, binding):
    assert binding.plan is not None
    args = p | dict(
        operation=uuid4(), hash=binding.plan.request_sha256, bind=True, seconds=630
    )
    accounting = c.execute(ACCOUNTING, p).one()
    denied(c, BIND, args, "usable, unique substantive evidence")
    assert c.scalar(LINKS, args) == 0
    assert c.scalar(TICKET, args) is None
    assert c.execute(ACCOUNTING, p).one() == accounting
    return ["known all-source failure admits no C model ticket or additional fee"]
