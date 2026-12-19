"""SC135. Install continuation checks without granting any live study."""

from collections.abc import Callable
from functools import partial

from sqlalchemy import Connection, text

from game_market_intel.storage.postgresql import (
    closed_web_fee_schedule,
    evaluation_actions,
    evaluation_admission,
    evaluation_attestation,
    evaluation_budget,
    evaluation_enrollment,
    evaluation_journal,
    evaluation_lane,
    evaluation_native_capacity,
    evaluation_native_fences,
    evaluation_native_routes,
    evaluation_prefix,
    evaluation_reference_gates,
    evaluation_sequence,
    evaluation_supply,
    intake_catalog,
    intake_upgrade,
    source_checkpoint,
)
from game_market_intel.storage.postgresql.administration_upgrade import PASSWORD_HELPERS
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

CONTRACT = "gml-security-v135-study-continuation"
_MONEY = "evaluation_money(uuid,uuid,text,uuid,text,text,jsonb)"
type Rewrite = Callable[[str], str]


def _marker(sql: str) -> str:
    return replace_once(sql, intake_catalog.CONTRACT, CONTRACT)


def _checkpoint(sql: str) -> str:
    return evaluation_native_fences.checkpoint(evaluation_sequence.checkpoint(sql))


def _definitions(c: Connection, rules: dict[str, Rewrite]) -> tuple[str, ...]:
    """One bounded catalog round trip per owner, with exact signature matches."""
    names = {
        k.replace("timestamptz", "timestamp with time zone"): v
        for k, v in rules.items()
    }
    rows = c.execute(
        text(
            "SELECT p.proname||'('||replace("
            "oidvectortypes(p.proargtypes),', ', ',')||')',"
            "pg_get_functiondef(p.oid) FROM pg_proc p JOIN pg_namespace n "
            "ON n.oid=p.pronamespace WHERE n.nspname='gmi' "
            "AND p.proowner=current_user::regrole AND p.proname||'('||"
            "replace(oidvectortypes(p.proargtypes),', ', ',')||')'=ANY(:names)"
        ),
        {"names": list(names)},
    ).all()
    originals = {name: definition for name, definition in rows}
    if len(originals) != len(rules) or originals.keys() != names.keys():
        raise ValueError("Unexpected continuation predecessor or owner.")
    return tuple(fn(originals[k]) for k, fn in names.items())


def _internal(c: Connection) -> tuple[str, ...]:
    gates = evaluation_reference_gates
    seq = evaluation_sequence
    nf = evaluation_native_fences
    extend = evaluation_native_routes.extend
    return _definitions(
        c,
        {
            evaluation_journal.CLAIM: gates.claim,
            evaluation_journal.FENCE: gates.fence,
            evaluation_admission.REGISTER: gates.register,
            evaluation_admission.CONTROL: seq.control,
            _MONEY: seq.money,
            evaluation_budget.WITHIN: seq.budget,
            evaluation_actions.RESERVE: seq.prepare,
            evaluation_actions.CHECKPOINT: _checkpoint,
            evaluation_lane.HEADROOM: evaluation_native_capacity.headroom,
            evaluation_lane.ENTER: evaluation_native_capacity.enter,
            evaluation_supply.TURN: nf.turn,
            evaluation_supply.ISSUE: partial(extend, groups_count=1, rows=2),
            nf.FENCE: nf.fence,
            nf.RECORD: partial(extend, rows=1),
            source_checkpoint.ACCESS: nf.projection,
        },
    )


def _gateway(c: Connection) -> tuple[str, ...]:
    gates = evaluation_reference_gates
    routes = evaluation_native_routes
    return _definitions(
        c,
        {
            evaluation_enrollment.STAGE: gates.stage,
            gates.DELIVERY: gates.deliver,
            evaluation_native_fences.UNKNOWN: partial(routes.extend, groups_count=1),
            closed_web_fee_schedule.SIGNATURE: routes.scheduler,
            evaluation_attestation.ENDORSE: evaluation_sequence.attest,
            **dict.fromkeys(PASSWORD_HELPERS, _marker),
            "security_contract_version()": _marker,
        },
    )


def install(c: Connection) -> None:
    """Keep both live admission controls closed throughout the caller transaction."""
    sql = c.exec_driver_sql
    options = {"no_parameters": True}
    sql(
        "SET LOCAL lock_timeout='3s'; SET LOCAL statement_timeout='10s'",
        execution_options=options,
    )
    intake_catalog.admit_catalog(c)
    intake_upgrade.require_idle(c)
    gateway = _gateway(c)
    sql("SET LOCAL ROLE gmi_schema_owner")
    internal = _internal(c)
    evaluation_native_routes.constraints(c)
    sql(
        ";\n".join(
            (
                evaluation_prefix.storage(),
                evaluation_native_routes.helpers(),
                evaluation_prefix.internals(),
                *internal,
                "GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner",
                "SET LOCAL ROLE gmi_auth_function_owner",
                *gateway,
                evaluation_prefix.endorse(),
                "SET LOCAL ROLE gmi_schema_owner",
                "REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner",
                "RESET ROLE",
            )
        ),
        execution_options=options,
    )
