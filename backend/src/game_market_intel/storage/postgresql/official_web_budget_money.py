"""Atomic assessed/held/actual USD projection, retaining pending receipt guards.

Inactive successor. New monetary columns are additive and independently bounded;
existing finite limits cannot be bypassed by non-web reservations. No table or
function is installed by importing this module.
"""
# Reviewed fixed SQL.
# ruff: noqa: E501

from game_market_intel.storage.postgresql import official_web_money_recovery as recovery
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

PROJECT = recovery.PROJECT
for old, new in (
    (
        "    reserve_value bigint; hold_delta bigint; spent_delta bigint;",
        "    reserve_value bigint; hold_delta bigint; spent_delta bigint;\n"
        "    previous_assessed bigint:=0; next_assessed bigint; assessed_delta bigint;",
    ),
    (
        "    next_hold:=CASE WHEN NEW.record->>'state'='released' OR NEW.record->>'money' IS NOT NULL",
        "    next_hold:=CASE WHEN NEW.record->>'state'='released' OR NEW.record->>'money' IS NOT NULL OR NEW.record ? 'budget_assessment'",
    ),
    (
        "    next_spent:=COALESCE((NEW.record#>>'{money,actual_usd_nano}')::bigint,0);",
        """    next_spent:=COALESCE((NEW.record#>>'{money,actual_usd_nano}')::bigint,0);
    next_assessed:=CASE WHEN NEW.record->>'money' IS NULL
        THEN COALESCE((NEW.record#>>'{budget_assessment,assessed_usd_nano}')::bigint,0) ELSE 0 END;""",
    ),
    (
        "       OR next_spent NOT BETWEEN 0 AND 9000000000000000",
        "       OR next_spent NOT BETWEEN 0 AND 9000000000000000\n"
        "       OR next_assessed NOT BETWEEN 0 AND 9000000000000000",
    ),
    (
        "        previous_hold:=CASE WHEN OLD.record->>'state'='released' OR OLD.record->>'money' IS NOT NULL",
        "        previous_hold:=CASE WHEN OLD.record->>'state'='released' OR OLD.record->>'money' IS NOT NULL OR OLD.record ? 'budget_assessment'",
    ),
    (
        "        previous_spent:=COALESCE((OLD.record#>>'{money,actual_usd_nano}')::bigint,0);",
        """        previous_spent:=COALESCE((OLD.record#>>'{money,actual_usd_nano}')::bigint,0);
        previous_assessed:=CASE WHEN OLD.record->>'money' IS NULL
            THEN COALESCE((OLD.record#>>'{budget_assessment,assessed_usd_nano}')::bigint,0) ELSE 0 END;""",
    ),
    (
        "        IF next_hold=previous_hold AND next_spent=previous_spent THEN RETURN NEW; END IF;",
        "        IF next_hold=previous_hold AND next_spent=previous_spent AND next_assessed=previous_assessed THEN RETURN NEW; END IF;",
    ),
    (
        "        IF next_hold>previous_hold OR next_spent<previous_spent",
        """        IF next_hold>previous_hold OR next_spent<previous_spent
           OR (next_assessed<previous_assessed AND NEW.record->>'money' IS NULL)""",
    ),
    (
        "    hold_delta:=next_hold-previous_hold; spent_delta:=next_spent-previous_spent;",
        "    hold_delta:=next_hold-previous_hold; spent_delta:=next_spent-previous_spent;\n"
        "    assessed_delta:=next_assessed-previous_assessed;",
    ),
    (
        "control.spent_units+control.held_units+reserve_value>control.limit_units",
        "control.spent_units+control.held_units+control.assessed_units+reserve_value>control.limit_units",
    ),
    (
        "account.spent_units+account.held_units+reserve_value>account.limit_units",
        "account.spent_units+account.held_units+account.assessed_units+reserve_value>account.limit_units",
    ),
    (
        "       OR account.spent_units+spent_delta NOT BETWEEN 0 AND 9000000000000000",
        """       OR account.spent_units+spent_delta NOT BETWEEN 0 AND 9000000000000000
       OR control.assessed_units<previous_assessed OR account.assessed_units<previous_assessed
       OR control.assessed_units+assessed_delta NOT BETWEEN 0 AND 9000000000000000
       OR account.assessed_units+assessed_delta NOT BETWEEN 0 AND 9000000000000000""",
    ),
    (
        "    UPDATE gmi.research_cost_control SET held_units=held_units+hold_delta,spent_units=spent_units+spent_delta WHERE singleton=1;",
        "    UPDATE gmi.research_cost_control SET held_units=held_units+hold_delta,spent_units=spent_units+spent_delta,\n"
        "        assessed_units=assessed_units+assessed_delta WHERE singleton=1;",
    ),
    (
        "    UPDATE gmi.research_cost_owners SET held_units=held_units+hold_delta,spent_units=spent_units+spent_delta",
        "    UPDATE gmi.research_cost_owners SET held_units=held_units+hold_delta,spent_units=spent_units+spent_delta,\n"
        "        assessed_units=assessed_units+assessed_delta",
    ),
):
    PROJECT = replace_once(PROJECT, old, new)
