"""SC129. Serialized, separately reviewed IGDB discovery after SC128.

An operator approves a bounded scope. A prior success proves closure,
never authority or spare capacity. The original incident remains outstanding
for ordinary discovery, joint collection and every unrelated operation.
"""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import (
    lookup_access,
    lookup_custody,
    lookup_dispatch,
    lookup_fence,
    lookup_gateway,
    lookup_ledger,
    provider_accounting,
    provider_authority,
    provider_report,
)
from game_market_intel.storage.postgresql.cost_input_schema import OPERATOR_GUARD
from game_market_intel.storage.postgresql.evaluation_source_journal import _protect
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.source_permit_bindings import (
    DISCOVERY_SIGNATURE,
    JOINT_SIGNATURE,
)
from game_market_intel.storage.postgresql.source_schedule_upgrade import body


def _namespace(sql: str) -> str:
    """Only frozen SC128 definitions, never runtime input."""
    if "lookup_" not in sql or "provider_turn_" in sql:
        raise ValueError("Unexpected discovery definition.")
    return sql.replace("lookup_", "provider_turn_")


def storage() -> str:
    # The original unique incident and application constraints remain intact.
    # Only a new order carrying fresh reviews may point to the same liability.
    sql = replace_once(
        _namespace(lookup_ledger.storage()),
        "origin uuid NOT NULL UNIQUE REFERENCES",
        "origin uuid NOT NULL REFERENCES",
    )
    sql = replace_once(
        sql,
        "application text NOT NULL UNIQUE CHECK",
        "application text NOT NULL CHECK",
    )
    # Name discovery has no numeric game ID before the provider replies.
    sql = replace_once(
        sql,
        "subject integer NOT NULL CHECK(subject>0)",
        "subject integer CHECK(subject>0)",
    )
    return (
        sql
        + provider_authority.storage()
        + f"""
CREATE TABLE gmi.provider_turn_reviews (
    request uuid PRIMARY KEY REFERENCES gmi.provider_turn_orders(request),
    previous uuid NOT NULL UNIQUE CHECK(previous<>request),
    execution_permit text NOT NULL REFERENCES gmi.provider_scopes(execution_permit),
    subject integer,
    use_case text NOT NULL,
    period_start timestamptz NOT NULL,
{provider_report.REVIEW_COLUMNS}
    UNIQUE(execution_permit,subject)
);
{_protect("provider_turn_reviews")}
"""
    )


def _private(c: Connection, sig: str) -> str:
    ddl = replace_once(
        body(c, sig), "CREATE OR REPLACE FUNCTION gmi.", "CREATE FUNCTION gmi."
    )
    if "SECURITY DEFINER" in ddl:
        raise ValueError("Unexpected private discovery privileges.")
    return _namespace(ddl + f";\nREVOKE ALL ON FUNCTION gmi.{sig} FROM PUBLIC;\n")


def _binding() -> str:
    # Both processes derive this tuple from the checked release, never from
    # client-supplied settings. A review hash alone cannot grant a permit.
    sql = replace_once(
        provider_report.binding(_namespace(lookup_fence.BINDING)),
        "AND d.admitted_at>=o.authorized",
        """AND d.admitted_at>=o.authorized
        AND EXISTS (SELECT FROM gmi.provider_turn_reviews r
          JOIN gmi.provider_scopes scope_row USING(execution_permit)
          WHERE r.request=o.request
            AND r.use_case=current_setting('app.provider_use',true)
            AND concat_ws(':',scope_row.security_review,
            scope_row.compatibility_review,scope_row.risk_decision,
            r.execution_permit,scope_row.isolation)
            =current_setting('app.provider_turn_review',true))""",
    )
    return replace_once(
        sql,
        "AND gmi.provider_turn_other_unknown(d.trial_id,'igdb',p_request) IS FALSE",
        """AND gmi.provider_turn_other_unknown(d.trial_id,'igdb',p_request) IS FALSE
          AND EXISTS (SELECT FROM gmi.provider_turn_reviews r
            JOIN gmi.provider_scopes a USING(execution_permit)
            LEFT JOIN gmi.provider_scope_stops x USING(execution_permit)
            WHERE r.request=o.request AND x.recorded IS NULL
              AND clock_timestamp() BETWEEN a.starts AND a.deadline)
          AND NOT EXISTS (SELECT FROM gmi.research_trials other
            WHERE other.trial_id<>d.trial_id
              AND gmi.source_provider_unknown(other.trial_id,'igdb',p_request))""",
    )


def functions(c: Connection) -> tuple[str, ...]:
    """Keep one discovery quota ledger and the ordinary command's old guard."""
    ordinary = body(c, DISCOVERY_SIGNATURE)
    start = ordinary.index(
        "    IF p_action<>'begin' AND EXISTS(\n        SELECT FROM gmi.lookup_orders"
    )
    end = ordinary.index("    IF p_action IN ('observe','finish','close') THEN", start)
    guard = ordinary[start:end]
    return (
        provider_accounting.preview(
            body(c, JOINT_SIGNATURE.replace("_before_trial", ""))
        )
        + ";",
        provider_accounting.unknown(
            _private(c, "lookup_other_unknown(uuid,text,uuid)")
        ),
        provider_accounting.discovery(
            _private(c, "lookup_discovery(" + DISCOVERY_SIGNATURE.split("(")[1])
        ),
        replace_once(ordinary, guard, guard + _namespace(guard)) + ";",
        provider_authority.control(),
        provider_report.register(registration()),
        _binding(),
        provider_report.inspection(_namespace(lookup_fence.inspection())),
        provider_accounting.dispatch(_namespace(lookup_dispatch.dispatch())),
        provider_report.custody(_namespace(lookup_custody.custody())),
        _namespace(lookup_access.finish()),
    )


# One linear chain per original application. Insist on a reconciled prior
# operation, even when an earlier lease or its authority has expired.
_PREDECESSOR = """
    IF p_previous IS NULL OR p_request=p_previous
       OR p_request='00000000-0000-0000-0000-000000000000'::uuid
       OR EXISTS (SELECT FROM gmi.evaluation_source_windows WHERE sample=p_request)
       OR EXISTS (SELECT FROM gmi.research_trials other WHERE other.trial_id<>trial
           AND gmi.source_provider_unknown(other.trial_id,'igdb',p_request))
       OR NOT EXISTS (SELECT FROM gmi.lookup_orders o
         WHERE o.application=p_app AND o.origin=p_origin AND o.owner_id=p_owner)
       OR EXISTS (SELECT FROM gmi.provider_turn_reviews WHERE previous=p_previous)
       OR NOT EXISTS (
         SELECT FROM (
           SELECT * FROM gmi.lookup_orders
           UNION ALL SELECT * FROM gmi.provider_turn_orders
         ) o
         JOIN gmi.research_trial_discovery_runs d ON d.operation_id=o.request
         WHERE o.request=p_previous AND o.application=p_app AND o.origin=p_origin
           AND o.owner_id=p_owner AND d.closed AND NOT d.failed AND d.trial_id=trial
           AND (SELECT count(*) FROM gmi.research_trial_discovery x
                WHERE x.operation_id=o.request AND x.provider='igdb'
                AND x.completed AND x.response_observed)=4
           AND (SELECT count(*) FROM (
              SELECT request,stage,recorded FROM gmi.lookup_facts
              UNION ALL SELECT request,stage,recorded FROM gmi.provider_turn_facts
            ) f WHERE f.request=o.request AND f.recorded<=p_approved
              AND f.stage IN ('observed','closed','revoked','destroyed'))=4
           AND EXISTS (SELECT FROM (
              SELECT * FROM gmi.lookup_cells
              UNION ALL SELECT * FROM gmi.provider_turn_cells
            ) x WHERE x.request=o.request AND x.envelope IS NULL)
         UNION ALL
         SELECT FROM gmi.provider_turn_orders o
         JOIN gmi.provider_turn_facts f USING(request)
         WHERE o.request=p_previous AND o.application=p_app AND o.origin=p_origin
           AND o.owner_id=p_owner AND f.stage='withdrawn' AND f.ordinal=1
           AND f.recorded<=p_approved
           AND NOT EXISTS (SELECT FROM gmi.research_trial_discovery_runs d
                           WHERE d.operation_id=o.request)
           AND NOT EXISTS (SELECT FROM gmi.provider_turn_facts a
                           WHERE a.request=o.request AND a.ordinal>1))
    THEN RAISE EXCEPTION 'Previous turn not reconciled'; END IF;
"""

_REVIEWS = f"""
    IF (SELECT count(DISTINCT v) FROM unnest(ARRAY[
        p_app,p_assignment,p_clearance,p_history,p_operation,p_mandate,p_executor,
        p_custodian,p_security,p_compatibility,p_risk,p_execution,p_isolation]) a(v)
          WHERE v ~ '{lookup_ledger.PIN}' AND v<>'{lookup_ledger.ZERO}')<>13
       OR EXISTS (
         SELECT FROM (
           SELECT ARRAY[assignment,clearance,operation,mandate,executor,custodian]
             FROM gmi.lookup_orders
           UNION ALL
           SELECT ARRAY[assignment,clearance,operation,mandate,executor,custodian]
             FROM gmi.provider_turn_orders
         ) used(pins)
         WHERE pins && ARRAY[p_assignment,p_clearance,p_operation,p_mandate,
            p_executor,p_custodian,p_security,p_compatibility,p_risk,p_execution,
            p_isolation])
    THEN RAISE EXCEPTION 'Fresh independent decisions required'; END IF;
"""

_EXTRA = ",text,text,text,text,text)"
AUTHORIZE = _namespace(lookup_gateway.AUTHORIZE[:-1] + _EXTRA)


def registration() -> str:
    source = lookup_gateway.operator()
    if source.count(OPERATOR_GUARD) != 2:
        raise ValueError("Unexpected operator guards.")
    # Only enrollment is delegated. Withdrawal remains operator-only.
    source = source.replace(OPERATOR_GUARD, "", 1)
    source = replace_once(
        source,
        "DECLARE trial uuid; stamp timestamptz;",
        "DECLARE trial uuid; stamp timestamptz; p_previous uuid;",
    )
    source = replace_once(
        source,
        lookup_gateway.AUTHORIZE + " TO gmi_operator_runtime;",
        lookup_gateway.AUTHORIZE + " TO gmi_authenticated_runtime;",
    )
    if source.count(lookup_gateway.AUTHORIZE) != 2:
        raise ValueError("Unexpected enrollment grants.")
    sql = _namespace(
        source.replace(lookup_gateway.AUTHORIZE, lookup_gateway.AUTHORIZE[:-1] + _EXTRA)
    )
    sql = replace_once(
        sql,
        "p_until timestamptz,p_cleanup integer)",
        "p_until timestamptz,p_cleanup integer,\n"
        "    p_security text,p_compatibility text,p_risk text,"
        "p_execution text,p_isolation text)",
    )
    sql = replace_once(
        sql,
        "OR EXISTS(SELECT FROM gmi.provider_turn_orders)",
        "OR EXISTS(SELECT FROM gmi.lookup_orders WHERE request=p_request)",
    )
    sql = replace_once(
        sql,
        "    INSERT INTO gmi.provider_turn_orders",
        provider_authority.ADMIT
        + _PREDECESSOR
        + _REVIEWS
        + "    INSERT INTO gmi.provider_turn_orders",
    )
    return replace_once(
        sql,
        "    RETURN true;\nEND\n$lookup$;",
        """    INSERT INTO gmi.provider_turn_reviews
        SELECT p_request,p_previous,p_execution,
            CASE WHEN a.purpose='exact' THEN p_subject END,
            current_setting('app.provider_use',true),
            date_bin(make_interval(secs=>a.period_seconds),p_approved,a.starts)
        FROM gmi.provider_scopes a WHERE a.execution_permit=p_execution;
    IF NOT FOUND THEN RAISE EXCEPTION 'Missing policy'; END IF;
    RETURN true;
END
$lookup$;""",
    )
