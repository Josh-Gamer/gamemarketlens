"""Bounded research reservations and settlement; no policy or positive quota seed.

Revision ID: g18m0014
Revises: g17aj0013
"""

from collections.abc import Sequence

from alembic import op

revision: str = "g18m0014"
down_revision: str | Sequence[str] | None = "g17aj0013"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

REVISION_SIGNATURE = "gmi.research_cost_revision()"
REVISION_FUNCTION = """
CREATE FUNCTION gmi.research_cost_revision() RETURNS text
LANGUAGE sql STABLE PARALLEL UNSAFE SECURITY DEFINER
SET search_path = pg_catalog, gmi, pg_temp
AS $g18m_revision$
    SELECT CASE WHEN count(version_num)=1 THEN min(version_num) ELSE NULL END
    FROM public.gmi_alembic_version
$g18m_revision$;
"""
TABLES = (
    "research_cost_control",
    "research_cost_owners",
    "research_cost_operations",
)
COMMAND_SIGNATURE = "gmi.research_cost_command(uuid,uuid,text,text,jsonb,bigint)"
CONFIGURE_SIGNATURE = (
    "gmi.configure_research_cost(jsonb,bigint,integer,boolean,"
    "uuid,bigint,integer,boolean)"
)

DDL = """
CREATE TABLE gmi.research_cost_control (
    singleton smallint PRIMARY KEY CHECK (singleton = 1),
    policy jsonb NOT NULL CHECK (jsonb_typeof(policy) = 'object' AND
        octet_length(policy::text) <= 8192),
    enabled boolean NOT NULL DEFAULT false,
    limit_units bigint NOT NULL CHECK (limit_units BETWEEN 0 AND 9000000000000000),
    spent_units bigint NOT NULL DEFAULT 0 CHECK (spent_units >= 0),
    held_units bigint NOT NULL DEFAULT 0 CHECK (held_units >= 0),
    active_count integer NOT NULL DEFAULT 0 CHECK (active_count >= 0),
    max_active integer NOT NULL CHECK (max_active BETWEEN 1 AND 16),
    CHECK (spent_units + held_units <= limit_units),
    CHECK (active_count <= max_active)
);
CREATE TABLE gmi.research_cost_owners (
    owner_user_id uuid PRIMARY KEY REFERENCES gmi.users(user_id) ON DELETE RESTRICT,
    eligible boolean NOT NULL DEFAULT false,
    limit_units bigint NOT NULL CHECK (limit_units BETWEEN 0 AND 9000000000000000),
    spent_units bigint NOT NULL DEFAULT 0 CHECK (spent_units >= 0),
    held_units bigint NOT NULL DEFAULT 0 CHECK (held_units >= 0),
    active_count integer NOT NULL DEFAULT 0 CHECK (active_count >= 0),
    max_active integer NOT NULL CHECK (max_active BETWEEN 1 AND 4),
    CHECK (spent_units + held_units <= limit_units),
    CHECK (active_count <= max_active)
);
CREATE TABLE gmi.research_cost_operations (
    operation_id uuid PRIMARY KEY,
    owner_user_id uuid NOT NULL REFERENCES
        gmi.research_cost_owners(owner_user_id) ON DELETE RESTRICT,
    policy jsonb NOT NULL CHECK (jsonb_typeof(policy) = 'object' AND
        octet_length(policy::text) <= 8192),
    closed boolean NOT NULL DEFAULT false,
    slot_released boolean NOT NULL DEFAULT false CHECK (NOT slot_released OR closed),
    extraction_state text NOT NULL DEFAULT 'reserved' CHECK (extraction_state
        IN ('reserved','dispatched','settled','released')),
    synthesis_state text NOT NULL DEFAULT 'reserved' CHECK (synthesis_state IN
        ('reserved','dispatched','settled','released')),
    extraction_reserved bigint NOT NULL CHECK (extraction_reserved BETWEEN 1
        AND 4500000000000000),
    synthesis_reserved bigint NOT NULL CHECK (synthesis_reserved BETWEEN 1 AND
        4500000000000000),
    extraction_spent bigint CHECK (extraction_spent BETWEEN 0 AND extraction_reserved),
    synthesis_spent bigint CHECK (synthesis_spent BETWEEN 0 AND synthesis_reserved),
    CHECK ((extraction_state = 'settled') = (extraction_spent IS NOT NULL)),
    CHECK ((synthesis_state = 'settled') = (synthesis_spent IS NOT NULL)),
    CHECK (NOT closed OR (extraction_state <> 'reserved' AND synthesis_state <>
        'reserved'))
);
CREATE INDEX ix_research_cost_operations_owner ON
        gmi.research_cost_operations(owner_user_id);
"""

COMMAND = """
CREATE FUNCTION gmi.research_cost_command(
    p_owner uuid, p_operation uuid, p_action text, p_stage text,
    p_policy jsonb, p_amount bigint
) RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE
SECURITY DEFINER SET search_path = pg_catalog, gmi, pg_temp
AS $g18m_command$
DECLARE
    control gmi.research_cost_control%ROWTYPE;
    account gmi.research_cost_owners%ROWTYPE;
    operation gmi.research_cost_operations%ROWTYPE;
    first_reserve bigint;
    second_reserve bigint;
    release_units bigint := 0;
    selected_state text;
    selected_reserved bigint;
    selected_spent bigint;
BEGIN
    IF p_owner IS NULL OR p_operation IS NULL
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',
        true),'')::uuid
       OR p_action IS NULL OR p_action NOT IN ('reserve','dispatch','settle',
        'close','inspect')
    THEN RAISE EXCEPTION 'Research cost admission unavailable.' USING
        ERRCODE='P0001'; END IF;
    -- One lock order for every mutating command and the author kill boundary.
    SELECT * INTO control FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Research cost admission unavailable.'; END IF;
    SELECT * INTO account FROM gmi.research_cost_owners WHERE
        owner_user_id=p_owner FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Research cost admission unavailable.'; END IF;
    SELECT * INTO operation FROM gmi.research_cost_operations WHERE
        operation_id=p_operation;
    IF FOUND AND operation.owner_user_id <> p_owner THEN RAISE EXCEPTION
        'Research cost admission unavailable.'; END IF;
    IF p_action='reserve' THEN
        IF operation.operation_id IS NOT NULL OR NOT control.enabled OR NOT
        account.eligible
           OR p_policy IS DISTINCT FROM control.policy
           OR NOT EXISTS (SELECT 1 FROM gmi.users WHERE user_id=p_owner AND
        status='active' AND deleted_at IS NULL)
           OR control.active_count >= control.max_active OR
        account.active_count >= account.max_active
        THEN RAISE EXCEPTION 'Research cost admission unavailable.'; END IF;
        first_reserve := (control.policy->>'input_ceiling')::bigint *
        (control.policy->>'input_rate')::bigint
            + (control.policy->>'extraction_output')::bigint *
        (control.policy->>'output_rate')::bigint;
        second_reserve := (control.policy->>'input_ceiling')::bigint *
        (control.policy->>'input_rate')::bigint
            + (control.policy->>'synthesis_output')::bigint *
        (control.policy->>'output_rate')::bigint;
        IF first_reserve IS NULL OR second_reserve IS NULL OR first_reserve <=
        0 OR second_reserve <= 0
           OR
        control.spent_units+control.held_units+first_reserve+second_reserve >
        control.limit_units
           OR
        account.spent_units+account.held_units+first_reserve+second_reserve >
        account.limit_units
        THEN RAISE EXCEPTION 'Research cost admission unavailable.'; END IF;
        INSERT INTO gmi.research_cost_operations(operation_id,owner_user_id,
        policy,extraction_reserved,synthesis_reserved)
            VALUES(p_operation,p_owner,control.policy,first_reserve,second_reserve);
        UPDATE gmi.research_cost_control SET
        held_units=held_units+first_reserve+second_reserve,
        active_count=active_count+1 WHERE singleton=1;
        UPDATE gmi.research_cost_owners SET
        held_units=held_units+first_reserve+second_reserve,
        active_count=active_count+1 WHERE owner_user_id=p_owner;
        RETURN jsonb_build_object('outcome','reserved','policy',control.policy);
    END IF;
    IF operation.operation_id IS NULL THEN RAISE EXCEPTION
        'Research cost admission unavailable.'; END IF;
    IF p_action='inspect' THEN
        RETURN jsonb_build_object('outcome','observed','closed',operation.closed,
            'extraction',operation.extraction_state,'synthesis',
        operation.synthesis_state);
    END IF;
    IF p_action='close' THEN
        IF operation.closed THEN RETURN jsonb_build_object('outcome','closed'); END IF;
        IF operation.extraction_state='reserved' THEN
        release_units:=release_units+operation.extraction_reserved; END IF;
        IF operation.synthesis_state='reserved' THEN
        release_units:=release_units+operation.synthesis_reserved; END IF;
        -- Fence first: a stale executor can never obtain another stage permit.
        UPDATE gmi.research_cost_operations SET closed=true,
            slot_released=(extraction_state<>'dispatched' AND
        synthesis_state<>'dispatched'),
            extraction_state=CASE WHEN extraction_state='reserved' THEN
        'released' ELSE extraction_state END,
            synthesis_state=CASE WHEN synthesis_state='reserved' THEN
        'released' ELSE synthesis_state END
            WHERE operation_id=p_operation;
        UPDATE gmi.research_cost_control SET
        held_units=held_units-release_units WHERE singleton=1;
        UPDATE gmi.research_cost_owners SET held_units=held_units-release_units
        WHERE owner_user_id=p_owner;
        IF operation.extraction_state<>'dispatched' AND
        operation.synthesis_state<>'dispatched' THEN
            UPDATE gmi.research_cost_control SET active_count=active_count-1
        WHERE singleton=1;
            UPDATE gmi.research_cost_owners SET active_count=active_count-1
        WHERE owner_user_id=p_owner;
        END IF;
        RETURN jsonb_build_object('outcome','closed');
    END IF;
    IF p_stage IS NULL OR p_stage NOT IN ('extraction','synthesis') THEN RAISE
        EXCEPTION 'Research cost admission unavailable.'; END IF;
    IF p_stage='extraction' THEN
        selected_state:=operation.extraction_state;
        selected_reserved:=operation.extraction_reserved;
        selected_spent:=operation.extraction_spent;
    ELSE
        selected_state:=operation.synthesis_state;
        selected_reserved:=operation.synthesis_reserved;
        selected_spent:=operation.synthesis_spent;
    END IF;
    IF p_action='dispatch' THEN
        IF operation.closed OR NOT control.enabled OR NOT account.eligible OR
        selected_state <> 'reserved'
           OR p_policy IS DISTINCT FROM operation.policy OR control.policy IS
        DISTINCT FROM operation.policy
           OR (p_stage='synthesis' AND operation.extraction_state <> 'settled')
           OR NOT EXISTS (SELECT 1 FROM gmi.users WHERE user_id=p_owner AND
        status='active' AND deleted_at IS NULL)
        THEN RAISE EXCEPTION 'Research cost admission unavailable.'; END IF;
        IF p_stage='extraction' THEN
            UPDATE gmi.research_cost_operations SET
        extraction_state='dispatched' WHERE operation_id=p_operation;
        ELSE
            UPDATE gmi.research_cost_operations SET
        synthesis_state='dispatched' WHERE operation_id=p_operation;
        END IF;
        RETURN jsonb_build_object('outcome','authorized');
    END IF;
    -- A repeated identical settlement can be reconciled, never redispatched.
    IF p_amount IS NULL OR p_amount < 0 OR p_amount > selected_reserved
       OR (selected_state='settled' AND p_amount IS DISTINCT FROM selected_spent)
       OR selected_state NOT IN ('dispatched','settled')
    THEN RAISE EXCEPTION 'Research cost settlement unavailable.'; END IF;
    IF selected_state='settled' THEN RETURN jsonb_build_object('outcome',
        'settled'); END IF;
    IF p_stage='extraction' THEN
        UPDATE gmi.research_cost_operations SET extraction_state='settled',
        extraction_spent=p_amount WHERE operation_id=p_operation;
    ELSE
        UPDATE gmi.research_cost_operations SET synthesis_state='settled',
        synthesis_spent=p_amount WHERE operation_id=p_operation;
    END IF;
    UPDATE gmi.research_cost_control SET
        held_units=held_units-selected_reserved,
        spent_units=spent_units+p_amount WHERE singleton=1;
    UPDATE gmi.research_cost_owners SET held_units=held_units-selected_reserved,
        spent_units=spent_units+p_amount WHERE owner_user_id=p_owner;
    IF operation.closed AND NOT operation.slot_released
       AND ((p_stage='extraction' AND operation.synthesis_state<>'dispatched')
         OR (p_stage='synthesis' AND operation.extraction_state<>'dispatched')) THEN
        UPDATE gmi.research_cost_operations SET slot_released=true WHERE
        operation_id=p_operation;
        UPDATE gmi.research_cost_control SET active_count=active_count-1 WHERE
        singleton=1;
        UPDATE gmi.research_cost_owners SET active_count=active_count-1 WHERE
        owner_user_id=p_owner;
    END IF;
    RETURN jsonb_build_object('outcome','settled');
END;
$g18m_command$;
"""

CONFIGURE = """
CREATE FUNCTION gmi.configure_research_cost(
    p_policy jsonb,p_limit bigint,p_concurrent integer,p_enabled boolean,
    p_owner uuid,p_owner_limit bigint,p_owner_concurrent integer,p_eligible boolean
) RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE
SECURITY DEFINER SET search_path = pg_catalog, gmi, pg_temp
AS $g18m_configure$
DECLARE control gmi.research_cost_control%ROWTYPE;
BEGIN
    PERFORM pg_advisory_xact_lock(18413,14);
    SELECT * INTO control FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    IF p_owner IS NULL THEN
        IF p_policy IS NULL OR p_enabled IS NULL OR p_policy->>'currency' IS
        DISTINCT FROM 'USD'
           OR p_policy->>'unit' IS DISTINCT FROM 'usd_nano'
           OR p_policy->>'bound_method' IS DISTINCT FROM 'responses-full-context-v1'
           OR p_policy->>'source_policy' IS DISTINCT FROM 'existing-free-sources-v1'
           OR (control.singleton IS NOT NULL AND p_policy IS DISTINCT FROM
        control.policy)
        THEN RAISE EXCEPTION 'Research cost configuration unavailable.'; END IF;
        INSERT INTO gmi.research_cost_control(singleton,policy,enabled,
        limit_units,max_active)
            VALUES(1,p_policy,p_enabled,p_limit,p_concurrent)
            ON CONFLICT(singleton) DO UPDATE SET enabled=excluded.enabled,
        limit_units=excluded.limit_units,max_active=excluded.max_active;
    ELSE
        IF control.singleton IS NULL OR p_eligible IS NULL THEN RAISE EXCEPTION
        'Research cost configuration unavailable.'; END IF;
        INSERT INTO gmi.research_cost_owners(owner_user_id,eligible,limit_units,
        max_active)
            VALUES(p_owner,p_eligible,p_owner_limit,p_owner_concurrent)
            ON CONFLICT(owner_user_id) DO UPDATE SET eligible=excluded.eligible,
        limit_units=excluded.limit_units,max_active=excluded.max_active;
    END IF;
    RETURN true;
END;
$g18m_configure$;
"""


def upgrade() -> None:
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute("""DO $guard$ BEGIN
        IF (SELECT rolsuper OR rolbypassrls FROM pg_catalog.pg_roles WHERE
        rolname=session_user)
           OR (SELECT pg_catalog.pg_get_userbyid(nspowner) FROM
        pg_catalog.pg_namespace WHERE nspname='gmi') <> 'gmi_schema_owner'
        THEN RAISE EXCEPTION 'Research cost migration authority unavailable.'; END IF;
    END $guard$""")
    op.execute(DDL)
    for table in TABLES:
        op.execute(f"ALTER TABLE gmi.{table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE gmi.{table} FORCE ROW LEVEL SECURITY")
        op.execute(f"REVOKE ALL ON gmi.{table} FROM PUBLIC")
        op.execute(
            f"GRANT SELECT,INSERT,UPDATE ON gmi.{table} TO gmi_auth_function_owner"
        )
        op.execute(
            f"CREATE POLICY {table}_functions ON gmi.{table} "
            "TO gmi_auth_function_owner USING (true) WITH CHECK (true)"
        )
        op.execute(f"GRANT SELECT ON gmi.{table} TO gmi_operator_runtime")
        op.execute(
            f"CREATE POLICY {table}_author_read ON gmi.{table} "
            "FOR SELECT TO gmi_operator_runtime USING (true)"
        )
    # Runtime sees only the frozen policy, never global/owner balances.
    op.execute(
        "GRANT SELECT(policy) ON gmi.research_cost_control TO gmi_authenticated_runtime"
    )
    op.execute(
        "CREATE POLICY research_cost_control_policy ON gmi.research_cost_control "
        "FOR SELECT TO gmi_authenticated_runtime USING (true)"
    )
    op.execute("SET LOCAL ROLE gmi_auth_function_owner")
    op.execute(COMMAND)
    op.execute(CONFIGURE)
    op.execute(REVISION_FUNCTION)
    op.execute("RESET ROLE")
    op.execute(
        "GRANT SELECT(version_num) ON public.gmi_alembic_version "
        "TO gmi_auth_function_owner"
    )
    op.execute("SET LOCAL ROLE gmi_auth_function_owner")
    op.execute(f"REVOKE ALL ON FUNCTION {REVISION_SIGNATURE} FROM PUBLIC")
    op.execute(
        f"GRANT EXECUTE ON FUNCTION {REVISION_SIGNATURE} "
        "TO gmi_authenticated_runtime,gmi_preauth_runtime,gmi_auth_runtime"
    )
    op.execute(f"REVOKE ALL ON FUNCTION {COMMAND_SIGNATURE} FROM PUBLIC")
    op.execute(f"REVOKE ALL ON FUNCTION {CONFIGURE_SIGNATURE} FROM PUBLIC")
    op.execute(
        f"GRANT EXECUTE ON FUNCTION {COMMAND_SIGNATURE} TO gmi_authenticated_runtime"
    )
    op.execute(
        f"GRANT EXECUTE ON FUNCTION {CONFIGURE_SIGNATURE} TO gmi_operator_runtime"
    )
    op.execute("SET LOCAL ROLE gmi_schema_owner")


def downgrade() -> None:
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute("""DO $guard$ DECLARE n bigint; BEGIN
        SET LOCAL ROLE gmi_auth_function_owner;
        SELECT count(*) INTO n FROM gmi.research_cost_operations;
        IF n <> 0 THEN RAISE EXCEPTION
        'Nonempty research cost state cannot be downgraded.'; END IF;
    END $guard$""")
    op.execute("SET LOCAL ROLE gmi_auth_function_owner")
    op.execute(f"DROP FUNCTION {COMMAND_SIGNATURE}")
    op.execute(f"DROP FUNCTION {CONFIGURE_SIGNATURE}")
    op.execute(f"DROP FUNCTION IF EXISTS {REVISION_SIGNATURE}")
    op.execute("RESET ROLE")
    op.execute(
        "REVOKE SELECT(version_num) ON public.gmi_alembic_version "
        "FROM gmi_auth_function_owner"
    )
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    for table in reversed(TABLES):
        op.execute(f"DROP TABLE gmi.{table}")
