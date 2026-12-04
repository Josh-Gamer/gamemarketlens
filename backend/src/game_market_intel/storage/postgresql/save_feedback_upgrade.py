"""Add one fixed final for the missing Traditional Chinese player account."""

# ruff: noqa: E501
import re

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.research_reports.quality_pair import attribution_finals
from game_market_intel.research_reports.quality_pair import save_feedback_final as batch
from game_market_intel.storage.postgresql import attribution_finals_catalog as prior
from game_market_intel.storage.postgresql import attribution_finals_upgrade as parent
from game_market_intel.storage.postgresql import scoped_reading_upgrade as reading
from game_market_intel.storage.postgresql.administration_upgrade import (
    PASSWORD_HELPERS,
    QUIESCENT,
)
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

CONTRACT = "gml-security-v108-save-feedback-final"
F = batch.FINAL


def reading_definition(source: str, control: bool) -> str:
    marker = (
        "IF p_action IN ('open_attribution_reading'"
        if control
        else "IF starts_with(p_lineage,'attribution_read/')"
    )
    start = source.index(marker)
    end = source.index("\n    END IF;", start) + len("\n    END IF;")
    template = source[start:end]
    branch = template.replace(parent.IDS, str(F.node.ordinal))
    if control:
        branch = branch.replace("attribution_reading", "save_feedback_reading").replace(
            attribution_finals.ROOT, batch.ROOT
        )
        branch = replace_once(branch, "<>3", "<>1")
        branch = replace_once(
            branch,
            "IF r.reading_claims IS NOT NULL OR",
            "IF stamp>=r.deadline OR r.reading_claims IS NOT NULL OR",
        )
    else:
        branch = replace_once(branch, "attribution_read/", "save_feedback_read/")
        branch = replace_once(
            branch, "IF NOT (", "IF clock_timestamp()>=r.deadline OR NOT ("
        )
        old = "'deadline',(r.reading_claims->>'opened')::timestamptz+interval '3 hours'"
        branch = replace_once(branch, old, "'deadline',r.deadline")
    return replace_once(source, template, branch + "\n    " + template)


def parent_match(ordinal: int, request: str, observation: str, parsed: str) -> str:
    return f"""r.ordinal={ordinal} AND r.request_hash='{request}' AND r.parsed_sha256='{parsed}'
        AND r.receipt#>>'{{observation,response_sha256}}'='{observation}' AND r.verdict='usable'
        AND r.settled_at IS NOT NULL AND r.stopped_at IS NOT NULL AND r.released_at IS NULL
        AND r.actual_units IS NOT NULL AND r.response_id IS NOT NULL AND r.reading_claims ? 'stopped'"""


def control_definition(source: str) -> str:
    source = reading_definition(source, True)
    n = F.node
    parent_receipt = parent_match(
        F.previous, F.request, F.observation, F.parsed
    ).replace("r.", "prior_case.")
    for old, new in (
        (
            "attribution boolean :=",
            "save_feedback boolean := p_action IN ('open_save_feedback','read_save_feedback','stop_save_feedback');\n    attribution boolean :=",
        ),
        (
            "first_case := CASE WHEN attribution",
            "first_case := CASE WHEN save_feedback THEN 154 WHEN attribution",
        ),
        (
            "last_case := CASE WHEN attribution",
            "last_case := CASE WHEN save_feedback THEN 154 WHEN attribution",
        ),
        (
            "OR first_editions OR attribution THEN\n",
            "OR first_editions OR attribution OR save_feedback THEN\n",
        ),
        (
            "CASE WHEN attribution THEN roots[ordinal-146]",
            "CASE WHEN save_feedback THEN roots[2] WHEN attribution THEN roots[ordinal-146]",
        ),
        (
            "IF attribution AND p_action='open' THEN",
            f"""IF save_feedback AND p_action='open' THEN
        IF p_root IS NULL OR p_root !~ '^{batch.ROOT}:[a-f0-9]{{64}}$' THEN RAISE EXCEPTION 'Different single-final manifest'; END IF;
        roots:=string_to_array(p_root,':'); p_root:=roots[1];
    END IF;
    IF attribution AND p_action='open' THEN""",
        ),
        (
            "IF attribution THEN\n            IF EXISTS",
            f"""IF save_feedback THEN
            IF EXISTS (SELECT FROM gmi.paired_followup_cases WHERE stopped_at IS NULL OR
                (reserved_at IS NOT NULL AND released_at IS NULL AND settled_at IS NULL) OR
                (reading_claims ? 'opened' AND NOT reading_claims ? 'stopped'))
            THEN RAISE EXCEPTION 'An earlier study or reading is open'; END IF;
            previous_owner_setting:=current_setting('app.current_user_id',true);
            PERFORM set_config('app.current_user_id',p_owner::text,true);
            SELECT {parent.OWNED} AND EXISTS (SELECT FROM gmi.paired_followup_cases prior_case WHERE prior_case.owner_id=p_owner AND {parent_receipt})
            INTO original_visible;
            PERFORM set_config('app.current_user_id',coalesce(previous_owner_setting,''),true);
            IF original_visible IS DISTINCT FROM true THEN RAISE EXCEPTION 'Original or settled attribution final differs'; END IF;
            INSERT INTO gmi.paired_followup_cases(ordinal,owner_id,operation_id,arm,purpose,language,
                output_cap,due_units,edition_hash,opened_at,deadline) VALUES
                (154,p_owner,'{n.operation}'::uuid,'candidate','final_review','zh-TW',{n.output_cap},{n.reserve},roots[2],stamp,stamp+interval '3 hours');
        ELSIF attribution THEN
            IF EXISTS""",
        ),
    ):
        source = replace_once(source, old, new)
    return _replace_count(
        source,
        "OR first_editions OR attribution)",
        "OR first_editions OR attribution OR save_feedback)",
        2,
    )


def claim_definition(source: str) -> str:
    source = reading_definition(source, False)
    # Preview needs the closed 132 and 150 metadata. Once opened, the new
    # reservation or the one reading window must still be within its deadline.
    matches = " OR ".join(
        f"({parent_match(f.previous, f.request, f.observation, f.parsed)})"
        for f in (batch.PARENT, F)
    )
    marker = "r.ordinal IN (78,82,83,84,99) OR"
    source = replace_once(
        source,
        marker,
        f"""(({matches}) AND ({parent.OWNED}) AND
        (NOT EXISTS (SELECT FROM gmi.paired_followup_cases x WHERE x.ordinal=154)
         OR EXISTS (SELECT FROM gmi.paired_followup_cases x WHERE x.owner_id=p_owner AND x.ordinal=154
         AND clock_timestamp()>=x.opened_at AND clock_timestamp()<x.deadline
         AND (x.stopped_at IS NULL OR ({reading.ACTIVE.replace("r.", "x.")}))))) OR
        (r.ordinal=154 AND clock_timestamp()<r.deadline AND ({reading.ACTIVE})) OR {marker}""",
    )
    for old, new in (
        (
            "ELSIF r.ordinal IN (114,122,148,149,150) THEN",
            "ELSIF r.ordinal IN (114,122,148,149,150,154) THEN",
        ),
        ("139,148,149,150) AND p_hash", "139,148,149,150,154) AND p_hash"),
        ("139,148,149,150))) AND", "139,148,149,150,154))) AND"),
        (
            "(ordinal>=148)=(r.ordinal>=148)",
            "(ordinal>=148)=(r.ordinal>=148) AND (ordinal=154)=(r.ordinal=154)",
        ),
        (
            "CASE WHEN r.ordinal>=148 THEN 728364000",
            f"CASE WHEN r.ordinal=154 THEN {F.node.reserve} WHEN r.ordinal>=148 THEN 728364000",
        ),
    ):
        source = replace_once(source, old, new)
    return source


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
            "AND r.ordinal NOT IN (148,149,150)",
            "AND r.ordinal NOT IN (148,149,150,154)",
        ),
        *(
            replace_once(body(c, sig), prior.CONTRACT, CONTRACT)
            for sig in (*PASSWORD_HELPERS, "security_contract_version()")
        ),
    ]
    sql("SET LOCAL ROLE gmi_schema_owner")
    checks = dict(
        sql(
            "SELECT conname,pg_get_expr(conbin,conrelid) FROM pg_constraint WHERE conrelid='gmi.paired_followup_cases'::regclass AND contype='c'"
        )
        .tuples()
        .all()
    )
    n = F.node
    name = "paired_followup_reading_claims"
    for key, expr in (
        ("paired_followup_cases_ordinal_check", "true"),
        ("paired_followup_cases_check", "next_ordinal IS NULL"),
        (
            "paired_followup_cases_check1",
            f"operation_id='{n.operation}'::uuid AND arm='candidate' AND purpose='final_review' AND language IS NOT DISTINCT FROM 'zh-TW' AND output_cap={n.output_cap} AND due_units={n.reserve}",
        ),
        (name, re.sub(r"\bordinal\b", "(150)", checks[name])),
    ):
        sql(
            f"ALTER TABLE gmi.paired_followup_cases DROP CONSTRAINT {key}, ADD CONSTRAINT {key} CHECK ((ordinal<>154 AND ({checks[key]})) OR (ordinal=154 AND ({expr})))"
        )
    sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    for definition in definitions:
        sql(definition, execution_options={"no_parameters": True})
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")
    sql("RESET ROLE")
