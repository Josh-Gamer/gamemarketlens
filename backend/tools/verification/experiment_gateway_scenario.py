"""Exercise the reviewed role transition in the empty disconnected cluster.

The surrounding setup owns simulated policies and test-only observation
helpers. Use no fixture login or role grants in an actual deployment.
"""

from game_market_intel.storage.postgresql import evaluation_gateway as gateway


def _replace(source: str, marker: str, replacement: str) -> str:
    if source.count(marker) != 1:
        raise ValueError("Review changed PostgreSQL fixture.")
    return source.replace(marker, replacement)


_ACLS = """
DO $verify$
DECLARE fn record; n int:=0;
BEGIN
    FOR fn IN SELECT oid,proname,proowner,prosecdef FROM pg_proc
        WHERE pronamespace='gmi'::regnamespace AND left(proname,6)='study_'
    LOOP
        n:=n+1;
        IF NOT fn.prosecdef OR fn.proowner<>'gmi_auth_function_owner'::regrole
           OR has_function_privilege('gmi_authenticated_runtime',fn.oid,'EXECUTE')
                IS DISTINCT FROM (fn.proname NOT IN ('study_decide','study_endorse'))
           OR has_function_privilege('reviewer',fn.oid,'EXECUTE')
                IS DISTINCT FROM (fn.proname IN ('study_decide','study_endorse'))
           OR has_function_privilege('public',fn.oid,'EXECUTE')
        THEN RAISE EXCEPTION 'Gateway authority differs'; END IF;
    END LOOP;
    IF n<>18 OR has_schema_privilege('gmi_auth_function_owner','gmi','CREATE')
    THEN RAISE EXCEPTION 'Incomplete or excessive grant'; END IF;
END
$verify$;
SELECT 'exact worker and operator roles, no direct table, PUBLIC or CREATE passed';
"""

_REGISTER = """
SET ROLE gmi_authenticated_runtime;
DO $deny$
BEGIN
    BEGIN
        PERFORM gmi.study_register(md5('owner')::uuid,md5('study')::uuid,
            '##SEAL##',repeat('e',40),decode('##PACKET##','hex'));
        RAISE EXCEPTION 'wrong deployment';
    EXCEPTION WHEN raise_exception THEN
        IF SQLERRM<>'Different release' THEN RAISE; END IF;
    END;
END
$deny$;
SELECT gmi.study_register(md5('owner')::uuid,md5('study')::uuid,
    '##SEAL##',repeat('c',40),decode('##PACKET##','hex'));
SET ROLE gmi_auth_function_owner;
"""

_ENTER = """
SET ROLE gmi_authenticated_runtime;
SELECT gmi.study_enter(md5('owner')::uuid,md5('study')::uuid,
    '##SEAL##',repeat('c',40),md5('ticket')::uuid,repeat('a',64),
    md5('allow1')::uuid,clock_timestamp()) IS NOT NULL;
SET ROLE gmi_auth_function_owner;
"""


def install(prefix: str, case: str, ddl: str) -> str:
    """Move the same private DDL before the synthetic action sequence."""
    if len(gateway.WORKER) != 15 or {s.partition("(")[0] for s in gateway.WORKER} != {
        "study_register",
        "study_enter",
        "study_authorized",
        "study_attested",
        "study_delivery",
        "study_claim",
        "study_checkpoint",
        "study_prepare",
        "study_contact",
        "study_confirm",
        "study_seen",
        "study_matches",
        "study_complete",
        "study_release",
        "study_snapshot",
    }:
        raise ValueError("Wrong expected worker API.")
    count = prefix.count("AND relrowsecurity AND relforcerowsecurity)<>15")
    if count != 1:
        raise ValueError("Incomplete internal posture audit.")
    prefix = prefix.replace(
        "AND relrowsecurity AND relforcerowsecurity)<>15",
        "AND relrowsecurity AND relforcerowsecurity)<>20",
    )
    marker = "RESET ROLE;\nCREATE ROLE reviewer LOGIN;"
    prefix = _replace(
        prefix,
        marker,
        ddl
        + """
GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner;
SET ROLE gmi_auth_function_owner;
"""
        + gateway.definitions()
        + """
SET ROLE gmi_schema_owner;
REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner;
"""
        + marker,
    )
    prefix = _replace(prefix, "SELECT public.act('register',1);", _REGISTER)
    prefix = _replace(prefix, "SELECT public.act('enter',1);", _ENTER)
    prefix = _replace(
        prefix, "called:=gmi.evaluation_control(", "called:=gmi.study_decide("
    )
    case = _replace(case, "##DDL##", _ACLS)
    common = "who,md5('study')::uuid,'##SEAL##',repeat('c',40),task,bound,"
    for src, dest in (
        ("checkpoint", "checkpoint"),
        ("prepare", "prepare"),
        ("contact", "contact"),
        ("check_contact", "confirm"),
        ("seen", "seen"),
        ("complete", "complete"),
    ):
        case = _replace(
            case,
            "gmi.evaluation_" + src + "(who,task,bound,",
            "gmi.study_" + dest + "(" + common,
        )
    case = _replace(
        case,
        "gmi.evaluation_claim(md5('owner')::uuid,md5('ticket')::uuid,",
        "gmi.study_claim(md5('owner')::uuid,md5('study')::uuid,'##SEAL##',"
        "repeat('c',40),md5('ticket')::uuid,",
    )
    case = _replace(
        case,
        "proof,request,data)->>'head' IS NOT NULL;",
        "proof,request,data) IS NOT NULL;",
    )
    case = case.replace("gmi.evaluation_snapshot(", "gmi.study_snapshot(")
    case = _replace(
        case, "DO $isolation$", "SET ROLE gmi_authenticated_runtime;\nDO $isolation$"
    )
    case = _replace(
        case,
        "SELECT 'private snapshot,",
        "SET ROLE gmi_auth_function_owner;\nSELECT 'private snapshot,",
    )
    return prefix + case
