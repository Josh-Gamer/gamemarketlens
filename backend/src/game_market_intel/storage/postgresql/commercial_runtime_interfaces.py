"""Commercial runtime entries; keep internal quota and custody functions private."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import (
    automatic_gamalytic_commands as commands,
)
from game_market_intel.storage.postgresql import (
    automatic_gamalytic_comparison_owned as comparison,
)
from game_market_intel.storage.postgresql import (
    automatic_gamalytic_input_schema as inputs,
)
from game_market_intel.storage.postgresql import (
    automatic_gamalytic_target_schema as target,
)
from game_market_intel.storage.postgresql import gamalytic_allowance_schema as allowance
from game_market_intel.storage.postgresql import gamalytic_phase_result_schema as result
from game_market_intel.storage.postgresql import gamalytic_report_read_schema as reader
from game_market_intel.storage.postgresql import gamalytic_strategy_read_schema as saved
from game_market_intel.storage.postgresql import (
    product_job_commercial_handoff as handoff,
)

READ_SIGNATURE = "read_automatic_gamalytic_phase_result(uuid,uuid,text,text)"
READ = """
CREATE FUNCTION gmi.read_automatic_gamalytic_phase_result(
    p_owner uuid,p_attempt uuid,p_phase text,p_binding text)
RETURNS bytea LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $commercial_read$
BEGIN
    IF p_owner IS NULL OR p_owner IS DISTINCT FROM
        NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Commercial result session unavailable.'; END IF;
    RETURN gmi.read_gamalytic_phase_result_internal(
        p_owner,p_attempt,p_phase,p_binding);
END;
$commercial_read$;
"""
# Only direct repository callers receive runtime access. Pure derivation,
# raw journals, quota reservation and captured comparison inputs remain internal.
INTERFACES = (
    inputs.SIGNATURE,
    target.BIND_SIGNATURE,
    target.RESERVE_SIGNATURE,
    comparison.BIND_SIGNATURE,
    comparison.RESERVE_SIGNATURE,
    commands.REQUIRE_SIGNATURE,
    commands.COMMAND_SIGNATURE,
    result.PUBLISH_SIGNATURE,
    result.EXPIRE_SIGNATURE,
    result.EXPIRED_CAPTURE_SIGNATURE,
    result.UNSTARTED_SIGNATURE,
    saved.SIGNATURE,
    reader.SIGNATURE,
    handoff.SIGNATURE,
    READ_SIGNATURE,
)
OPERATOR_INTERFACES = (allowance.CONFIGURE_SIGNATURE,)
_PROMOTED = frozenset((handoff.SIGNATURE, allowance.CONFIGURE_SIGNATURE))
_METADATA = text(
    "SELECT pg_get_userbyid(p.proowner),p.prosecdef,p.proconfig,"
    "NOT EXISTS(SELECT 1 FROM aclexplode(COALESCE(p.proacl,"
    "acldefault('f',p.proowner))) a WHERE a.grantee<>p.proowner) "
    "FROM pg_proc p WHERE p.oid=to_regprocedure(:signature) AND p.prokind='f'"
)


def install(connection: Connection) -> None:
    """Finite grants after every private definition and predecessor was verified."""
    signatures = (*INTERFACES, *OPERATOR_INTERFACES)
    if len(signatures) != 16 or len(set(signatures)) != len(signatures):
        raise ValueError("Commercial runtime interface inventory differs.")
    connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    for signature in signatures:
        row = connection.execute(
            _METADATA, {"signature": "gmi." + signature}
        ).one_or_none()
        if row is None or tuple(row) != (
            "gmi_auth_function_owner",
            signature not in _PROMOTED,
            ["search_path=pg_catalog, gmi, pg_temp"],
            True,
        ):
            raise ValueError("Commercial interface predecessor differs: " + signature)
    for signature in signatures:
        if signature in _PROMOTED:
            connection.exec_driver_sql(
                f"ALTER FUNCTION gmi.{signature} SECURITY DEFINER"
            )
        role = (
            "gmi_operator_runtime"
            if signature in OPERATOR_INTERFACES
            else "gmi_authenticated_runtime"
        )
        connection.exec_driver_sql(
            f"GRANT EXECUTE ON FUNCTION gmi.{signature} TO {role}"
        )
    connection.exec_driver_sql("RESET ROLE")
