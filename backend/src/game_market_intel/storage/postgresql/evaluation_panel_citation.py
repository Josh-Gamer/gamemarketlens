"""SC165. One complete ordered cell and a separately authorized R5 successor."""

from hashlib import sha256

from game_market_intel.research_reports.quality_pair import (
    experiment_panel_citation,
    experiment_panel_ordered,
)
from game_market_intel.research_reports.quality_pair.core import encoded
from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    CITATION,
    COMBINED,
    ORDERED,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_relations import (
    PROTOCOL,
)
from game_market_intel.storage.postgresql import (
    evaluation_panel_ordered as ordered,
)
from game_market_intel.storage.postgresql import evaluation_statement
from game_market_intel.storage.postgresql.evaluation_citation_shape import (
    SHAPE as SHAPE,
)
from game_market_intel.storage.postgresql.evaluation_panel_cell import (
    DEFINITION as DEFINITION,
)
from game_market_intel.storage.postgresql.evaluation_panel_cell import (
    OBSERVED as OBSERVED,
)
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

STORAGE = (
    replace_once(
        ordered.STORAGE,
        f"(singleton=3 AND protocol_hash='{ORDERED}'));",
        f"""(singleton=3 AND protocol_hash='{ORDERED}') OR
        (singleton=4 AND protocol_hash='{CITATION}'));""",
    )
    + """
ALTER TABLE gmi.evaluation_positions DROP CONSTRAINT evaluation_positions_check,
    ADD CONSTRAINT evaluation_positions_check CHECK(
        request IS NOT NULL OR slot IN (9,10,17,18,19,20,21,22,23,26,29,32)
        OR slot BETWEEN 33 AND 41 OR (position IN (1,2) AND slot=position+23));
"""
)


def link() -> str:
    sql = replace_once(ordered.link(), "VALUES (3,u,s,t,", "VALUES (4,u,s,t,")
    return replace_once(sql, ORDERED, CITATION)


def references() -> str:
    sql = ordered.references()
    if (
        sql.count("g.singleton=3") != 3
        or sql.count(ORDERED) != 3
        or sql.count("sealed-panel-r4:") != 9
    ):
        raise ValueError("Unexpected R4 reference domains.")
    return (
        sql.replace("g.singleton=3", "g.singleton=4")
        .replace(ORDERED, CITATION)
        .replace("sealed-panel-r4:", "sealed-panel-r5:")
    )


def custody() -> str:
    sql = replace_once(
        ordered.custody(),
        f"g.singleton=3 AND g.protocol_hash='{ORDERED}'",
        f"""g.singleton=4 AND g.protocol_hash='{CITATION}'
      AND gmi.evaluation_ordered_history(who,g.old_study,g.old_task) IS NOT NULL""",
    )
    sql = replace_once(sql, "former.singleton IN (1,2)", "former.singleton IN (1,2,3)")
    return replace_once(
        sql,
        "AND 2=(SELECT count(*) FROM gmi.evaluation_panel_r2 former",
        "AND 3=(SELECT count(*) FROM gmi.evaluation_panel_r2 former",
    )


def read() -> str:
    sql = replace_once(
        ordered.read(),
        "'prior_combined',gmi.evaluation_combined_excluded(p_owner,prior_study,prior_task)",
        """'prior_combined',gmi.evaluation_combined_excluded(p_owner,prior_study,prior_task),
        'prior_ordered',gmi.evaluation_ordered_history(p_owner,prior_study,prior_task)""",
    )
    # Same authenticated server gateway. Only the first complete unit is
    # addressable. Never include incomplete, rejected or earlier generations.
    records = replace_once(
        evaluation_statement.PROJECTION,
        "WHERE t.study=:study AND t.owner_id=:owner AND t.approval=:approval",
        "WHERE v.operation=a.operation AND t.owner_id=p_owner",
    )
    anchor = "IF clock_timestamp()>=cutoff"
    return replace_once(
        sql,
        anchor,
        f"""RETURN QUERY WITH old AS MATERIALIZED (
        SELECT g.* FROM gmi.evaluation_panel_r2 g
        WHERE g.singleton=3 AND g.protocol_hash='{ORDERED}' AND g.owner_id=p_owner
          AND g.old_study=prior_study AND g.old_task=prior_task
    )
    SELECT 'cell_packet'::text,0,0,jsonb_build_object('projection',o.projection_pin),
        CASE WHEN p_bodies THEN k.packet ELSE sha256(k.packet) END
    FROM old o JOIN gmi.evaluation_packets k USING(study)
    UNION ALL
    SELECT 'cell_'||e.kind,0,a.position,item.record,
        CASE WHEN p_bodies THEN e.content ELSE sha256(e.content) END
    FROM old o JOIN gmi.evaluation_positions a USING(ticket)
    JOIN gmi.evaluation_entries e ON e.ticket=o.ticket AND e.position=a.position
    JOIN LATERAL ({records}) item ON true
    WHERE a.position BETWEEN 1 AND 3 AND a.slot=23+a.position AND
        ((e.kind='request' AND e.seq=3*a.position-1)
         OR (e.kind='response' AND e.seq=3*a.position+1));
    """
        + anchor,
    )


def prior(sql: str) -> str:
    sql = replace_once(
        sql,
        f"IN ('{PROTOCOL}','{COMBINED}','{ORDERED}'))",
        f"IN ('{PROTOCOL}','{COMBINED}','{ORDERED}','{CITATION}'))",
    )
    return replace_once(
        sql,
        f"g.singleton=3 AND g.protocol_hash='{ORDERED}'",
        f"g.singleton=4 AND g.protocol_hash='{CITATION}'",
    )


# The three references consume logical positions but cannot acquire holds.
# Other panels cannot use this extension of the no-call constraint.
_CELL = f"""
    IF pos BETWEEN 1 AND 3 AND EXISTS (
        SELECT FROM gmi.evaluation_panel_r2 WHERE study=w.study AND singleton=4)
    THEN
        IF request_hash IS NOT NULL OR step<>23+pos OR NOT EXISTS (
            SELECT FROM gmi.evaluation_panel_r2 g
            JOIN gmi.evaluation_rosters r USING(study)
            CROSS JOIN LATERAL gmi.evaluation_ordered_history(
                g.owner_id,g.old_study,g.old_task) h(doc)
            WHERE g.study=w.study AND g.singleton=4 AND g.ticket=task
              AND g.protocol_hash='{CITATION}' AND g.owner_id=who
              AND subject=r.samples[1] AND w.lane=0 AND proof=encode(sha256(
                convert_to('gml-cell-v5:'||w.binding||':'||(doc->>'decision')||':'
                ||pos::text||':'||(doc->'entries'->(pos-1)->>'review_seal'),'UTF8')),'hex')
        ) THEN RAISE EXCEPTION 'Unbound inherited cell'; END IF;
    ELSIF request_hash IS NULL AND step IN (24,25)
    THEN RAISE EXCEPTION 'Required independent review'; END IF;
    """


def reserve(sql: str) -> str:
    before = experiment_panel_ordered.template()
    after = experiment_panel_citation.template()
    old, new = before.pop("instructions"), after.pop("instructions")
    del before["input"], after["input"]
    orig = encoded(before).replace("'", "''")
    revised = encoded(after).replace("'", "''")
    sql = replace_once(
        sql,
        f"=gmi.evaluation_ordered_shape((fs_wire->>'input')::jsonb,'{orig}'::jsonb)",
        f"=gmi.evaluation_citation_shape((fs_wire->>'input')::jsonb,'{revised}'::jsonb)",
    )
    sql = replace_once(
        sql, sha256(old.encode()).hexdigest(), sha256(new.encode()).hexdigest()
    )
    sql = replace_once(sql, "Not an R4 position", "Not an R5 position")
    sql = replace_once(sql, "Changed R4 review contract", "Changed R5 review contract")
    sql = replace_once(sql, "Unregistered R4 wire", "Unregistered R5 wire")
    sql = replace_once(
        sql,
        "IN ('LinkedResponse','CombinedResponse','OrderedResponse')",
        "IN ('LinkedResponse','CombinedResponse','OrderedResponse','CitationResponse')",
    )
    anchor = "INSERT INTO gmi.evaluation_positions VALUES(op,task,pos,subject,step,"
    return replace_once(sql, anchor, _CELL + anchor)
