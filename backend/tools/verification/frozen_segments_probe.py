"""Exercise SC161's exact request schema guard on a rollback-only task database."""

import json
from collections.abc import Iterator
from copy import deepcopy
from unittest.mock import patch

from sqlalchemy import Connection, text
from sqlalchemy.exc import DBAPIError

from game_market_intel.research_reports.quality_pair.content import Row
from game_market_intel.research_reports.quality_pair.experiment_candidate import (
    Candidate,
)
from game_market_intel.research_reports.quality_pair.experiment_progress import Proposal
from game_market_intel.research_reports.quality_pair.experiment_stream import Stream
from game_market_intel.storage.postgresql.frozen_segments_dispatch import _SEGMENTS
from tools.verification.migration_rehearsal import _target
from tools.verification.offline_isolation import (
    attest_offline_cli_guards,
    installed_offline_cli_guards,
)

_FUNCTION = (
    """
CREATE FUNCTION pg_temp.sc161_probe(step integer, fs_wire jsonb)
RETURNS text LANGUAGE plpgsql SECURITY INVOKER SET search_path=pg_catalog,pg_temp
AS $probe$
DECLARE
    material jsonb := (fs_wire->>'input')::jsonb;
    choices jsonb := fs_wire#>'{text,format,schema,properties,decisions}';
    variants jsonb;
BEGIN
"""
    + _SEGMENTS
    + """
    RETURN 'accepted';
EXCEPTION WHEN raise_exception THEN
    RETURN CASE SQLERRM
        WHEN 'Different frozen review scope' THEN 'scope'
        WHEN 'Different frozen citation checks' THEN 'citation'
        WHEN 'Different frozen grading scope' THEN 'grading'
        WHEN 'Different frozen verdict branch' THEN 'branch'
        WHEN 'Different frozen schema references' THEN 'schema'
        ELSE 'unexpected'
    END;
END
$probe$
"""
)


def _samples() -> dict[int, Row]:
    """Collect real serialized proposals while retaining every fixture assertion."""
    import test_experiment_segments as lab

    original = lab._proposal
    wires: dict[int, Row] = {}

    def collect(stream: Stream, task: Candidate) -> Proposal:
        proposal = original(stream, task)
        assert proposal.request is not None
        wires[proposal.slot] = deepcopy(proposal.request.envelope)
        return proposal

    # Only observe the synthetic fixture. No production function is replaced.
    with patch.object(lab, "_proposal", collect):
        lab.test_dispute_and_content_recheck("shared")
        lab.test_dispute_and_content_recheck("mixed")
        lab.test_full_three_language_roundtrip_keeps_frozen_grades_and_dependencies()
    assert set(wires) == {8, 10, 12, 14, 16, 17, 19, 21, 23}
    return wires


def _cases(step: int, wire: Row) -> Iterator[tuple[str, Row, str]]:
    yield "original", wire, "accepted"

    def altered() -> tuple[Row, Row, Row]:
        copy = deepcopy(wire)
        schema = copy["text"]["format"]["schema"]
        return copy, schema["$defs"], schema["properties"]["decisions"]

    copy, _, choices = altered()
    choices["minItems"] -= 1
    yield "wrong count", copy, "schema"

    copy, _, choices = altered()
    items = choices["items"]
    first = items.get("anyOf", [items])[0]
    first["required"].remove("checked")
    yield "optional evidence", copy, "branch"

    copy, defs, _ = altered()
    defs["Grade"]["properties"]["meaning"]["enum"].append("undetermined")
    yield "weaker grade", copy, "schema"

    copy, defs, _ = altered()
    del defs["Relation"]
    yield "dangling relation", copy, "schema"

    copy, _, choices = altered()
    items = choices["items"]
    first = items.get("anyOf", [items])[0]
    first["properties"]["fields"]["$ref"] = "#/$defs/Grade"
    yield "wrong score reference", copy, "branch"

    if step == 8:
        copy, _, choices = altered()
        choices["items"]["anyOf"].reverse()
        yield "target order", copy, "branch"
        copy, _, choices = altered()
        choices["items"]["$ref"] = "#/$defs/Grade"
        yield "extra anyOf sibling", copy, "schema"
        copy, _, choices = altered()
        for variant in choices["items"]["anyOf"]:
            labels = variant["properties"]["checked"]["items"]["enum"]
            if len(labels) > 1:
                labels.reverse()
                break
        else:
            raise AssertionError("Expected multiple checks for one target.")
        yield "check order", copy, "branch"
        copy, _, _ = altered()
        body = json.loads(copy["input"])
        body["segments"][0]["checks"][0]["role"] = "contrary"
        copy["input"] = json.dumps(body)
        yield "wrong role", copy, "citation"
        copy, _, _ = altered()
        body = json.loads(copy["input"])
        body["targets"].reverse()
        copy["input"] = json.dumps(body)
        yield "different target list", copy, "scope"
    if step in (12, 14, 16, 19, 21, 23):
        copy, defs, _ = altered()
        fields = defs["Verdict0_fields"]
        fields["required"].pop()
        yield "missing grade", copy, "grading"
        copy, defs, _ = altered()
        fields = defs["Verdict0_fields"]
        fields["properties"]["foreign"] = {"$ref": "#/$defs/Grade"}
        yield "extra grade", copy, "schema"
    if step in (19, 21, 23):
        copy, defs, choices = altered()
        assert "anyOf" not in choices["items"]
        fields = defs["Verdict0_fields"]
        assert fields["required"] == ["rationale"]
        fields["properties"]["rationale"]["$ref"] = "#/$defs/Relation"
        yield "wrong scoped grade", copy, "schema"


def probe(connection: Connection) -> dict[str, int]:
    """Run on the lab migration connection. Never commit the caller's transaction."""
    database, login = _target(connection.engine)
    driver = connection.connection.driver_connection
    if driver is None or driver.autocommit or driver.info.hostaddr != "127.0.0.1":
        raise PermissionError("Expected a local transactional task connection.")
    with installed_offline_cli_guards():
        attest_offline_cli_guards()
        wires = _samples()
    statement = text("SELECT pg_temp.sc161_probe(:step, CAST(:wire AS jsonb))")
    counts = {"accepted": 0, "rejected": 0}
    tx = (
        connection.begin_nested() if connection.in_transaction() else connection.begin()
    )
    try:
        identity = connection.exec_driver_sql(
            "SELECT current_database(),session_user,current_user,"
            "inet_server_addr()=inet '127.0.0.1',"
            "current_setting('server_version_num')::int/10000"
        ).one()
        if tuple(identity) != (database, login, login, True, 18):
            raise PermissionError("Wrong task database, server or migration login.")
        connection.exec_driver_sql(_FUNCTION, execution_options={"no_parameters": True})
        for step, wire in sorted(wires.items()):
            for name, request, expected in _cases(step, wire):
                result = connection.execute(
                    statement, dict(step=step, wire=json.dumps(request))
                ).scalar_one()
                if result != expected:
                    raise AssertionError(
                        f"SC161 {step} {name} expected {expected}, got {result}"
                    )
                counts["accepted" if expected == "accepted" else "rejected"] += 1
    except DBAPIError as exc:
        state = getattr(exc.orig, "sqlstate", None)
        raise RuntimeError(f"SC161 isolated SQL failure ({state}).") from None
    finally:
        tx.rollback()
    return counts
