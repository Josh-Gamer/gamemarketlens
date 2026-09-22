"""Phase 6G R1/R4: closed, one-way GPT-6 Luna cost-policy transition.

Revision ID: r1lm0018
Revises: r5ps0017
"""

from collections.abc import Sequence

from alembic import op

revision: str = "r1lm0018"
down_revision: str | Sequence[str] | None = "r5ps0017"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TRANSITION_SIGNATURE = "gmi.transition_research_cost_policy(uuid,jsonb,jsonb)"
INSPECT_SIGNATURE = "gmi.inspect_research_cost_transition(uuid,jsonb,jsonb)"

# These are the complete frozen R3 and approved successor policies. JSONB equality
# makes this a single named transition, not a general policy-editing interface.
OLD_POLICY = """
{
  "version": "r3-hades-igdb-luna-2026-09-15-v1",
  "model": "gpt-5.6-luna",
  "currency": "USD",
  "unit": "usd_nano",
  "synthetic": false,
  "bound_method": "responses-full-context-v1",
  "settlement": "openai-direct-luna-standard-2026-09-14",
  "input_ceiling": 1050000,
  "extraction_output": 4096,
  "synthesis_output": 6144,
  "request_bytes": 262144,
  "input_rate": 500,
  "cached_input_rate": 40,
  "output_rate": 1800,
  "service_tier": "default",
  "source_policy": "existing-free-sources-v1"
}
"""
NEW_POLICY = """
{
  "version": "r1r4-gpt6-luna-2026-09-23-v1",
  "model": "gpt-6-luna",
  "currency": "USD",
  "unit": "usd_nano",
  "synthetic": false,
  "bound_method": "responses-full-context-v1",
  "settlement": "openai-direct-gpt6-luna-standard-2026-09-23-v1",
  "input_ceiling": 1050000,
  "extraction_output": 4096,
  "synthesis_output": 6144,
  "request_bytes": 262144,
  "input_rate": 250,
  "cached_input_rate": 20,
  "output_rate": 750,
  "service_tier": "default",
  "source_policy": "existing-free-sources-v1"
}
"""

DDL = """
CREATE TABLE gmi.research_cost_policy_transitions (
    request_id uuid PRIMARY KEY,
    old_policy jsonb NOT NULL CHECK (jsonb_typeof(old_policy)='object'
        AND octet_length(old_policy::text)<=8192),
    new_policy jsonb NOT NULL CHECK (jsonb_typeof(new_policy)='object'
        AND octet_length(new_policy::text)<=8192),
    old_sha256 text NOT NULL CHECK (old_sha256 ~ '^[0-9a-f]{64}$'),
    new_sha256 text NOT NULL CHECK (new_sha256 ~ '^[0-9a-f]{64}$'),
    actor_sha256 text NOT NULL CHECK (actor_sha256 ~ '^[0-9a-f]{64}$'),
    receipt jsonb NOT NULL CHECK (jsonb_typeof(receipt)='object'
        AND octet_length(receipt::text)<=2048),
    occurred_at timestamptz NOT NULL CHECK (isfinite(occurred_at))
);
ALTER TABLE gmi.research_cost_policy_transitions ENABLE ROW LEVEL SECURITY;
ALTER TABLE gmi.research_cost_policy_transitions FORCE ROW LEVEL SECURITY;
REVOKE ALL ON gmi.research_cost_policy_transitions FROM PUBLIC;
GRANT SELECT,INSERT ON gmi.research_cost_policy_transitions
    TO gmi_auth_function_owner;
CREATE POLICY research_cost_transition_read ON
    gmi.research_cost_policy_transitions FOR SELECT
    TO gmi_auth_function_owner USING(true);
CREATE POLICY research_cost_transition_insert ON
    gmi.research_cost_policy_transitions FOR INSERT
    TO gmi_auth_function_owner WITH CHECK(true);
"""

# session_user is the bounded operator login, never a claimed name supplied by
# the caller. The capability is inherited, non-admin and cannot be SET ROLE.
OPERATOR_GUARD = """
    IF NOT EXISTS (SELECT 1 FROM pg_catalog.pg_roles r
        WHERE r.rolname=session_user AND r.rolcanlogin AND NOT
        (r.rolsuper OR r.rolcreatedb OR r.rolcreaterole OR r.rolreplication
         OR r.rolbypassrls))
       OR (SELECT count(*) FROM pg_catalog.pg_auth_members m
           JOIN pg_catalog.pg_roles r ON r.oid=m.member
           WHERE r.rolname IN (session_user,'gmi_operator_runtime')) <> 1
       OR NOT EXISTS (SELECT 1 FROM pg_catalog.pg_auth_members m
           JOIN pg_catalog.pg_roles r ON r.oid=m.member
           JOIN pg_catalog.pg_roles c ON c.oid=m.roleid
           WHERE r.rolname=session_user AND c.rolname='gmi_operator_runtime'
             AND m.inherit_option AND NOT m.set_option AND NOT m.admin_option)
    THEN RAISE EXCEPTION 'Research cost transition unavailable.'; END IF;
"""

TRANSITION = """
CREATE FUNCTION gmi.transition_research_cost_policy(
    p_request uuid,p_old jsonb,p_new jsonb
) RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE
SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp
AS $r1lm_transition$
DECLARE
    control gmi.research_cost_control%ROWTYPE;
    prior gmi.research_cost_policy_transitions%ROWTYPE;
    result jsonb;
    old_hash text;
    new_hash text;
    actor_hash text;
BEGIN
__OPERATOR_GUARD__
    IF p_request IS NULL OR p_old IS DISTINCT FROM '__OLD_POLICY__'::jsonb
       OR p_new IS DISTINCT FROM '__NEW_POLICY__'::jsonb
    THEN RAISE EXCEPTION 'Research cost transition unavailable.'; END IF;
    -- R5's shared policy barrier precedes the cost control row. Configure's
    -- advisory key precedes the same row; no provider or user IO occurs here.
    PERFORM gmi.password_policy_lock();
    PERFORM pg_advisory_xact_lock(18413,14);
    SELECT * INTO control FROM gmi.research_cost_control
        WHERE singleton=1 FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION
        'Research cost transition unavailable.'; END IF;
    SELECT * INTO prior FROM gmi.research_cost_policy_transitions
        WHERE request_id=p_request;
    IF FOUND THEN
        IF prior.old_policy IS DISTINCT FROM p_old
           OR prior.new_policy IS DISTINCT FROM p_new
           OR control.policy IS DISTINCT FROM p_new
        THEN RAISE EXCEPTION 'Research cost transition conflict.'; END IF;
        RETURN prior.receipt;
    END IF;
    IF control.enabled IS DISTINCT FROM false
       OR control.policy IS DISTINCT FROM p_old
       OR control.held_units<>0 OR control.active_count<>0
       OR EXISTS (SELECT 1 FROM gmi.research_cost_owners a
           WHERE a.held_units<>0 OR a.active_count<>0
              OR a.spent_units IS DISTINCT FROM COALESCE((
                  SELECT sum(COALESCE(o.extraction_spent,0)
                           + COALESCE(o.synthesis_spent,0))
                  FROM gmi.research_cost_operations o
                  WHERE o.owner_user_id=a.owner_user_id),0))
       OR EXISTS (SELECT 1 FROM gmi.research_cost_operations o
           WHERE NOT o.closed OR NOT o.slot_released
              OR o.extraction_state IN ('reserved','dispatched')
              OR o.synthesis_state IN ('reserved','dispatched'))
       OR control.spent_units IS DISTINCT FROM COALESCE((
           SELECT sum(COALESCE(o.extraction_spent,0)
                    + COALESCE(o.synthesis_spent,0))
           FROM gmi.research_cost_operations o),0)
    THEN RAISE EXCEPTION 'Research cost transition unavailable.'; END IF;
    old_hash := encode(sha256(convert_to(p_old::text,'UTF8')),'hex');
    new_hash := encode(sha256(convert_to(p_new::text,'UTF8')),'hex');
    actor_hash := encode(sha256(convert_to(session_user::text,'UTF8')),'hex');
    result := jsonb_build_object(
        'outcome','transitioned','request_id',p_request,
        'old_sha256',old_hash,'new_sha256',new_hash,
        'actor_sha256',actor_hash,'spent_units',control.spent_units,'held_units',control.held_units,
        'active_count',control.active_count,'limit_units',control.limit_units,
        'max_active',control.max_active,'enabled',false);
    UPDATE gmi.research_cost_control SET policy=p_new
        WHERE singleton=1 AND policy=p_old AND enabled=false;
    IF NOT FOUND THEN RAISE EXCEPTION
        'Research cost transition unavailable.'; END IF;
    INSERT INTO gmi.research_cost_policy_transitions
        (request_id,old_policy,new_policy,old_sha256,new_sha256,
         actor_sha256,receipt,occurred_at)
    VALUES(p_request,p_old,p_new,old_hash,new_hash,
           actor_hash,result,clock_timestamp());
    RETURN result;
END;
$r1lm_transition$;
"""

INSPECT = """
CREATE FUNCTION gmi.inspect_research_cost_transition(
    p_request uuid,p_old jsonb,p_new jsonb
) RETURNS jsonb LANGUAGE plpgsql STABLE PARALLEL UNSAFE
SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp
AS $r1lm_inspect$
DECLARE
    prior gmi.research_cost_policy_transitions%ROWTYPE;
    current_policy jsonb;
BEGIN
__OPERATOR_GUARD__
    IF p_request IS NULL OR p_old IS DISTINCT FROM '__OLD_POLICY__'::jsonb
       OR p_new IS DISTINCT FROM '__NEW_POLICY__'::jsonb
    THEN RAISE EXCEPTION 'Research cost transition unavailable.'; END IF;
    SELECT * INTO prior FROM gmi.research_cost_policy_transitions
        WHERE request_id=p_request;
    SELECT policy INTO current_policy FROM gmi.research_cost_control
        WHERE singleton=1;
    IF prior.request_id IS NOT NULL THEN
        IF prior.old_policy IS DISTINCT FROM p_old
           OR prior.new_policy IS DISTINCT FROM p_new
        THEN RAISE EXCEPTION 'Research cost transition conflict.'; END IF;
        IF current_policy IS DISTINCT FROM p_new THEN
            RETURN jsonb_build_object('outcome','unknown','request_id',p_request);
        END IF;
        RETURN prior.receipt;
    END IF;
    IF current_policy IS NOT DISTINCT FROM p_old THEN
        RETURN jsonb_build_object('outcome','not_committed',
            'request_id',p_request);
    END IF;
    RETURN jsonb_build_object('outcome','unknown','request_id',p_request);
END;
$r1lm_inspect$;
"""


def _fixed_sql(source: str) -> str:
    for marker, replacement in (
        ("__OPERATOR_GUARD__", OPERATOR_GUARD),
        ("__OLD_POLICY__", OLD_POLICY),
        ("__NEW_POLICY__", NEW_POLICY),
    ):
        if source.count(marker) != 1:
            raise ValueError("Frozen transition SQL marker is ambiguous.")
        source = source.replace(marker, replacement)
    return source


def upgrade() -> None:
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute(DDL)
    op.execute("SET LOCAL ROLE gmi_auth_function_owner")
    for body, signature in (
        (TRANSITION, TRANSITION_SIGNATURE),
        (INSPECT, INSPECT_SIGNATURE),
    ):
        op.execute(_fixed_sql(body))
        op.execute(f"REVOKE ALL ON FUNCTION {signature} FROM PUBLIC")
        op.execute(f"GRANT EXECUTE ON FUNCTION {signature} TO gmi_operator_runtime")
    op.execute("SET LOCAL ROLE gmi_schema_owner")


def downgrade() -> None:
    # An applied receipt and policy change cannot be undone without replacing
    # financial authority. Even an empty successor is an explicit forward path.
    raise RuntimeError("GPT-6 cost transition requires reviewed forward repair.")
