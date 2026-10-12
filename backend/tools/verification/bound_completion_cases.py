"""Exact-binding and daily/global parity checks on this task's fictional database."""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.daily_product_usage import DailyUsage, ProductAttempt

CALL = text(
    "SELECT gmi.record_bound_daily_product("
    ":owner,:attempt,:request,:kind,:operation,:stage,"
    "CAST(:binding AS jsonb),:amount)"
)


def verify_result(resources, wire, fault, saved_before, status):
    admin, *_ = resources
    operation = UUID(wire.completed["metadata"]["gml_operation_id"])
    with admin.connect() as c:
        fee = c.execute(
            text(
                "SELECT progress,settled_usd_nano,slot_released "
                "FROM gmi.report_translation_attempts WHERE attempt_id=:op"
            ),
            {"op": operation},
        ).one()
        state = c.scalar(
            text(
                "SELECT a.state FROM gmi.daily_product_attempts a "
                "JOIN gmi.daily_product_operations o USING(owner_user_id,attempt_id) "
                "WHERE o.kind='translation' AND o.operation_id=:op"
            ),
            {"op": operation},
        )
        saved_after = c.scalar(
            text("SELECT count(*) FROM gmi.report_translation_artifacts")
        )
    expected = (
        "completed"
        if not fault or fault == "expire_revalidation"
        else "failed_after_settlement"
    )
    assert fee == (expected, 20000, True), (fault, fee)
    attempt = ProductAttempt.model_validate_json(json.dumps(state))
    assert attempt.spent_units == 20000 and attempt.held_units == 0
    assert attempt.stages[0].state == "settled"
    assert saved_after == saved_before + (1 if expected == "completed" else 0)
    assert (status == 200) == (expected == "completed")


def verify(resources, output):
    admin, runtime, *_, owners = resources
    with admin.connect() as c:
        operation = c.execute(
            text(
                "SELECT t.attempt_id,t.session_id,t.credential_digest,t.session_policy,"
                "a.attempt_id,a.state,e.binding FROM gmi.report_translation_attempts t "
                "JOIN gmi.daily_product_operations o ON o.operation_id=t.attempt_id "
                "AND o.kind='translation' JOIN gmi.daily_product_attempts a "
                "ON a.owner_user_id=o.owner_user_id AND a.attempt_id=o.attempt_id "
                "JOIN gmi.model_executions e ON e.operation_id=t.attempt_id "
                "AND e.kind='translation' WHERE t.owner_user_id=:owner "
                "ORDER BY t.created_at DESC LIMIT 1"
            ),
            {"owner": owners[0]},
        ).one()
    op, session, digest, policy, attempt_id, state, binding = operation
    params = dict(
        owner=owners[0],
        attempt=attempt_id,
        request=state["request_sha256"],
        kind="translation",
        operation=op,
        stage="translation",
        binding=None,
        amount=20000,
    )
    context = dict(
        owner=str(owners[0]),
        session=str(session),
        digest=bytes(digest).hex(),
        policy=policy,
    )

    def bind(c, overrides=None):
        c.execute(text("SET LOCAL lock_timeout='1s'"))
        c.execute(text("SET LOCAL statement_timeout='5s'"))
        c.execute(
            text(
                "SELECT set_config('app.current_user_id',:owner,true),"
                "set_config('app.password_session_id',:session,true),"
                "set_config('app.password_credential_digest',:digest,true),"
                "set_config('app.password_policy_version',:policy,true)"
            ),
            context | (overrides or {}),
        )

    def snapshot():
        with admin.connect() as c:
            return {
                table: c.execute(
                    text(
                        f"SELECT to_jsonb(t) FROM gmi.{table} t "
                        "ORDER BY to_jsonb(t)::text"
                    )
                )
                .scalars()
                .all()
                for table in (
                    "daily_product_attempts",
                    "daily_product_days",
                    "daily_product_events",
                    "report_translation_attempts",
                    "report_translation_artifacts",
                )
            }

    before = snapshot()

    def replay():
        with runtime.authenticated_engine.begin() as c:
            bind(c)
            assert c.scalar(CALL, params) == state
            assert (
                c.scalar(
                    CALL,
                    params
                    | {
                        "binding": json.dumps(binding),
                        "amount": None,
                    },
                )
                == state
            )

    # Same original proof can record completion after logout, but not gain reads.
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(replay) for _ in range(2)]
        for future in futures:
            future.result(timeout=8)
    assert snapshot() == before
    denied = []
    for name, context_change, argument_change in (
        ("other_owner", {"owner": str(owners[1])}, {"owner": owners[1]}),
        ("other_session", {"session": str(uuid4())}, {}),
        ("other_credential", {"digest": "ab" * 32}, {}),
        ("other_policy", {"policy": "not-the-original-policy"}, {}),
        ("other_product", {}, {"attempt": uuid4()}),
        ("other_request", {}, {"request": "f" * 64}),
        ("other_operation", {}, {"operation": uuid4()}),
        ("other_stage", {}, {"stage": "extraction"}),
        ("changed_amount", {}, {"amount": 20001}),
        (
            "changed_binding",
            {},
            {
                "amount": None,
                "binding": json.dumps(binding | {"request_sha256": "f" * 64}),
            },
        ),
    ):
        try:
            with runtime.authenticated_engine.begin() as c:
                bind(c, context_change)
                c.scalar(CALL, params | argument_change)
        except DBAPIError as error:
            assert getattr(error.orig, "sqlstate", None) == "P0001", name
        else:
            raise AssertionError("Bound completion accepted " + name)
        assert snapshot() == before, name
        denied.append(name)
    with runtime.authenticated_engine.begin() as c:
        bind(c)
        try:
            with c.begin_nested():
                rows = c.execute(
                    text("SELECT state FROM gmi.daily_product_attempts")
                ).all()
                assert rows == [], "Revoked proof gained protected table reads."
        except DBAPIError as error:
            assert getattr(error.orig, "sqlstate", None) in {"P0001", "P0002"}

    # Independent pure-domain recomputation must match all SQL-maintained counters.
    with admin.connect() as c:
        attempts = [
            ProductAttempt.model_validate_json(json.dumps(row))
            for row in c.execute(
                text(
                    "SELECT state FROM gmi.daily_product_attempts "
                    "WHERE owner_user_id=:o"
                ),
                {"o": owners[0]},
            ).scalars()
        ]
        days = (
            c.execute(
                text("SELECT usage FROM gmi.daily_product_days WHERE owner_user_id=:o"),
                {"o": owners[0]},
            )
            .scalars()
            .all()
        )
    for raw in days:
        actual = DailyUsage.model_validate_json(json.dumps(raw))
        expected = DailyUsage.from_attempts(owners[0], actual.window, attempts)
        assert actual == expected, (actual, expected)
    result = dict(
        concurrent_replay_no_writes=True,
        rejected_bindings=denied,
        revoked_proof_no_business_reads=True,
        daily_counter_parity=True,
        live_provider_calls=0,
    )
    (output / "completion-boundaries.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result), flush=True)
