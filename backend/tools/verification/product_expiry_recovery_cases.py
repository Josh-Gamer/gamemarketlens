"""Native scheduled maintenance over synthetic retained product states."""

import json
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from sqlalchemy import event, text
from sqlalchemy.exc import DBAPIError

from game_market_intel.daily_product_usage import (
    DailyUsage,
    DailyWindow,
    ProductAttempt,
    StageCharge,
)
from game_market_intel.storage.postgresql.automatic_recovery import (
    PostgresqlRecoveryStore,
)
from tools.verification.native_identity_pg import snapshot_data


def verify(resources, output):
    admin, runtime, *_, owners = resources
    stamp = datetime.now(UTC)
    old = stamp - timedelta(hours=2)

    def attempt(owner, created):
        return ProductAttempt(
            owner_user_id=owner,
            attempt_id=uuid4(),
            request_sha256=uuid4().hex * 2,
            policy_version="synthetic-expiry-v1",
            kind="report",
            window=DailyWindow.containing(created),
            created_at=created,
            stages=tuple(
                StageCharge(stage=s, reserved_units=10, state="planned")
                for s in ("extraction", "synthesis")
            ),
        )

    planned = attempt(owners[0], old)
    settled = (
        attempt(owners[1], old).dispatch("extraction", old).settle("extraction", 3, old)
    )
    current = attempt(owners[0], stamp)
    retained = (
        attempt(owners[1], old).dispatch("extraction", old).fail_after_fencing(old)
    )
    values = (planned, settled, current, retained)
    assert retained.held_units == 10 and retained.closed_at is not None
    with admin.begin() as c:
        for owner in owners:
            for window in {v.window for v in values if v.owner_user_id == owner}:
                usage = DailyUsage.from_attempts(
                    owner, window, (v for v in values if v.owner_user_id == owner)
                )
                c.execute(
                    text(
                        "INSERT INTO gmi.daily_product_days(owner_user_id,day,usage) "
                        "VALUES(:o,:d,CAST(:u AS jsonb))"
                    ),
                    dict(o=owner, d=window.day, u=usage.model_dump_json()),
                )
        for value in values:
            c.execute(
                text(
                    "INSERT INTO gmi.daily_product_attempts"
                    "(owner_user_id,attempt_id,day,revision,state,"
                    "created_at,updated_at) "
                    "VALUES(:o,:a,:d,1,CAST(:s AS jsonb),:t,:t)"
                ),
                dict(
                    o=value.owner_user_id,
                    a=value.attempt_id,
                    d=value.window.day,
                    s=value.model_dump_json(),
                    t=value.created_at,
                ),
            )
        assert c.scalar(text("SELECT enabled FROM gmi.model_recovery_control")) is False

    def read(value):
        with admin.connect() as c:
            raw = c.scalar(
                text(
                    "SELECT state FROM gmi.daily_product_attempts "
                    "WHERE owner_user_id=:o AND attempt_id=:a"
                ),
                dict(o=value.owner_user_id, a=value.attempt_id),
            )
        return ProductAttempt.model_validate_json(json.dumps(raw))

    store = PostgresqlRecoveryStore(runtime.authenticated_engine)
    before = snapshot_data(admin)
    assert store.next_delay() == 1.0
    assert read(planned) == planned and snapshot_data(admin) == before
    injected = []

    def fail_after_claim(connection, cursor, statement, parameters, context, many):
        if statement.startswith("SELECT gmi.claim_model_recovery("):
            injected.append(True)
            connection.exec_driver_sql("SELECT 1/0")

    event.listen(runtime.authenticated_engine, "after_cursor_execute", fail_after_claim)
    try:
        try:
            store.claim()
        except DBAPIError:
            assert injected == [True]
        else:
            raise AssertionError("Faulted scheduled maintenance committed.")
    finally:
        event.remove(
            runtime.authenticated_engine, "after_cursor_execute", fail_after_claim
        )
    assert snapshot_data(admin) == before
    assert store.claim() is None
    for value in (planned, settled):
        actual = read(value)
        assert actual.closed_at is not None
        assert actual == value.expire_after_fencing(actual.closed_at)
        assert actual.held_units == 0 and actual.result is None
    assert read(settled).spent_units == 3
    assert read(current) == current and read(retained) == retained
    after = snapshot_data(admin)
    changed = {name for name in before if before[name] != after[name]}
    assert changed == {
        "daily_product_attempts",
        "daily_product_days",
        "daily_product_events",
        "product_personal_risk",
        "administration_incidents",
        "administration_incident_events",
        "administration_notifications",
    }, changed
    with admin.connect() as c:
        for owner in owners:
            for window in {v.window for v in values if v.owner_user_id == owner}:
                expected = DailyUsage.from_attempts(
                    owner, window, (read(v) for v in values if v.owner_user_id == owner)
                )
                raw = c.scalar(
                    text(
                        "SELECT usage FROM gmi.daily_product_days "
                        "WHERE owner_user_id=:o AND day=:d"
                    ),
                    dict(o=owner, d=window.day),
                )
                assert DailyUsage.model_validate_json(json.dumps(raw)) == expected
        events = c.execute(
            text("SELECT action,count(*) FROM gmi.daily_product_events GROUP BY action")
        ).all()
        assert events == [("expire", 2)]
        incidents = c.execute(
            text(
                "SELECT i.owner_user_id,i.subject_id,i.revision,e.event,e.facts,"
                "n.notification_key,n.revision,n.kind "
                "FROM gmi.administration_incidents i "
                "JOIN gmi.administration_incident_events e USING(incident_id) "
                "JOIN gmi.administration_notifications n USING(incident_id)"
            )
        ).all()
        assert len(incidents) == 2
        for row in incidents:
            owner, subject, revision, kind, facts, cue, cue_revision, level = row
            value = next(v for v in (planned, settled) if v.attempt_id == subject)
            assert owner == value.owner_user_id and revision == cue_revision == 1
            assert kind == "product_stopped" and cue == "product:failure"
            assert level == "fault"
            assert facts == dict(
                action="expire",
                closed=True,
                held_units=0,
                actual_units=value.spent_units,
                product_kind="report",
                complete_saved=False,
                original_saved=False,
                unknown_stages=0,
                dispatched_stages=int(value == settled),
            )
        risks = c.execute(
            text("SELECT attempt_id,revision,pending FROM gmi.product_personal_risk")
        ).all()
        assert set(risks) == {
            (planned.attempt_id, 2, False),
            (settled.attempt_id, 2, False),
            (retained.attempt_id, 1, True),
        }
    assert store.claim() is None and snapshot_data(admin) == after
    assert store.next_delay() > 1.0
    for engine in (runtime.authenticated_engine, runtime.operator_engine):
        try:
            with engine.begin() as c:
                c.scalar(text("SELECT gmi.reap_daily_products(NULL)"))
        except DBAPIError as error:
            assert error.orig.sqlstate == "42501"
        else:
            raise AssertionError("Internal maintenance privilege widened.")
    assert snapshot_data(admin) == after
    result = dict(
        checks=[
            "optional_provider_lookup_disabled_still_sweeps",
            "expired_unstarted_releases_reservation",
            "settled_cost_preserved_no_success_publication",
            "unexpired_product_unchanged",
            "closed_unknown_risk_unchanged",
            "read_and_schedule_are_pure",
            "claim_failure_rolls_back",
            "retry_is_idempotent",
            "audit_and_daily_totals_match",
            "management_incidents_and_notifications_match",
            "personal_risk_projection_preserves_unknown",
            "fee_execution_report_tables_unchanged",
            "internal_reaper_not_exposed",
        ],
        live_calls=0,
        production_sql=0,
        limitations=(
            "Synthetic retained states; live provider settlement "
            "and OS termination are not exercised."
        ),
    )
    (output / "scheduled-expiry-cases.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result), flush=True)
