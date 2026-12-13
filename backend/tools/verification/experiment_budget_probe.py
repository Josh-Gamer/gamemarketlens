"""A second synthetic budget on the unmodified admission and ledger SQL.

A simulated previous UTC-day posting tests the no-reset predicate. No
system or database clock is changed. This is not a real midnight run.
"""

from __future__ import annotations

import sys
from datetime import UTC, datetime
from hashlib import sha256

from game_market_intel.research_reports.quality_pair.experiment_batch import charges
from game_market_intel.research_reports.quality_pair.experiment_budget import (
    DailyCeiling,
)
from tools.verification.experiment_admission_probe import _TEST, registration, scenario

_BOUNDARY = r"""
SET test.max='1000';
SET ROLE gmi_schema_owner;
UPDATE gmi.research_cost_owners SET limit_units=30000000000;
UPDATE gmi.research_cost_control SET limit_units=30000000000;
SET ROLE gmi_auth_function_owner;
SELECT public.act('enter',1);
INSERT INTO gmi.evaluation_positions
  SELECT md5('study/1/'||i)::uuid, md5('ticket')::uuid,i,
     md5('study/sample/1')::uuid,i,repeat('e',64),repeat('d',64)
  FROM generate_series(1,2) i;
SELECT public.step('study',1,1,'reserve');
SELECT public.step('study',1,1,'dispatch');
SELECT public.step('study',1,1,'bind');
SELECT public.step('study',1,1,'settle');
SELECT public.step('study',1,2,'reserve','',true);
DO $check$
BEGIN
  IF (SELECT count(*) FROM gmi.evaluation_holds)<>1 OR
     (SELECT count(*) FROM gmi.evaluation_postings)<>2 OR
     (SELECT count(*) FROM gmi.evaluation_results WHERE consumed=15000)<>1
  THEN RAISE EXCEPTION 'tight phase leaked spend'; END IF;
END
$check$;
SELECT 'different pinned daily amount and tighter phase rejected next hold';

-- The prior-day fixture is isolated from the live-ticket checks above.
-- Feed the actual cost guard prior charges from outside the current day.
SET timezone='UTC';
DO $past$
DECLARE
    who uuid:=md5('owner')::uuid;
    trial uuid:=md5('trial')::uuid;
    key uuid; member uuid; task uuid;
    cfg jsonb; cut text; price bigint:=##PRICE##;
    today timestamptz:=current_date::timestamptz;
    proof text; subject uuid;
BEGIN
    FOREACH cut IN ARRAY ARRAY['total','research','phase','operation','exact'] LOOP
        key:=md5('prior/'||cut)::uuid;
        member:=md5('member/'||cut)::uuid;
        task:=md5('prior/ticket/'||cut)::uuid;
        proof:=encode(sha256(convert_to(cut,'UTF8')),'hex');
        cfg:='##BUDGET##'::jsonb || jsonb_build_object(
            'study',key,'samples',jsonb_build_array(member),
            'approval',proof,'daily',NULL,'research',5657852000::bigint,
            'review',4591368000::bigint,'total',10249220000::bigint);
        cfg:=jsonb_set(cfg,'{phases,0}',to_jsonb(price+15000));
        IF cut='total' THEN
            cfg:=jsonb_set(cfg,'{total}',to_jsonb(price+14999));
        ELSIF cut='research' THEN
            cfg:=jsonb_set(cfg,'{research}',to_jsonb(price+14999));
            cfg:=jsonb_set(cfg,'{total}',to_jsonb(price+14999+4591368000));
        ELSIF cut='phase' THEN
            cfg:=jsonb_set(cfg,'{phases,0}',to_jsonb(price+14999));
        ELSIF cut='operation' THEN
            cfg:=jsonb_set(cfg,'{items,1}',to_jsonb(price-1));
        END IF;
        INSERT INTO gmi.evaluation_rosters VALUES(key,who,trial,proof,
            ARRAY[member],5657852000,4591368000,today-interval '1 hour',
            today+interval '2 hours',NULL,NULL,cfg);
        INSERT INTO gmi.evaluation_source_windows VALUES(member,key,who,trial,
            proof,proof,today-interval '1 hour',today+interval '2 hours',
            today-interval '1 hour',today);
        INSERT INTO gmi.evaluation_tickets VALUES(task,key,1,proof,
            today-interval '1 hour',today+interval '2 hours',NULL);
        subject:=md5('prior/operation/'||cut)::uuid;
        INSERT INTO gmi.evaluation_positions
            VALUES(subject,task,1,member,1,proof,proof);
        INSERT INTO gmi.evaluation_results
            VALUES(subject,'answered',15000,today-interval '1 second',
                '{"synthetic":true}',proof);
        IF gmi.evaluation_within(who,key,member,2,price)
             IS DISTINCT FROM (cut='exact')
        THEN RAISE EXCEPTION 'cross-day allowance differs'; END IF;
    END LOOP;
END
$past$;
SELECT 'previous day retained for item, phase, category and study ceilings';
SETUP
ps <<'READBACK'
SET ROLE gmi_auth_function_owner;
SELECT public.session_fixture();
DO $audit$
BEGIN
    IF EXISTS (SELECT FROM gmi.evaluation_holds WHERE operation=md5('study/1/2')::uuid)
        OR (SELECT count(*) FROM gmi.evaluation_postings)<>2
    THEN RAISE EXCEPTION 'rejected liability'; END IF;
END
$audit$;
SELECT 'independent second-budget rejection readback passed';
READBACK
"""


def probe() -> bytes:
    record = registration(datetime.now(UTC))
    price = charges()[1]
    alt = record.budget.model_copy(
        update={
            "daily": DailyCeiling(
                version="controlled-day-v1",
                receipt=sha256(b"second-day").hexdigest(),
                nano=22000000000,
            ),
            "phases": (price + 14999, *record.budget.phases[1:]),
        }
    )
    alternate = record.model_copy(update={"budget": alt})
    common, marker, _ = _TEST.partition("SET test.max='1000';")
    if not marker or alternate.seal == record.seal:
        raise ValueError("Synthetic budget not changed.")
    return scenario(alternate, common + _BOUNDARY.replace("##PRICE##", str(price)))


if __name__ == "__main__":
    if len(sys.argv) != 1 or sys.stdout.isatty():
        raise SystemExit("Use an empty offline test container.")
    sys.stdout.buffer.write(probe())
