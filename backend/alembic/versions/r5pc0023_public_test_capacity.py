"""Bounded public-test capacity; migration alone never widens adopted coverage."""

import runpy
from collections.abc import Sequence
from pathlib import Path

from alembic import op

revision: str = "r5pc0023"
down_revision: str | Sequence[str] | None = "r5ir0022"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DDL = """
ALTER TABLE gmi.password_revalidation_policy
    DROP CONSTRAINT password_revalidation_policy_daily_users_check,
    ADD CONSTRAINT password_revalidation_policy_daily_users_check
        CHECK(daily_users BETWEEN 1 AND 3000),
    ADD COLUMN coverage text NOT NULL DEFAULT 'allowlist'
        CHECK(coverage IN ('allowlist','application')),
    ADD COLUMN max_inflight integer NOT NULL DEFAULT 1
        CHECK(max_inflight BETWEEN 1 AND 8),
    ADD COLUMN previous_request_id uuid,
    ADD COLUMN capacity_adopted_at timestamptz,
    ADD CONSTRAINT revalidation_capacity_profile CHECK(
        (coverage='allowlist' AND max_inflight=1 AND previous_request_id IS NULL
            AND capacity_adopted_at IS NULL)
        OR (coverage='application' AND required AND daily_users=3000
            AND daily_tokens=24 AND max_inflight=8 AND previous_request_id IS NOT NULL
            AND capacity_adopted_at IS NOT NULL AND isfinite(capacity_adopted_at)));
ALTER TABLE gmi.password_revalidation_budget
    DROP CONSTRAINT password_revalidation_budget_user_count_check,
    ADD CONSTRAINT password_revalidation_budget_user_count_check
        CHECK(user_count BETWEEN 0 AND 3000),
    ADD COLUMN user_alert_70 boolean NOT NULL DEFAULT false,
    ADD COLUMN user_alert_90 boolean NOT NULL DEFAULT false,
    ADD COLUMN token_alert_70 boolean NOT NULL DEFAULT false,
    ADD COLUMN token_alert_90 boolean NOT NULL DEFAULT false;
CREATE INDEX ix_revalidation_pending ON gmi.password_revalidation_requests(deadline)
    WHERE outcome='unknown';
"""

PERMIT = """
CREATE FUNCTION gmi.permit_password_revalidation(p_request uuid,p_kind text)
RETURNS jsonb LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $pc$
DECLARE r gmi.password_revalidation_requests%ROWTYPE;
    p gmi.password_revalidation_policy%ROWTYPE;
    b gmi.password_revalidation_budget%ROWTYPE; stamp timestamptz; today date;
    used integer; ceiling integer; next_at timestamptz;
    seen70 boolean; seen90 boolean; alerts integer[]:=ARRAY[]::integer[];
BEGIN
__REVALIDATION_PRINCIPAL__
    PERFORM gmi.password_policy_lock();
    PERFORM pg_advisory_xact_lock(18417,22);
    SELECT * INTO r FROM gmi.password_revalidation_requests
        WHERE request_id=p_request FOR UPDATE;
    SELECT * INTO p FROM gmi.password_revalidation_policy WHERE singleton=1;
    stamp:=clock_timestamp(); today:=(stamp AT TIME ZONE 'UTC')::date;
    IF r.request_id IS NULL OR NOT p.required OR r.policy_request_id<>p.request_id
        OR r.deadline<=stamp OR r.outcome<>'unknown' OR p_kind NOT IN ('token','user')
        OR p_kind IS NULL
    THEN RETURN jsonb_build_object('outcome','unavailable'); END IF;
    INSERT INTO gmi.password_revalidation_budget(day,next_user_at,next_token_at)
        SELECT today,
            greatest(stamp,coalesce(max(next_user_at),stamp)),
            greatest(stamp,coalesce(max(next_token_at),stamp))
        FROM gmi.password_revalidation_budget WHERE day=today-1
        ON CONFLICT DO NOTHING;
    SELECT * INTO b FROM gmi.password_revalidation_budget WHERE day=today FOR UPDATE;
    stamp:=clock_timestamp();
    IF r.deadline<=stamp
    THEN RETURN jsonb_build_object('outcome','unavailable'); END IF;
    IF p_kind='token' THEN
        used:=b.token_count; ceiling:=p.daily_tokens; next_at:=b.next_token_at;
        seen70:=b.token_alert_70; seen90:=b.token_alert_90;
        IF r.token_permitted THEN
            RETURN jsonb_build_object('outcome','unavailable'); END IF;
    ELSE
        used:=b.user_count; ceiling:=p.daily_users; next_at:=b.next_user_at;
        seen70:=b.user_alert_70; seen90:=b.user_alert_90;
        IF r.user_permitted THEN
            RETURN jsonb_build_object('outcome','unavailable'); END IF;
    END IF;
    IF used>=ceiling THEN RETURN jsonb_build_object('outcome','unavailable'); END IF;
    IF next_at>stamp THEN
        IF p.coverage<>'application' OR next_at>=r.deadline THEN
            RETURN jsonb_build_object('outcome','unavailable'); END IF;
        RETURN jsonb_build_object('outcome','wait',
            'seconds',extract(epoch FROM next_at-stamp));
    END IF;
    used:=used+1;
    IF NOT seen70 AND used*100>=ceiling*70 THEN alerts:=array_append(alerts,70); END IF;
    IF NOT seen90 AND used*100>=ceiling*90 THEN alerts:=array_append(alerts,90); END IF;
    IF p_kind='token' THEN
        UPDATE gmi.password_revalidation_budget SET token_count=used,
            next_token_at=stamp+interval '10 seconds',
            token_alert_70=seen70 OR 70=ANY(alerts),
            token_alert_90=seen90 OR 90=ANY(alerts) WHERE day=today;
        UPDATE gmi.password_revalidation_requests SET token_permitted=true
            WHERE request_id=p_request;
    ELSE
        UPDATE gmi.password_revalidation_budget SET user_count=used,
            next_user_at=stamp+interval '1 second',
            user_alert_70=seen70 OR 70=ANY(alerts),
            user_alert_90=seen90 OR 90=ANY(alerts) WHERE day=today;
        UPDATE gmi.password_revalidation_requests SET user_permitted=true
            WHERE request_id=p_request;
    END IF;
    RETURN jsonb_build_object('outcome','allowed','kind',p_kind,
        'used',used,'limit',ceiling,'alerts',alerts);
END $pc$;
"""

ADOPT = """
CREATE FUNCTION gmi.expand_password_revalidation(p_request uuid,p_expected uuid)
RETURNS jsonb LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $pc$
DECLARE p gmi.password_revalidation_policy%ROWTYPE;
BEGIN
__OPERATOR_GUARD__
    IF p_request IS NULL OR p_expected IS NULL OR p_request=p_expected
    THEN RAISE EXCEPTION 'Capacity adoption request rejected.'; END IF;
    PERFORM pg_advisory_xact_lock(18417,1);
    PERFORM pg_advisory_xact_lock(18417,22);
    IF gmi.research_cost_revision()<>'r5pc0023' OR NOT EXISTS(
        SELECT 1 FROM gmi.password_security_policy WHERE singleton=1 AND active
            AND version='r5-research-idle1800-absolute14400-v2')
    THEN RAISE EXCEPTION 'Capacity adoption requires compensated V2.'; END IF;
    SELECT * INTO p FROM gmi.password_revalidation_policy WHERE singleton=1 FOR UPDATE;
    IF p.coverage='application' THEN
        IF p.request_id IS DISTINCT FROM p_request
            OR p.previous_request_id IS DISTINCT FROM p_expected
        THEN RAISE EXCEPTION 'Capacity adoption conflict.'; END IF;
        RETURN jsonb_build_object('outcome','expanded','request_id',p_request);
    END IF;
    PERFORM singleton FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    IF NOT p.required OR p.request_id IS DISTINCT FROM p_expected
        OR p.coverage<>'allowlist'
        OR EXISTS(SELECT 1 FROM gmi.research_cost_control
            WHERE enabled OR held_units<>0 OR active_count<>0)
        OR EXISTS(SELECT 1 FROM gmi.research_cost_owners
            WHERE held_units<>0 OR active_count<>0)
        OR EXISTS(SELECT 1 FROM gmi.research_cost_operations
            WHERE NOT closed OR NOT slot_released
            OR extraction_state IN ('reserved','dispatched')
            OR synthesis_state IN ('reserved','dispatched'))
        OR (gmi.password_revalidation_state()->>'inflight')::integer<>0
    THEN RAISE EXCEPTION
        'Capacity adoption requires drained closed research and checks.';
    END IF;
    UPDATE gmi.password_revalidation_policy SET coverage='application',
        daily_users=3000,daily_tokens=24,max_inflight=8,previous_request_id=p_expected,
        request_id=p_request,capacity_adopted_at=clock_timestamp() WHERE singleton=1;
    RETURN jsonb_build_object('outcome','expanded','request_id',p_request);
END $pc$;
"""


def _function(source: str, name: str) -> str:
    prefix = "CREATE FUNCTION gmi." + name + "("
    if source.count(prefix) != 1:
        raise ValueError("Frozen capacity predecessor is ambiguous.")
    return prefix + source.split(prefix, 1)[1].split("\nCREATE FUNCTION ", 1)[0]


def upgrade() -> None:
    root = Path(__file__).parent
    prior = runpy.run_path(str(root / "r5ir0022_password_revalidation.py"))
    cost = runpy.run_path(str(root / "r1lm0018_gpt6_luna_policy_transition.py"))
    replace = prior["_replace"]
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute(DDL)
    op.execute("GRANT CREATE ON SCHEMA gmi TO gmi_password_function_owner")
    op.execute("SET LOCAL ROLE gmi_password_function_owner")
    state = _function(prior["FUNCTIONS"], "password_revalidation_state")
    state = replace(state, "CREATE FUNCTION", "CREATE OR REPLACE FUNCTION")
    state = replace(
        state,
        "'daily_tokens',daily_tokens,'request_id',request_id)",
        """'daily_tokens',daily_tokens,'request_id',request_id,
        'coverage',coverage,'max_inflight',max_inflight,
        'capacity_adopted_at',capacity_adopted_at,
        'inflight',(SELECT count(*) FROM gmi.password_revalidation_requests
            WHERE outcome='unknown'
                AND deadline+interval '5 seconds'>clock_timestamp()),
        'usage',(SELECT jsonb_build_object('day',day,'user_count',user_count,
            'token_count',token_count,'user_alert_70',user_alert_70,
            'user_alert_90',user_alert_90,'token_alert_70',token_alert_70,
            'token_alert_90',token_alert_90)
            FROM gmi.password_revalidation_budget
            WHERE day=(clock_timestamp() AT TIME ZONE 'UTC')::date))""",
    )
    op.execute(state)
    op.execute(
        "GRANT EXECUTE ON FUNCTION gmi.password_revalidation_state() "
        "TO gmi_auth_function_owner"
    )
    guard = _function(prior["FUNCTIONS"], "password_revalidation_guard")
    guard = replace(guard, "CREATE FUNCTION", "CREATE OR REPLACE FUNCTION")
    guard = replace(
        guard,
        "p.singleton=1 AND p_owner=ANY(p.owners)",
        "p.singleton=1 AND (p.coverage='application' OR p_owner=ANY(p.owners))",
    )
    op.execute(guard)
    claim = _function(prior["FUNCTIONS"], "claim_password_revalidation")
    claim = replace(claim, "CREATE FUNCTION", "CREATE OR REPLACE FUNCTION")
    claim = replace(
        claim,
        "OR p_owner IS NULL OR NOT p_owner=ANY(p.owners)",
        "OR p_owner IS NULL OR (p.coverage='allowlist' AND NOT p_owner=ANY(p.owners))",
    )
    claim = replace(
        claim,
        "-- This finite tenant-wide mutex deliberately admits only one HTTP task.",
        "-- Serialize short admission decisions; no lock crosses supplier I/O.",
    )
    claim = replace(
        claim,
        """    IF EXISTS(SELECT 1 FROM gmi.password_revalidation_requests
        WHERE deadline+interval '5 seconds'>checked)
        OR EXISTS(SELECT 1 FROM gmi.password_revalidation_requests
            WHERE request_id=p_request)
    THEN RETURN jsonb_build_object('outcome','busy'); END IF;""",
        """    IF p.coverage='application' THEN
        SELECT request_id INTO prior FROM gmi.password_revalidation_requests
            WHERE external_identity_id=i.external_identity_id
                AND policy_request_id=p.request_id AND outcome='unknown'
                AND deadline+interval '5 seconds'>checked
            ORDER BY started_at DESC LIMIT 1;
        IF FOUND THEN
            RETURN (SELECT jsonb_build_object('outcome','pending',
                'request_id',request_id,'deadline',deadline)
                FROM gmi.password_revalidation_requests WHERE request_id=prior);
        END IF;
        IF (SELECT count(*) FROM gmi.password_revalidation_requests
            WHERE outcome='unknown' AND deadline+interval '5 seconds'>checked)
                >=p.max_inflight
        THEN RETURN jsonb_build_object('outcome','busy'); END IF;
    ELSIF EXISTS(SELECT 1 FROM gmi.password_revalidation_requests
        WHERE deadline+interval '5 seconds'>checked)
    THEN RETURN jsonb_build_object('outcome','busy'); END IF;
    IF EXISTS(SELECT 1 FROM gmi.password_revalidation_requests
        WHERE request_id=p_request)
    THEN RETURN jsonb_build_object('outcome','unavailable'); END IF;""",
    )
    op.execute(claim.replace("__REVALIDATION_PRINCIPAL__", prior["PRINCIPAL"]))
    op.execute("DROP FUNCTION gmi.permit_password_revalidation(uuid,text)")
    op.execute(PERMIT.replace("__REVALIDATION_PRINCIPAL__", prior["PRINCIPAL"]))
    op.execute(
        "REVOKE ALL ON FUNCTION gmi.permit_password_revalidation(uuid,text) FROM PUBLIC"
    )
    op.execute(
        "GRANT EXECUTE ON FUNCTION gmi.permit_password_revalidation(uuid,text) "
        "TO gmi_password_revalidation_runtime"
    )
    op.execute("SET LOCAL ROLE gmi_auth_function_owner")
    # Preserve the frozen adoption body and all its guards; only admit the
    # additive revision and raised ceiling. Unexpected predecessor text aborts.
    op.execute("""
DO $legacy$ DECLARE body text; revision_guard text:='<>' || quote_literal('r5ir0022');
    ceiling_guard text:='p_users NOT BETWEEN 1 AND 1000';
BEGIN
    SELECT pg_get_functiondef(
        'gmi.adopt_password_revalidation(uuid,text,text,text,text,text,text,text,text,uuid[],integer,integer)'
        ::regprocedure) INTO body;
    IF (length(body)-length(replace(body,revision_guard,'')))<>length(revision_guard)
        OR (length(body)-length(replace(body,ceiling_guard,'')))<>length(ceiling_guard)
    THEN RAISE EXCEPTION 'Frozen capacity adoption predecessor is ambiguous.'; END IF;
    body:=replace(body,revision_guard,
        ' NOT IN (' || quote_literal('r5ir0022') || ','
        || quote_literal('r5pc0023') || ')');
    body:=replace(body,ceiling_guard,'p_users NOT BETWEEN 1 AND 3000');
    EXECUTE body;
END $legacy$;
""")
    op.execute(ADOPT.replace("__OPERATOR_GUARD__", cost["OPERATOR_GUARD"]))
    op.execute(
        "REVOKE ALL ON FUNCTION gmi.expand_password_revalidation(uuid,uuid) FROM PUBLIC"
    )
    op.execute(
        "GRANT EXECUTE ON FUNCTION gmi.expand_password_revalidation(uuid,uuid) "
        "TO gmi_operator_runtime"
    )
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute("REVOKE CREATE ON SCHEMA gmi FROM gmi_password_function_owner")


def downgrade() -> None:
    raise RuntimeError("Public-test password capacity requires closed forward repair.")
