"""Compare SC167's installed shape function to synthetic R6 SDK requests.

Only the JSONB contract used by reserve is exercised here. This is neither
an admission nor a dispatch. The role and settlement probes remain separate.
"""

from __future__ import annotations

import json
from copy import deepcopy
from dataclasses import dataclass
from datetime import timedelta
from itertools import product
from typing import TYPE_CHECKING
from unittest.mock import patch
from uuid import UUID, uuid5

from sqlalchemy import Engine
from sqlalchemy.exc import DBAPIError

from game_market_intel.research_reports import blind_wire
from game_market_intel.research_reports.quality_pair import (
    experiment_panel_choice as choice,
)
from game_market_intel.research_reports.quality_pair.content import Row
from game_market_intel.research_reports.quality_pair.core import encoded
from game_market_intel.research_reports.quality_pair.editions import LOCALE
from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    CHOICE,
)
from game_market_intel.services import experiment_panel_preflight as preflight
from tools.verification import citation_panel_fixture as fixture
from tools.verification.offline_isolation import (
    attest_offline_cli_guards,
    installed_offline_cli_guards,
)
from tools.verification.product_queue_linux_boundary import namespace_suffix

# JSONB compares ordered arrays (including required and anyOf) and ignores
# mapping order. Python checks property order before SDK serialization.
_COMPARE = """
WITH compared AS MATERIALIZED (
    SELECT wire-ARRAY['metadata','instructions','input'] AS offered,
        gmi.evaluation_choice_shape((wire->>'input')::jsonb,%s::jsonb) AS derived
    FROM (VALUES (%s::jsonb)) AS source(wire)
)
SELECT CASE
    WHEN derived IS NULL THEN 'rejected'
    WHEN derived=offered THEN 'match'
    WHEN derived#>'{text,format,schema,$defs}'
        IS DISTINCT FROM offered#>'{text,format,schema,$defs}' THEN 'definitions'
    WHEN derived#>'{text,format,schema}'
        IS DISTINCT FROM offered#>'{text,format,schema}' THEN 'schema'
    ELSE 'envelope'
END FROM compared
"""


@dataclass(frozen=True, repr=False)
class _Sample:
    label: str
    wire: str
    expected: str = "match"


def _variants(body: Row) -> list[_Sample]:
    """Supplement the actual requests with isolated shape-only counterexamples."""
    extra: list[_Sample] = []
    for lang in LOCALE:
        for arm in ("left", "right"):
            doc = {**body, "language": lang, arm: []}
            wire = choice.payload(encoded(doc))
            schema = wire["text"]["format"]["schema"]
            assert schema["properties"]["preference"]["enum"] == ["tie"]
            assert schema["properties"][arm]["maxItems"] == 0
            extra.append(_Sample(f"empty-{arm}-{lang}", encoded(wire)))
        # Missing locations in the target and in either sibling lead to
        # different branch counts and therefore different reference numbers.
        sparse = deepcopy(body)
        sparse["left"][tuple(LOCALE).index(lang)]["sections"] = []
        sparse_wire = choice.payload(encoded(sparse))
        extra.append(_Sample(f"sparse-{lang}", encoded(sparse_wire)))

    good = choice.payload(encoded(body))
    doc = json.loads(good["input"])
    invalid = {
        "language": {**doc, "language": "other"},
        "rubric": {**doc, "rubric": []},
        "cross-side": {**doc, "right": doc["left"]},
        "edition-order": {**doc, "left": doc["left"][::-1]},
    }
    for key, corruption in (("id", "Q0"), ("contrary", None), ("supporting", {})):
        invalid[key] = deepcopy(doc)
        invalid[key]["rubric"][0][key] = corruption
    for label, changed in invalid.items():
        wire = {**good, "input": encoded(changed)}
        extra.append(_Sample(label, encoded(wire), "rejected"))

    # The supplied schema must have no influence on the reconstruction.
    altered = deepcopy(good)
    altered["text"]["format"]["schema"]["$defs"]["M1"]["pattern"] = ".*"
    extra.append(_Sample("loosened-reason", encoded(altered), "definitions"))
    altered = deepcopy(good)
    nodes = altered["text"]["format"]["schema"]["$defs"]
    branches = next(v["anyOf"] for v in nodes.values() if "anyOf" in v)
    branches.reverse()
    extra.append(_Sample("branch-order", encoded(altered), "definitions"))
    altered = deepcopy(good)
    altered["text"]["format"]["schema"]["required"].reverse()
    extra.append(_Sample("field-order", encoded(altered), "schema"))
    altered = deepcopy(good)
    altered["text"]["format"]["strict"] = False
    extra.append(_Sample("non-strict", encoded(altered), "envelope"))
    return extra


def _samples(task: UUID) -> tuple[list[_Sample], dict[str, int]]:
    if TYPE_CHECKING:
        from test_experiment_progress import POLICY
    else:
        from tests.unit.test_experiment_progress import POLICY

    source = fixture._original(uuid5(task, "shape-owner"), uuid5(task, "shape-trial"))
    panel = fixture._projection(
        source,
        uuid5(task, "shape-study"),
        source.batch.closes + timedelta(hours=1),
        CHOICE,
    ).build()
    ticket = uuid5(task, "shape-ticket")
    assert panel.synthetic and POLICY.synthetic
    with patch.object(preflight, "_blueprint", wraps=preflight._blueprint) as made:
        report = preflight.measure(panel, ticket, POLICY)
    matrix = set(
        product((1, 2), ("first_visible", "raw"), LOCALE, range(3), ("left", "right"))
    )
    remaining = {k for k in matrix if k[:3] != (1, "first_visible", "en")}
    rows = []
    pair: Row | None = None
    empty = largest = arbitration = 0
    games = [case.inputs.spec.sample for case in panel.cases]
    for prepared in made.call_args_list:
        call = preflight._blueprint(*prepared.args)
        ask = call.ask
        assignment = ask.packet.assignment
        display = assignment.display
        reviewer = panel.reviewers.index(display.reviewer)
        slot = (
            games.index(ask.sample) + 1,
            display.stage,
            display.language,
            reviewer,
            assignment.candidate,
        )
        assert slot in remaining, "Duplicate or unplanned synthetic request."
        remaining.remove(slot)
        arbitration += int(reviewer == 2)
        raw = blind_wire.request_body(call.envelope())
        largest = max(largest, len(raw))
        rows.append(_Sample("-".join(map(str, slot)), raw.decode("utf-8")))
        data = json.loads(ask.packet.body)
        if not data["left"] or not data["right"]:
            empty += 1
        elif pair is None:
            pair = data
    assert not remaining and report.candidates == 33 and len(rows) == 66
    assert largest == report.largest and arbitration == 22 and pair
    extra = _variants(pair)
    return rows + extra, {
        "choice_sdk_shapes": len(rows),
        "choice_arbitration_shapes": arbitration,
        "choice_empty_sdk_shapes": empty,
        "choice_extra_shapes": sum(row.expected == "match" for row in extra),
        "choice_invalid_inputs": sum(row.expected == "rejected" for row in extra),
        "choice_altered_contracts": sum(
            row.expected in ("definitions", "schema", "envelope") for row in extra
        ),
    }


def probe(admin: Engine, task: UUID) -> dict[str, int]:
    """Use only the migrated, disconnected PG18 task and a read-only transaction."""
    if not __debug__ or not isinstance(task, UUID) or not task.int:
        raise PermissionError("Expected an isolated task with assertions enabled.")
    suffix = namespace_suffix("gmi-r6-" + task.hex[:12], task)
    login, database = "gmi_g16w_admin_" + suffix, "gmi_g16w_" + suffix
    url = admin.url
    if (
        url.drivername != "postgresql+psycopg"
        or url.host != "127.0.0.1"
        or url.port not in (None, 5432)
        or url.database != database
        or url.username != login
        or set(url.query) - {"sslmode", "connect_timeout"}
    ):
        raise PermissionError("Unexpected isolated principal.")
    with installed_offline_cli_guards():
        attest_offline_cli_guards()
        samples, totals = _samples(task)
        template = choice.template()
        del template["instructions"], template["input"]
        assert "schema" not in template["text"]["format"]
        base = encoded(template)
    stage = "identity"
    try:
        with admin.connect() as c:
            driver = c.connection.driver_connection
            if driver is None or driver.autocommit or driver.info.hostaddr != url.host:
                raise PermissionError("Expected local transactional task connection.")
            sql = c.exec_driver_sql
            sql("SET TRANSACTION READ ONLY")
            identity = sql(
                "SELECT current_database(),session_user,current_user,"
                "inet_server_addr()=inet '127.0.0.1',inet_server_port(),"
                "current_setting('server_version_num')::int/10000"
            ).one()
            if tuple(identity) != (database, login, login, True, 5432, 18):
                raise PermissionError("Unexpected task database, server or role.")
            stage = "function role"
            sql("SET LOCAL ROLE gmi_auth_function_owner")
            permission = sql(
                "SELECT current_user,current_setting('transaction_read_only'),"
                "has_function_privilege('gmi_operator_runtime',"
                "'gmi.evaluation_choice_shape(jsonb,jsonb)','EXECUTE')"
            ).one()
            if tuple(permission) != ("gmi_auth_function_owner", "on", False):
                raise PermissionError("Unexpected shape function privileges.")
            for sample in samples:
                stage = sample.label
                actual = sql(_COMPARE, (base, sample.wire)).scalar_one()
                if actual != sample.expected:
                    raise AssertionError(
                        f"SC167 synthetic {stage} expected {sample.expected}, "
                        f"got {actual}."
                    )
            c.rollback()
    except DBAPIError as exc:
        state = getattr(exc.orig, "sqlstate", None)
        raise RuntimeError(f"SC167 synthetic {stage} SQL failure ({state}).") from None
    return totals
