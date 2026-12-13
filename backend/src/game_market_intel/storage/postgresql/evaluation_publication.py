"""Time-bound private release checks and one PDF claim per first edition."""

from game_market_intel.storage.postgresql.evaluation_source_journal import _protect


def storage() -> str:
    return f"""
CREATE TABLE gmi.evaluation_exports (
    panel uuid NOT NULL REFERENCES gmi.evaluation_tickets(ticket),
    subject uuid NOT NULL REFERENCES gmi.evaluation_tickets(ticket),
    arm text NOT NULL CHECK(arm IN ('baseline','candidate')),
    lang text NOT NULL CHECK(lang IN ('en','zh-CN','zh-TW')),
    digest text NOT NULL CHECK(digest ~ '^[a-f0-9]{{64}}$'),
    reviewed text NOT NULL REFERENCES gmi.evaluation_entries(head),
    committed text NOT NULL REFERENCES gmi.evaluation_entries(head),
    claimed timestamptz NOT NULL CHECK(isfinite(claimed)),
    PRIMARY KEY(subject,arm,lang)
);
{_protect("evaluation_exports")}
"""


def internal() -> str:
    return """
CREATE FUNCTION gmi.evaluation_delivery(
    who uuid,batch uuid,panel_id uuid,bound text,review_head text,
    item uuid,case_head text,side text,locale text,pin text,purpose text
) RETURNS timestamptz LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $delivery$
DECLARE
    stamp timestamptz; finish timestamptz;
BEGIN
    IF (purpose IN ('view','claim','confirm') AND side IN ('baseline','candidate')
        AND locale IN ('en','zh-CN','zh-TW') AND pin ~ '^[a-f0-9]{64}$')
        IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Invalid edition'; END IF;
    PERFORM gmi.password_policy_lock();
    PERFORM pg_advisory_xact_lock(18413,14);
    stamp:=clock_timestamp();
    SELECT p.deadline INTO STRICT finish FROM gmi.evaluation_plans p
        JOIN gmi.evaluation_rosters r USING(study)
        JOIN gmi.evaluation_tickets a ON a.study=p.study AND a.lane=0
        JOIN gmi.evaluation_tickets b ON b.study=p.study AND b.lane>0
        JOIN gmi.evaluation_entries v ON v.ticket=a.ticket AND v.kind='review'
        JOIN gmi.evaluation_entries c ON c.ticket=b.ticket AND c.kind='pair'
        WHERE p.study=batch AND p.owner_id=who AND r.owner_id=who
          AND p.withdrawn IS NULL AND r.stopped IS NULL
          AND p.deadline=r.deadline AND r.opens<=stamp AND stamp<r.deadline
          AND a.ticket=panel_id AND a.binding=bound AND b.ticket=item
          AND a.stopped<=stamp AND b.stopped<=a.opens
          AND v.head=review_head AND c.head=case_head
          AND gmi.evaluation_tip(a.ticket)=review_head
          AND gmi.evaluation_tip(b.ticket)=case_head
          AND gmi.password_business_guard(who) IS TRUE
          AND gmi.designated_test_account(who) IS TRUE
          AND gmi.private_research_member(who,p.trial_id) IS TRUE;
    IF purpose='claim' THEN
        INSERT INTO gmi.evaluation_exports
        VALUES(panel_id,item,side,locale,pin,review_head,case_head,stamp);
    ELSIF purpose='confirm' AND NOT EXISTS(
        SELECT FROM gmi.evaluation_exports x WHERE x.panel=panel_id
          AND x.subject=item AND x.arm=side AND x.lang=locale
          AND x.digest=pin AND x.reviewed=review_head AND x.committed=case_head)
    THEN RAISE EXCEPTION 'Missing export claim'; END IF;
    RETURN finish;
END
$delivery$;
REVOKE ALL ON FUNCTION gmi.evaluation_delivery(
    uuid,uuid,uuid,text,text,uuid,text,text,text,text,text) FROM PUBLIC;
"""
