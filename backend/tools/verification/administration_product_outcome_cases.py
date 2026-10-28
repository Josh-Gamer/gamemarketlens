"""SC44 native projection/backfill proof; successor admission is a separate gate."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.administration_incidents import ProductEvent
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.daily_product_usage import DailyUsage, ProductAttempt
from game_market_intel.storage.postgresql import (
    administration_product_outcome_backfill as history,
)
from game_market_intel.storage.postgresql import (
    administration_product_outcome_schema as candidate,
)
from game_market_intel.storage.postgresql.password_authorization import (
    bind_transaction_authorization,
)
from tests.unit.test_daily_product_usage import NOW
from tools.verification.administration_incident_cases import isolate
from tools.verification.administration_product_outcome_component import cases
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.product_jobs_pg import function_inventory

CHANGED = {
    "administration_incidents",
    "administration_incident_events",
    "administration_notifications",
}
STATE = text(
    "SELECT value FROM gmi.administration_notification_states"
    "(:actor,ARRAY[CAST(:incident AS uuid)],:now)"
)


def install_component(connection):
    """Restricted-role component only; no version marker or admission bypass."""
    connection.exec_driver_sql("SET LOCAL lock_timeout='3s'")
    connection.exec_driver_sql("SET LOCAL statement_timeout='10s'")
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.exec_driver_sql(
        "GRANT CREATE ON SCHEMA gmi TO gmi_operator_function_owner"
    )
    connection.exec_driver_sql("SET LOCAL ROLE gmi_operator_function_owner")
    for _, definition in candidate.FUNCTIONS:
        connection.exec_driver_sql(definition)
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.exec_driver_sql(
        "REVOKE CREATE ON SCHEMA gmi FROM gmi_operator_function_owner"
    )
    history.correct_history(connection)
    connection.exec_driver_sql("RESET ROLE")


def seed(connection, proof, value, *, action="fence"):
    owner = proof.owner
    with authorization_scope(proof):
        bind_transaction_authorization(connection, owner)
    payload = value.model_dump()
    payload.update(owner_user_id=owner, attempt_id=uuid4())
    if payload["result"]:
        payload["result"].update(owner_user_id=owner, attempt_id=payload["attempt_id"])
    value = ProductAttempt.model_validate(payload)
    day = value.window.day
    usage = DailyUsage.from_attempts(owner, value.window, (value,))
    parameters = dict(
        owner=owner,
        product=value.attempt_id,
        day=day,
        usage=usage.model_dump_json(),
        state=value.model_dump_json(),
        created=value.created_at,
        stamp=value.closed_at or value.created_at,
        action=action,
    )
    connection.execute(
        text(
            "INSERT INTO gmi.daily_product_days "
            "VALUES(:owner,:day,CAST(:usage AS jsonb)) ON CONFLICT DO NOTHING"
        ),
        parameters,
    )
    connection.execute(
        text(
            "INSERT INTO gmi.daily_product_attempts VALUES("
            ":owner,:product,:day,1,CAST(:state AS jsonb),:created,:stamp)"
        ),
        parameters,
    )
    connection.execute(
        text(
            "INSERT INTO gmi.daily_product_events VALUES("
            ":owner,:product,1,:action,CAST(:state AS jsonb),:stamp)"
        ),
        parameters,
    )
    incident = connection.scalar(
        text(
            "SELECT incident_id FROM gmi.administration_incidents "
            "WHERE owner_user_id=:owner AND scope='product' AND subject_id=:product"
        ),
        parameters,
    )
    return value, incident


def states(admin, actor, identities):
    with admin.connect() as c:
        return {
            name: c.scalar(
                STATE, dict(actor=actor, incident=item, now=NOW + timedelta(minutes=5))
            )
            for name, item in identities.items()
        }


def verify(resources, migration, proofs):
    admin, _runtime, _url, _roles, _receiver, _checker, owners = resources
    definitions = {name: value for name, value, _ in cases()}
    identities = {}
    with Session(admin) as c, c.begin():
        for index in range(3):
            _, item = seed(c, proofs[0], definitions["received"])
            identities[f"received{index}"] = item
        for name in ("interrupted", "unknown", "reconciled", "unsaved"):
            _, item = seed(c, proofs[1], definitions[name])
            identities[name] = item
        value, item = seed(c, proofs[2], definitions["received"])
        identities["independent_risk"] = item
        isolate(c, owners[2], "research", uuid4(), value.attempt_id)
        # Preserve an existing personal read watermark; another actor stays unread.
        c.execute(
            text(
                "INSERT INTO gmi.administration_incident_reads "
                "SELECT :actor,incident_id,revision,clock_timestamp() "
                "FROM gmi.administration_incidents WHERE incident_id=:incident"
            ),
            dict(actor=owners[0], incident=identities["received0"]),
        )
        # Keep persisted day counters consistent with all synthetic attempts.
        for owner in owners:
            attempts = [
                ProductAttempt.model_validate_json(json.dumps(row))
                for row in c.scalars(
                    text(
                        "SELECT state FROM gmi.daily_product_attempts "
                        "WHERE owner_user_id=:o"
                    ),
                    dict(o=owner),
                )
                if row["window"]["day"] == NOW.date().isoformat()
            ]
            if attempts:
                usage = DailyUsage.from_attempts(owner, attempts[0].window, attempts)
                c.execute(
                    text(
                        "UPDATE gmi.daily_product_days SET usage=CAST(:state AS jsonb) "
                        "WHERE owner_user_id=:o AND day=:day"
                    ),
                    dict(o=owner, day=NOW.date(), state=usage.model_dump_json()),
                )
    before = snapshot_data(admin)
    old = states(admin, owners[0], identities)
    assert old["received0"]["notification_kind"] == "fault"
    assert old["received0"]["recent_incidents"] == 3
    with migration.connect() as c:
        original_functions = function_inventory(c)
        c.rollback()
        with c.begin() as trial:
            install_component(c)
            changed_functions = function_inventory(c)
            assert changed_functions.keys() == original_functions.keys()
            assert {
                name
                for name in original_functions
                if changed_functions[name] != original_functions[name]
            } == {name for name, _ in candidate.FUNCTIONS}
            assert all(
                changed_functions[name][1:] == original_functions[name][1:]
                for name in original_functions
            )
            trial.rollback()
        assert function_inventory(c) == original_functions
    assert snapshot_data(admin) == before
    with migration.begin() as c:
        install_component(c)
    after = snapshot_data(admin)
    assert {k: v for k, v in after.items() if k not in CHANGED} == {
        k: v for k, v in before.items() if k not in CHANGED
    }
    for table in ("administration_incident_events", "administration_notifications"):
        assert all(row in after[table] for row in before[table])
    corrected = states(admin, owners[0], identities)
    for name in ("received0", "received1", "received2"):
        result = corrected[name]
        assert result["notification_kind"] == "outcome"
        assert result["recent_incidents"] == 0 and result["attention_mask"] == 0
        assert result["unread"] is True
    assert corrected["received0"]["acknowledged_revision"] == 1
    for name in ("interrupted", "unknown", "reconciled", "unsaved"):
        assert corrected[name]["notification_kind"] == "fault"
        assert corrected[name]["recent_incidents"] == 4
        assert corrected[name]["attention_mask"] == 2
    risk = corrected["independent_risk"]
    assert risk["cost_state"] == "records_missing"
    assert risk["work_state"] == "review"
    with admin.connect() as c:
        aged = c.scalar(
            STATE,
            dict(
                actor=owners[0],
                incident=identities["independent_risk"],
                now=datetime.now(UTC),
            ),
        )
        assert aged["attention_mask"] & 1 and aged["work_state"] == "review"
    with migration.begin() as c:
        history.correct_history(c)
    assert snapshot_data(admin) == after
    # Synthetic acknowledgement fixture: correction must not move either actor.
    with admin.begin() as c:
        c.execute(
            text(
                "UPDATE gmi.administration_incident_reads r SET revision=i.revision "
                "FROM gmi.administration_incidents i WHERE r.incident_id=i.incident_id "
                "AND r.actor_user_id=:actor AND r.incident_id=:incident"
            ),
            dict(actor=owners[0], incident=identities["received0"]),
        )
    marked = snapshot_data(admin)
    with migration.begin() as c:
        history.correct_history(c)
    assert snapshot_data(admin) == marked
    assert states(admin, owners[0], identities)["received0"]["unread"] is False
    assert states(admin, owners[1], identities)["received0"]["unread"] is True
    with Session(admin) as c, c.begin():
        _, new_item = seed(c, proofs[0], definitions["received"])
        row = (
            c.execute(
                text(
                    "SELECT revision,event,occurred_at,recorded_at,facts "
                    "FROM gmi.administration_incident_events WHERE incident_id=:i"
                ),
                dict(i=new_item),
            )
            .mappings()
            .one()
        )
        parsed = ProductEvent.model_validate_json(json.dumps(dict(row), default=str))
        assert parsed.event == "product_updated"
        assert parsed.facts.reading_outcome == "outputs_received"
        assert (
            c.scalar(
                text(
                    "SELECT count(*) FROM gmi.administration_notifications "
                    "WHERE incident_id=:i AND kind='fault'"
                ),
                dict(i=new_item),
            )
            == 0
        )
    latest = snapshot_data(admin)
    with migration.begin() as c:
        history.correct_history(c)
    assert snapshot_data(admin) == latest
    return dict(
        restricted_existing_function_replacement=True,
        function_owners_acl_settings_unchanged=True,
        complete_component_rollback=True,
        independent_post_commit_conservation=True,
        old_events_notifications_and_read_markers_retained=True,
        historical_false_fault_corrected_once=True,
        repeated_correction_and_new_trigger_do_not_relight=True,
        content_omissions_removed_from_failure_burst=True,
        interrupted_unknown_unsaved_faults_retained=True,
        independent_missing_cost_and_review_retained=True,
        installed_version_still_sc44=True,
        successor_catalog_and_runtime_admission_verified=False,
        live_provider_calls=0,
    )
