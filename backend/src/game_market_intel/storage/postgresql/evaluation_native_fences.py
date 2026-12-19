"""Apply the reviewed schedule at entry, dispatch, result and checkpoint.

A paid first lane records an independently verified collection with zero
new root HTTP requests. No placeholder observations or old projection writes.
"""

from game_market_intel.storage.postgresql.evaluation_native_routes import extend
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

FENCE = (
    "fence_evaluation_source(uuid,uuid,uuid,text,integer,text,integer,text,"
    "integer,text,uuid)"
)
RECORD = "record_evaluation_source(uuid,uuid,uuid,integer,integer,boolean,bigint)"
UNKNOWN = "source_provider_unknown(uuid,text,uuid)"


def _prior(sample: str, slot: str) -> str:
    # Ordinality and equality of the entire prefix, including planned gaps.
    return f"""array_position(route,{slot}) IS NULL
        OR ARRAY(SELECT x.slot FROM gmi.evaluation_source_calls x
            WHERE x.sample={sample} ORDER BY x.slot)
          IS DISTINCT FROM route[1:array_position(route,{slot})-1]
        OR EXISTS (SELECT FROM gmi.evaluation_source_calls x
            LEFT JOIN gmi.evaluation_source_results obs USING(permit)
            WHERE x.sample={sample} AND (obs.complete AND obs.status=200
                AND obs.cost_nano=0 AND obs.observed>=x.issued
                AND obs.observed<=clock_timestamp()) IS DISTINCT FROM true)"""


def fence(sql: str) -> str:
    sql = extend(sql, rows=1)
    sql = replace_once(sql, "cleanup boolean;", "cleanup boolean; route integer[];")
    sql = replace_once(
        sql,
        "    cleanup:=stage_name='revoke';",
        """    cleanup:=stage_name='revoke';
    IF NOT cleanup THEN route:=gmi.evaluation_source_steps(sample_id); END IF;
    IF (route IS NULL)<>(pos<=41) THEN
        RAISE EXCEPTION 'Wrong source protocol';
    END IF;""",
    )
    # Keep all shared liveness, permission and provider-specific unknown
    # fences. Only the old all-provider cycle test requires an IGDB receipt.
    sql = replace_once(
        sql,
        """           OR EXISTS (
                SELECT FROM gmi.evaluation_source_calls c
                JOIN gmi.evaluation_source_windows prior USING(sample)
                LEFT JOIN""",
        """           OR (route IS NULL AND (EXISTS (
                SELECT FROM gmi.evaluation_source_calls c
                JOIN gmi.evaluation_source_windows prior USING(sample)
                LEFT JOIN""",
    )
    sql = replace_once(
        sql,
        "cleanup_call.slot=c.slot+3))",
        "cleanup_call.slot=c.slot+3))))",
    )
    sql = replace_once(
        sql,
        "        IF EXISTS (SELECT FROM gmi.evaluation_source_calls\n",
        f"""        IF route IS NOT NULL THEN
            IF {_prior("sample_id", "pos")}
               OR EXISTS(SELECT FROM gmi.evaluation_source_calls a
                   WHERE a.sample=sample_id AND (a.slot>=52)=(pos>=52)
                     AND a.issued<=t-interval '120 seconds')
            THEN RAISE EXCEPTION 'Missing or expired native prerequisite'; END IF;
        ELSIF EXISTS (SELECT FROM gmi.evaluation_source_calls
""",
    )
    return sql


def turn(sql: str) -> str:
    sql = extend(sql, groups_count=2)
    sql = replace_once(
        sql, "count_prior integer;", "count_prior integer; route integer[];"
    )
    sql = replace_once(
        sql,
        "        SELECT count(*) INTO count_prior",
        """        route:=gmi.evaluation_source_steps(subject);
        IF (route IS NULL)<>(first_pos<=41) THEN
            RAISE EXCEPTION 'Wrong turn protocol';
        END IF;
        SELECT count(*) INTO count_prior""",
    )
    sql = replace_once(
        sql,
        "(c.slot>16)=(first_pos>16)",
        "((c.slot BETWEEN 17 AND 41) OR c.slot>=52)="
        "((first_pos BETWEEN 17 AND 41) OR first_pos>=52)",
    )
    sql = replace_once(
        sql,
        "OR (first_pos=1 AND proof<>bound)",
        f"""OR (route IS NOT NULL AND (
                {_prior("subject", "first_pos")}
                OR count_prior+gmi.evaluation_prefix_count(who,task)
                     <>(CASE WHEN first_pos>=52 THEN 2 ELSE 0 END)
                OR (first_pos<52 AND expected<>bound)
                OR ((first_pos>=52) IS DISTINCT FROM EXISTS(
                    SELECT FROM gmi.evaluation_entries
                    WHERE ticket=task AND kind='collection'))
                OR EXISTS(SELECT FROM gmi.evaluation_entries
                    WHERE ticket=task AND kind='strategy')))
           OR (route IS NULL AND ((first_pos=1 AND proof<>bound)""",
    )
    return replace_once(
        sql,
        "ELSE 0 END)\n           OR (SELECT count(*) FROM gmi.evaluation_positions",
        "ELSE 0 END)))\n           OR (SELECT count(*) FROM gmi.evaluation_positions",
    )


def projection(sql: str) -> str:
    sql = extend(sql, groups_count=2)
    sql = replace_once(
        sql,
        "(slot>16)=(first_pos>16)",
        "((slot BETWEEN 17 AND 41) OR slot>=52)="
        "((first_pos BETWEEN 17 AND 41) OR first_pos>=52)",
    )
    return replace_once(
        sql, "(first_pos<=16)", "(first_pos<=16 OR first_pos BETWEEN 42 AND 51)"
    )


def checkpoint(sql: str) -> str:
    sql = extend(sql, groups_count=1)
    sql = replace_once(sql, "target_id uuid;", "target_id uuid; route integer[];")
    sql = replace_once(
        sql,
        "IF tag IN ('collection','strategy') THEN",
        """IF tag IN ('collection','strategy') THEN
        route:=gmi.evaluation_source_steps(target_id);
        IF route IS NOT NULL THEN
            IF tag='collection' THEN
                route:=route[1:array_position(route,52)-1];
            ELSIF NOT EXISTS (SELECT FROM gmi.evaluation_entries
                WHERE ticket=task AND kind='collection') THEN
                RAISE EXCEPTION 'Missing native collection';
            END IF;
            IF ARRAY(SELECT slot FROM gmi.evaluation_source_calls
                    WHERE sample=target_id ORDER BY slot) IS DISTINCT FROM route
                OR ARRAY(SELECT slot FROM gmi.evaluation_source_plan
                    WHERE sample=target_id ORDER BY slot) IS DISTINCT FROM route
            THEN RAISE EXCEPTION 'Incomplete native custody'; END IF;
        END IF;""",
    )
    sql = replace_once(
        sql,
        "OR (SELECT count(*) FROM gmi.evaluation_source_calls",
        "OR (route IS NULL AND ((SELECT count(*) FROM gmi.evaluation_source_calls",
    )
    return replace_once(sql, "slot=41))", "slot=41))))")
