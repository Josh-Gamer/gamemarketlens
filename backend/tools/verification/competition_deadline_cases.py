"""Real candidate SQL timing guards; never full product admission or live IO."""

from __future__ import annotations

import json
from copy import deepcopy
from datetime import timedelta
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.authentication.password_revalidation_scope import (
    completion_scope,
)
from game_market_intel.daily_product_usage import DailyWindow, ProductAttempt
from game_market_intel.research_reports.competition_product_budget import (
    CompetitionProductBudget,
)
from game_market_intel.storage.postgresql import competition_product_deadline as timing
from game_market_intel.storage.postgresql.competition_collection_registration import (
    REGISTER_SIGNATURE,
)
from game_market_intel.storage.postgresql.source_schedule_upgrade import body
from tools.verification.native_identity_pg import snapshot_data


def install(c):
    definitions = (
        timing.operation_body(
            body(c, "daily_product_operation(uuid,uuid,text,text,uuid,boolean)")
        ),
        timing.reap_body(body(c, "reap_daily_products(uuid)")),
        timing.next_deadlines_body(body(c, "next_model_recovery()")),
        timing.registration_body(body(c, REGISTER_SIGNATURE)),
    )
    c.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    c.exec_driver_sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    for value in (timing.DEADLINE, timing.GUARD, *definitions):
        c.execute(text(value))
    for signature in (timing.DEADLINE_SIGNATURE, timing.GUARD_SIGNATURE):
        c.exec_driver_sql(f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC")
    c.exec_driver_sql(
        f"GRANT EXECUTE ON FUNCTION gmi.{timing.GUARD_SIGNATURE} TO gmi_schema_owner"
    )
    c.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    c.exec_driver_sql(timing.TRIGGER)
    c.exec_driver_sql("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")
    c.exec_driver_sql("RESET ROLE")


def verify(resources, prepared, *, migrated=False):
    admin, runtime, *_ = resources
    proof, other, factory, run, report, plan = prepared
    initial = snapshot_data(admin)
    if not migrated:
        with admin.connect() as c:
            tx = c.begin()
            signature = "daily_product_operation(uuid,uuid,text,text,uuid,boolean)"
            previous = body(c, signature)
            install(c)
            tx.rollback()
            assert body(c, signature) == previous
            installed = c.scalar(
                text("SELECT to_regprocedure('gmi.daily_product_deadline(jsonb)')")
            )
            assert installed is None
        assert snapshot_data(admin) == initial
        with admin.begin() as c:
            install(c)
    assert snapshot_data(admin) == initial
    passed = [
        "migrated_deadline_data_preservation"
        if migrated
        else "deadline_install_rollback_and_data_preservation"
    ]
    with admin.connect() as c:
        raw = c.scalar(
            text(
                "SELECT a.state FROM gmi.daily_product_attempts a "
                "JOIN gmi.daily_product_operations o USING(owner_user_id,attempt_id) "
                "WHERE o.operation_id=:r"
            ),
            dict(r=run),
        )
        revision = c.scalar(
            text(
                "SELECT revision FROM gmi.competition_collection_control "
                "WHERE owner_user_id=:o"
            ),
            dict(o=proof.owner),
        )
    budget = CompetitionProductBudget(
        authority_revision=revision,
        profiles=len(plan.profiles),
        histories=len(plan.histories),
    )

    # Pure deadline evaluation is independent of authentication. It grants no
    # new execution. Every finite inventory is compared to Python, not a sample.
    with admin.connect() as c:
        for profiles in range(7):
            for histories in range(7):
                if profiles + histories == 0:
                    continue
                for kind in ("report", "strategy"):
                    value = deepcopy(raw)
                    value["kind"] = kind
                    if kind == "report":
                        value["stages"] = [
                            dict(value["stages"][0], stage="extraction"),
                            dict(value["stages"][1], stage="synthesis"),
                            *value["stages"],
                            dict(value["stages"][1], stage="language"),
                        ]
                        for charge in value["stages"]:
                            charge["cost_policy"] = None
                    value["execution_budget"] = CompetitionProductBudget(
                        authority_revision=revision,
                        profiles=profiles,
                        histories=histories,
                    ).model_dump(mode="json")
                    parsed = ProductAttempt.model_validate_json(json.dumps(value))
                    sql_deadline = c.scalar(
                        text("SELECT gmi.daily_product_deadline(CAST(:s AS jsonb))"),
                        dict(s=json.dumps(value)),
                    )
                    assert sql_deadline == parsed.expires_at
        sql_legacy = c.scalar(
            text("SELECT gmi.daily_product_deadline(CAST(:s AS jsonb))"),
            dict(s=json.dumps(raw)),
        )
        legacy = ProductAttempt.model_validate_json(json.dumps(raw))
        assert sql_legacy == legacy.expires_at
    passed.append("deadline_all_96_finite_inventories_and_legacy_match_python")

    def fresh(u, *, age=0):
        now = u._session.scalar(text("SELECT clock_timestamp()"))
        value = deepcopy(raw)
        value.update(
            attempt_id=str(uuid4()),
            created_at=(now - timedelta(seconds=age)).isoformat(),
            window=DailyWindow.containing(now - timedelta(seconds=age)).model_dump(
                mode="json"
            ),
            execution_budget=budget.model_dump(mode="json"),
        )
        return ProductAttempt.model_validate_json(json.dumps(value))

    def save(u, value):
        # Exercise the real atomic journal writer under its existing owner lock.
        # Complete successor catalog admission/reserve orchestration is separate.
        assert u._session.scalar(
            text("SELECT gmi.lock_daily_product_execution(:o)"), dict(o=proof.owner)
        )
        usage = u.daily_products._day(value.window)
        u.daily_products._save(None, value, 0, usage, "reserve", value.created_at)

    def case(name, callback, error=None, auth=proof):
        try:
            with (
                authorization_scope(auth),
                completion_scope(True),
                factory(auth.owner) as u,
            ):
                callback(u)
                if error is not None:
                    raise AssertionError(name + " was accepted")
        except DBAPIError as exc:
            if error is None or error not in str(exc.orig):
                raise
        assert snapshot_data(admin) == initial, name + " changed retained state"
        passed.append(name)

    def read_and_gate(u):
        value = fresh(u)
        save(u, value)
        stored = u.daily_products._read(value.attempt_id)
        assert stored[0] == value and stored[1] == 1
        accepted = u._session.scalar(
            text("SELECT gmi.daily_product_operation(:o,:a,:r,'strategy',:op,true)"),
            dict(o=proof.owner, a=value.attempt_id, r=value.request_sha256, op=uuid4()),
        )
        assert accepted is True
        expired = u._session.scalar(
            text("SELECT gmi.maintain_owned_daily_products(:o)"), dict(o=proof.owner)
        )
        assert expired == 0
        assert u.daily_products._read(value.attempt_id)[0] == value

    case("deadline_real_journal_read_operation_and_no_early_expiry", read_and_gate)

    def altered(u, field, changed):
        value = fresh(u).model_dump(mode="json")
        value["execution_budget"][field] = changed
        # Malformed receipt intentionally reaches the database through owned DML.
        now = value["created_at"]
        u._session.execute(
            text(
                "INSERT INTO gmi.daily_product_attempts"
                "(owner_user_id,attempt_id,day,revision,state,created_at,updated_at) "
                "VALUES(:o,:a,:day,1,CAST(:s AS jsonb),:stamp,:stamp)"
            ),
            dict(
                o=proof.owner,
                a=value["attempt_id"],
                day=value["window"]["day"],
                s=json.dumps(value),
                stamp=now,
            ),
        )

    for field, changed in (
        ("version", "competition-product-v2"),
        ("profiles", True),
        ("profiles", 7),
        ("histories", "1"),
        ("authority_revision", 0),
    ):
        case(
            "deadline_bad_" + field + "_" + str(changed),
            lambda u, f=field, v=changed: altered(u, f, v),
            "Product execution budget unavailable.",
        )
    case(
        "deadline_wrong_catalog_revision",
        lambda u: altered(u, "authority_revision", revision + 100),
        "Product source catalog differs.",
    )
    case(
        "deadline_wrong_inventory",
        lambda u: altered(u, "profiles", 6),
        "Product source catalog differs.",
    )

    def mutate(u, replacement):
        value = fresh(u)
        save(u, value)
        changed = value.model_dump(mode="json")
        changed["execution_budget"] = replacement
        u._session.execute(
            text(
                "UPDATE gmi.daily_product_attempts SET state=CAST(:s AS jsonb),"
                "revision=revision+1,updated_at=clock_timestamp() WHERE attempt_id=:a"
            ),
            dict(s=json.dumps(changed), a=value.attempt_id),
        )

    case(
        "deadline_cannot_remove_budget",
        lambda u: mutate(u, None),
        "Product execution budget is immutable.",
    )
    case(
        "deadline_cannot_increase_budget",
        lambda u: mutate(u, budget.model_dump() | dict(profiles=6, histories=6)),
        "Product execution budget is immutable.",
    )

    def full_report(u):
        value = fresh(u).model_dump(mode="json")
        value["kind"] = "report"
        value["stages"] = [
            dict(value["stages"][0], stage="extraction"),
            dict(value["stages"][1], stage="synthesis"),
            *value["stages"],
        ]
        save(u, ProductAttempt.model_validate_json(json.dumps(value)))

    # This fixture deliberately retains the predecessor's stored V2 idle30.
    # A longer B receipt must not silently upgrade it to the current V3 policy.
    case(
        "deadline_does_not_extend_stored_idle30_session",
        full_report,
        "Product budget remaining time unavailable.",
    )

    def expire(u):
        value = fresh(u, age=budget.lease_seconds("strategy") - 3)
        save(u, value)
        maintenance = text("SELECT gmi.maintain_owned_daily_products(:o)")
        assert u._session.scalar(maintenance, dict(o=proof.owner)) == 0
        u._session.execute(text("SELECT pg_sleep(3.1)"))
        assert u._session.scalar(maintenance, dict(o=proof.owner)) == 1
        closed = u.daily_products._read(value.attempt_id)[0]
        assert closed.closed_at >= value.expires_at
        assert closed.execution_budget == value.execution_budget
        assert closed.expires_at == value.expires_at
        assert closed.result is None
        assert all(s.state == "cancelled" for s in closed.stages)
        events = u._session.scalar(
            text(
                "SELECT count(*) FROM gmi.daily_product_events "
                "WHERE attempt_id=:a AND action='expire'"
            ),
            dict(a=value.attempt_id),
        )
        assert events == 1
        assert u._session.scalar(maintenance, dict(o=proof.owner)) == 0

    case("deadline_actual_clock_expiry_once_preserves_budget_and_originals", expire)
    private_helper = text("SELECT gmi.daily_product_deadline('{}'::jsonb)")
    denied = "permission denied for function daily_product_deadline"
    case(
        "deadline_internal_helper_runtime_denied",
        lambda u: u._session.scalar(private_helper),
        denied,
    )
    try:
        with runtime.operator_engine.begin() as c:
            c.scalar(private_helper)
    except DBAPIError as exc:
        assert denied in str(exc.orig)
    else:
        raise AssertionError("Internal deadline helper was externally callable")
    assert snapshot_data(admin) == initial
    passed.append("deadline_internal_helper_operator_denied")
    return passed
