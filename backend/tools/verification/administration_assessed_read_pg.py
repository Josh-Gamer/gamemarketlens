"""Passive assessed readback against the actual source/day/shared ledgers.

Uses the existing real management identity/guard; absent model queue, incidents
and cooldown are synthetic dependencies. Full worker/login is not claimed.
"""

# Fixed synthetic SQL only.
# ruff: noqa: E501
from __future__ import annotations

import json
from typing import Any

from administration_web_quote_pg import ACTOR, invoke
from gamalytic_allowance_postgresql import Proof, identity

from game_market_intel.administration_admission_state import IncidentAdmissionState
from game_market_intel.daily_product_usage import DailyUsage
from game_market_intel.storage.postgresql import administration_admission_schema as old
from game_market_intel.storage.postgresql import official_web_budget_admission as sql

FIXTURE = """
CREATE TABLE gmi.administration_incidents(incident_id uuid PRIMARY KEY,owner_user_id uuid);
CREATE TABLE gmi.model_risk_isolations(owner_user_id uuid,isolated_at timestamptz,resolved_at timestamptz);
CREATE TABLE gmi.model_queue(state text);
CREATE TABLE gmi.administration_allowances(owner_user_id uuid,day date,policy_version text,revision integer,limits jsonb);
CREATE FUNCTION gmi.designated_test_account(uuid) RETURNS boolean LANGUAGE sql AS 'SELECT false';
CREATE FUNCTION gmi.public_product_cooldown(uuid) RETURNS jsonb LANGUAGE sql AS 'SELECT ''{}''::jsonb';
"""


def install(proof: Proof) -> None:
    tables = (
        "administration_incidents",
        "model_risk_isolations",
        "model_queue",
        "administration_allowances",
        "daily_product_control",
        "daily_product_policies",
        "daily_product_days",
    )
    statements = FIXTURE + sql.admission_read(old.READ)
    for table in tables:
        statements += f"GRANT SELECT ON gmi.{table} TO {sql.ADMISSION_OWNER};"
    for table, columns in old.READ_COLUMNS.items():
        extra = ",assessed_units" if table.startswith("research_cost_") else ""
        statements += (
            f"GRANT SELECT({columns}{extra}) ON gmi.{table} TO {sql.ADMISSION_OWNER};"
        )
    statements += (
        f"ALTER FUNCTION gmi.{sql.ADMISSION_SIGNATURE} OWNER TO {sql.ADMISSION_OWNER};"
        f"REVOKE ALL ON FUNCTION gmi.{sql.ADMISSION_SIGNATURE} FROM PUBLIC;"
        f"GRANT EXECUTE ON FUNCTION gmi.{sql.ADMISSION_SIGNATURE} TO gmi_operator_runtime;"
    )
    proof.run("install-passive-assessed-budget-reader", statements, role="postgres")


def seed(proof: Proof, number: int) -> None:
    proof.run(
        "seed-admission-incident",
        f"INSERT INTO gmi.administration_incidents VALUES('{identity(number + 5000)}','{identity(number)}')",
        role="postgres",
    )


def observe(proof: Proof, number: int, ledger: dict[str, Any], label: str) -> None:
    raw = invoke(
        proof,
        label + "-admission",
        (
            f"SELECT gmi.read_administration_incident_admission('{ACTOR}','{identity(number + 5000)}')"
        ),
    )
    value = IncidentAdmissionState.model_validate_json(raw)
    owner = next(
        row for row in ledger["owners"] if row["owner_user_id"] == identity(number)
    )
    assert value.budget_accounting_version == "separate-assessed-v1"
    assert value.owner_user_id.int == number and not value.dispatch_authorized
    for budget, stored in (
        (value.owner_budget, owner),
        (value.platform_budget, ledger["control"]),
    ):
        assert budget is not None
        assert budget.spent_units == stored["spent_units"]
        assert budget.held_units == stored["held_units"]
        assert budget.assessed_units == stored["assessed_units"]
        assert budget.active == stored["active_count"]
    usage = next(
        row for row in ledger["days"] if row["owner_user_id"] == identity(number)
    )
    expected = DailyUsage.model_validate_json(json.dumps(usage))
    assert value.daily.usage == expected
    assert value.daily.assessed_units == expected.assessed_units
    assert value.daily.usage.successful_reports == 0
