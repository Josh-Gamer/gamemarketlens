"""SC125. Two bounded comparisons of first editions after coverage checks."""

# ruff: noqa: E501
from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.research_reports.quality_pair import blind_manifest
from game_market_intel.research_reports.quality_pair import coverage_manifest as trial
from game_market_intel.research_reports.quality_pair.blind_manifest import Original
from game_market_intel.storage.postgresql import blind_editions_upgrade as earlier
from game_market_intel.storage.postgresql import reading_recovery_catalog as prior
from game_market_intel.storage.postgresql.administration_upgrade import (
    PASSWORD_HELPERS,
    QUIESCENT,
)
from game_market_intel.storage.postgresql.blind_editions_upgrade import owned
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

CONTRACT = "gml-security-v125-coverage-editions"
FINALS = ",".join(map(str, trial.FINALS))
STARTS = ",".join(str(s.start) for s in trial.SAMPLES)
TERMINALS = ",".join(str(n.ordinal) for n in trial.NODES if trial.may_finish(n.ordinal))
FIRST, LAST = trial.NODES[0].ordinal, trial.NODES[-1].ordinal
WIDTH = 12


def edges(current: str, following: str) -> str:
    return " OR ".join(
        f"({current}={n.ordinal} AND {following} IN ({','.join(map(str, trial.following(n.ordinal)))}))"
        for n in trial.NODES
        if trial.following(n.ordinal)
    )


def control_definition(source: str) -> str:
    if (
        sum(n.reserve for n in trial.NODES) != trial.MAXIMUM_NANO_USD
        or [n.ordinal for n in trial.NODES] != list(range(FIRST, LAST + 1))
        or len(trial.SAMPLES) != 2
        or not all(len(spec.nodes) == WIDTH for spec in trial.SAMPLES)
    ):
        raise ValueError("Different study window.")
    values = ",\n".join(
        f"({n.ordinal},p_owner,'{n.operation}'::uuid,'{n.arm}','{n.role}',"
        + (f"'{n.language}'" if n.language else "NULL")
        + f",{n.output_cap},{n.reserve},roots[{2 + (n.ordinal - FIRST) // WIDTH}],stamp,stamp+interval '3 hours')"
        for n in trial.NODES
    )
    registration = ":".join([trial.ROOT, *(s.first for s in trial.SAMPLES)])
    originals = " AND ".join(f"EXISTS ({owned(s)})" for s in trial.SAMPLES)
    branch = f"""ELSIF coverage_trial THEN
            IF EXISTS (SELECT FROM gmi.paired_followup_cases WHERE stopped_at IS NULL OR
                (reserved_at IS NOT NULL AND released_at IS NULL AND settled_at IS NULL) OR
                (reading_claims ? 'opened' AND NOT reading_claims ? 'stopped') OR
                (replacement_reading ? 'opened' AND NOT replacement_reading ? 'stopped'))
            THEN RAISE EXCEPTION 'Earlier study has not closed'; END IF;
            previous_owner_setting:=current_setting('app.current_user_id',true);
            PERFORM set_config('app.current_user_id',p_owner::text,true);
            SELECT {originals} INTO original_visible;
            PERFORM set_config('app.current_user_id',coalesce(previous_owner_setting,''),true);
            IF NOT original_visible THEN RAISE EXCEPTION 'Different coverage originals'; END IF;
            INSERT INTO gmi.paired_followup_cases(ordinal,owner_id,operation_id,arm,purpose,language,
                output_cap,due_units,edition_hash,opened_at,deadline) VALUES {values};
        ELSIF blind_pair THEN"""
    for old, new in (
        (
            "recovery_pair boolean :=",
            "coverage_trial boolean := p_action IN ('open_coverage_trial','read_coverage_trial','stop_coverage_trial');\n    recovery_pair boolean :=",
        ),
        (
            "first_case := CASE WHEN recovery_pair",
            f"first_case := CASE WHEN coverage_trial THEN {FIRST} WHEN recovery_pair",
        ),
        (
            "last_case := CASE WHEN recovery_pair",
            f"last_case := CASE WHEN coverage_trial THEN {LAST} WHEN recovery_pair",
        ),
        (
            "IF before_delivery AND p_action='open' THEN",
            f"""IF coverage_trial AND p_action='open' THEN
        IF p_root IS DISTINCT FROM '{registration}' THEN RAISE EXCEPTION 'Different coverage manifest'; END IF;
        roots:=string_to_array(p_root,':'); p_root:=roots[1];
    ELSIF before_delivery AND p_action='open' THEN""",
        ),
        ("ELSIF blind_pair THEN", branch),
        (
            "CASE WHEN before_delivery THEN roots",
            f"CASE WHEN coverage_trial THEN roots[2+(ordinal-{FIRST})/{WIDTH}] WHEN before_delivery THEN roots",
        ),
    ):
        source = replace_once(source, old, new)
    return _replace_count(
        source,
        "before_delivery OR hike_amendment",
        "before_delivery OR hike_amendment OR coverage_trial",
        4,
    )


def _reading_guard(items: tuple[Original, ...]) -> str:
    return " OR ".join(
        f"(r.ordinal BETWEEN {s.start + 3} AND {s.start + 5} AND EXISTS ({owned(s)}))"
        for s in items
    )


def claim_definition(source: str) -> str:
    pos = source.index("    IF starts_with(p_lineage,'blind_edition_read/') THEN")
    end = source.index("\n    END IF;", pos) + len("\n    END IF;")
    template = source[pos:end]
    reader = replace_once(template, "blind_edition_read/", "coverage_read/")
    reader = _replace_count(reader, earlier.FINALS, FINALS, 2)
    reader = replace_once(
        reader, _reading_guard(blind_manifest.SAMPLES), _reading_guard(trial.SAMPLES)
    )
    source = replace_once(source, template, reader + "\n" + template)
    marker = "ELSIF r.ordinal BETWEEN 195 AND 200 OR"
    owners = "".join(
        f"ELSIF r.ordinal BETWEEN {s.start} AND {s.start + WIDTH - 1} THEN\n        SELECT report_id INTO STRICT saved_report FROM ({owned(s)}) owned;\n    "
        for s in trial.SAMPLES
    )
    source = replace_once(source, marker, owners + marker)
    group = "(r.ordinal BETWEEN 258 AND 259 AND p.ordinal BETWEEN 258 AND 259)"
    lineages = " OR ".join(
        f"(r.ordinal BETWEEN {s.start} AND {s.start + WIDTH - 1} AND p.ordinal BETWEEN {s.start} AND {s.start + WIDTH - 1})"
        for s in trial.SAMPLES
    )
    source = _replace_count(source, group, group + " OR " + lineages, 6)
    # Only the last language decision and its correction chain are replay
    # anchors. Require all three final reading permits for this exact title.
    anchor = "(r.ordinal BETWEEN 231 AND 246 AND (r.ordinal-229)%9 >= 2"
    offset = f"{FIRST + 3}+{WIDTH}*((r.ordinal-{FIRST})/{WIDTH})"
    visible = f"""(r.ordinal IN ({TERMINALS}) AND r.owner_id=p_owner
        AND r.stopped_at IS NULL AND r.released_at IS NULL
        AND clock_timestamp()>=r.opened_at AND clock_timestamp()<r.deadline
        AND r.verdict='usable' AND r.response_id IS NOT NULL AND r.parsed_sha256 IS NOT NULL
        AND (SELECT count(*) FROM gmi.paired_followup_cases reader
            WHERE reader.owner_id=r.owner_id AND reader.ordinal BETWEEN {offset} AND {offset}+2
            AND reader.opened_at=r.opened_at AND reader.deadline=r.deadline
            AND reader.stopped_at IS NULL AND reader.verdict='usable'
            AND reader.reading_claims ? 'opened' AND NOT reader.reading_claims ? 'stopped'
            AND clock_timestamp()>=(reader.reading_claims->>'opened')::timestamptz
            AND clock_timestamp()<(reader.reading_claims->>'opened')::timestamptz+interval '3 hours')=3)"""
    source = replace_once(source, anchor, visible + " OR " + anchor)
    # Require a complete record of both Web/PDF pairs before advancing to
    # the other game. Never infer successful delivery from a render attempt.
    first, second = trial.SAMPLES
    gate = "IF (r.ordinal BETWEEN 201 AND 208 AND ("
    for old, new in (
        (
            "(ordinal>=258)=(r.ordinal>=258)",
            f"(ordinal>=258)=(r.ordinal>=258) AND (ordinal>={FIRST})=(r.ordinal>={FIRST})",
        ),
        (
            "CASE WHEN r.ordinal>=249 THEN",
            f"CASE WHEN r.ordinal>={FIRST} THEN {trial.MAXIMUM_NANO_USD} WHEN r.ordinal>=249 THEN",
        ),
        ("229,238) AND p_hash", f"229,238,{STARTS}) AND p_hash"),
        ("255,258))) AND", f"255,258,{STARTS}))) AND"),
        (
            gate,
            f"""IF (r.ordinal BETWEEN {second.start} AND {LAST} AND (
            SELECT count(*) FROM gmi.paired_followup_cases x WHERE x.owner_id=p_owner
            AND x.ordinal BETWEEN {first.start + 3} AND {first.start + 5} AND x.deadline=r.deadline
            AND x.settled_at IS NOT NULL AND x.verdict='usable' AND x.stopped_at IS NULL
            AND x.reading_claims ? 'opened' AND NOT x.reading_claims ? 'stopped'
            AND x.reading_claims ?& ARRAY['baseline_web','candidate_web']
            AND x.reading_claims#>>'{{baseline_pdf,file}}' IS NOT NULL
            AND x.reading_claims#>>'{{candidate_pdf,file}}' IS NOT NULL)<>3)
        OR (r.ordinal BETWEEN 201 AND 208 AND (""",
        ),
    ):
        source = replace_once(source, old, new)
    return source


def receipt_definition(source: str) -> str:
    source = replace_once(
        source,
        "253,256,259) AND r.ordinal NOT",
        f"253,256,259,{TERMINALS}) AND r.ordinal NOT",
    )
    source = replace_once(
        source,
        "(r.ordinal=9 AND p_next=10)",
        "(r.ordinal=9 AND p_next=10) OR " + edges("r.ordinal", "p_next"),
    )
    anchor = "IF r.ordinal IN (231,232,233,234,235,236,237,240,241,242,243,244,245,246) AND p_verdict"
    bounds = f"BETWEEN {FIRST + 3}+{WIDTH}*((r.ordinal-{FIRST})/{WIDTH}) AND {FIRST + 5}+{WIDTH}*((r.ordinal-{FIRST})/{WIDTH})"
    grant = f"""IF r.ordinal IN ({TERMINALS}) AND p_verdict='usable' AND p_next IS NULL AND r.stopped_at IS NULL
        AND clock_timestamp()<r.deadline AND (SELECT count(*) FROM gmi.paired_followup_cases x
          WHERE x.owner_id=r.owner_id AND x.ordinal {bounds}
          AND x.deadline=r.deadline AND x.stopped_at IS NULL AND x.reading_claims IS NULL
          AND x.settled_at IS NOT NULL AND x.released_at IS NULL AND x.actual_units IS NOT NULL
          AND x.verdict='usable' AND x.response_id IS NOT NULL AND x.parsed_sha256 IS NOT NULL)=3 THEN
        UPDATE gmi.paired_followup_cases SET reading_claims=jsonb_build_object('opened',opened_at)
          WHERE owner_id=r.owner_id AND ordinal {bounds};
    END IF;
    """
    return replace_once(source, anchor, grant + anchor)


def _reading_shape() -> str:
    return replace_once(earlier._reading_shape(), earlier.FINALS, FINALS)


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
        "SELECT EXISTS (SELECT FROM gmi.paired_followup_cases WHERE (reading_claims ? 'opened' AND NOT reading_claims ? 'stopped') OR (replacement_reading ? 'opened' AND NOT replacement_reading ? 'stopped'))"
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
        f"ordinal BETWEEN {FIRST} AND {LAST}",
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
