"""SC172. One atomic risk transfer separate from executor isolation.

No replacement posting, settlement or change to dispatch state. The historical
hold remains evidence. Only its matching assessment can offset it. No runtime
role can create, update or remove an assessment after this transaction.
"""

import json
import re
from dataclasses import dataclass
from datetime import date
from uuid import UUID

from sqlalchemy import Connection, text

from game_market_intel.research_reports.quality_pair.experiment_panel_risk import UNIT
from game_market_intel.storage.postgresql import intake_upgrade

STORAGE = f"""
CREATE TABLE gmi.evaluation_panel_assessments (
    operation uuid PRIMARY KEY REFERENCES gmi.evaluation_panel_isolations(operation),
    singleton integer NOT NULL UNIQUE CHECK(singleton BETWEEN 1 AND 5),
    owner_id uuid NOT NULL REFERENCES gmi.users(user_id),
    account_day date NOT NULL CHECK(isfinite(account_day)),
    units bigint NOT NULL CHECK(units={UNIT}),
    assessed_at timestamptz NOT NULL CHECK(isfinite(assessed_at)),
    decision_pin text NOT NULL CHECK(decision_pin ~ '^[a-f0-9]{{64}}$'
        AND decision_pin<>repeat('0',64)),
    before_balances jsonb NOT NULL,
    after_balances jsonb NOT NULL
);
ALTER TABLE gmi.evaluation_panel_assessments ENABLE ROW LEVEL SECURITY;
ALTER TABLE gmi.evaluation_panel_assessments FORCE ROW LEVEL SECURITY;
REVOKE ALL ON gmi.evaluation_panel_assessments FROM PUBLIC;
GRANT SELECT ON gmi.evaluation_panel_assessments TO gmi_auth_function_owner;
CREATE POLICY evaluation_assessment_read ON gmi.evaluation_panel_assessments
    FOR SELECT TO gmi_auth_function_owner USING (true);
"""

# Re-establish the exact signed row order and two UTC days under the same locks
# as the migration. Validate the final three-book proof before yielding control
# to the caller. Any exception aborts the entire transfer, including the ACL.
_TRANSFER = f"""
SET LOCAL ROLE gmi_schema_owner;
GRANT INSERT ON gmi.evaluation_panel_assessments TO gmi_auth_function_owner;
CREATE POLICY evaluation_assessment_write ON gmi.evaluation_panel_assessments
    FOR INSERT TO gmi_auth_function_owner WITH CHECK (
        decision_pin=current_setting('gmi.transfer_decision')
        AND owner_id=current_setting('app.current_user_id')::uuid);
SET LOCAL ROLE gmi_auth_function_owner;
DO $transfer$
DECLARE
    u uuid:=current_setting('app.current_user_id')::uuid;
    pin text:=current_setting('gmi.transfer_decision');
    approved jsonb:=current_setting('gmi.transfer_rows')::jsonb;
    opening gmi.evaluation_panel_isolations%ROWTYPE;
    latest gmi.evaluation_panel_isolations%ROWTYPE;
    r record; n integer; prev jsonb; following jsonb; expected jsonb;
    amount constant bigint:={UNIT};
BEGIN
    SELECT * INTO STRICT opening FROM gmi.evaluation_panel_isolations WHERE singleton=1;
    SELECT * INTO STRICT latest FROM gmi.evaluation_panel_isolations
        WHERE singleton=5 AND xmin<>pg_current_xact_id()::xid;
    IF u IS DISTINCT FROM latest.owner_id
        OR gmi.lock_daily_product_execution(u) IS NOT TRUE
        OR EXISTS (TABLE gmi.evaluation_panel_assessments)
        OR EXISTS (SELECT FROM gmi.evaluation_panel_isolations
                   WHERE decision_pin=pin OR owner_id<>u)
        OR EXISTS (SELECT FROM gmi.evaluation_tickets WHERE stopped IS NULL)
        OR EXISTS (SELECT FROM gmi.evaluation_panel_r2 WHERE singleton=11)
        OR NOT EXISTS (SELECT FROM gmi.evaluation_panel_preview
            WHERE singleton=7 AND owner_id=u AND old_seal=latest.seal
              AND decision=latest.decision_pin AND cutoff>clock_timestamp())
        OR NOT EXISTS (SELECT FROM gmi.product_queue_control
                       WHERE singleton=1 AND NOT accepting AND NOT claiming)
        OR EXISTS (SELECT FROM gmi.research_cost_owners
            WHERE owner_user_id<>u AND (active_count<>0 OR held_units<>0))
    THEN RAISE EXCEPTION 'Different transfer scope'; END IF;

    IF (SELECT jsonb_agg(jsonb_build_array(i.operation,i.account_day,
               i.contact,i.seal,i.decision_pin) ORDER BY i.singleton)
            FROM gmi.evaluation_panel_isolations i) IS DISTINCT FROM approved
    THEN RAISE EXCEPTION 'Original order mismatch' USING ERRCODE='B1722'; END IF;

    PERFORM 1 FROM gmi.research_cost_control WHERE singleton=1
        AND NOT enabled AND active_count=0 AND held_units=5*amount FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Site changed'; END IF;
    IF (SELECT sum(assessed_units) FROM gmi.research_cost_owners)
        IS DISTINCT FROM (SELECT assessed_units FROM gmi.research_cost_control
                          WHERE singleton=1)
    THEN RAISE EXCEPTION 'Site assessment mismatch' USING ERRCODE='B1723'; END IF;
    PERFORM 1 FROM gmi.evaluation_holds h WHERE NOT EXISTS (
        SELECT FROM gmi.evaluation_results x WHERE x.operation=h.operation) FOR UPDATE;
    GET DIAGNOSTICS n = ROW_COUNT;
    IF n<>5 THEN RAISE EXCEPTION 'Different unsettled operations'; END IF;
    PERFORM 1 FROM gmi.research_cost_owners WHERE owner_user_id=u
        AND active_count=0 AND held_units=5*amount FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Owner changed'; END IF;
    PERFORM 1 FROM gmi.daily_product_days WHERE owner_user_id=u AND day IN
        (SELECT account_day FROM gmi.evaluation_panel_isolations)
        ORDER BY day FOR UPDATE;
    GET DIAGNOSTICS n = ROW_COUNT;
    IF n<>2 THEN RAISE EXCEPTION 'Original days missing'; END IF;
    IF EXISTS (
        SELECT FROM (
            SELECT DISTINCT ON (account_day) account_day,after_balances
            FROM gmi.evaluation_panel_isolations
            ORDER BY account_day,singleton DESC
        ) day_end WHERE gmi.evaluation_balances(u,day_end.account_day)->2
            IS DISTINCT FROM day_end.after_balances->2
    ) THEN RAISE EXCEPTION 'Original day mismatch' USING ERRCODE='B1721'; END IF;
    IF gmi.evaluation_balances(u,latest.account_day)
           IS DISTINCT FROM latest.after_balances OR EXISTS (
        SELECT FROM gmi.evaluation_panel_isolations i
        JOIN gmi.evaluation_holds h USING(operation)
        LEFT JOIN gmi.evaluation_results x USING(operation)
        WHERE x.operation IS NOT NULL OR h.response_id IS NOT NULL
           OR h.account_day<>i.account_day OR h.dispatched IS NULL)
    THEN RAISE EXCEPTION 'Changed original books'; END IF;

    FOR r IN SELECT * FROM gmi.evaluation_panel_isolations ORDER BY singleton LOOP
        prev:=gmi.evaluation_balances(u,r.account_day);
        UPDATE gmi.research_cost_control
            SET held_units=held_units-amount,assessed_units=assessed_units+amount
            WHERE singleton=1 AND held_units>=amount AND NOT enabled AND active_count=0;
        IF NOT FOUND THEN RAISE EXCEPTION 'Site guard'; END IF;
        UPDATE gmi.research_cost_owners
            SET held_units=held_units-amount,assessed_units=assessed_units+amount
            WHERE owner_user_id=u AND held_units>=amount AND active_count=0;
        IF NOT FOUND THEN RAISE EXCEPTION 'Owner guard'; END IF;
        UPDATE gmi.daily_product_days d
           SET usage=d.usage || jsonb_build_object(
              'held_units',(d.usage->>'held_units')::bigint-amount,
              'assessed_units',coalesce((d.usage->>'assessed_units')::bigint,0)+amount)
           WHERE d.owner_user_id=u AND d.day=r.account_day
             AND (d.usage->>'held_units')::bigint>=amount;
        IF NOT FOUND THEN RAISE EXCEPTION 'Original day guard'; END IF;
        following:=gmi.evaluation_balances(u,r.account_day);
        expected:=prev;
        FOR k IN 0..2 LOOP
            expected:=jsonb_set(jsonb_set(expected,ARRAY[k::text,'0'],
              to_jsonb((prev->k->>0)::bigint-amount)),ARRAY[k::text,'2'],
              to_jsonb((prev->k->>2)::bigint+amount));
        END LOOP;
        IF following IS DISTINCT FROM expected
        THEN RAISE EXCEPTION 'Different risk transfer'; END IF;
        INSERT INTO gmi.evaluation_panel_assessments
            (operation,singleton,owner_id,account_day,units,assessed_at,
             decision_pin,before_balances,after_balances)
        VALUES (r.operation,r.singleton,u,r.account_day,amount,clock_timestamp(),
                pin,prev,following);
    END LOOP;
    IF (SELECT sum(assessed_units) FROM gmi.research_cost_owners)
        IS DISTINCT FROM (SELECT assessed_units FROM gmi.research_cost_control
                          WHERE singleton=1)
    THEN RAISE EXCEPTION 'Post-transfer mismatch' USING ERRCODE='B1724'; END IF;
    IF gmi.evaluation_panel_isolated(u,opening.study,opening.ticket) IS NOT TRUE
       OR gmi.evaluation_blocks_unknown(u,opening.study,opening.ticket)->>'decision'
           IS DISTINCT FROM latest.decision_pin
    THEN RAISE EXCEPTION 'Unverified assessed history'; END IF;
END
$transfer$;
SET LOCAL ROLE gmi_schema_owner;
DROP POLICY evaluation_assessment_write ON gmi.evaluation_panel_assessments;
REVOKE INSERT ON gmi.evaluation_panel_assessments FROM gmi_auth_function_owner;
RESET ROLE;
"""


@dataclass(frozen=True, slots=True, repr=False)
class Original:
    operation: UUID
    day: date
    contact: UUID
    seal: str
    isolation: str


def _approved(owner: UUID, decision: str, rows: tuple[Original, ...]) -> str:
    if (
        type(rows) is not tuple
        or len(rows) != 5
        or any(type(r) is not Original for r in rows)
    ):
        raise ValueError("Expected five approved exposures.")
    ids = [owner, *(r.operation for r in rows), *(r.contact for r in rows)]
    pins = [decision, *(r.seal for r in rows), *(r.isolation for r in rows)]
    if (
        any(type(x) is not UUID or x.int == 0 for x in ids)
        or len(set(ids)) != len(ids)
        or any(
            type(s) is not str or not re.fullmatch("[a-f0-9]{64}", s) or s == "0" * 64
            for s in pins
        )
        or len(set(pins)) != len(pins)
        or any(type(r.day) is not date for r in rows)
        or not rows[0].day == rows[1].day < rows[2].day == rows[3].day == rows[4].day
    ):
        raise ValueError("Different exposure binding.")
    return json.dumps(
        [
            [str(r.operation), r.day.isoformat(), str(r.contact), r.seal, r.isolation]
            for r in rows
        ]
    )


def assess(
    c: Connection, owner: UUID, decision: str, rows: tuple[Original, ...]
) -> None:
    """Called only on a separate controlled maintenance ticket, never at startup."""
    from game_market_intel.storage.postgresql.panel_renewal_catalog import admit_catalog
    from game_market_intel.storage.postgresql.panel_renewal_upgrade import (
        require_closed,
    )

    payload = _approved(owner, decision, rows)
    if not c.in_transaction():
        raise ValueError("Explicit maintenance transaction required.")
    admit_catalog(c)
    intake_upgrade.lock_controls(c)
    require_closed(c)
    c.execute(
        text(
            "SELECT set_config('app.current_user_id',:owner,true),"
            "set_config('gmi.transfer_rows',:approved,true),"
            "set_config('gmi.transfer_decision',:decision,true)"
        ),
        {"owner": str(owner), "approved": payload, "decision": decision},
    )
    c.exec_driver_sql(_TRANSFER, execution_options={"no_parameters": True})
