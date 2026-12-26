"""Candidate SC161 definition transforms for isolated R2 rehearsals.

Two closed markers are evidence only. The one historical unknown stays in
the existing balances and never contributes a vote. A ticket, lease or first
checkpoint alone cannot authorize a paid operation. No installer or grants
to runtime roles live here.
"""

from hashlib import sha256

from game_market_intel.research_reports.model_recovery import canonical_sha256
from game_market_intel.research_reports.quality_pair.core import encoded, wire
from game_market_intel.research_reports.quality_pair.experiment_batch import (
    charges,
    output_caps,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_relations import (
    PROTOCOL,
    LinkedResponse,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_risk import (
    R2_LIMIT,
    UNIT,
)
from game_market_intel.research_reports.strategy_agents import _prompt
from game_market_intel.storage.postgresql import (
    comparison_budget_sql,
    continuation_upgrade,
    evaluation_actions,
    evaluation_admission,
    evaluation_contacts,
    evaluation_journal,
    evaluation_lane,
    evaluation_panel_start,
    evaluation_prefix,
    evaluation_sequence,
)
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

PRIOR = "evaluation_panel_prior(uuid,uuid,uuid)"
UNTIL = "evaluation_panel_until(uuid,uuid)"


def helpers() -> str:
    """Private invoker functions. Install after the separately approved gates."""
    return f"""
CREATE FUNCTION gmi.evaluation_panel_prior(p_owner uuid,p_study uuid,p_task uuid)
RETURNS uuid LANGUAGE plpgsql VOLATILE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $prior$
DECLARE
    g gmi.evaluation_panel_r2%ROWTYPE;
    pending uuid;
BEGIN
    SELECT * INTO g FROM gmi.evaluation_panel_r2 WHERE study=p_study;
    IF NOT FOUND THEN
        IF EXISTS (SELECT FROM gmi.evaluation_packets k WHERE k.study=p_study
            AND convert_from(k.packet,'UTF8')::jsonb#>>'{{order,rules,review_protocol}}'
                ='{PROTOCOL}')
        THEN RAISE EXCEPTION 'Unregistered panel'; END IF;
        RETURN NULL;
    END IF;
    SELECT i.operation INTO STRICT pending
    FROM gmi.evaluation_panel_isolations i
    JOIN gmi.evaluation_rosters r ON r.study=g.study AND r.owner_id=g.owner_id
    JOIN gmi.evaluation_packets k ON k.study=r.study
    WHERE i.owner_id=p_owner AND g.owner_id=p_owner
      AND i.study=g.old_study AND i.ticket=g.old_task
      AND g.study<>i.study AND g.ticket<>i.ticket
      AND (p_task IS NULL OR p_task=g.ticket)
      AND g.protocol_hash='{PROTOCOL}' AND g.approval=r.approval
      AND g.seal=encode(sha256(k.packet),'hex')
      AND convert_from(k.packet,'UTF8')::jsonb#>>'{{order,rules,review_protocol}}'
            =g.protocol_hash
      AND cardinality(r.samples)=2 AND r.review={R2_LIMIT}
      AND (r.budget->>'review')::bigint=r.review
      AND (r.budget->>'total')::bigint>=r.review
      AND r.budget#>'{{phases,5}}'=to_jsonb({9 * UNIT}::bigint)
      AND r.budget#>'{{phases,6}}'=to_jsonb({9 * UNIT}::bigint)
      AND NOT EXISTS (SELECT FROM generate_series(23,40) slot
          WHERE r.budget->'items'->slot IS DISTINCT FROM to_jsonb({UNIT}::bigint))
      AND r.stopped IS NULL AND clock_timestamp()>=r.opens AND g.deadline<=r.deadline;
    IF pending IS NULL OR gmi.evaluation_panel_history(p_owner,p_study) IS NOT TRUE
       OR gmi.evaluation_panel_markers(p_owner,p_study) IS NOT TRUE
       -- The history gate also verifies the original isolated hold.
       OR clock_timestamp()>=g.deadline
    THEN RAISE EXCEPTION 'Unverified panel history'; END IF;
    RETURN pending;
END
$prior$;
REVOKE ALL ON FUNCTION gmi.{PRIOR} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{PRIOR} TO gmi_auth_function_owner;

CREATE FUNCTION gmi.evaluation_panel_until(p_owner uuid,p_task uuid)
RETURNS timestamptz LANGUAGE plpgsql VOLATILE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC'
SET join_collapse_limit=4 SET from_collapse_limit=4 SET jit=off AS $until$
DECLARE
    p_study uuid; p_seal text; p_release text; expires timestamptz;
BEGIN
    SELECT study,seal,release INTO STRICT p_study,p_seal,p_release
        FROM gmi.evaluation_panel_r2 WHERE ticket=p_task AND owner_id=p_owner;
    SELECT a.auth_until INTO STRICT expires
    {evaluation_panel_start._TARGET}
      AND t.ticket=p_task AND {evaluation_panel_start._ACTIVE}
      AND {evaluation_panel_start._INTACT}
      AND a.xmin<>pg_current_xact_id()::xid AND a.auth_until<=s.idle_expires_at
      AND q.session_id=current_setting('app.password_session_id')::uuid
      AND q.credential_digest=decode(current_setting(
          'app.password_credential_digest'),'hex')
      AND q.session_policy=current_setting('app.password_policy_version')
      AND s.absolute_expires_at=current_setting('app.password_deadline')::timestamptz
      AND least(l.until_at,a.auth_until)>clock_timestamp();
    RETURN expires;
END
$until$;
REVOKE ALL ON FUNCTION gmi.{UNTIL} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{UNTIL} TO gmi_auth_function_owner;
"""


def _declare(sql: str) -> str:
    return replace_once(sql, "DECLARE\n", "DECLARE\n    panel_prior uuid;\n")


def _earlier(sql: str, study: str, lane: str) -> str:
    # The independently verified two-marker case has no physical research
    # positions or draft transfers. Still count any unexpected physical rows.
    legacy = comparison_budget_sql._panel(
        evaluation_sequence._earlier(study, lane), study, lane
    )
    # In PL/pgSQL IF expressions a top-level THEN ends the condition.
    return replace_once(
        sql, legacy, f"(CASE WHEN panel_prior IS NOT NULL THEN 46 ELSE {legacy} END)"
    )


def _holds(sql: str) -> str:
    # NULL only on an ordinary study. Every unresolved operation then blocks.
    return replace_once(
        sql,
        "WHERE x.operation IS NULL)",
        "WHERE x.operation IS NULL AND operation IS DISTINCT FROM panel_prior)",
    )


def control(sql: str) -> str:
    """Do not touch propose or stop. Only lane zero can receive permission."""
    sql = _earlier(_holds(_declare(sql)), "p_study", "p_lane")
    return replace_once(
        sql,
        "n:=cardinality(roster.samples);\n            IF EXISTS (",
        """n:=cardinality(roster.samples);
            panel_prior:=gmi.evaluation_panel_prior(p_owner,p_study,NULL);
            IF panel_prior IS NOT NULL THEN
                IF p_lane<>0 THEN RAISE EXCEPTION 'Panel only'; END IF;
            ELSIF EXISTS (""",
    )


def enter(sql: str) -> str:
    sql = _holds(_declare(sql))
    sql = replace_once(
        sql,
        "k:=approved.lane;\n    IF ((packet ? 'frozen') IS TRUE)",
        """k:=approved.lane;
    panel_prior:=gmi.evaluation_panel_prior(who,study_id,task);
    IF panel_prior IS NOT NULL THEN
        IF k<>0 THEN RAISE EXCEPTION 'Panel only'; END IF;
    ELSIF ((packet ? 'frozen') IS TRUE)""",
    )
    sql = replace_once(
        sql,
        "IF gmi.evaluation_native_path(packet,greatest(k,1)) IS NOT NULL THEN",
        """IF panel_prior IS NOT NULL THEN
        remaining_cost:=roster.review;
    ELSIF gmi.evaluation_native_path(packet,greatest(k,1)) IS NOT NULL THEN""",
    )
    anchor = "finish:=least(plan.deadline, started+cap);"
    return replace_once(
        sql,
        anchor,
        anchor
        + """
    IF panel_prior IS NOT NULL THEN
        SELECT least(finish,g.deadline) INTO STRICT finish
            FROM gmi.evaluation_panel_r2 g WHERE g.ticket=task AND g.study=study_id;
    END IF;""",
    )


def credit(sql: str) -> str:
    """Keep owner, ticket, plan and packet checks ahead of the specialized path."""
    sql = replace_once(sql, "lane_no integer;", "lane_no integer; cohort uuid;")
    sql = replace_once(
        sql,
        "::jsonb,t.lane\n    INTO STRICT trial,first_ticket,packet,lane_no",
        "::jsonb,t.lane,t.study\n"
        "    INTO STRICT trial,first_ticket,packet,lane_no,cohort",
    )
    anchor = "SELECT * INTO row_data FROM gmi.evaluation_resolved()"
    return replace_once(
        sql,
        anchor,
        """IF gmi.evaluation_panel_prior(who,cohort,
        CASE WHEN lane_no=0 THEN task END) IS NOT NULL
    THEN
        IF lane_no NOT IN (0,1,2) THEN RAISE EXCEPTION 'Invalid panel lane'; END IF;
        RETURN CASE WHEN lane_no=0 THEN 0 ELSE 23 END;
    END IF;
    """
        + anchor,
    )


def money(sql: str) -> str:
    sql = _earlier(_declare(sql), "w.study", "w.lane")
    # The panel never has research credit on its own ticket. The same
    # decision below already verifies both sealed lanes and the old hold.
    sql = replace_once(
        sql,
        "+gmi.evaluation_prefix_count(p_owner,p_ticket)",
        " + (CASE WHEN panel_prior IS NOT NULL THEN 0 ELSE "
        "gmi.evaluation_prefix_count(p_owner,p_ticket) END)",
    )
    anchor = "IF a IN ('reserve','dispatch','skip') THEN"
    sql = replace_once(
        sql,
        anchor,
        """IF EXISTS (SELECT FROM gmi.evaluation_panel_isolations i
        WHERE i.ticket=p_ticket OR i.operation=p_op)
    THEN RAISE EXCEPTION 'Historical panel remains isolated'; END IF;
    """
        + anchor
        + """
        panel_prior:=gmi.evaluation_panel_prior(p_owner,w.study,p_ticket);
        IF panel_prior IS NOT NULL THEN
            IF w.lane<>0 THEN RAISE EXCEPTION 'Panel only'; END IF;
            PERFORM gmi.evaluation_panel_until(p_owner,p_ticket);
        END IF;""",
    )
    return replace_once(
        sql,
        "WHERE x.operation IS NULL AND h.operation<>p_op)",
        """WHERE x.operation IS NULL AND h.operation<>p_op
              AND h.operation IS DISTINCT FROM panel_prior)""",
    )


def _envelope() -> str:
    """Verify the frozen contract at construction. Never embed a ballot."""
    prompt = _prompt("experiment_review") + "\n" + _prompt("experiment_relations")
    value = wire(prompt, "", LinkedResponse, output_caps()[-1]).wire
    value.update(background=False, store=False)
    if (
        canonical_sha256(["private-relations-v2", value, UNIT]) != PROTOCOL
        or charges()[23:] != (UNIT,) * 18
    ):
        raise ValueError("Changed R2 wire or quote.")
    del value["instructions"], value["input"]
    template = encoded(value).replace("'", "''")
    return f"""
    IF EXISTS (SELECT FROM gmi.evaluation_panel_r2 g WHERE g.study=w.study) THEN
        PERFORM gmi.evaluation_panel_until(who,task);
        IF w.lane<>0 OR pos NOT BETWEEN 1 AND 36 OR step NOT BETWEEN 24 AND 41
        THEN RAISE EXCEPTION 'Not an R2 position'; END IF;
        IF request_hash IS NOT NULL AND (
            convert_from(payload,'UTF8') IS JSON OBJECT WITH UNIQUE KEYS
            AND convert_from(payload,'UTF8')::jsonb->>'nonce' ~ '^[a-f0-9]{{64}}$'
            AND convert_from(payload,'UTF8')::jsonb-ARRAY['nonce','envelope']='{{}}'
            AND fs_wire-ARRAY['metadata','instructions','input']='{template}'::jsonb
            AND encode(sha256(convert_to(fs_wire->>'instructions','UTF8')),'hex')
                ='{sha256(prompt.encode()).hexdigest()}'
            AND jsonb_typeof(fs_wire->'input')='string'
            AND (fs_wire->>'input') IS JSON OBJECT WITH UNIQUE KEYS
            AND fs_wire#>>'{{metadata,gml_request_sha256}}' ~ '^[a-f0-9]{{64}}$'
            AND fs_wire->'metadata'=jsonb_build_object('gml_operation_id',op,
                'gml_stage','synthesis','gml_request_sha256',
                fs_wire#>>'{{metadata,gml_request_sha256}}')
        ) IS NOT TRUE THEN RAISE EXCEPTION 'Changed R2 review contract'; END IF;
    ELSIF fs_wire#>>'{{text,format,name}}'='LinkedResponse'
    THEN RAISE EXCEPTION 'Unregistered R2 wire'; END IF;
    """


def reserve(sql: str) -> str:
    # SC161 already extracts the actual envelope before this insertion.
    anchor = "INSERT INTO gmi.evaluation_positions VALUES(op,task,pos,subject,step,"
    return replace_once(sql, anchor, _envelope() + anchor)


def _live(counter: str) -> str:
    return f"""IF NOT EXISTS (SELECT FROM gmi.evaluation_leases l
            JOIN gmi.evaluation_tickets t USING(ticket)
            WHERE l.ticket=task AND l.worker=agent AND l.fence={counter}
              AND l.token_hash=sha256(uuid_send(token)) AND t.binding=bound
              AND t.stopped IS NULL AND least(l.until_at,t.deadline)>clock_timestamp())
        THEN RAISE EXCEPTION 'Expired panel worker'; END IF;"""


def fence(sql: str) -> str:
    # Claim and the first checkpoint precede acceptance. Once the receipt
    # exists, its original deadline also bounds checkpointing and renewal.
    anchor = "PERFORM gmi.evaluation_prefix_count(who,task);"
    return replace_once(
        sql,
        anchor,
        anchor
        + f"""
    IF EXISTS (SELECT FROM gmi.evaluation_panel_r2 WHERE ticket=task) THEN
        IF EXISTS (SELECT FROM gmi.evaluation_panel_starts WHERE ticket=task) THEN
            PERFORM gmi.evaluation_panel_until(who,task);
        END IF;
        {_live("seq_no")}
    END IF;""",
    )


def check(sql: str) -> str:
    # Keep the contact deadline used for exact independent readback.
    # The transport applies its own shorter cap and settlement margin.
    anchor = "UPDATE gmi.evaluation_contacts SET checked=stamp,"
    sql = replace_once(
        sql,
        "deadline_at timestamptz;",
        "deadline_at timestamptz; authority timestamptz;",
    )
    return replace_once(
        sql,
        anchor,
        f"""IF EXISTS (SELECT FROM gmi.evaluation_panel_r2 WHERE ticket=task) THEN
        authority:=gmi.evaluation_panel_until(who,task);
        {_live("num")}
        stamp:=clock_timestamp();
        IF attempt<>0 OR h.account_day<>stamp::date OR authority IS NULL
            OR least(deadline_at,authority)<stamp+interval '30 seconds'
        THEN RAISE EXCEPTION 'Expired panel contact'; END IF;
    END IF;
    """
        + anchor,
    )


INTERNAL: dict[str, continuation_upgrade.Rewrite] = {
    evaluation_admission.CONTROL: control,
    evaluation_lane.ENTER: enter,
    evaluation_prefix.CREDIT: credit,
    continuation_upgrade._MONEY: money,
    evaluation_actions.RESERVE: reserve,
    evaluation_journal.FENCE: fence,
    evaluation_contacts.CHECK: check,
}
