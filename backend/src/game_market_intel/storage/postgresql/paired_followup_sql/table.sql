CREATE TABLE gmi.paired_followup_cases (
    ordinal smallint PRIMARY KEY CHECK(ordinal BETWEEN 1 AND 8),
    owner_id uuid NOT NULL REFERENCES gmi.users(user_id),
    operation_id uuid NOT NULL UNIQUE,
    request_hash text CHECK(request_hash ~ '^[0-9a-f]{64}$'),
    purpose text NOT NULL, arm text NOT NULL, language text, output_cap integer NOT NULL, due_units bigint NOT NULL,
    next_ordinal smallint, lineage text CHECK(lineage ~ '^[a-f0-9]{64}$'), verdict text, parsed_sha256 text,
    CHECK(next_ordinal IS NULL OR (verdict='usable' AND (
        (ordinal=1 AND next_ordinal=2) OR (ordinal=2 AND next_ordinal IN (3,4))
        OR (ordinal=3 AND next_ordinal=4) OR (ordinal=4 AND next_ordinal IN (5,6))
        OR (ordinal=5 AND next_ordinal=6) OR (ordinal=6 AND next_ordinal IN (7,8))
        OR (ordinal=7 AND next_ordinal=8)))),
    CHECK(due_units=922000::bigint*250+output_cap*750 AND output_cap IN (8192,22528,32768)),
    CHECK((request_hash IS NULL)=(lineage IS NULL)), CHECK(reserved_at IS NULL OR request_hash IS NOT NULL),
    CHECK((verdict IS NULL)=(parsed_sha256 IS NULL) AND (verdict IS NULL)=(settled_at IS NULL)),
    CHECK(verdict IN ('invalid','usable') AND parsed_sha256 ~ '^[a-f0-9]{64}$'),
    edition_hash text NOT NULL CHECK(edition_hash ~ '^[0-9a-f]{64}$'),
    opened_at timestamptz NOT NULL CHECK(isfinite(opened_at)),
    deadline timestamptz NOT NULL CHECK(isfinite(deadline) AND deadline>opened_at AND deadline<=opened_at+interval '3 hours'),
    stopped_at timestamptz, reserved_at timestamptz, account_day date, reserved_session uuid,
    confirmation uuid, invoked_at timestamptz, released_at timestamptz,
    response_id text UNIQUE CHECK(response_id ~ '^resp_[A-Za-z0-9_-]{1,160}$'),
    receipt jsonb CHECK(jsonb_typeof(receipt)='object' AND octet_length(receipt::text)<=4096),
    actual_units bigint CHECK(actual_units BETWEEN 0 AND due_units), settled_at timestamptz,
    CHECK ((reserved_at IS NULL)=(account_day IS NULL) AND (reserved_at IS NULL)=(reserved_session IS NULL)
        AND (reserved_at IS NULL)=(confirmation IS NULL)),
    CHECK (invoked_at IS NULL OR reserved_at IS NOT NULL),
    CHECK (released_at IS NULL OR (reserved_at IS NOT NULL AND invoked_at IS NULL)),
    CHECK (response_id IS NULL OR invoked_at IS NOT NULL),
    CHECK ((actual_units IS NULL)=(settled_at IS NULL) AND (actual_units IS NULL)=(receipt IS NULL)),
    CHECK (actual_units IS NULL OR response_id IS NOT NULL)
);
ALTER TABLE gmi.paired_followup_cases ENABLE ROW LEVEL SECURITY;
ALTER TABLE gmi.paired_followup_cases FORCE ROW LEVEL SECURITY;
REVOKE ALL ON gmi.paired_followup_cases FROM PUBLIC;
GRANT SELECT,INSERT ON gmi.paired_followup_cases TO gmi_auth_function_owner;
GRANT UPDATE(next_ordinal,request_hash,lineage,verdict,parsed_sha256,stopped_at,reserved_at,account_day,reserved_session,confirmation,invoked_at,released_at,response_id,receipt,actual_units,settled_at)
    ON gmi.paired_followup_cases TO gmi_auth_function_owner;
CREATE POLICY paired_followup_internal ON gmi.paired_followup_cases TO gmi_auth_function_owner USING(true) WITH CHECK(true);
