"""SC115. Bind a single pair of held-out titles to native language receipts."""

# ruff: noqa: E501
from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.research_reports.quality_pair import blind_manifest as trial
from game_market_intel.research_reports.quality_pair import (
    first_edition_manifest as first,
)
from game_market_intel.research_reports.quality_pair.graph import LANGUAGES
from game_market_intel.storage.postgresql import first_editions_upgrade as reading
from game_market_intel.storage.postgresql import literal_feedback_catalog as prior
from game_market_intel.storage.postgresql.administration_upgrade import (
    PASSWORD_HELPERS,
    QUIESCENT,
)
from game_market_intel.storage.postgresql.cohort_study_upgrade import original
from game_market_intel.storage.postgresql.factorio_synthesis_upgrade import (
    extend_checks,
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

CONTRACT = "gml-security-v115-blind-editions"
FINALS = ",".join(map(str, trial.FINALS))
EDGES = {
    195: (196, 198),
    196: (197,),
    197: (198,),
    198: (199,),
    199: (200,),
    201: (202,),
    202: (203,),
    203: (204, 206),
    204: (205,),
    205: (206,),
    206: (207,),
    207: (208,),
}


def edges(current: str, following: str) -> str:
    return " OR ".join(
        f"({current}={i} AND {following} IN ({','.join(map(str, choices))}))"
        for i, choices in EDGES.items()
    )


def owned(spec: trial.Original) -> str:
    result = original(spec.sample(spec.claims))
    for lang, digest in zip(LANGUAGES, spec.translations, strict=True):
        result += f"""
        AND EXISTS(SELECT FROM gmi.report_translation_artifacts t
            JOIN gmi.report_translation_attempts v USING(owner_user_id,report_id,attempt_id)
            WHERE t.owner_user_id=p_owner AND t.report_id=a.report_id
            AND v.binding->>'language'='{lang}' AND v.progress='completed'
            AND v.settled_usd_nano IS NOT NULL AND t.sha256=v.artifact_sha256 AND t.sha256='{digest}')"""
    if spec.analysis:
        result += f"""
        AND EXISTS(SELECT FROM gmi.strategy_attempts s
            JOIN gmi.strategy_artifacts st USING(owner_user_id,run_id)
            JOIN gmi.strategy_inputs i USING(owner_user_id,run_id,report_id)
            WHERE s.owner_user_id=p_owner AND s.report_id=a.report_id
            AND i.original_sha256=a.sha256 AND st.sha256='{spec.analysis}'
            AND s.artifact_sha256=st.sha256 AND s.state='completed')"""
    return result


def control_definition(source: str) -> str:
    if sum(n.reserve for n in trial.NODES) != trial.MAXIMUM_NANO_USD:
        raise ValueError("The paired allowance changed.")
    values = ",\n".join(
        f"({n.ordinal},p_owner,'{n.operation}'::uuid,'{n.arm}','{n.role}',"
        + (f"'{n.language}'" if n.language else "NULL")
        + f",{n.output_cap},{n.reserve},roots[{2 if n.ordinal <= 200 else 3}],stamp,stamp+interval '3 hours')"
        for n in trial.NODES
    )
    manifest = f"{trial.ROOT}:{trial.HIKE.first}:{trial.CITIES.first}"
    branch = f"""IF blind_pair THEN
            IF EXISTS (SELECT FROM gmi.paired_followup_cases WHERE stopped_at IS NULL OR
                (reserved_at IS NOT NULL AND released_at IS NULL AND settled_at IS NULL) OR
                (reading_claims ? 'opened' AND NOT reading_claims ? 'stopped'))
            THEN RAISE EXCEPTION 'Earlier study has not closed'; END IF;
            previous_owner_setting:=current_setting('app.current_user_id',true);
            PERFORM set_config('app.current_user_id',p_owner::text,true);
            SELECT EXISTS ({owned(trial.HIKE)}) AND EXISTS ({owned(trial.CITIES)}) INTO original_visible;
            PERFORM set_config('app.current_user_id',coalesce(previous_owner_setting,''),true);
            IF NOT original_visible THEN RAISE EXCEPTION 'Different held-out originals'; END IF;
            INSERT INTO gmi.paired_followup_cases(ordinal,owner_id,operation_id,arm,purpose,language,
                output_cap,due_units,edition_hash,opened_at,deadline) VALUES {values};
        ELSIF qualified THEN"""
    for old, new in (
        (
            "literal_trial boolean :=",
            "blind_pair boolean := p_action IN ('open_blind_editions','read_blind_editions','stop_blind_editions');\n    literal_trial boolean :=",
        ),
        (
            "first_case := CASE WHEN literal_trial",
            "first_case := CASE WHEN blind_pair THEN 195 WHEN literal_trial",
        ),
        (
            "last_case := CASE WHEN literal_trial",
            "last_case := CASE WHEN blind_pair THEN 208 WHEN literal_trial",
        ),
        (
            "OR comparison OR qualified THEN",
            "OR comparison OR qualified OR blind_pair THEN",
        ),
        (
            "IF literal_trial AND p_action='open' THEN",
            f"""IF blind_pair AND p_action='open' THEN
        IF p_root IS DISTINCT FROM '{manifest}' THEN RAISE EXCEPTION 'Different paired preview'; END IF;
        roots:=string_to_array(p_root,':'); p_root:=roots[1];
    ELSIF literal_trial AND p_action='open' THEN""",
        ),
        (
            "IF qualified THEN\n            IF EXISTS",
            branch + "\n            IF EXISTS",
        ),
        (
            "CASE WHEN qualified THEN roots[2]",
            "CASE WHEN blind_pair THEN roots[CASE WHEN ordinal<=200 THEN 2 ELSE 3 END] WHEN qualified THEN roots[2]",
        ),
        (
            "IF first_editions OR remaining_editions OR farm_repair THEN",
            "IF first_editions OR remaining_editions OR farm_repair OR blind_pair THEN",
        ),
    ):
        source = replace_once(source, old, new)
    return _replace_count(
        source,
        "OR comparison OR qualified)",
        "OR comparison OR qualified OR blind_pair)",
        2,
    )


def claim_definition(source: str) -> str:
    pos = source.index("    IF starts_with(p_lineage,'first_edition_read/') THEN")
    end = source.index("\n    END IF;", pos) + len("\n    END IF;")
    template = source[pos:end]
    reader = replace_once(template, "first_edition_read/", "blind_edition_read/")
    reader = _replace_count(reader, reading.FINALS, FINALS, 2)
    old_owned = " OR ".join(
        f"(r.ordinal BETWEEN {s.start + 3} AND {s.start + 5} AND EXISTS ({original(s)}))"
        for s in first.SAMPLES
    )
    new_owned = " OR ".join(
        f"(r.ordinal BETWEEN {s.start + 3} AND {s.start + 5} AND EXISTS ({owned(s)}))"
        for s in trial.SAMPLES
    )
    reader = replace_once(reader, old_owned, new_owned)
    source = replace_once(source, template, reader + "\n" + template)
    marker = "ELSIF r.ordinal IN (114,122,148,149,150,154,191,193) THEN"
    source = replace_once(
        source,
        marker,
        f"""ELSIF r.ordinal BETWEEN 195 AND 200 THEN
        SELECT report_id INTO STRICT saved_report FROM ({owned(trial.HIKE)}) owned;
    ELSIF r.ordinal BETWEEN 201 AND 208 THEN
        SELECT report_id INTO STRICT saved_report FROM ({owned(trial.CITIES)}) owned;
    {marker}""",
    )
    # Do not mix receipts from distinct games, even in one timed window.
    group = "(r.ordinal BETWEEN 157 AND 168 AND p.ordinal BETWEEN 157 AND 168 AND (p.ordinal-157)/6=(r.ordinal-157)/6)"
    source = _replace_count(
        source,
        group,
        group
        + " OR (r.ordinal BETWEEN 195 AND 200 AND p.ordinal BETWEEN 195 AND 200) OR (r.ordinal BETWEEN 201 AND 208 AND p.ordinal BETWEEN 201 AND 208)",
        6,
    )
    for old, new in (
        (
            "(ordinal=193)=(r.ordinal=193)",
            "(ordinal=193)=(r.ordinal=193) AND (ordinal>=195)=(r.ordinal>=195)",
        ),
        (
            "CASE WHEN r.ordinal IN (191,193) THEN",
            f"CASE WHEN r.ordinal>=195 THEN {trial.MAXIMUM_NANO_USD} WHEN r.ordinal IN (191,193) THEN",
        ),
        ("191,193) AND p_hash", "191,193,195,201) AND p_hash"),
        ("191,193))) AND", "191,193,195,201))) AND"),
        (
            "r.ordinal IN (132,138,144,162,168) AND r.stopped_at",
            "r.ordinal IN (132,138,144,162,168,200,208) AND r.stopped_at",
        ),
        (
            "IF (r.ordinal IN (133,139,163) AND",
            """IF (r.ordinal BETWEEN 201 AND 208 AND (
            SELECT count(*) FROM gmi.paired_followup_cases x WHERE x.owner_id=p_owner
            AND x.ordinal BETWEEN 198 AND 200 AND x.deadline=r.deadline
            AND x.settled_at IS NOT NULL AND x.verdict='usable' AND x.stopped_at IS NULL
            AND x.reading_claims ? 'opened' AND NOT x.reading_claims ? 'stopped'
            AND x.reading_claims#>>'{baseline_pdf,file}' IS NOT NULL
            AND x.reading_claims#>>'{candidate_pdf,file}' IS NOT NULL)<>3)
        OR (r.ordinal IN (133,139,163) AND""",
        ),
    ):
        source = replace_once(source, old, new)
    return source


def receipt_definition(source: str) -> str:
    for old, new in (
        (
            "185,186,191,193) AND r.ordinal NOT",
            "185,186,191,193,195,197,200,203,205,208) AND r.ordinal NOT",
        ),
        (
            "(r.ordinal=9 AND p_next=10)",
            "(r.ordinal=9 AND p_next=10) OR " + edges("r.ordinal", "p_next"),
        ),
        (
            "IF r.ordinal IN (132,138,144,162,168) AND p_verdict",
            "IF r.ordinal IN (132,138,144,162,168,200,208) AND p_verdict",
        ),
    ):
        source = replace_once(source, old, new)
    return source


def _reading_shape() -> str:
    slots = [
        f"{arm}_{kind}" for arm in ("baseline", "candidate") for kind in ("web", "pdf")
    ]
    fields = ",".join(f"'{k}'" for k in ("opened", "stopped", *slots))
    shape = [
        f"""ordinal IN ({FINALS}) AND settled_at IS NOT NULL AND verdict='usable'
        AND jsonb_typeof(reading_claims)='object' AND reading_claims ? 'opened' AND octet_length(reading_claims::text)<=4096
        AND reading_claims-ARRAY[{fields}]::text[]='{{}}'::jsonb"""
    ]
    for k in slots:
        extra = ",'file','bytes','delivered'" if k.endswith("_pdf") else ""
        shape.append(f"""(NOT reading_claims ? '{k}' OR (jsonb_typeof(reading_claims->'{k}')='object' AND
           (reading_claims->'{k}') ?& ARRAY['edition','binding','claimed'] AND
           (reading_claims->'{k}')-ARRAY['edition','binding','claimed'{extra}]::text[]='{{}}'::jsonb AND
           reading_claims#>>'{{{k},edition}}' ~ '^[0-9a-f]{{64}}$' AND reading_claims#>>'{{{k},binding}}' ~ '^[0-9a-f]{{64}}$'))""")
    return "reading_claims IS NULL OR (" + " AND ".join(shape) + ")"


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
            raise ValueError("An experiment or risk reservation is open.")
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
    fixed = " OR ".join(
        f"(ordinal={n.ordinal} AND operation_id='{n.operation}'::uuid AND arm='{n.arm}' AND purpose='{n.role}' AND language IS NOT DISTINCT FROM "
        + (f"'{n.language}'" if n.language else "NULL")
        + f" AND output_cap={n.output_cap} AND due_units={n.reserve} AND edition_hash='{trial.BY_ORDINAL[n.ordinal].first}')"
        for n in trial.NODES
    )
    extend_checks(
        c,
        "paired_followup_cases",
        "ordinal BETWEEN 195 AND 208",
        {
            "paired_followup_cases_ordinal_check": "true",
            "paired_followup_cases_check": f"next_ordinal IS NULL OR (verdict='usable' AND ({edges('ordinal', 'next_ordinal')}))",
            "paired_followup_cases_check1": fixed,
            "paired_followup_reading_claims": _reading_shape(),
        },
    )
    sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    for ddl in definitions:
        sql(ddl, execution_options={"no_parameters": True})
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")
    sql("RESET ROLE")
