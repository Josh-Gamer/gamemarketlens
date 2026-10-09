"""Real restricted operator policy transactions with synthetic values only."""

import json
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

CALL = text(
    "SELECT gmi.configure_daily_product_policy("
    ":id,:expected,CAST(:limits AS jsonb),:reason)"
)


def configure(engine, limits, *, request=None, expected=None, reason="revision"):
    with engine.begin() as c:
        return c.scalar(
            CALL,
            {
                "id": request or uuid4(),
                "expected": expected,
                "limits": json.dumps(limits),
                "reason": reason,
            },
        )


def verify(resources, limits, output):
    admin, runtime, _, _, receiver, checker, _ = resources
    document = limits.model_dump()
    passed = []

    def state():
        with runtime.operator_engine.connect() as c:
            return (
                c.scalar(text("SELECT active_version FROM gmi.daily_product_control")),
                c.scalar(text("SELECT count(*) FROM gmi.daily_product_policies")),
                c.scalar(text("SELECT count(*) FROM gmi.daily_product_policy_changes")),
            )

    def rejected(engine, values, **kwargs):
        before = state()
        try:
            configure(engine, values, **kwargs)
        except DBAPIError:
            pass
        else:
            raise AssertionError("Invalid policy change succeeded.")
        assert state() == before

    assert state() == (None, 0, 0)
    for engine in (
        runtime.authenticated_engine,
        runtime.auth_engine,
        runtime.pre_auth_engine,
        receiver,
        checker,
        admin,
    ):
        rejected(engine, document)
    passed.append("only_restricted_operator_can_configure")

    for values in (
        None,
        [],
        {},
        {**document, "unknown": 1},
        {key: value for key, value in document.items() if key != "risk_units"},
        {**document, "timezone": "local"},
        {**document, "version": "bad version"},
        *({**document, "paid_attempts": value} for value in (True, None, "7", -1, 1.5)),
        {**document, "successful_reports": 1000001},
        {**document, "risk_units": 9000000000000001},
    ):
        rejected(runtime.operator_engine, values)
    rejected(runtime.operator_engine, document, request=UUID(int=0))
    rejected(runtime.operator_engine, document, reason="unreviewed")
    passed.append("invalid_missing_extra_or_out_of_range_inputs_write_nothing")

    request = uuid4()
    with runtime.operator_engine.connect() as c:
        transaction = c.begin()
        c.execute(
            CALL,
            {
                "id": request,
                "expected": None,
                "limits": json.dumps(document),
                "reason": "initial",
            },
        )
        transaction.rollback()
    assert state() == (None, 0, 0)
    passed.append("policy_version_control_and_audit_rollback_together")

    barrier = Barrier(2)

    def duplicate(_):
        barrier.wait(timeout=10)
        return configure(
            runtime.operator_engine, document, request=request, reason="initial"
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(duplicate, index) for index in range(2)]
        receipts = [future.result(timeout=20) for future in futures]
    assert receipts[0] == receipts[1]
    assert state() == (limits.version, 1, 1)
    assert receipts[0]["previous_version"] is None
    assert receipts[0]["limits"] == document
    assert len(receipts[0]["actor_sha256"]) == 64
    passed.append("concurrent_duplicate_has_one_immutable_audit_receipt")

    rejected(
        runtime.operator_engine,
        {**document, "risk_units": 901},
        request=request,
        reason="initial",
    )
    rejected(
        runtime.operator_engine,
        {**document, "risk_units": 901},
        expected=limits.version,
    )
    passed.append("same_request_or_version_cannot_change_meaning")

    barrier = Barrier(2)

    def competing(index):
        barrier.wait(timeout=10)
        candidate = {**document, "version": f"synthetic-policy-race-{index}"}
        try:
            return configure(
                runtime.operator_engine, candidate, expected=limits.version
            )
        except DBAPIError:
            return None

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(competing, index) for index in range(2)]
        results = [future.result(timeout=20) for future in futures]
    assert sum(result is not None for result in results) == 1
    winner = next(result for result in results if result is not None)
    assert state() == (winner["next_version"], 2, 2)
    passed.append("competing_expected_version_updates_have_one_winner")

    assert (
        configure(runtime.operator_engine, document, request=request, reason="initial")
        == receipts[0]
    )
    assert state() == (winner["next_version"], 2, 2)
    restored = configure(
        runtime.operator_engine,
        document,
        expected=winner["next_version"],
        reason="restore",
    )
    assert restored["previous_version"] == winner["next_version"]
    assert state() == (limits.version, 2, 3)
    passed.append(
        "late_replay_cannot_reactivate_old_policy_explicit_restore_is_audited"
    )

    with runtime.operator_engine.connect() as c:
        for table in (
            "daily_product_days",
            "daily_product_attempts",
            "daily_product_events",
        ):
            assert c.scalar(text(f"SELECT count(*) FROM gmi.{table}")) == 0
    result = {
        "checks": passed,
        "scope": "synthetic_restricted_operator",
        "production_configuration": False,
        "model_calls": 0,
    }
    (output / "daily-policy-cases.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result), flush=True)
