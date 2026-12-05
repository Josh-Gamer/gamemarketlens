"""SC110: one paid farm ballot and three language-bound reading deliveries."""

# ruff: noqa: E501
from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.research_reports.quality_pair import (
    valley_passage_repair as trial,
)
from game_market_intel.storage.postgresql import remaining_editions_catalog as previous
from game_market_intel.storage.postgresql import remaining_editions_upgrade as parent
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

CONTRACT = "gml-security-v110-valley-passage-repair"
NODE = trial.FINAL.node
OWNED = f"EXISTS ({original(trial.FINAL.sample)})"


def control_definition(source: str) -> str:
    pins = ",".join(f"({n},'{q}','{s}','{d}')" for n, (q, s, d) in trial.CASES.items())
    branch = f"""IF farm_repair THEN
            IF EXISTS (SELECT FROM gmi.paired_followup_cases WHERE stopped_at IS NULL OR
                (reserved_at IS NOT NULL AND released_at IS NULL AND settled_at IS NULL) OR
                (reading_claims ? 'opened' AND NOT reading_claims ? 'stopped'))
            THEN RAISE EXCEPTION 'Earlier study has not closed'; END IF;
            previous_owner_setting:=current_setting('app.current_user_id',true);
            PERFORM set_config('app.current_user_id',p_owner::text,true);
            SELECT {OWNED} AND NOT EXISTS (SELECT FROM (VALUES {pins}) AS h(n,q,s,d)
                WHERE NOT EXISTS (SELECT FROM gmi.paired_followup_cases c WHERE c.owner_id=p_owner AND c.ordinal=h.n
                    AND c.stopped_at IS NOT NULL AND c.settled_at IS NOT NULL AND c.actual_units IS NOT NULL
                    AND c.released_at IS NULL AND c.response_id IS NOT NULL AND c.verdict='usable'
                    AND c.request_hash=h.q AND c.receipt#>>'{{observation,response_sha256}}'=h.s AND c.parsed_sha256=h.d))
                INTO original_visible;
            PERFORM set_config('app.current_user_id',coalesce(previous_owner_setting,''),true);
            IF original_visible IS DISTINCT FROM true THEN RAISE EXCEPTION 'Earlier report or receipt differs'; END IF;
            INSERT INTO gmi.paired_followup_cases(ordinal,owner_id,operation_id,arm,purpose,language,
                output_cap,due_units,edition_hash,opened_at,deadline,reading_claims) VALUES
                (171,p_owner,'{NODE.operation}'::uuid,'candidate','final_review','zh-CN',{NODE.output_cap},{NODE.reserve},roots[2],stamp,
                 stamp+interval '3 hours',jsonb_build_object('opened',stamp));
        ELSIF save_feedback THEN"""
    for old, new in (
        (
            "remaining_editions boolean :=",
            "farm_repair boolean := p_action IN ('open_farm_repair','read_farm_repair','stop_farm_repair');\n    remaining_editions boolean :=",
        ),
        (
            "first_case := CASE WHEN remaining_editions",
            "first_case := CASE WHEN farm_repair THEN 171 WHEN remaining_editions",
        ),
        (
            "last_case := CASE WHEN remaining_editions",
            "last_case := CASE WHEN farm_repair THEN 171 WHEN remaining_editions",
        ),
        (
            "OR save_feedback OR remaining_editions THEN\n",
            "OR save_feedback OR remaining_editions OR farm_repair THEN\n",
        ),
        (
            "IF remaining_editions AND p_action='open' THEN",
            f"""IF farm_repair AND p_action='open' THEN
        IF p_root IS NULL OR p_root !~ '^{trial.ROOT}:[a-f0-9]{{64}}$' THEN RAISE EXCEPTION 'Invalid farm repair manifest'; END IF;
        roots:=string_to_array(p_root,':'); p_root:=roots[1];
    END IF;
    IF remaining_editions AND p_action='open' THEN""",
        ),
        (
            "IF save_feedback THEN\n            IF EXISTS",
            branch + "\n            IF EXISTS",
        ),
        (
            "CASE WHEN remaining_editions THEN roots[2+(ordinal-157)/6]",
            "CASE WHEN farm_repair THEN roots[2] WHEN remaining_editions THEN roots[2+(ordinal-157)/6]",
        ),
        (
            "IF first_editions OR remaining_editions THEN\n            UPDATE",
            "IF first_editions OR remaining_editions OR farm_repair THEN\n            UPDATE",
        ),
    ):
        source = replace_once(source, old, new)
    return _replace_count(
        source,
        "OR save_feedback OR remaining_editions)",
        "OR save_feedback OR remaining_editions OR farm_repair)",
        2,
    )


def claim_definition(source: str) -> str:
    start = source.index("    IF starts_with(p_lineage,'remaining_edition_read/') THEN")
    end = source.index("\n    END IF;", start) + len("\n    END IF;")
    template = source[start:end]
    branch = replace_once(template, "remaining_edition_read/", "farm_repair_read/")
    branch = _replace_count(branch, f"ordinal IN ({parent.FINALS})", "ordinal=171", 2)
    branch = replace_once(
        branch, "fields[3] <> 'candidate'", "fields[3] NOT IN ('en','zh-CN','zh-TW')"
    )
    start = branch.index("OR (r.stopped_at IS NULL AND clock_timestamp()<r.deadline")
    end = branch.index("\n           OR gmi.designated_test_account", start)
    branch = replace_once(
        branch,
        branch[start:end],
        f"""OR r.stopped_at IS NOT NULL OR clock_timestamp()>=r.deadline
           OR (fields[3]='zh-CN' AND (r.verdict IS DISTINCT FROM 'usable' OR r.settled_at IS NULL OR r.response_id IS NULL))
           OR NOT {OWNED}""",
    )
    branch = replace_once(
        branch,
        "'deadline',(r.reading_claims->>'opened')::timestamptz+interval '3 hours'",
        "'deadline',r.deadline",
    )
    source = replace_once(source, template, branch + "\n" + template)
    active = """EXISTS (SELECT FROM gmi.paired_followup_cases child WHERE child.owner_id=p_owner AND child.ordinal=171
                AND child.stopped_at IS NULL AND clock_timestamp()>=child.opened_at AND clock_timestamp()<child.deadline
                AND child.reading_claims ? 'opened' AND NOT child.reading_claims ? 'stopped')"""
    for before, after in (
        (
            "OR r.ordinal BETWEEN 163 AND 168) THEN\n        SELECT report_id",
            "OR r.ordinal BETWEEN 163 AND 168 OR r.ordinal=171) THEN\n        SELECT report_id",
        ),
        (
            "r.ordinal IN (78,82,83,84,99) OR",
            f"(r.ordinal IN (110,168,171) AND {active}) OR r.ordinal IN (78,82,83,84,99) OR",
        ),
        ("150,154,157,163) AND p_hash", "150,154,157,163,171) AND p_hash"),
        ("150,154,157,163))) AND", "150,154,157,163,171))) AND"),
        (
            "(ordinal>=157)=(r.ordinal>=157)",
            "(ordinal>=157)=(r.ordinal>=157) AND (ordinal=171)=(r.ordinal=171)",
        ),
        (
            "CASE WHEN r.ordinal>=157 THEN",
            f"CASE WHEN r.ordinal=171 THEN {NODE.reserve} WHEN r.ordinal>=157 THEN",
        ),
    ):
        source = replace_once(source, before, after)
    return source


def receipt_definition(source: str) -> str:
    return replace_once(
        source,
        "150,154,157,159,162,163,165,168) AND r.ordinal NOT",
        "150,154,157,159,162,163,165,168,171) AND r.ordinal NOT",
    )


def reading_shape() -> str:
    checks = []
    slots = [
        lang + "_" + kind for lang in trial.READINGS.values() for kind in ("web", "pdf")
    ]
    keys = ",".join(f"'{k}'" for k in ("opened", "stopped", *slots))
    for slot in slots:
        extra = ",'file','bytes','delivered'" if slot.endswith("_pdf") else ""
        checks.append(f"""(NOT reading_claims ? '{slot}' OR (jsonb_typeof(reading_claims->'{slot}')='object'
            AND (reading_claims->'{slot}') ?& ARRAY['edition','binding','claimed']
            AND (reading_claims->'{slot}')-ARRAY['edition','binding','claimed'{extra}]::text[]='{{}}'::jsonb
            AND reading_claims#>>'{{{slot},edition}}' ~ '^[a-f0-9]{{64}}$'
            AND reading_claims#>>'{{{slot},binding}}' ~ '^[a-f0-9]{{64}}$'))""")
    return f"""(jsonb_typeof(reading_claims)='object' AND reading_claims ? 'opened'
        AND octet_length(reading_claims::text)<=4096 AND reading_claims-ARRAY[{keys}]::text[]='{{}}'::jsonb AND {" AND ".join(checks)}) IS TRUE"""


def install(c: Connection) -> None:
    sql = c.exec_driver_sql
    sql("SET LOCAL lock_timeout='3s'")
    sql("SET LOCAL statement_timeout='10s'")
    previous.admit_catalog(c)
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
        receipt_definition(body(c, RECEIPT)),
        *(
            replace_once(body(c, sig), previous.CONTRACT, CONTRACT)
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
    for key, expr in (
        ("paired_followup_cases_ordinal_check", "true"),
        ("paired_followup_cases_check", "next_ordinal IS NULL"),
        (
            "paired_followup_cases_check1",
            f"operation_id='{NODE.operation}'::uuid AND arm='candidate' AND purpose='final_review' AND language IS NOT DISTINCT FROM 'zh-CN' AND output_cap={NODE.output_cap} AND due_units={NODE.reserve}",
        ),
        ("paired_followup_reading_claims", reading_shape()),
    ):
        sql(
            f"ALTER TABLE gmi.paired_followup_cases DROP CONSTRAINT {key}, ADD CONSTRAINT {key} CHECK ((ordinal<>171 AND ({checks[key]})) OR (ordinal=171 AND ({expr})))"
        )
    sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    for definition in definitions:
        sql(definition, execution_options={"no_parameters": True})
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")
    sql("RESET ROLE")
