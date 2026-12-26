"""SC164. One independently bound ordered ballot after two settled failures."""

from hashlib import sha256

from game_market_intel.research_reports.quality_pair import experiment_panel_ordered
from game_market_intel.research_reports.quality_pair.core import encoded
from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    COMBINED,
    ORDERED,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_relations import (
    PROTOCOL,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_risk import (
    COMBINED_FEE,
    COMBINED_LIMIT,
    ORDERED_LIMIT,
    ORDERED_TOTAL,
    PRIOR_FEE,
    TOTAL_LIMIT,
)
from game_market_intel.research_reports.strategy_agents import _prompt
from game_market_intel.storage.postgresql import evaluation_panel_closed as closed
from game_market_intel.storage.postgresql import evaluation_panel_combined as combined
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

STORAGE = f"""
ALTER TABLE gmi.evaluation_panel_r2 DROP CONSTRAINT evaluation_panel_protocol,
    ADD CONSTRAINT evaluation_panel_protocol CHECK(
        (singleton=1 AND protocol_hash='{PROTOCOL}') OR
        (singleton=2 AND protocol_hash='{COMBINED}') OR
        (singleton=3 AND protocol_hash='{ORDERED}'));
"""

# Apply the same journal, session, position, closure and three-book proof to
# the R3 record. The anchor is still the first isolated, unresolved liability.
OBSERVED = replace_once(
    closed.OBSERVED,
    f"g.singleton=1 AND g.protocol_hash='{PROTOCOL}'",
    f"""g.singleton=2 AND g.protocol_hash='{COMBINED}'
        AND gmi.evaluation_panel_excluded(g.owner_id,g.old_study,g.old_task) IS NOT NULL
        AND EXISTS (
            SELECT FROM gmi.evaluation_panel_r2 older
            JOIN gmi.evaluation_plans plan ON plan.study=older.study
            WHERE older.singleton=1 AND older.owner_id=g.owner_id
              AND older.old_study=g.old_study AND older.old_task=g.old_task
              AND older.ledger_pin=g.ledger_pin AND older.research_paid=g.research_paid
              AND plan.withdrawn<=r.opens)""",
)
OBSERVED = replace_once(
    OBSERVED, f"x.consumed={PRIOR_FEE}", f"x.consumed={COMBINED_FEE}"
)
OBSERVED = replace_once(
    OBSERVED,
    f"+{COMBINED_LIMIT}::bigint<={TOTAL_LIMIT}::bigint",
    f"+{ORDERED_LIMIT}::bigint<={ORDERED_TOTAL}::bigint",
)
OBSERVED = replace_once(OBSERVED, "excluded-v3", "excluded-v4")
SIGNATURE = "evaluation_combined_excluded(uuid,uuid,uuid)"
DEFINITION = replace_once(closed.DEFINITION, closed.OBSERVED, OBSERVED)
DEFINITION = replace_once(
    DEFINITION,
    "CREATE FUNCTION gmi.evaluation_panel_excluded(",
    "CREATE FUNCTION gmi.evaluation_combined_excluded(",
).replace(closed.SIGNATURE, SIGNATURE)


def link() -> str:
    sql = replace_once(combined.link(), "VALUES (2,u,s,t,", "VALUES (3,u,s,t,")
    return replace_once(sql, COMBINED, ORDERED)


def references() -> str:
    sql = combined.references()
    if (
        sql.count("g.singleton=2") != 3
        or sql.count(COMBINED) != 3
        or sql.count("sealed-panel-r3:") != 9
    ):
        raise ValueError("Unexpected R3 reference domains.")
    return (
        sql.replace("g.singleton=2", "g.singleton=3")
        .replace(COMBINED, ORDERED)
        .replace("sealed-panel-r3:", "sealed-panel-r4:")
    )


def custody() -> str:
    # Both closed predecessors must refer to these same research books.
    sql = replace_once(
        combined.custody(),
        f"g.singleton=2 AND g.protocol_hash='{COMBINED}'",
        f"""g.singleton=3 AND g.protocol_hash='{ORDERED}'
      AND gmi.evaluation_combined_excluded(who,g.old_study,g.old_task) IS NOT NULL""",
    )
    sql = replace_once(
        sql,
        "AND EXISTS (\n        SELECT FROM gmi.evaluation_panel_r2 former",
        "AND 2=(SELECT count(*) FROM gmi.evaluation_panel_r2 former",
    )
    sql = replace_once(sql, "former.singleton=1", "former.singleton IN (1,2)")
    return sql


def read() -> str:
    return replace_once(
        combined.read(),
        "'excluded',gmi.evaluation_panel_excluded(p_owner,prior_study,prior_task)",
        """'excluded',gmi.evaluation_panel_excluded(p_owner,prior_study,prior_task),
        'prior_combined',gmi.evaluation_combined_excluded(p_owner,prior_study,prior_task)""",
    )


def prior(sql: str) -> str:
    sql = replace_once(
        sql,
        f"IN ('{PROTOCOL}','{COMBINED}'))",
        f"IN ('{PROTOCOL}','{COMBINED}','{ORDERED}'))",
    )
    return replace_once(
        sql,
        f"g.singleton=2 AND g.protocol_hash='{COMBINED}'",
        f"g.singleton=3 AND g.protocol_hash='{ORDERED}'",
    )


# Independent reconstruction from the projected input. Verify the label of
# every ordered option before concatenating it. Never use packet prose as SQL.
SHAPE = """
CREATE FUNCTION gmi.evaluation_ordered_shape(doc jsonb, base jsonb)
RETURNS jsonb LANGUAGE plpgsql IMMUTABLE STRICT SECURITY INVOKER
SET search_path=pg_catalog,pg_temp AS $fn$
DECLARE
  p text := left(doc->>'packet', 6);
  arm text; prefix text;
  ling text[] := array['en','zh-CN','zh-TW'];
  fields text[] := array['en','zh_cn','zh_tw'];
  codes text[] := array['E','C','T'];
  n int; cnt int; i integer;
  listing jsonb; edition jsonb; rx text; block jsonb;
  spec jsonb := base#>'{text,format,schema}';
  orig jsonb := spec#>'{$defs,Assessment}';
BEGIN
  IF (jsonb_typeof(doc->'packet')='string' AND (doc->>'packet') ~ '^[0-9a-f]{20}$'
      AND jsonb_typeof(doc->'rubric')='array' AND doc->>'language'=ANY(ling))
     IS NOT TRUE THEN RETURN NULL; END IF;
  n := jsonb_array_length(doc->'rubric');
  IF n=0 OR EXISTS (SELECT FROM jsonb_array_elements(doc->'rubric')
       WITH ORDINALITY AS a(r,ord)
       WHERE r->>'id' IS DISTINCT FROM 'Q'||p||ord::text) THEN RETURN NULL; END IF;
  spec := spec #- '{$defs,Assessment}';
  FOREACH arm IN ARRAY array['left','right'] LOOP
    listing := doc->arm;
    IF (jsonb_typeof(listing)='array' AND jsonb_array_length(listing) IN (0,3))
       IS NOT TRUE THEN RETURN NULL; END IF;
    cnt := CASE WHEN jsonb_array_length(listing)=0 THEN 0 ELSE n END;
    block := orig;
    FOR i IN 1..3 LOOP
      rx := '^$';
      IF cnt>0 THEN
        edition := listing->(i-1);
        IF (edition->>'language'=ling[i] AND jsonb_typeof(edition->'sections')='array')
          IS NOT TRUE OR
          EXISTS (SELECT FROM jsonb_array_elements(edition->'sections') AS s(e)
              WHERE jsonb_typeof(e->'paragraphs') IS DISTINCT FROM 'array')
          THEN RETURN NULL; END IF;
        prefix := upper(left(arm,1))||codes[i]||p;
        SELECT CASE WHEN bool_and((pid IS NOT DISTINCT FROM prefix||idx::text)) IS FALSE
           THEN NULL ELSE '^'||coalesce(
               string_agg('(?:'||prefix||idx::text||';)?','' ORDER BY idx),'')||'$' END
        INTO rx
        FROM (SELECT x.val->>'id' AS pid,row_number() OVER (ORDER BY s.ord,x.ord) AS idx
              FROM jsonb_array_elements(edition->'sections')
                   WITH ORDINALITY AS s(val,ord)
              CROSS JOIN LATERAL jsonb_array_elements(s.val->'paragraphs')
                   WITH ORDINALITY AS x(val,ord)) t;
        IF rx IS NULL THEN RETURN NULL; END IF;
      END IF;
      block := jsonb_set(block,array['properties',fields[i]],
             jsonb_build_object('type','string','pattern',rx));
    END LOOP;
    spec := jsonb_set(spec,array['$defs',arm||'Entry'],block);
    spec := jsonb_set(spec,array['properties',arm],(spec#>array['properties',arm])||
            jsonb_build_object('minItems',cnt,'maxItems',cnt,
              'items',jsonb_build_object('$ref','#/$defs/'||arm||'Entry')));
  END LOOP;
  RETURN jsonb_set(base,'{text,format,schema}',spec);
END
$fn$;
REVOKE ALL ON FUNCTION gmi.evaluation_ordered_shape(jsonb,jsonb) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.evaluation_ordered_shape(jsonb,jsonb)
    TO gmi_auth_function_owner;
"""


def reserve(sql: str) -> str:
    base = experiment_panel_ordered.template()
    prompt = base.pop("instructions")
    del base["input"]
    literal = encoded(base).replace("'", "''")
    old = _prompt("experiment_combined")
    sql = replace_once(
        sql,
        f"='{combined._wire(old, combined=True)}'::jsonb",
        f"=gmi.evaluation_ordered_shape((fs_wire->>'input')::jsonb,'{literal}'::jsonb)",
    )
    sql = replace_once(
        sql, sha256(old.encode()).hexdigest(), sha256(prompt.encode()).hexdigest()
    )
    sql = replace_once(sql, "Not an R3 position", "Not an R4 position")
    sql = replace_once(sql, "Changed R3 review contract", "Changed R4 review contract")
    sql = replace_once(sql, "Unregistered R3 wire", "Unregistered R4 wire")
    return replace_once(
        sql,
        "IN ('LinkedResponse','CombinedResponse')",
        "IN ('LinkedResponse','CombinedResponse','OrderedResponse')",
    )
