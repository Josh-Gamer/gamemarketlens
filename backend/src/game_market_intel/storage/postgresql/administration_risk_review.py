"""Review held money in short, audited transactions using only stored evidence.

A reviewed key and an upper boundary survive a lost response or reauthentication.
The database chooses each operation. No provider I/O runs inside these functions.
"""

from game_market_intel.storage.postgresql.administration_risk_inventory import (
    INVENTORY,
    INVENTORY_172,
    REVIEW_INVENTORY,
    REVIEW_INVENTORY_172,
)
from game_market_intel.storage.postgresql.private_research_upgrade import (
    replace_once,
    successor,
)

# Fixed SQL with schema-qualified names.
# ruff: noqa: E501

TABLE = "administration_risk_review_pages"
APPLY_SIGNATURE = "review_administration_risk(uuid,uuid,integer)"
READ_SIGNATURE = "read_administration_risk_review(uuid,uuid)"
UNSENT_SIGNATURE = "release_reviewed_web_unsent(uuid)"

DDL = """
CREATE TABLE gmi.administration_risk_review_pages (
    request_id uuid NOT NULL CHECK(request_id<>'00000000-0000-0000-0000-000000000000'),
    page_no integer NOT NULL CHECK(page_no>0),
    actor_user_id uuid NOT NULL REFERENCES gmi.users(user_id),
    started_at timestamptz NOT NULL, recorded_at timestamptz NOT NULL,
    upper_key jsonb, cursor_key jsonb,
    decisions jsonb NOT NULL CHECK(jsonb_typeof(decisions)='array' AND jsonb_array_length(decisions)<=20),
    result jsonb NOT NULL CHECK(jsonb_typeof(result)='object' AND octet_length(result::text)<=4096),
    PRIMARY KEY(request_id,page_no),
    CHECK(recorded_at>=started_at),
    CHECK(result->>'request_id' IS NOT DISTINCT FROM request_id::text),
    CHECK((result->>'page')::integer IS NOT DISTINCT FROM page_no)
);
CREATE INDEX risk_review_actor_latest
    ON gmi.administration_risk_review_pages(actor_user_id,recorded_at DESC,request_id DESC,page_no DESC);
"""


def single_unsent(previous: str) -> str:
    """Reuse the effective locked and fenced reaper, scoped to exactly one key."""
    declaration = "FUNCTION gmi.reap_official_web_unsent_internal()"
    value = replace_once(
        previous, declaration, "FUNCTION gmi.release_reviewed_web_unsent(p_target uuid)"
    )
    return replace_once(
        value,
        "WHERE r.record->>'state'='reserved'",
        "WHERE r.operation_id=p_target AND r.record->>'state'='reserved'",
    )


READ = """
CREATE FUNCTION gmi.read_administration_risk_review(p_actor uuid,p_request uuid)
RETURNS jsonb LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $review_read$
DECLARE found_result jsonb;
BEGIN
    PERFORM gmi.administration_guard(p_actor,'observe');
    SELECT result INTO found_result FROM gmi.administration_risk_review_pages
        WHERE actor_user_id=p_actor AND (p_request IS NULL OR request_id=p_request)
        ORDER BY recorded_at DESC,request_id DESC,page_no DESC LIMIT 1;
    RETURN found_result;
END $review_read$;
"""

APPLY = """
CREATE FUNCTION gmi.review_administration_risk(p_actor uuid,p_request uuid,p_page integer)
RETURNS jsonb LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $review$
DECLARE prior gmi.administration_risk_review_pages%ROWTYPE; checkpoint jsonb; upper_bound jsonb;
    p_kind text; p_operation uuid; p_stage text; started timestamptz; stamp timestamptz;
    before_page jsonb; after_page jsonb; row_data jsonb; result jsonb; receipt jsonb;
    operation uuid; owner_id uuid; subrequest uuid; receipt_hash text; decision text;
    reviewed integer:=0; posted integer:=0; released bigint:=0; exceptions integer:=0;
    decisions jsonb:='[]'; last_reached boolean:=false; phase text;
BEGIN
    IF p_actor IS NULL OR p_actor IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR p_request IS NULL OR p_request='00000000-0000-0000-0000-000000000000'
       OR p_page IS NULL OR p_page<1 OR current_setting('transaction_isolation')<>'read committed'
    THEN RAISE EXCEPTION 'Reservation review denied.' USING ERRCODE='42501'; END IF;
    PERFORM gmi.password_policy_lock();
    PERFORM gmi.administration_guard(p_actor,'observe');
    PERFORM gmi.administration_guard(p_actor,'manual_recovery');
    PERFORM pg_advisory_xact_lock(18413,14);
    PERFORM singleton FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Accounting control unavailable.'; END IF;
    PERFORM gmi.administration_guard(p_actor,'manual_recovery');
    SELECT * INTO prior FROM gmi.administration_risk_review_pages
        WHERE request_id=p_request ORDER BY page_no DESC LIMIT 1;
    IF FOUND THEN
        IF prior.actor_user_id<>p_actor THEN RAISE EXCEPTION 'Reservation review conflict.'; END IF;
        IF p_page<=prior.page_no THEN
            SELECT r.result INTO STRICT result FROM gmi.administration_risk_review_pages r
                WHERE r.request_id=p_request AND r.page_no=p_page;
            RETURN result;
        END IF;
        IF p_page<>prior.page_no+1 OR prior.result->>'state'<>'continue'
        THEN RAISE EXCEPTION 'Reservation review is not resumable at this page.'; END IF;
        checkpoint:=prior.cursor_key; upper_bound:=prior.upper_key; started:=prior.started_at;
        p_kind:=checkpoint->>'kind'; p_operation:=(checkpoint->>'operation_id')::uuid; p_stage:=checkpoint->>'stage';
    ELSIF p_page<>1 THEN RAISE EXCEPTION 'Missing reservation review.';
    ELSE started:=clock_timestamp(); END IF;

    IF p_page=1 THEN
        SELECT q.snapshot INTO STRICT before_page FROM (__REVIEW_INVENTORY__) q(snapshot);
        upper_bound:=nullif(before_page->'last_key','null'::jsonb);
    ELSE
        SELECT q.snapshot INTO STRICT before_page FROM (__INVENTORY__) q(snapshot);
    END IF;
    IF (before_page->>'balanced')::boolean IS DISTINCT FROM true THEN phase:='ledger_conflict';
    ELSE
        FOR row_data IN SELECT value FROM jsonb_array_elements(before_page->'items') LOOP
            operation:=(row_data->>'operation_id')::uuid;
            IF upper_bound IS NULL OR (row_data->>'kind',operation,row_data->>'stage')>
                (upper_bound->>'kind',(upper_bound->>'operation_id')::uuid,upper_bound->>'stage')
            THEN last_reached:=true; EXIT; END IF;
            owner_id:=(row_data->>'owner_user_id')::uuid;
            checkpoint:=jsonb_build_object('kind',row_data->>'kind','operation_id',operation,'stage',row_data->>'stage');
            reviewed:=reviewed+1; decision:='retained'; subrequest:=NULL; receipt:=NULL;
            IF (row_data->>'observed_from')::timestamptz>started THEN decision:='later_reservation';
            ELSIF row_data->>'kind'='web' THEN
                BEGIN
                    CASE row_data->>'reason'
                    WHEN 'verified_money_unposted' THEN
                        SELECT receipt_sha256 INTO STRICT receipt_hash FROM gmi.official_web_money_receipts
                            WHERE operation_id=operation AND owner_user_id=owner_id;
                        subrequest:=gen_random_uuid();
                        receipt:=gmi.recover_administration_web_money(p_actor,subrequest,owner_id,operation,receipt_hash);
                        decision:='actual_posted';
                    WHEN 'source_assessment_needed' THEN
                        subrequest:=gen_random_uuid();
                        receipt:=gmi.assess_administration_web_log(p_actor,subrequest,operation);
                        decision:='budget_assessed';
                    WHEN 'dispatch_evidence_needed' THEN
                        IF gmi.release_reviewed_web_unsent(operation)=1 THEN decision:='unsent_released'; END IF;
                    ELSE NULL;
                    END CASE;
                EXCEPTION WHEN raise_exception OR no_data_found THEN
                    -- A stored attribution/eligibility failure rolls back just this item.
                    -- SQL timeouts, access failures and unexpected errors abort the transaction.
                    decision:='evidence_review'; subrequest:=NULL; exceptions:=exceptions+1;
                END;
            END IF;
            IF decision IN ('actual_posted','budget_assessed') AND (
                receipt->>'request_id' IS DISTINCT FROM subrequest::text OR receipt->>'operation_id' IS DISTINCT FROM operation::text
                OR receipt->>'owner_user_id' IS DISTINCT FROM owner_id::text)
            THEN RAISE EXCEPTION 'Economic receipt differs from the reviewed item.'; END IF;
            IF decision IN ('actual_posted','budget_assessed','unsent_released') THEN
                released:=released+(row_data->>'units')::bigint; posted:=posted+1;
            END IF;
            decisions:=decisions || jsonb_build_array(checkpoint || jsonb_build_object(
                'owner_user_id',owner_id,'units',row_data->'units','reason',row_data->>'reason',
                'decision',decision,'posting_request_id',subrequest));
            last_reached:=checkpoint=upper_bound;
            -- Bound locked writes to one actionable item; ordinary observations are cheap.
            EXIT WHEN last_reached OR decision IN ('actual_posted','budget_assessed','unsent_released','evidence_review');
        END LOOP;
        phase:=CASE WHEN last_reached OR reviewed=0 OR
            (reviewed=jsonb_array_length(before_page->'items') AND NOT (before_page->>'has_more')::boolean)
            THEN 'complete' ELSE 'continue' END;
    END IF;
    IF released>0 THEN
        SELECT q.snapshot INTO STRICT after_page FROM (__INVENTORY__) q(snapshot);
        IF (after_page->>'balanced')::boolean IS DISTINCT FROM true OR
           (before_page->>'held')::bigint-(after_page->>'held')::bigint IS DISTINCT FROM released
        THEN RAISE EXCEPTION 'Released amount and independent inventory disagree.'; END IF;
    ELSE after_page:=before_page; END IF;
    stamp:=clock_timestamp();
    result:=jsonb_build_object('request_id',p_request,'page',p_page,'state',phase,
        'started_at',started,'observed_at',stamp,
        'reviewed',COALESCE((prior.result->>'reviewed')::bigint,0)+reviewed,
        'posted',COALESCE((prior.result->>'posted')::bigint,0)+posted,
        'exceptions',COALESCE((prior.result->>'exceptions')::bigint,0)+exceptions,
        'released',COALESCE((prior.result->>'released')::bigint,0)+released,
        'held',after_page->'held','available',after_page->'available','cap',after_page->'cap',
        'remaining',after_page->'count');
    INSERT INTO gmi.administration_risk_review_pages
        (request_id,page_no,actor_user_id,started_at,recorded_at,upper_key,cursor_key,decisions,result)
        VALUES(p_request,p_page,p_actor,started,stamp,upper_bound,checkpoint,decisions,result);
    RETURN result;
END $review$;
""".replace("__REVIEW_INVENTORY__", REVIEW_INVENTORY).replace(
    "__INVENTORY__", INVENTORY
)  # Frozen predecessor.


# All three reads see the same classes of liability. The existing web-only
# posting branch cannot act on an experiment, regardless of its review status.
APPLY_172 = successor(
    APPLY,
    (
        (REVIEW_INVENTORY, REVIEW_INVENTORY_172),
        (f"before_page FROM ({INVENTORY})", f"before_page FROM ({INVENTORY_172})"),
        (f"after_page FROM ({INVENTORY})", f"after_page FROM ({INVENTORY_172})"),
        (
            "'remaining',after_page->'count'",
            """'evaluation_assessed',after_page->'evaluation_assessed',
        'remaining',after_page->'count'""",
        ),
    ),
)
