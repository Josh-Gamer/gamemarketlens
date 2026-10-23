"""Inactive C atomic start verification on an admitted, isolated SC42 predecessor."""

from sqlalchemy import text

from game_market_intel.storage.postgresql import news_execution_rules as rules
from game_market_intel.storage.postgresql import product_job_phase_handoff as handoff
from game_market_intel.storage.postgresql import product_job_phase_start as phase_start
from game_market_intel.storage.postgresql.durable_artwork_catalog import (
    admit_artwork_catalog,
)
from tools.verification import c_phase_start_cases
from tools.verification.c_source_foundation_pg import install as install_foundation
from tools.verification.product_jobs_pg import function_inventory

TRANSFORMS = {
    "bind_automatic_research_plan(uuid,bytea)": rules.bind,
    "validate_automatic_product_state(jsonb)": rules.state,
    "daily_product_deadline(jsonb)": rules.budget_branch,
    "competition_product_budget_guard()": rules.budget_branch,
    "start_product_job(uuid,uuid,uuid,bigint,timestamp with time zone,bytea)": (
        phase_start.start
    ),
    "product_job_transition_guard()": lambda previous: handoff.transition(
        phase_start.transition(previous)
    ),
}
CONSTRAINT = text(
    "SELECT pg_get_constraintdef(k.oid) FROM pg_constraint k "
    "JOIN pg_class t ON t.oid=k.conrelid JOIN pg_namespace n ON n.oid=t.relnamespace "
    "WHERE k.conname='daily_product_attempts_state_check2' "
    "AND n.nspname='gmi' AND t.relname='daily_product_attempts'"
)


def verify(engine, proof, root_fixture):
    passed = []
    with engine.connect() as c:
        admit_artwork_catalog(c)
        original = function_inventory(c)
        constraint = c.scalar(CONSTRAINT)
        assert "<= 5" in constraint
        c.rollback()
        tx = c.begin()
        try:
            install_foundation(c)
            previous = function_inventory(c)
            definitions = [
                transform(previous[key][0]) for key, transform in TRANSFORMS.items()
            ]
            c.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
            c.execute(text(rules.DDL))
            c.exec_driver_sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
            c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
            for signature, definition in (
                (phase_start.SIGNATURE, phase_start.INITIALIZE),
                (handoff.SIGNATURE, handoff.HANDOFF),
            ):
                c.execute(text(definition))
                c.exec_driver_sql(f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC")
            for definition in definitions:
                c.execute(text(definition))
            c.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
            c.exec_driver_sql(
                "REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner"
            )
            c.exec_driver_sql("RESET ROLE")
            current = function_inventory(c)
            assert set(current) - set(previous) == {
                phase_start.SIGNATURE,
                handoff.SIGNATURE,
            }
            for key, value in previous.items():
                assert current[key][1:] == value[1:]
                assert (current[key][0] != value[0]) == (key in TRANSFORMS)
            for signature in (phase_start.SIGNATURE, handoff.SIGNATURE):
                assert "gmi_authenticated_runtime" not in current[signature][2]
            passed.append(
                "six replacements preserve ACLs; both internal writers remain ungranted"
            )
            c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
            passed.extend(c_phase_start_cases.verify(c, proof, root_fixture))
        finally:
            tx.rollback()
        admit_artwork_catalog(c)
        assert function_inventory(c) == original and c.scalar(CONSTRAINT) == constraint
        passed.append("exact SC42 functions and stage constraint restored by rollback")
    return dict(
        passed=passed,
        production_adoption=False,
        source_or_model_calls=0,
        fixture_scope="isolated role switches; synthetic root storage, not generation",
        not_verified=[
            "phase-aware initial admission, real expiry/reauthentication and recovery",
            "completion/advance after research and canonical C publication",
            "whole-plan session guard still applies; four-subject C remains unadmitted",
            "C source/model results, worker composition and successor migration",
        ],
    )
