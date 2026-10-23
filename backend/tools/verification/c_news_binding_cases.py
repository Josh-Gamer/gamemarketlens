"""Native canonical/parity proof; no fixture is used as runtime authority."""

import json
from datetime import timedelta
from functools import partial
from unittest.mock import patch

from sqlalchemy import text

from game_market_intel.research_reports.competition_bundle import CompetitionBundle
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.storage.postgresql.automatic_collection import canonical
from tests.unit.test_automatic_news_binding import READY
from tests.unit.test_automatic_news_inputs import derive, document
from tests.unit.test_news_competitor_binding import prepared
from tools.verification.c_phase_handoff_cases import denied

DERIVE = text(
    "SELECT gmi.derive_automatic_news_binding(CAST(:input AS jsonb),:started,:now)"
)
CANONICAL = text("SELECT gmi.news_binding_canonical(CAST(:value AS jsonb),:depth)")


def verify(c):
    for value in (
        {"z": [None, True, False, 0, -27, 4294967295], "a": "first"},
        {"字幕": "中繁 / é 😀 \u2028", "control": '\b\f\n\r\t\\"'},
        {"nested": [{"b": 2, "a": 1}], "empty": {}, "array": []},
    ):
        encoded = json.dumps(
            value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode()
        assert (
            bytes(c.scalar(CANONICAL, dict(value=encoded.decode(), depth=0))) == encoded
        )
    for value, depth in (("1.25", 0), ("1.0", 0), ("null", 25), ("[]", -1)):
        denied(c, CANONICAL, dict(value=value, depth=depth), "News canonical value")
    values = [document(original_only=True), document()]
    for changes in (
        dict(ongoing=True),
        dict(maximum=1),
        dict(no_target=True),
        dict(ongoing=True, maximum=2, no_target=True),
    ):
        with patch(
            "tests.unit.test_automatic_news_inputs.prepared",
            partial(prepared, **changes),
        ):
            values.append(document())
    for case in ("missing", "ambiguous", "duplicate", "target-duplicate"):
        value = document()
        bundle = json.loads(bytes.fromhex(value["bundle"]))
        identity = bundle["news_identities"][1]
        edges = identity["content"]["external_games"]
        if case == "missing":
            identity["content"]["external_games"] = []
        elif case == "ambiguous":
            edges.append(
                edges[0] | dict(id=999, uid="9999", locator="/external_games/1")
            )
        elif case == "duplicate":
            other = bundle["news_identities"][2]["content"]["external_games"]
            edges[0]["uid"] = other[0]["uid"]
        else:
            edges[0]["uid"] = "1000"
        identity["content_sha256"] = fingerprint(identity["content"])
        checked = CompetitionBundle.model_validate_json(json.dumps(bundle))
        value["bundle"] = canonical(checked).hex()
        value["collection"]["bundle_sha256"] = checked.sha256
        values.append(value)
    for index, value in enumerate(values):
        expected = derive(value)
        args = dict(input=json.dumps(value), started=READY, now=READY)
        actual = c.scalar(DERIVE, args)
        assert actual == expected.model_dump(mode="json"), index
        # Current checks never move the original query window or its hashes.
        assert (
            c.scalar(DERIVE, args | dict(now=READY + timedelta(seconds=31))) == actual
        )
        invalid = json.loads(json.dumps(value))
        del invalid["attempt"]["execution_budget"]
        denied(c, DERIVE, args | dict(input=json.dumps(invalid)), "budget unavailable")
    return [
        "canonical Unicode/control/nested bytes match Python; fractions/depth rejected",
        "ten finite/continuing/capped/absent/conflicted bindings match Python",
        "missing execution budget rejected; no computed-field JSON assumption",
        "later rederivation preserves fixed news windows and canonical identities",
    ]
