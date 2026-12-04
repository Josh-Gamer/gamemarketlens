"""Bind three independent language finals and their corrected-only reading rights."""

# ruff: noqa: E501
import json
import re

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.research_reports.quality_pair import attribution_finals as batch
from game_market_intel.research_reports.quality_pair import remaining_passages
from game_market_intel.storage.postgresql import first_editions_catalog as prior
from game_market_intel.storage.postgresql import remaining_finals_upgrade as previous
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

CONTRACT = "gml-security-v107-attribution-finals"
IDS = "148,149,150"
OWNED = f"EXISTS ({original(batch.SAMPLE)})"


def _reading(source: str, control: bool) -> str:
    marker = (
        "IF p_action IN ('open_remaining_reading'"
        if control
        else "IF starts_with(p_lineage,'remaining_read/')"
    )
    start = source.index(marker)
    end = source.index("\n    END IF;", start) + len("\n    END IF;")
    template = source[start:end]
    branch = template.replace(previous.IDS, IDS).replace(previous.OWNED, OWNED)
    if control:
        branch = branch.replace("remaining_reading", "attribution_reading").replace(
            remaining_passages.ROOT, batch.ROOT
        )
        branch = replace_once(branch, "<>4", "<>3")
    else:
        branch = replace_once(branch, "remaining_read/", "attribution_read/")
    return replace_once(source, template, branch + "\n    " + template)


def control_definition(source: str) -> str:
    source = _reading(source, True)
    checks = []
    rows = []
    for f in batch.FINALS.values():
        n = f.node
        rows.append([n.ordinal, str(n.operation), n.language, n.output_cap, n.reserve])
        checks.append(f"""EXISTS (SELECT FROM gmi.paired_followup_cases WHERE ordinal={f.previous}
            AND owner_id=p_owner AND settled_at IS NOT NULL AND stopped_at IS NOT NULL AND released_at IS NULL
            AND verdict='usable' AND actual_units IS NOT NULL AND response_id IS NOT NULL AND reading_claims ? 'stopped'
            AND request_hash='{f.request}' AND parsed_sha256='{f.parsed}' AND receipt#>>'{{observation,response_sha256}}'='{f.observation}')""")
    total = sum(f.node.reserve for f in batch.FINALS.values())
    if tuple(batch.FINALS) != (148, 149, 150) or total != 728364000:
        raise ValueError("Different three-final fee schedule.")
    marker = "IF remaining THEN\n            IF EXISTS"
    for old, new in (
        (
            "first_editions boolean :=",
            "attribution boolean := p_action IN ('open_attribution_finals','read_attribution_finals','stop_attribution_finals');\n    first_editions boolean :=",
        ),
        (
            "first_case := CASE WHEN first_editions",
            "first_case := CASE WHEN attribution THEN 148 WHEN first_editions",
        ),
        (
            "last_case := CASE WHEN first_editions",
            "last_case := CASE WHEN attribution THEN 150 WHEN first_editions",
        ),
        (
            "OR remaining OR first_editions THEN\n",
            "OR remaining OR first_editions OR attribution THEN\n",
        ),
        (
            "CASE WHEN first_editions THEN roots[2+(ordinal-127)/6]",
            "CASE WHEN attribution THEN roots[ordinal-146] WHEN first_editions THEN roots[2+(ordinal-127)/6]",
        ),
        (
            "IF remaining AND p_action='open' THEN",
            f"""IF attribution AND p_action='open' THEN
        IF p_root IS NULL OR p_root !~ '^{batch.ROOT}(:[a-f0-9]{{64}}){{3}}$' THEN RAISE EXCEPTION 'Different attribution final manifest'; END IF;
        roots:=string_to_array(p_root,':'); p_root:=roots[1];
        IF (SELECT count(DISTINCT v) FROM unnest(roots[2:4]) v)<>3 THEN RAISE EXCEPTION 'Repeated preview'; END IF;
    END IF;
    IF remaining AND p_action='open' THEN""",
        ),
        (
            marker,
            f"""IF attribution THEN
            IF EXISTS (SELECT FROM gmi.paired_followup_cases WHERE stopped_at IS NULL OR
                (reserved_at IS NOT NULL AND released_at IS NULL AND settled_at IS NULL) OR
                (reading_claims ? 'opened' AND NOT reading_claims ? 'stopped'))
            THEN RAISE EXCEPTION 'An earlier study or reading is open'; END IF;
            previous_owner_setting:=current_setting('app.current_user_id',true);
            PERFORM set_config('app.current_user_id',p_owner::text,true);
            SELECT {OWNED} AND {" AND ".join(checks)} INTO original_visible;
            PERFORM set_config('app.current_user_id',coalesce(previous_owner_setting,''),true);
            IF original_visible IS DISTINCT FROM true THEN RAISE EXCEPTION 'Original or settled reviews differ'; END IF;
            INSERT INTO gmi.paired_followup_cases(ordinal,owner_id,operation_id,arm,purpose,language,
                output_cap,due_units,edition_hash,opened_at,deadline)
            SELECT (v->>0)::smallint,p_owner,(v->>1)::uuid,'candidate','final_review',v->>2,
                (v->>3)::int,(v->>4)::bigint,roots[(v->>0)::int-146],stamp,stamp+interval '3 hours'
                FROM jsonb_array_elements('{json.dumps(rows)}'::jsonb) v;
        ELS{marker}""",
        ),
    ):
        source = replace_once(source, old, new)
    return _replace_count(
        source,
        "OR remaining OR first_editions)",
        "OR remaining OR first_editions OR attribution)",
        2,
    )


def claim_definition(source: str) -> str:
    source = _reading(source, False)
    # A closed parent's own metadata is needed to compute the preview, while
    # reviewing, and while reading. An expired or explicitly closed grant ends access.
    parents = " OR ".join(
        f"(r.ordinal={f.previous} AND r.request_hash='{f.request}' AND r.parsed_sha256='{f.parsed}' AND r.receipt#>>'{{observation,response_sha256}}'='{f.observation}')"
        for f in batch.FINALS.values()
    )
    old = "r.ordinal IN (78,82,83,84,99) OR"
    source = replace_once(
        source,
        old,
        f"""(({parents}) AND r.stopped_at IS NOT NULL AND r.verdict='usable'
        AND r.released_at IS NULL AND r.reading_claims ? 'stopped' AND ({OWNED})
        AND (NOT EXISTS (SELECT FROM gmi.paired_followup_cases x WHERE x.ordinal IN ({IDS}))
        OR EXISTS (SELECT FROM gmi.paired_followup_cases x WHERE x.owner_id=p_owner AND x.ordinal=r.ordinal+18
        AND clock_timestamp()>=x.opened_at AND clock_timestamp()<x.deadline AND (x.stopped_at IS NULL OR ({reading.ACTIVE.replace("r.", "x.")}))))) OR
        (r.ordinal IN ({IDS}) AND ({reading.ACTIVE})) OR {old}""",
    )
    for old, new in (
        (
            "ELSIF r.ordinal IN (114,122) THEN",
            f"ELSIF r.ordinal IN (114,122,{IDS}) THEN",
        ),
        ("127,133,139) AND p_hash", f"127,133,139,{IDS}) AND p_hash"),
        ("127,133,139))) AND", f"127,133,139,{IDS}))) AND"),
        (
            "(ordinal>=127)=(r.ordinal>=127)",
            "(ordinal>=127)=(r.ordinal>=127) AND (ordinal>=148)=(r.ordinal>=148)",
        ),
        (
            "CASE WHEN r.ordinal>=127 THEN 4347144000",
            "CASE WHEN r.ordinal>=148 THEN 728364000 WHEN r.ordinal>=127 THEN 4347144000",
        ),
    ):
        source = replace_once(source, old, new)
    return _replace_count(
        source,
        "(r.ordinal>=127 AND p.ordinal>=127 AND",
        "(r.ordinal BETWEEN 127 AND 144 AND p.ordinal>=127 AND",
        6,
    )


def install(c: Connection) -> None:
    sql = c.exec_driver_sql
    sql("SET LOCAL lock_timeout='3s'")
    sql("SET LOCAL statement_timeout='10s'")
    prior.admit_catalog(c)
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    sql("SELECT pg_advisory_xact_lock(18417,1)")
    sql("SELECT pg_advisory_xact_lock(18413,14)")
    for guard in (QUIESCENT, BOUND_WORK, PRODUCTS_QUIESCENT, QUEUE_QUIESCENT):
        c.execute(text(guard))
    for table in (
        "quality_study_cases",
        "paired_report_cases",
        "paired_followup_cases",
    ):
        if sql(
            f"SELECT EXISTS (SELECT FROM gmi.{table} WHERE stopped_at IS NULL OR (reserved_at IS NOT NULL AND released_at IS NULL AND settled_at IS NULL))"
        ).scalar_one():
            raise ValueError("An experiment or fee reservation is open.")
    if sql(
        "SELECT EXISTS (SELECT FROM gmi.paired_followup_cases WHERE reading_claims ? 'opened' AND NOT reading_claims ? 'stopped')"
    ).scalar_one():
        raise ValueError("A reading window is open.")
    definitions = [
        control_definition(body(c, CONTROL)),
        claim_definition(body(c, CLAIM)),
        replace_once(
            body(c, RECEIPT),
            "AND r.ordinal NOT IN (94,96,99)",
            f"AND r.ordinal NOT IN ({IDS}) AND r.ordinal NOT IN (94,96,99)",
        ),
        *(
            replace_once(body(c, sig), prior.CONTRACT, CONTRACT)
            for sig in (*PASSWORD_HELPERS, "security_contract_version()")
        ),
    ]
    sql("SET LOCAL ROLE gmi_schema_owner")
    checks: dict[str, str] = {
        name: expression
        for name, expression in sql(
            "SELECT conname,pg_get_expr(conbin,conrelid) FROM pg_constraint WHERE conrelid='gmi.paired_followup_cases'::regclass AND contype='c'"
        )
    }
    fixed = " OR ".join(
        f"(ordinal={n.ordinal} AND operation_id='{n.operation}'::uuid AND arm='candidate' AND purpose='final_review' AND language IS NOT DISTINCT FROM '{n.language}' AND output_cap={n.output_cap} AND due_units={n.reserve})"
        for n in (f.node for f in batch.FINALS.values())
    )
    access = "paired_followup_reading_claims"
    shape = checks[access]
    # Evaluate the SC105 stopped candidate-only shape for these new ordinals.
    # Substitute a fixed allowed ordinal only inside the inherited constraint.
    analogous = re.sub(r"\bordinal\b", "(119)", shape)
    for name, tail in (
        ("paired_followup_cases_ordinal_check", "true"),
        ("paired_followup_cases_check", "next_ordinal IS NULL"),
        ("paired_followup_cases_check1", fixed),
        (
            access,
            f"({analogous}) AND NOT coalesce(reading_claims ?| ARRAY['baseline_web','baseline_pdf'],false)",
        ),
    ):
        expr = (
            f"(ordinal<148 AND ({checks[name]})) OR (ordinal IN ({IDS}) AND ({tail}))"
        )
        sql(
            f"ALTER TABLE gmi.paired_followup_cases DROP CONSTRAINT {name}, ADD CONSTRAINT {name} CHECK ({expr})"
        )
    sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    for definition in definitions:
        sql(definition, execution_options={"no_parameters": True})
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")
    sql("RESET ROLE")
