"""Extend the shared study scheduler for authorized Steam and ITAD steps.

No new provider, dispatch privilege, quota store or renewal mechanism.
All additional positions are outside the historical and cleanup ranges.
"""

from sqlalchemy import Connection, text

from game_market_intel.research_reports.quality_pair.experiment_native_layout import (
    CONTACTS,
    FIRST,
    TURNS,
)
from game_market_intel.research_reports.quality_pair.experiment_native_steps import (
    HISTORY,
    LAST,
    REFERENCES,
    WIDTH,
    alternatives,
)
from game_market_intel.storage.postgresql import (
    evaluation_schedule,
    evaluation_source_journal,
)
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

PATH = "evaluation_native_path(jsonb,integer)"
STEPS = "evaluation_source_steps(uuid)"


def groups() -> str:
    return ",\n".join(
        f"({lo},{hi},'{CONTACTS[lo - FIRST].provider}',{seconds})"
        for lo, hi, seconds in TURNS
    )


def values() -> str:
    return ",\n".join(
        f"({i},'{c.provider}',{c.group},'{c.stage}',{c.maximum})"
        for i, c in enumerate(CONTACTS, FIRST)
    )


def extend(sql: str, *, groups_count: int = 0, rows: int = 0) -> str:
    for old, addition, expected in (
        (evaluation_schedule.groups(), groups(), groups_count),
        (evaluation_source_journal._values(), values(), rows),
    ):
        if sql.count(old) != expected:
            raise ValueError("Source plan definition changed.")
        if expected:
            sql = sql.replace(old, old + ",\n" + addition)
    return sql


def _paths() -> str:
    return ",\n".join(
        f"({str(done).lower()},{len([n for n in path if n > HISTORY]) // WIDTH},"
        f"ARRAY{list(path)})"
        for done in (True, False)
        for path in alternatives(done, REFERENCES)
    )


def helpers() -> str:
    """Return NULL only for a verified legacy packet. Invalid lanes raise."""
    return f"""
CREATE FUNCTION gmi.evaluation_native_path(packet jsonb, lane_no integer)
RETURNS integer[] LANGUAGE plpgsql IMMUTABLE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $path$
DECLARE
    result integer[]; rules jsonb; paths jsonb; n integer;
BEGIN
    IF packet->>'version'='paired-registration-v1' AND NOT (packet ? 'continuation')
    THEN RETURN NULL; END IF;
    rules:=packet#>'{{order,rules}}';
    paths:=packet#>'{{continuation,paths}}';
    n:=jsonb_array_length(packet->'targets');
    IF (packet->>'version'='paired-continuation-v1'
        AND jsonb_typeof(rules)='object' AND n BETWEEN 1 AND 64
        AND jsonb_array_length(paths)=n AND lane_no BETWEEN 1 AND n)
       IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Incomplete source route'; END IF;
    SELECT v.slots INTO STRICT result FROM (VALUES
{_paths()}
    ) AS v(completed,refs,slots)
    WHERE v.completed=(lane_no=1) AND to_jsonb(v.slots)=paths->(lane_no-1)
        AND v.refs<=CASE WHEN rules ? 'maximum_comparisons'
            THEN (rules->>'maximum_comparisons')::integer ELSE 5 END;
    RETURN result;
END
$path$;
REVOKE ALL ON FUNCTION gmi.{PATH} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{PATH} TO gmi_auth_function_owner;

CREATE FUNCTION gmi.evaluation_source_steps(subject uuid)
RETURNS integer[] LANGUAGE plpgsql STABLE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $steps$
DECLARE
    result integer[];
BEGIN
    SELECT gmi.evaluation_native_path(convert_from(k.packet,'UTF8')::jsonb,
            array_position(r.samples,subject)) INTO STRICT result
    FROM gmi.evaluation_source_windows w
    JOIN gmi.evaluation_rosters r USING(study)
    JOIN gmi.evaluation_packets k USING(study)
    JOIN gmi.evaluation_plans p USING(study)
    WHERE w.sample=subject AND w.trial_id=r.trial_id AND w.owner_id=r.owner_id
      AND encode(sha256(k.packet),'hex')=p.seal;
    RETURN result;
END
$steps$;
REVOKE ALL ON FUNCTION gmi.{STEPS} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{STEPS} TO gmi_auth_function_owner;
"""


def scheduler(sql: str) -> str:
    duration = "\n".join(
        f"            WHEN p_purpose='experiment' AND p_step='study-{first}' "
        f"AND p_provider='{CONTACTS[first - FIRST].provider}' THEN {seconds}"
        for first, _, seconds in TURNS
    )
    return replace_once(
        sql,
        "        duration:=CASE\n",
        "        duration:=CASE\n" + duration + "\n",
    )


def constraints(c: Connection) -> None:
    allowed = " OR ".join(
        f"(provider='{CONTACTS[lo - FIRST].provider}' AND step='study-{lo}')"
        for lo, _, _ in TURNS
    )
    for name in ("source_turns_step_check", "source_turns_purpose_check"):
        old = c.scalar(
            text(
                "SELECT pg_get_expr(conbin,conrelid) FROM pg_constraint "
                "WHERE conrelid='gmi.source_turns'::regclass AND conname=:name"
            ),
            dict(name=name),
        )
        if not isinstance(old, str) or "study-41" not in old or "study-42" in old:
            raise ValueError("Unexpected original source turn constraint.")
        c.exec_driver_sql(
            f"ALTER TABLE gmi.source_turns DROP CONSTRAINT {name}, "
            f"ADD CONSTRAINT {name} CHECK(({old}) OR "
            f"(purpose='experiment' AND ({allowed})))",
            execution_options={"no_parameters": True},
        )
    c.exec_driver_sql(
        "ALTER TABLE gmi.evaluation_source_plan "
        "DROP CONSTRAINT evaluation_source_plan_slot_check, "
        "ADD CONSTRAINT evaluation_source_plan_slot_check "
        f"CHECK(slot BETWEEN 1 AND {LAST})"
    )
