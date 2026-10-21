"""Durable product rows; installed only by the future controlled successor.

No application table grants, runtime DDL, default capacity or activation.
Restricted commands and the complete catalog must be installed before use.
"""

TABLES = ("product_queue_control", "product_jobs", "product_job_events")

# Fixed reviewed SQL identifiers, never request-built SQL.
# ruff: noqa: E501
DDL = """
CREATE TABLE gmi.product_queue_control (
    singleton smallint PRIMARY KEY CHECK(singleton=1),
    revision integer NOT NULL CHECK(revision BETWEEN 1 AND 2147483647),
    accepting boolean NOT NULL,
    claiming boolean NOT NULL,
    maximum_nonterminal integer CHECK(maximum_nonterminal BETWEEN 1 AND 1000),
    maximum_progress integer CHECK(maximum_progress BETWEEN 1 AND 32),
    accepted_per_minute integer CHECK(accepted_per_minute BETWEEN 1 AND 1000),
    accepted_per_owner_minute integer CHECK(accepted_per_owner_minute BETWEEN 1 AND 100),
    wait_seconds integer CHECK(wait_seconds BETWEEN 1 AND 14400),
    lease_seconds integer CHECK(lease_seconds BETWEEN 1 AND 300),
    recovery_batch integer CHECK(recovery_batch BETWEEN 1 AND 100),
    CHECK (
        (NOT accepting AND NOT claiming AND maximum_nonterminal IS NULL
         AND maximum_progress IS NULL AND accepted_per_minute IS NULL
         AND accepted_per_owner_minute IS NULL AND wait_seconds IS NULL
         AND lease_seconds IS NULL AND recovery_batch IS NULL)
        OR (maximum_nonterminal IS NOT NULL AND maximum_progress IS NOT NULL
            AND accepted_per_minute IS NOT NULL AND accepted_per_owner_minute IS NOT NULL
            AND wait_seconds IS NOT NULL AND lease_seconds IS NOT NULL
            AND recovery_batch IS NOT NULL AND maximum_progress<=maximum_nonterminal
            AND accepted_per_owner_minute<=accepted_per_minute)
    )
);
INSERT INTO gmi.product_queue_control(singleton,revision,accepting,claiming)
VALUES(1,1,false,false);

CREATE TABLE gmi.product_jobs (
    owner_user_id uuid NOT NULL REFERENCES gmi.users(user_id),
    request_id uuid NOT NULL CHECK(request_id<>'00000000-0000-0000-0000-000000000000'),
    request_sha256 text NOT NULL CHECK(request_sha256 ~ '^[0-9a-f]{64}$'),
    command_sha256 text NOT NULL CHECK(command_sha256 ~ '^[0-9a-f]{64}$'),
    quote_sha256 text NOT NULL CHECK(quote_sha256 ~ '^[0-9a-f]{64}$'),
    command_content bytea CHECK(octet_length(command_content) BETWEEN 1 AND 295936),
    quote_content bytea CHECK(octet_length(quote_content) BETWEEN 1 AND 32768),
    kind text NOT NULL CHECK(kind IN('report','translation','strategy')),
    state text NOT NULL CHECK(state IN(
        'queued','processing','awaiting_auth','recovering',
        'completed','partial','failed','cancelled','expired')),
    phase text CHECK(phase IN(
        'preparation','sources','extraction','synthesis','strategy','translation','publication')),
    revision integer NOT NULL CHECK(revision BETWEEN 1 AND 2147483647),
    fence bigint NOT NULL CHECK(fence>=0),
    accepted_at timestamptz NOT NULL CHECK(isfinite(accepted_at)),
    wait_deadline timestamptz NOT NULL CHECK(isfinite(wait_deadline) AND wait_deadline>accepted_at),
    execution_seconds integer NOT NULL CHECK(execution_seconds BETWEEN 1 AND 14400),
    execution_started_at timestamptz CHECK(isfinite(execution_started_at)),
    execution_deadline timestamptz CHECK(isfinite(execution_deadline)),
    closed_at timestamptz CHECK(isfinite(closed_at) AND closed_at>=accepted_at),
    cancellation_requested_at timestamptz CHECK(
        isfinite(cancellation_requested_at) AND cancellation_requested_at>=accepted_at),
    report_id text CHECK(report_id ~ '^report-[0-9a-f]{12}$'),
    worker_id uuid CHECK(worker_id<>'00000000-0000-0000-0000-000000000000'),
    claimed_at timestamptz CHECK(isfinite(claimed_at) AND claimed_at>=accepted_at),
    lease_expires_at timestamptz CHECK(isfinite(lease_expires_at)),
    session_id uuid NOT NULL CHECK(session_id<>'00000000-0000-0000-0000-000000000000'),
    credential_digest bytea CHECK(octet_length(credential_digest)=32),
    session_policy text NOT NULL CHECK(length(session_policy) BETWEEN 1 AND 80),
    session_deadline timestamptz NOT NULL CHECK(isfinite(session_deadline)),
    reservation_day date NOT NULL CHECK(isfinite(reservation_day)),
    reservation_pending boolean NOT NULL,
    reserved_units bigint NOT NULL CHECK(reserved_units BETWEEN 1 AND 9000000000000000),
    PRIMARY KEY(owner_user_id,request_id),
    CHECK (reservation_day=(accepted_at AT TIME ZONE 'UTC')::date),
    CHECK ((execution_started_at IS NULL)=(execution_deadline IS NULL)),
    CHECK (execution_started_at IS NULL OR (
        execution_started_at>=accepted_at AND execution_started_at<wait_deadline
        AND execution_deadline=execution_started_at+make_interval(secs=>execution_seconds))),
    CHECK ((state IN('completed','partial','failed','cancelled','expired'))=(closed_at IS NOT NULL)),
    CHECK (closed_at IS NULL OR (closed_at>=COALESCE(execution_started_at,accepted_at)
        AND (cancellation_requested_at IS NULL OR cancellation_requested_at<=closed_at))),
    CHECK ((state='processing')=(worker_id IS NOT NULL)),
    CHECK ((worker_id IS NULL)=(claimed_at IS NULL)),
    CHECK ((worker_id IS NULL)=(lease_expires_at IS NULL)),
    CHECK (worker_id IS NULL OR (fence>0 AND lease_expires_at>claimed_at)),
    CHECK (state NOT IN('completed','partial') OR (report_id IS NOT NULL AND execution_started_at IS NOT NULL)),
    CHECK (state<>'queued' OR execution_started_at IS NULL),
    CHECK (phase IS NULL OR execution_started_at IS NOT NULL),
    CHECK (reservation_pending=(execution_started_at IS NULL AND closed_at IS NULL)),
    CHECK ((closed_at IS NULL)=(command_content IS NOT NULL)),
    CHECK ((closed_at IS NULL)=(quote_content IS NOT NULL)),
    CHECK ((closed_at IS NULL)=(credential_digest IS NOT NULL)),
    CHECK (command_content IS NULL OR encode(sha256(command_content),'hex')=command_sha256),
    CHECK (quote_content IS NULL OR encode(sha256(quote_content),'hex')=quote_sha256)
);
CREATE UNIQUE INDEX product_jobs_one_pending_owner ON gmi.product_jobs(owner_user_id)
    WHERE closed_at IS NULL;
CREATE INDEX product_jobs_waiting ON gmi.product_jobs(accepted_at,owner_user_id,request_id)
    WHERE state='queued';
CREATE INDEX product_jobs_recovery ON gmi.product_jobs(state,lease_expires_at,accepted_at)
    WHERE closed_at IS NULL;
CREATE INDEX product_jobs_acceptance_rate ON gmi.product_jobs(accepted_at DESC,owner_user_id);
CREATE INDEX product_jobs_owned_history ON gmi.product_jobs(owner_user_id,accepted_at DESC,request_id);

CREATE TABLE gmi.product_job_events (
    event_id uuid PRIMARY KEY CHECK(event_id<>'00000000-0000-0000-0000-000000000000'),
    owner_user_id uuid,
    request_id uuid,
    revision integer NOT NULL CHECK(revision BETWEEN 1 AND 2147483647),
    occurred_at timestamptz NOT NULL CHECK(isfinite(occurred_at)),
    action text NOT NULL CHECK(action IN(
        'accepted','claimed','requeued','phase','awaiting_auth','reauthorized','cancel_requested',
        'recovering','completed','partial','failed','cancelled','expired','configured')),
    state text CHECK(state IN(
        'queued','processing','awaiting_auth','recovering',
        'completed','partial','failed','cancelled','expired')),
    phase text CHECK(phase IN(
        'preparation','sources','extraction','synthesis','strategy','translation','publication')),
    reason text NOT NULL CHECK(reason IN(
        'accepted','eligible','progress','authentication','user_request',
        'lease_expired','shutdown','known_result','unconfirmed_dispatch','wait_expired',
        'execution_expired','permission','plan_changed','input_unavailable',
        'failed','initial','revision','restore')),
    control_receipt jsonb,
    FOREIGN KEY(owner_user_id,request_id) REFERENCES gmi.product_jobs(owner_user_id,request_id),
    UNIQUE(owner_user_id,request_id,revision),
    CHECK ((action='configured')=(owner_user_id IS NULL)),
    CHECK ((owner_user_id IS NULL)=(request_id IS NULL)),
    CHECK ((action='configured')=(control_receipt IS NOT NULL)),
    CHECK (action='configured' OR state IS NOT NULL),
    CHECK (action<>'configured' OR (state IS NULL AND phase IS NULL)),
    CHECK (control_receipt IS NULL OR (
        jsonb_typeof(control_receipt)='object' AND octet_length(control_receipt::text)<=4096))
);
CREATE UNIQUE INDEX product_job_control_event ON gmi.product_job_events(revision)
    WHERE action='configured';
"""

IMMUTABLE = """
CREATE FUNCTION gmi.product_job_transition_guard()
RETURNS trigger LANGUAGE plpgsql SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $product_job_transition$
DECLARE before_binding jsonb; after_binding jsonb;
BEGIN
    IF TG_OP='INSERT' THEN
        IF NEW.state<>'queued' OR NEW.revision<>1 OR NEW.fence<>0
           OR NEW.phase IS NOT NULL OR NEW.execution_started_at IS NOT NULL
           OR NEW.cancellation_requested_at IS NOT NULL OR NEW.report_id IS NOT NULL
        THEN RAISE EXCEPTION 'Initial product job state unavailable.'; END IF;
        RETURN NEW;
    END IF;
    before_binding:=to_jsonb(OLD)-ARRAY[
        'command_content','quote_content','state','phase','revision','fence',
        'execution_started_at','execution_deadline','closed_at','cancellation_requested_at',
        'report_id','worker_id','claimed_at','lease_expires_at','session_id',
        'credential_digest','session_policy','session_deadline','reservation_pending'];
    after_binding:=to_jsonb(NEW)-ARRAY[
        'command_content','quote_content','state','phase','revision','fence',
        'execution_started_at','execution_deadline','closed_at','cancellation_requested_at',
        'report_id','worker_id','claimed_at','lease_expires_at','session_id',
        'credential_digest','session_policy','session_deadline','reservation_pending'];
    IF before_binding IS DISTINCT FROM after_binding OR OLD.closed_at IS NOT NULL
       OR NEW.revision<>OLD.revision+1 OR NEW.fence<OLD.fence OR NEW.fence>OLD.fence+1
       OR (OLD.execution_started_at IS NOT NULL AND (
            NEW.execution_started_at IS DISTINCT FROM OLD.execution_started_at
            OR NEW.execution_deadline IS DISTINCT FROM OLD.execution_deadline))
       OR (OLD.cancellation_requested_at IS NOT NULL
            AND NEW.cancellation_requested_at IS DISTINCT FROM OLD.cancellation_requested_at)
       OR (OLD.report_id IS NOT NULL AND NEW.report_id IS DISTINCT FROM OLD.report_id)
       OR (NOT OLD.reservation_pending AND NEW.reservation_pending)
       OR (NEW.command_content IS NOT NULL AND NEW.command_content IS DISTINCT FROM OLD.command_content)
       OR (NEW.quote_content IS NOT NULL AND NEW.quote_content IS DISTINCT FROM OLD.quote_content)
    THEN RAISE EXCEPTION 'Product job binding is immutable.'; END IF;
    IF (NEW.session_id,NEW.credential_digest,NEW.session_policy,NEW.session_deadline)
       IS DISTINCT FROM (OLD.session_id,OLD.credential_digest,OLD.session_policy,OLD.session_deadline)
       AND NOT (NEW.closed_at IS NOT NULL AND NEW.credential_digest IS NULL
            AND NEW.session_id=OLD.session_id AND NEW.session_policy=OLD.session_policy
            AND NEW.session_deadline=OLD.session_deadline)
       AND (OLD.state<>'awaiting_auth' OR NEW.state NOT IN('queued','recovering'))
    THEN RAISE EXCEPTION 'Product job reauthorization unavailable.'; END IF;
    IF OLD.state<>NEW.state AND NOT (
        (OLD.state='queued' AND NEW.state IN('processing','awaiting_auth','cancelled','expired','failed'))
        OR (OLD.state='processing' AND NEW.state IN(
            'awaiting_auth','recovering','completed','partial','failed','cancelled','expired'))
        OR (OLD.state='processing' AND NEW.state='queued'
            AND OLD.execution_started_at IS NULL AND NEW.execution_started_at IS NULL)
        OR (OLD.state='awaiting_auth' AND NEW.state IN(
            'queued','recovering','cancelled','expired','failed','partial'))
        OR (OLD.state='recovering' AND NEW.state IN(
            'processing','awaiting_auth','completed','partial','failed','cancelled','expired')))
    THEN RAISE EXCEPTION 'Product job transition unavailable.'; END IF;
    IF (OLD.worker_id IS DISTINCT FROM NEW.worker_id OR OLD.state<>NEW.state)
       AND (OLD.worker_id IS NOT NULL OR NEW.worker_id IS NOT NULL)
       AND NEW.fence<>OLD.fence+1
    THEN RAISE EXCEPTION 'Product worker transition requires a new fence.'; END IF;
    IF OLD.worker_id IS NOT NULL AND NEW.worker_id IS NOT DISTINCT FROM OLD.worker_id THEN
        IF NEW.fence<>OLD.fence OR NEW.claimed_at IS DISTINCT FROM OLD.claimed_at
           OR NEW.lease_expires_at<OLD.lease_expires_at
           OR OLD.lease_expires_at<=clock_timestamp()
        THEN RAISE EXCEPTION 'Product worker lease cannot be rewritten.'; END IF;
    END IF;
    RETURN NEW;
END;
$product_job_transition$;
REVOKE ALL ON FUNCTION gmi.product_job_transition_guard() FROM PUBLIC;
"""

TRIGGER = """
CREATE TRIGGER product_job_transition_guard BEFORE INSERT OR UPDATE ON gmi.product_jobs
FOR EACH ROW EXECUTE FUNCTION gmi.product_job_transition_guard();
"""


def security_statements() -> tuple[str, ...]:
    """Only the existing no-login function owner can reach private queue rows."""
    statements: list[str] = []
    for table in TABLES:
        permissions = (
            "SELECT,INSERT"
            if table == "product_job_events"
            else "SELECT,INSERT,UPDATE"
            if table == "product_jobs"
            else "SELECT,UPDATE"
        )
        statements.extend(
            (
                f"ALTER TABLE gmi.{table} ENABLE ROW LEVEL SECURITY",
                f"ALTER TABLE gmi.{table} FORCE ROW LEVEL SECURITY",
                f"REVOKE ALL ON gmi.{table} FROM PUBLIC",
                f"GRANT {permissions} ON gmi.{table} TO gmi_auth_function_owner",
                f"CREATE POLICY {table}_functions ON gmi.{table} "
                "TO gmi_auth_function_owner USING(true) WITH CHECK(true)",
            )
        )
    return tuple(statements)
