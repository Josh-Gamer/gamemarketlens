"""SC105. Four fixed language finals and one candidate-only delivery per case."""

# ruff: noqa: E501
import json

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.research_reports.quality_pair import remaining_passages as batch
from game_market_intel.research_reports.quality_pair.scoped_passage_finals import (
    ROOT as PRIOR_ROOT,
)
from game_market_intel.research_reports.quality_pair.scoped_reading_manifest import (
    SETTLED,
)
from game_market_intel.storage.postgresql import scoped_reading_catalog as prior
from game_market_intel.storage.postgresql import scoped_reading_upgrade as reading
from game_market_intel.storage.postgresql.administration_upgrade import (
    PASSWORD_HELPERS,
    QUIESCENT,
)
from game_market_intel.storage.postgresql.cohort_study_upgrade import original
from game_market_intel.storage.postgresql.model_capacity_upgrade import QUEUE_QUIESCENT
from game_market_intel.storage.postgresql.postreview_upgrade import (
    CLAIM,
    CONTROL,
    RECEIPT,
)
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.product_queue_upgrade import (
    PRODUCTS_QUIESCENT,
)
from game_market_intel.storage.postgresql.source_schedule_upgrade import body
from game_market_intel.storage.postgresql.strategy_timing_upgrade import BOUND_WORK
from game_market_intel.storage.postgresql.valley_quote_review_upgrade import (
    _replace_count,
)

CONTRACT = "gml-security-v105-remaining-language-finals"
IDS = "119,120,121,122"
PREVIOUS_IDS = "111,112,113,114"
OWNED = reading.ORIGINAL.replace("r.ordinal=114", "r.ordinal=122").replace(
    "r.ordinal<>114", "r.ordinal<>122"
)
USABLE = """r.stopped_at IS NOT NULL AND r.settled_at IS NOT NULL AND r.released_at IS NULL
    AND r.actual_units IS NOT NULL AND r.response_id IS NOT NULL AND r.verdict='usable'
    AND r.request_hash=r.edition_hash AND r.parsed_sha256 IS NOT NULL AND r.next_ordinal IS NULL"""
WINDOW = """clock_timestamp()>=r.opened_at AND clock_timestamp()<r.deadline"""


def _add_reading(source: str, *, control: bool) -> str:
    # Reuse exactly the installed session, ownership, file and one-delivery checks.
    start = (
        "IF p_action IN ('open_scoped_reading'"
        if control
        else "IF starts_with(p_lineage,'pair_read/')"
    )
    first = source.index(start)
    stop = source.index("\n    END IF;", first) + len("\n    END IF;")
    template = source[first:stop]
    branch = (
        template.replace(PREVIOUS_IDS, IDS)
        .replace(reading.CLOSED, USABLE)
        .replace(reading.ORIGINAL, OWNED)
    )
    if control:
        branch = branch.replace("scoped_reading", "remaining_reading").replace(
            PRIOR_ROOT, batch.ROOT
        )
        branch = replace_once(
            branch,
            "IF r.reading_claims IS NOT NULL OR",
            f"IF r.reading_claims IS NOT NULL OR NOT ({WINDOW}) OR",
        )
        branch = replace_once(
            branch,
            "jsonb_build_object('opened',stamp)",
            "jsonb_build_object('opened',opened_at)",
        )
        # An unusable verdict is still charged. Only a usable sibling can be opened.
        branch = replace_once(
            branch,
            "<>4",
            f"""<>4
             OR EXISTS (SELECT FROM gmi.paired_followup_cases x WHERE x.owner_id=p_owner AND x.ordinal IN ({IDS})
                        AND (x.stopped_at IS NULL OR (x.reserved_at IS NOT NULL AND x.released_at IS NULL AND x.settled_at IS NULL)))
             OR NOT EXISTS (SELECT FROM gmi.paired_followup_cases x WHERE x.owner_id=p_owner AND x.ordinal IN ({IDS})
                            AND x.verdict='usable')""",
        )
        loop = f"x.ordinal IN ({IDS}) LOOP"
        branch = replace_once(
            branch, loop, f"x.ordinal IN ({IDS}) AND x.verdict='usable' LOOP"
        )
        branch = replace_once(
            branch,
            f"WHERE owner_id=p_owner AND ordinal IN ({IDS});",
            f"WHERE owner_id=p_owner AND ordinal IN ({IDS}) AND verdict='usable';",
        )
    else:
        branch = branch.replace("pair_read/", "remaining_read/")
        branch = replace_once(
            branch,
            "fields[3] NOT IN ('baseline','candidate')",
            "fields[3] <> 'candidate'",
        )
        branch = replace_once(
            branch, f"IF ({reading.ACTIVE})", f"IF NOT ({WINDOW}) OR ({reading.ACTIVE})"
        )
    return replace_once(source, template, branch + "\n    " + template)


def control_definition(source: str) -> str:
    source = _add_reading(source, control=True)
    checks = []
    rows = []
    for number, final in batch.FINALS.items():
        previous = batch.PRECEDING[number]
        request, observation, parsed = SETTLED[previous]
        n = final.node
        checks.append(f"""(EXISTS ({original(final.sample)}) AND EXISTS (
            SELECT FROM gmi.paired_followup_cases WHERE ordinal={previous} AND owner_id=p_owner
            AND settled_at IS NOT NULL AND stopped_at IS NOT NULL AND released_at IS NULL AND reading_claims ? 'stopped'
            AND actual_units IS NOT NULL AND verdict='usable' AND response_id IS NOT NULL
            AND request_hash='{request}' AND parsed_sha256='{parsed}' AND receipt#>>'{{observation,response_sha256}}'='{observation}'))""")
        rows.append([number, str(n.operation), n.language, n.output_cap, n.reserve])
    if (
        list(batch.FINALS) != [119, 120, 121, 122]
        or sum(f.node.reserve for f in batch.FINALS.values()) != 971_152_000
    ):
        raise ValueError("Different remaining final schedule.")
    marker = "IF scoped THEN\n            IF EXISTS"
    for before, after in (
        (
            "scoped boolean :=",
            "remaining boolean := p_action IN ('open_remaining_finals','read_remaining_finals','stop_remaining_finals');\n    scoped boolean :=",
        ),
        (
            "first_case := CASE WHEN scoped",
            "first_case := CASE WHEN remaining THEN 119 WHEN scoped",
        ),
        (
            "last_case := CASE WHEN scoped",
            "last_case := CASE WHEN remaining THEN 122 WHEN scoped",
        ),
        ("OR returned OR scoped THEN\n", "OR returned OR scoped OR remaining THEN\n"),
        (
            "CASE WHEN scoped THEN roots[ordinal-109]",
            "CASE WHEN remaining THEN roots[ordinal-117] WHEN scoped THEN roots[ordinal-109]",
        ),
        (
            "IF scoped AND p_action='open' THEN",
            f"""IF remaining AND p_action='open' THEN
        IF p_root IS NULL OR p_root !~ '^{batch.ROOT}(:[a-f0-9]{{64}}){{4}}$' THEN RAISE EXCEPTION 'Different remaining final manifest'; END IF;
        roots:=string_to_array(p_root,':'); p_root:=roots[1];
        IF (SELECT count(DISTINCT v) FROM unnest(roots[2:5]) v)<>4 THEN RAISE EXCEPTION 'Repeated preview'; END IF;
    END IF;
    IF scoped AND p_action='open' THEN""",
        ),
        (
            marker,
            f"""IF remaining THEN
            IF EXISTS (SELECT FROM gmi.paired_followup_cases WHERE stopped_at IS NULL OR
                (reserved_at IS NOT NULL AND released_at IS NULL AND settled_at IS NULL))
            THEN RAISE EXCEPTION 'An earlier study is still open'; END IF;
            previous_owner_setting:=current_setting('app.current_user_id',true);
            PERFORM set_config('app.current_user_id',p_owner::text,true);
            SELECT {" AND ".join(checks)} INTO original_visible;
            PERFORM set_config('app.current_user_id',coalesce(previous_owner_setting,''),true);
            IF original_visible IS DISTINCT FROM true THEN RAISE EXCEPTION 'Closed reading or original differs'; END IF;
            INSERT INTO gmi.paired_followup_cases(ordinal,owner_id,operation_id,arm,purpose,language,
                output_cap,due_units,edition_hash,opened_at,deadline)
            SELECT (v->>0)::smallint,p_owner,(v->>1)::uuid,'candidate','final_review',v->>2,
                (v->>3)::int,(v->>4)::bigint,roots[(v->>0)::int-117],stamp,stamp+interval '3 hours'
                FROM jsonb_array_elements('{json.dumps(rows)}'::jsonb) v;
        ELS{marker}""",
        ),
    ):
        source = replace_once(source, before, after)
    return _replace_count(
        source, "OR returned OR scoped)", "OR returned OR scoped OR remaining)", 2
    )


def claim_definition(source: str) -> str:
    source = _add_reading(source, control=False)
    old_self = "r.ordinal IN (78,82,83,84,99) OR"
    parent_window = f"""r.ordinal IN ({PREVIOUS_IDS}) AND EXISTS (
        SELECT FROM gmi.paired_followup_cases x WHERE x.ordinal=r.ordinal+8 AND x.owner_id=p_owner
        AND clock_timestamp()>=x.opened_at AND clock_timestamp()<x.deadline AND
        (x.stopped_at IS NULL OR (x.verdict='usable' AND x.reading_claims ? 'opened' AND NOT x.reading_claims ? 'stopped')))"""
    for before, after in (
        (
            old_self,
            f"{old_self} ({parent_window}) OR (r.ordinal IN ({IDS}) AND ({reading.ACTIVE})) OR",
        ),
        (
            "r.ordinal IN (111,112,113) THEN",
            "r.ordinal IN (111,112,113,119,120,121) THEN",
        ),
        ("ELSIF r.ordinal=114 THEN", "ELSIF r.ordinal IN (114,122) THEN"),
        ("106,111,112,113,114) AND p_hash", f"106,111,112,113,114,{IDS}) AND p_hash"),
        ("106,111,112,113,114))) AND", f"106,111,112,113,114,{IDS}))) AND"),
        (
            "(ordinal>=111)=(r.ordinal>=111)",
            "(ordinal>=111)=(r.ordinal>=111) AND (ordinal>=119)=(r.ordinal>=119)",
        ),
    ):
        source = replace_once(source, before, after)
    return source


def install(connection: Connection) -> None:
    sql = connection.exec_driver_sql
    sql("SET LOCAL lock_timeout='3s'")
    sql("SET LOCAL statement_timeout='10s'")
    prior.admit_catalog(connection)
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    sql("SELECT pg_advisory_xact_lock(18417,1)")
    sql("SELECT pg_advisory_xact_lock(18413,14)")
    for guard in (QUIESCENT, BOUND_WORK, PRODUCTS_QUIESCENT, QUEUE_QUIESCENT):
        connection.execute(text(guard))
    for table in (
        "quality_study_cases",
        "paired_report_cases",
        "paired_followup_cases",
    ):
        if sql(
            f"SELECT EXISTS (SELECT FROM gmi.{table} WHERE stopped_at IS NULL OR (reserved_at IS NOT NULL AND released_at IS NULL AND settled_at IS NULL))"
        ).scalar_one():
            raise ValueError("An experiment or reservation is open.")
    if sql(
        "SELECT EXISTS (SELECT FROM gmi.paired_followup_cases WHERE reading_claims ? 'opened' AND NOT reading_claims ? 'stopped')"
    ).scalar_one():
        raise ValueError("A reading window is open.")
    fixed = " OR ".join(
        f"(ordinal={n.ordinal} AND operation_id='{n.operation}'::uuid AND arm='candidate' AND purpose='final_review' AND language IS NOT DISTINCT FROM '{n.language}' AND output_cap={n.output_cap} AND due_units={n.reserve})"
        for n in (final.node for final in batch.FINALS.values())
    )
    definitions = [
        control_definition(body(connection, CONTROL)),
        claim_definition(body(connection, CLAIM)),
        replace_once(
            body(connection, RECEIPT),
            f"r.ordinal NOT IN ({PREVIOUS_IDS})",
            f"r.ordinal NOT IN ({PREVIOUS_IDS},{IDS})",
        ),
        *(
            replace_once(body(connection, sig), prior.CONTRACT, CONTRACT)
            for sig in (*PASSWORD_HELPERS, "security_contract_version()")
        ),
    ]
    sql("SET LOCAL ROLE gmi_schema_owner")
    checks = {
        name: definition
        for name, definition in sql(
            "SELECT conname,pg_get_expr(conbin,conrelid) FROM pg_constraint WHERE conrelid='gmi.paired_followup_cases'::regclass AND contype='c'"
        )
    }
    bound, branch, price, access = (
        "paired_followup_cases_ordinal_check",
        "paired_followup_cases_check",
        "paired_followup_cases_check1",
        "paired_followup_reading_claims",
    )
    # New cases inherit the old JSON shape, restricted further to the candidate arm.
    marker = "ARRAY[111, 112, 113, 114]"
    read_check = replace_once(
        checks[access], marker, "ARRAY[111, 112, 113, 114, 119, 120, 121, 122]"
    )
    for name, expression in (
        (bound, f"({checks[bound]}) OR ordinal IN ({IDS})"),
        (
            branch,
            f"(ordinal<119 AND ({checks[branch]})) OR (ordinal IN ({IDS}) AND next_ordinal IS NULL)",
        ),
        (price, f"(ordinal<119 AND ({checks[price]})) OR ({fixed})"),
        (
            access,
            f"({read_check}) AND (ordinal<119 OR (NOT coalesce(reading_claims ?| ARRAY['baseline_web','baseline_pdf'],false)))",
        ),
    ):
        sql(
            f"ALTER TABLE gmi.paired_followup_cases DROP CONSTRAINT {name}, ADD CONSTRAINT {name} CHECK ({expression})"
        )
    sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    for definition in definitions:
        sql(definition, execution_options={"no_parameters": True})
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")
    sql("RESET ROLE")
