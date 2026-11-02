"""Original authenticated authority for late official-web money completion.

Inactive successor. Capture proof in the registration transaction, before any
dispatch. Completion may outlive authentication/lease but cannot start work,
publish content, raise budgets or replace the original proof. No raw credential
or provider input is stored. Installation rejects any unbound old journal.
"""
# Fixed SQL and identifiers, never caller-selected SQL.
# ruff: noqa: E501

from game_market_intel.storage.postgresql import official_web_product as product
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

TABLE = "official_web_completion_authority"
CAPTURE_SIGNATURE = "capture_official_web_authority_internal()"
REQUIRE_SIGNATURE = "require_official_web_completion_internal(uuid,uuid,text)"
RETAIN_SIGNATURE = "retain_official_web_money(uuid,uuid,text,bytea)"
READ_SIGNATURE = "read_official_web_money(uuid,uuid,text)"
POST_SIGNATURE = "complete_official_web_money(uuid,integer,bytea,bytea,integer,bytea)"
CREDIT_READ_SIGNATURE = "read_official_web_credits(uuid,uuid,text)"
CREDIT_POST_SIGNATURE = (
    "complete_official_web_credits(uuid,integer,bytea,bytea,integer,bytea)"
)

DDL = """
CREATE TABLE gmi.official_web_completion_authority (
    operation_id uuid PRIMARY KEY,
    owner_user_id uuid NOT NULL,
    binding_sha256 text NOT NULL CHECK(binding_sha256 ~ '^[0-9a-f]{64}$'),
    session_id uuid NOT NULL,
    credential_digest bytea NOT NULL CHECK(octet_length(credential_digest)=32),
    session_policy text NOT NULL CHECK(length(session_policy) BETWEEN 1 AND 80),
    session_deadline timestamptz NOT NULL CHECK(isfinite(session_deadline)),
    worker_id uuid NOT NULL,
    fence bigint NOT NULL CHECK(fence>0),
    captured_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    FOREIGN KEY(owner_user_id,operation_id) REFERENCES gmi.official_web_collection_records(owner_user_id,operation_id)
);
"""

CAPTURE = """
CREATE FUNCTION gmi.capture_official_web_authority_internal()
RETURNS trigger LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $web_authority_capture$
DECLARE job gmi.product_jobs%ROWTYPE; b jsonb:=NEW.record->'binding';
BEGIN
    -- Registration already owns policy/money/owner locks. All job mutation
    -- takes the same owner lock. Do not read mutable job proof outside it.
    PERFORM gmi.password_policy_lock();
    PERFORM user_id FROM gmi.users WHERE user_id=NEW.owner_user_id FOR UPDATE;
    SELECT * INTO job FROM gmi.product_jobs
        WHERE owner_user_id=NEW.owner_user_id AND request_id=NEW.attempt_id FOR SHARE;
    IF job.request_id IS NULL OR NEW.revision<>1 OR NEW.record->>'state'<>'reserved'
       OR job.kind<>'report' OR job.request_sha256 IS DISTINCT FROM b->>'request_sha256'
       OR job.session_id::text IS DISTINCT FROM b->>'session_id'
       OR job.worker_id::text IS DISTINCT FROM b->>'worker_id'
       OR job.fence::text IS DISTINCT FROM b->>'fence'
       OR job.credential_digest IS NULL
       OR (b->>'created_at')::timestamptz<job.execution_started_at
       OR (b->>'deadline_at')::timestamptz>job.execution_deadline
       OR (b->>'deadline_at')::timestamptz>job.session_deadline
       OR gmi.require_product_job_lease(job,true) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Web original authority unavailable.'; END IF;
    INSERT INTO gmi.official_web_completion_authority(
        operation_id,owner_user_id,binding_sha256,session_id,credential_digest,
        session_policy,session_deadline,worker_id,fence)
    VALUES(NEW.operation_id,NEW.owner_user_id,NEW.binding_sha256,job.session_id,
        job.credential_digest,job.session_policy,job.session_deadline,job.worker_id,job.fence);
    RETURN NEW;
END;
$web_authority_capture$;
"""

REQUIRE = """
CREATE FUNCTION gmi.require_official_web_completion_internal(p_owner uuid,p_operation uuid,p_binding text)
RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $web_completion_authority$
DECLARE origin gmi.official_web_completion_authority%ROWTYPE;
BEGIN
    IF p_owner IS NULL OR p_operation IS NULL OR p_binding IS NULL
       OR p_binding !~ '^[0-9a-f]{64}$'
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR current_setting('transaction_isolation')<>'read committed'
    THEN RAISE EXCEPTION 'Web completion authority unavailable.'; END IF;
    SELECT a.* INTO origin FROM gmi.official_web_completion_authority a
      JOIN gmi.official_web_collection_records r
        ON r.owner_user_id=a.owner_user_id AND r.operation_id=a.operation_id
          AND r.binding_sha256=a.binding_sha256
      WHERE a.owner_user_id=p_owner AND a.operation_id=p_operation
        AND a.binding_sha256=p_binding AND r.record->>'dispatched_at' IS NOT NULL;
    -- This deliberately uses immutable dispatch-origin proof, not the current
    -- job/session. A takeover, cancellation or expiry cannot move old liability.
    IF NOT FOUND
       OR origin.session_id IS DISTINCT FROM NULLIF(current_setting('app.password_session_id',true),'')::uuid
       OR origin.credential_digest IS DISTINCT FROM decode(NULLIF(current_setting('app.password_credential_digest',true),''),'hex')
       OR origin.session_policy IS DISTINCT FROM NULLIF(current_setting('app.password_policy_version',true),'')
       OR origin.session_deadline IS DISTINCT FROM NULLIF(current_setting('app.password_deadline',true),'')::timestamptz
       OR origin.worker_id IS DISTINCT FROM NULLIF(current_setting('app.product_job_worker',true),'')::uuid
       OR origin.fence IS DISTINCT FROM NULLIF(current_setting('app.product_job_fence',true),'')::bigint
    THEN RAISE EXCEPTION 'Web completion proof differs from original dispatch.'; END IF;
    RETURN true;
END;
$web_completion_authority$;
"""

RETAIN = """
CREATE FUNCTION gmi.retain_official_web_money(p_owner uuid,p_operation uuid,p_binding text,p_content bytea)
RETURNS bytea LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $web_owned_money_retain$
BEGIN
    PERFORM gmi.require_official_web_completion_internal(p_owner,p_operation,p_binding);
    RETURN gmi.retain_official_web_money_internal(p_owner,p_operation,p_binding,p_content);
END;
$web_owned_money_retain$;
"""

READ = """
CREATE FUNCTION gmi.read_official_web_money(p_owner uuid,p_operation uuid,p_binding text)
RETURNS TABLE(journal bytea,attempt jsonb,revision integer,evidence bytea,committed boolean)
LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $web_owned_money_read$
BEGIN
    PERFORM gmi.require_official_web_completion_internal(p_owner,p_operation,p_binding);
    RETURN QUERY SELECT r.content,d.state,d.revision,m.content,m.retained_xid<>pg_current_xact_id()
      FROM gmi.official_web_collection_records r
      JOIN gmi.daily_product_attempts d ON d.owner_user_id=r.owner_user_id AND d.attempt_id=r.attempt_id
      JOIN gmi.official_web_money_receipts m ON m.owner_user_id=r.owner_user_id
        AND m.operation_id=r.operation_id AND m.binding_sha256=r.binding_sha256
      WHERE r.owner_user_id=p_owner AND r.operation_id=p_operation AND r.binding_sha256=p_binding;
END;
$web_owned_money_read$;
"""

POST = """
CREATE FUNCTION gmi.complete_official_web_money(
    p_owner uuid,p_product_revision integer,p_before bytea,p_after bytea,p_journal_revision integer,p_content bytea)
RETURNS bytea LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $web_owned_money_post$
DECLARE v jsonb; b jsonb;
BEGIN
    IF p_content IS NULL OR octet_length(p_content) NOT BETWEEN 1 AND 262144
    THEN RAISE EXCEPTION 'Web completion journal unavailable.'; END IF;
    v:=convert_from(p_content,'UTF8')::jsonb; b:=v->'binding';
    PERFORM gmi.require_official_web_completion_internal(p_owner,(b->>'operation_id')::uuid,
        encode(sha256(gmi.news_binding_canonical(b,0)),'hex'));
    -- The private command verifies exact committed receipt, prior projection
    -- and counters. There is no caller-selected action or new source dispatch.
    RETURN gmi.official_web_product_command_internal(p_owner,p_product_revision,p_before,p_after,
        p_journal_revision,'money',p_content);
END;
$web_owned_money_post$;
"""

CREDIT_READ = """
CREATE FUNCTION gmi.read_official_web_credits(p_owner uuid,p_operation uuid,p_binding text)
RETURNS TABLE(journal bytea,attempt jsonb,revision integer)
LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $web_owned_credit_read$
BEGIN
    PERFORM gmi.require_official_web_completion_internal(p_owner,p_operation,p_binding);
    RETURN QUERY SELECT r.content,d.state,d.revision
      FROM gmi.official_web_collection_records r
      JOIN gmi.daily_product_attempts d ON d.owner_user_id=r.owner_user_id AND d.attempt_id=r.attempt_id
      WHERE r.owner_user_id=p_owner AND r.operation_id=p_operation AND r.binding_sha256=p_binding;
END;
$web_owned_credit_read$;
"""

CREDIT_POST = """
CREATE FUNCTION gmi.complete_official_web_credits(
    p_owner uuid,p_product_revision integer,p_before bytea,p_after bytea,p_journal_revision integer,p_content bytea)
RETURNS bytea LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $web_owned_credit_post$
DECLARE v jsonb; b jsonb;
BEGIN
    IF p_content IS NULL OR octet_length(p_content) NOT BETWEEN 1 AND 262144
    THEN RAISE EXCEPTION 'Web credit journal unavailable.'; END IF;
    v:=convert_from(p_content,'UTF8')::jsonb; b:=v->'binding';
    PERFORM gmi.require_official_web_completion_internal(p_owner,(b->>'operation_id')::uuid,
        encode(sha256(gmi.news_binding_canonical(b,0)),'hex'));
    -- Fixed credit-only action preserves money, content, dispatch and counters.
    -- The private owner applies the original shared/owner lock order and audit.
    RETURN gmi.official_web_product_command_internal(p_owner,p_product_revision,p_before,p_after,
        p_journal_revision,'credits',p_content);
END;
$web_owned_credit_post$;
"""


def product_command(previous: str) -> str:
    """Capture original proof after taking the established policy/money/owner locks."""
    return replace_once(
        previous,
        "    -- Same global-money-before-owner order as model work.",
        "    PERFORM gmi.password_policy_lock();\n"
        "    -- Same global-money-before-owner order as model work.",
    )


PRODUCT_COMMAND = product_command(product.COMMAND)
FUNCTIONS = (
    (product.COMMAND_SIGNATURE, PRODUCT_COMMAND),
    (CAPTURE_SIGNATURE, CAPTURE),
    (REQUIRE_SIGNATURE, REQUIRE),
    (RETAIN_SIGNATURE, RETAIN),
    (READ_SIGNATURE, READ),
    (POST_SIGNATURE, POST),
    (CREDIT_READ_SIGNATURE, CREDIT_READ),
    (CREDIT_POST_SIGNATURE, CREDIT_POST),
)
PUBLIC_SIGNATURES = (
    RETAIN_SIGNATURE,
    READ_SIGNATURE,
    POST_SIGNATURE,
    CREDIT_READ_SIGNATURE,
    CREDIT_POST_SIGNATURE,
)

TRIGGERS = """
LOCK TABLE gmi.official_web_collection_records IN ACCESS EXCLUSIVE MODE;
DO $web_completion_install$
BEGIN
    IF EXISTS(SELECT 1 FROM gmi.official_web_collection_records)
    THEN RAISE EXCEPTION 'Web completion installation requires an empty journal or reviewed original-proof backfill.'; END IF;
END;
$web_completion_install$;
CREATE TRIGGER official_web_capture_authority AFTER INSERT ON gmi.official_web_collection_records
FOR EACH ROW EXECUTE FUNCTION gmi.capture_official_web_authority_internal();
CREATE TRIGGER official_web_authority_immutable BEFORE UPDATE OR DELETE
ON gmi.official_web_completion_authority
FOR EACH ROW EXECUTE FUNCTION gmi.immutable_official_web_recovery_internal();
"""


def security_statements() -> tuple[str, ...]:
    return (
        f"ALTER TABLE gmi.{TABLE} ENABLE ROW LEVEL SECURITY",
        f"ALTER TABLE gmi.{TABLE} FORCE ROW LEVEL SECURITY",
        f"REVOKE ALL ON gmi.{TABLE} FROM PUBLIC",
        f"GRANT SELECT,INSERT ON gmi.{TABLE} TO gmi_auth_function_owner",
        f"CREATE POLICY web_completion_internal ON gmi.{TABLE} "
        "TO gmi_auth_function_owner USING(true) WITH CHECK(true)",
        *(
            f"ALTER FUNCTION gmi.{signature} OWNER TO gmi_auth_function_owner"
            for signature, _ in FUNCTIONS
        ),
        *(
            f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC"
            for signature, _ in FUNCTIONS
        ),
        *(
            f"GRANT EXECUTE ON FUNCTION gmi.{signature} TO gmi_authenticated_runtime"
            for signature in PUBLIC_SIGNATURES
        ),
    )
