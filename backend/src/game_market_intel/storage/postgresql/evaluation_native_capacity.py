"""Check remaining approved exposure and actual source groups on opening."""

from game_market_intel.research_reports.quality_pair.experiment_batch import charges
from game_market_intel.storage.postgresql.evaluation_native_routes import values
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once


def headroom(sql: str) -> str:
    sql = replace_once(sql, "spent bigint;", "spent bigint; wire jsonb; idx integer;")
    sql = replace_once(
        sql,
        "    FOR spec IN SELECT * FROM (VALUES",
        """    SELECT convert_from(p.packet,'UTF8')::jsonb,
            array_position(r.samples,subject) INTO STRICT wire,idx
        FROM gmi.evaluation_packets p JOIN gmi.evaluation_rosters r USING(study)
        JOIN gmi.evaluation_plans a USING(study)
        WHERE p.study=study_id AND r.trial_id=trial AND r.owner_id=who
          AND encode(sha256(p.packet),'hex')=a.seal
          AND cardinality(r.samples)-remaining+1=array_position(r.samples,subject);
    FOR spec IN
    SELECT name,remaining*calls AS calls,remaining*bytes AS bytes FROM (VALUES""",
    )
    sql = replace_once(
        sql,
        ") AS s(name,calls,bytes) ORDER BY s.name LOOP",
        f""") AS s(name,calls,bytes)
    WHERE gmi.evaluation_native_path(wire,idx) IS NULL
    UNION ALL
    SELECT v.name,count(*),sum(v.cap) FROM generate_series(idx,idx+remaining-1) i
    CROSS JOIN LATERAL unnest(gmi.evaluation_native_path(wire,i)) path(slot)
    JOIN (VALUES
{values()}
    ) v(pos,name,grp,stage,cap) ON path.slot=v.pos
    GROUP BY v.name ORDER BY 1 LOOP""",
    )
    sql = replace_once(sql, ">=remaining*spec.calls", ">=spec.calls")
    return replace_once(sql, ">=remaining*spec.bytes", ">=spec.bytes")


def enter(sql: str) -> str:
    sql = replace_once(
        sql,
        "packet jsonb;",
        "packet jsonb; remaining_cost bigint; position_no integer;",
    )
    exposure = "roster.review+CASE WHEN k=0 THEN 0 ELSE roster.research/n*(n-k+1) END"
    if sql.count(exposure) != 2:
        raise ValueError("Unexpected admission risk expressions.")
    sql = sql.replace(exposure, "remaining_cost")
    sql = replace_once(
        sql,
        "    finish:=least(plan.deadline, started+cap);",
        f"""    remaining_cost:={exposure};
    position_no:=CASE WHEN k=0 THEN 24 ELSE 1 END;
    IF gmi.evaluation_native_path(packet,greatest(k,1)) IS NOT NULL THEN
        IF k=1 THEN
            IF task::text IS DISTINCT FROM packet#>>'{{continuation,ticket}}'
            THEN RAISE EXCEPTION 'Different successor'; END IF;
            position_no:=3;
        END IF;
        -- New budgets exclude carry. Only subtract actual physical postings
        -- in this study. The source and the three original books are intact.
        SELECT least((roster.budget->>'total')::bigint-coalesce(sum(x.consumed),0),
            (roster.budget->>'review')::bigint+CASE WHEN k=0 THEN 0 ELSE
                (roster.budget->>'research')::bigint-coalesce(sum(x.consumed),0) END)
        INTO remaining_cost FROM gmi.evaluation_tickets a
        JOIN gmi.evaluation_positions v USING(ticket)
        JOIN gmi.evaluation_results x USING(operation) WHERE a.study=study_id;
    END IF;
    finish:=least(plan.deadline, started+cap);""",
    )
    return replace_once(
        sql,
        f"""CASE WHEN k=0 THEN 24 ELSE 1 END,
           CASE WHEN k=0 THEN {charges()[23]} ELSE {charges()[0]} END)""",
        f"""position_no,CASE position_no WHEN 24 THEN {charges()[23]}
               WHEN 3 THEN {charges()[2]} ELSE {charges()[0]} END)""",
    )
