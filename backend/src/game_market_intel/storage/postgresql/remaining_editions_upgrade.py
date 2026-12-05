"""SC109. Two closed, unstarted games receive distinct operations and one-arm reading."""

# ruff: noqa: E501
from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.research_reports.quality_pair import (
    first_edition_manifest as previous,
)
from game_market_intel.research_reports.quality_pair import remaining_editions as trial
from game_market_intel.storage.postgresql import first_editions_upgrade as first
from game_market_intel.storage.postgresql import save_feedback_catalog as prior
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

CONTRACT = "gml-security-v109-remaining-editions"
FINALS = ",".join(str(n) for n in trial.FINALS)


def control_definition(source: str) -> str:
    start = source.index("ELSIF first_editions THEN\n")
    end = source.index("ELSIF cohort THEN\n", start)
    template = source[start:end]
    branch = replace_once(
        template, "ELSIF first_editions THEN", "ELSIF remaining_editions THEN"
    )
    branch = replace_once(
        branch, "24,25,26,27,38,39,40,41,42,11,12", "38,39,40,41,42,11,12"
    )
    branch = replace_once(branch, "<>11", "<>7")
    branch = replace_once(branch, f"EXISTS ({original(previous.SAMPLES[0])}) AND ", "")
    branch = replace_once(
        branch,
        "IF EXISTS (SELECT FROM gmi.paired_followup_cases WHERE stopped_at IS NULL OR",
        """IF (SELECT count(*) FROM gmi.paired_followup_cases WHERE owner_id=p_owner AND ordinal BETWEEN 133 AND 144
                AND stopped_at IS NOT NULL AND reserved_at IS NULL AND invoked_at IS NULL AND settled_at IS NULL AND released_at IS NULL AND reading_claims IS NULL)<>12
               OR EXISTS (SELECT FROM gmi.paired_followup_cases WHERE (reading_claims ? 'opened' AND NOT reading_claims ? 'stopped') OR stopped_at IS NULL OR""",
    )
    branch = replace_once(branch, first._rows(previous.NODES), first._rows(trial.NODES))
    branch = replace_once(branch, "(v->>0)::int-127", "(v->>0)::int-157")
    source = replace_once(source, template, branch + template)
    for old, new in (
        (
            "save_feedback boolean :=",
            "remaining_editions boolean := p_action IN ('open_remaining_editions','read_remaining_editions','stop_remaining_editions');\n    save_feedback boolean :=",
        ),
        (
            "first_case := CASE WHEN save_feedback",
            "first_case := CASE WHEN remaining_editions THEN 157 WHEN save_feedback",
        ),
        (
            "last_case := CASE WHEN save_feedback",
            "last_case := CASE WHEN remaining_editions THEN 168 WHEN save_feedback",
        ),
        ("OR save_feedback THEN\n", "OR save_feedback OR remaining_editions THEN\n"),
        (
            "CASE WHEN save_feedback THEN roots",
            "CASE WHEN remaining_editions THEN roots[2+(ordinal-157)/6] WHEN save_feedback THEN roots",
        ),
        (
            "IF save_feedback AND p_action='open' THEN",
            f"""IF remaining_editions AND p_action='open' THEN
        IF p_root IS NULL OR p_root !~ '^{trial.ROOT}(:[a-f0-9]{{64}}){{2}}$' THEN RAISE EXCEPTION 'Different two-game manifest'; END IF;
        roots:=string_to_array(p_root,':');
        IF roots[2]=roots[3] THEN RAISE EXCEPTION 'Repeated preview'; END IF;
        p_root:=roots[1];
    END IF;
    IF save_feedback AND p_action='open' THEN""",
        ),
        (
            "IF first_editions THEN\n            UPDATE",
            "IF first_editions OR remaining_editions THEN\n            UPDATE",
        ),
    ):
        source = replace_once(source, old, new)
    return _replace_count(
        source, "OR save_feedback)", "OR save_feedback OR remaining_editions)", 2
    )


def claim_definition(source: str) -> str:
    start = source.index("    IF starts_with(p_lineage,'first_edition_read/') THEN")
    end = source.index("\n    END IF;", start) + len("\n    END IF;")
    template = source[start:end]
    branch = replace_once(template, "first_edition_read/", "remaining_edition_read/")
    branch = _replace_count(branch, first.FINALS, FINALS, 2)
    branch = replace_once(
        branch, "fields[3] NOT IN ('baseline','candidate')", "fields[3] <> 'candidate'"
    )
    branch = replace_once(
        branch,
        f"(r.ordinal BETWEEN 130 AND 132 AND EXISTS ({original(previous.SAMPLES[0])})) OR ",
        "",
    )
    for prior_sample, sample in zip(previous.SAMPLES[1:], trial.SAMPLES, strict=True):
        branch = replace_once(
            branch,
            f"BETWEEN {prior_sample.start + 3} AND {prior_sample.start + 5}",
            f"BETWEEN {sample.start + 3} AND {sample.start + 5}",
        )
        marker = f"OR r.ordinal BETWEEN {prior_sample.start} AND {prior_sample.start + 5}) THEN\n        SELECT report_id"
        source = replace_once(
            source,
            marker,
            f"OR r.ordinal BETWEEN {prior_sample.start} AND {prior_sample.start + 5} OR r.ordinal BETWEEN {sample.start} AND {sample.start + 5}) THEN\n        SELECT report_id",
        )
    source = replace_once(source, template, branch + "\n" + template)
    group = "(r.ordinal BETWEEN 127 AND 144 AND p.ordinal>=127 AND (p.ordinal-127)/6=(r.ordinal-127)/6)"
    source = _replace_count(
        source,
        group,
        group
        + " OR (r.ordinal BETWEEN 157 AND 168 AND p.ordinal BETWEEN 157 AND 168 AND (p.ordinal-157)/6=(r.ordinal-157)/6)",
        6,
    )
    for old, new in (
        (
            "(ordinal=154)=(r.ordinal=154)",
            "(ordinal=154)=(r.ordinal=154) AND (ordinal>=157)=(r.ordinal>=157)",
        ),
        (
            "CASE WHEN r.ordinal=154 THEN 242788000",
            f"CASE WHEN r.ordinal>=157 THEN {trial.MAXIMUM_NANO_USD} WHEN r.ordinal=154 THEN 242788000",
        ),
        ("148,149,150,154) AND p_hash", "148,149,150,154,157,163) AND p_hash"),
        ("148,149,150,154))) AND", "148,149,150,154,157,163))) AND"),
        (
            "r.ordinal IN (132,138,144) AND r.stopped_at",
            "r.ordinal IN (132,138,144,162,168) AND r.stopped_at",
        ),
        ("IF (r.ordinal IN (133,139) AND", "IF (r.ordinal IN (133,139,163) AND"),
    ):
        source = replace_once(source, old, new)
    return source


def edges(current: str, following: str) -> str:
    return " OR ".join(
        f"({current}={s.start + i} AND {following} IN ({','.join(str(s.start + j) for j in choices)}))"
        for s in trial.SAMPLES
        for i, choices in ((0, (1, 3)), (1, (2,)), (2, (3,)), (3, (4,)), (4, (5,)))
    )


def receipt_definition(source: str) -> str:
    for old, new in (
        (
            "AND r.ordinal NOT IN (148,149,150,154)",
            "AND r.ordinal NOT IN (148,149,150,154,157,159,162,163,165,168)",
        ),
        (
            "(r.ordinal=9 AND p_next=10)",
            "(r.ordinal=9 AND p_next=10) OR " + edges("r.ordinal", "p_next"),
        ),
        (
            "IF r.ordinal IN (132,138,144) AND p_verdict",
            "IF r.ordinal IN (132,138,144,162,168) AND p_verdict",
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
        receipt_definition(body(c, RECEIPT)),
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
    fixed = " OR ".join(
        f"(ordinal={n.ordinal} AND operation_id='{n.operation}'::uuid AND arm='candidate' AND purpose='{n.role}' AND language IS NOT DISTINCT FROM "
        + (f"'{n.language}'" if n.language else "NULL")
        + f" AND output_cap={n.output_cap} AND due_units={n.reserve})"
        for n in trial.NODES
    )
    keys = "ARRAY['opened','stopped','candidate_web','candidate_pdf']"
    shape = " AND ".join(
        f"(NOT reading_claims ? '{key}' OR (jsonb_typeof(reading_claims->'{key}')='object' AND (reading_claims->'{key}') ?& ARRAY['edition','binding','claimed'] AND "
        f"(reading_claims->'{key}')-ARRAY['edition','binding','claimed'{extra}]::text[]='{{}}'::jsonb AND reading_claims#>>'{{{key},edition}}' ~ '^[a-f0-9]{{64}}$' AND reading_claims#>>'{{{key},binding}}' ~ '^[a-f0-9]{{64}}$'))"
        for key, extra in (
            ("candidate_web", ""),
            ("candidate_pdf", ",'file','bytes','delivered'"),
        )
    )
    for key, expr in (
        ("paired_followup_cases_ordinal_check", "true"),
        (
            "paired_followup_cases_check",
            f"next_ordinal IS NULL OR (verdict='usable' AND ({edges('ordinal', 'next_ordinal')}))",
        ),
        ("paired_followup_cases_check1", fixed),
        (
            "paired_followup_reading_claims",
            f"reading_claims IS NULL OR (ordinal IN ({FINALS}) AND settled_at IS NOT NULL AND verdict='usable' AND jsonb_typeof(reading_claims)='object' AND reading_claims ? 'opened' AND octet_length(reading_claims::text)<=4096 AND reading_claims-{keys}::text[]='{{}}'::jsonb AND {shape}) IS TRUE",
        ),
    ):
        sql(
            f"ALTER TABLE gmi.paired_followup_cases DROP CONSTRAINT {key}, ADD CONSTRAINT {key} CHECK ((ordinal NOT BETWEEN 157 AND 168 AND ({checks[key]})) OR (ordinal BETWEEN 157 AND 168 AND ({expr})))"
        )
    sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    for definition in definitions:
        sql(definition, execution_options={"no_parameters": True})
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")
    sql("RESET ROLE")
