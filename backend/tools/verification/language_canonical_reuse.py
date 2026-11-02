"""Native proof that reused canonical bytes preserve language custody and bounds."""

import json
from copy import deepcopy
from hashlib import sha256

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.research_reports.automatic_news_inputs import AutomaticNewsInput
from tests.unit.test_automatic_language_profile import language_document


def encoded(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def verify(connection, output):
    captured = AutomaticNewsInput.capture(language_document())
    plan = captured.collection.plan.model_dump(mode="json")
    original = captured.bundle.model_dump(mode="json")
    query = text(
        "SELECT gmi.validate_competition_news_identities("
        "CAST(:plan AS jsonb),CAST(:bundle AS jsonb))"
    )
    passed = []

    def check(name, bundle, reject=False):
        with connection.begin_nested() as point:
            try:
                connection.execute(
                    query, dict(plan=encoded(plan), bundle=encoded(bundle))
                )
            except DBAPIError as error:
                assert reject and error.orig.sqlstate == "P0001", (
                    name,
                    error.orig.sqlstate,
                )
                point.rollback()
            else:
                assert not reject, name
        passed.append(name)

    def rehash(row):
        row["content_sha256"] = sha256(
            encoded(
                {
                    "request_sha256": row["use"]["request_sha256"],
                    "identity_sha256": row["identity_sha256"],
                    "coverage": row["coverage"],
                }
            ).encode()
        ).hexdigest()

    check("exact saved language graph", original)
    for value in ("繁體/简体/English😀", 'quote" slash\\ newline\n', 0, True, None):
        bundle = deepcopy(original)
        row = bundle["language_profiles"][0]
        row["coverage"]["rows"][0]["language"]["name"] = value
        rehash(row)
        # This is the SQL envelope guard; Python retains its stricter row typing.
        check("canonical UTF8/scalar parity " + repr(value), bundle)
    for size in (131071, 131072, 131073):
        bundle = deepcopy(original)
        row = bundle["language_profiles"][0]
        coverage = row["coverage"]
        coverage["rows"][0]["language"]["name"] = ""
        overhead = len(encoded(coverage).encode())
        coverage["rows"][0]["language"]["name"] = "x" * (size - overhead)
        assert len(encoded(coverage).encode()) == size
        rehash(row)
        check("coverage bytes " + str(size), bundle, reject=size > 131072)

    for name in ("changed hash", "fraction", "excess depth", "oversized envelope"):
        bundle = deepcopy(original)
        row = bundle["language_profiles"][0]
        if name == "changed hash":
            row["content_sha256"] = "0" * 64
        else:
            value = 1.5 if name == "fraction" else "x" * 2097152
            if name == "excess depth":
                value = 0
                for _ in range(24):
                    value = [value]
            row["coverage"]["rows"][0]["language"]["name"] = value
            rehash(row)
        check(name, bundle, reject=True)

    # Independent byte count, using the actual canonical function and original
    # coverage representation, including non-ASCII and escape expansion.
    length_query = text("""
        WITH e AS MATERIALIZED (
            SELECT gmi.news_binding_canonical(jsonb_build_object(
                'request_sha256',CAST(:request AS text),
                'identity_sha256',CAST(:identity AS text),
                'coverage',CAST(:coverage AS jsonb)),0) AS bytes),
        n AS MATERIALIZED (
            SELECT gmi.news_binding_canonical(jsonb_build_object(
                'request_sha256',CAST(:request AS text),
                'identity_sha256',CAST(:identity AS text),
                'coverage',NULL),0) AS bytes)
        SELECT octet_length(e.bytes)-octet_length(n.bytes)+4,
            octet_length(gmi.news_binding_canonical(CAST(:coverage AS jsonb),0))
        FROM e,n
    """)
    for coverage in (
        {},
        {"x": '語😀"\\\n'},
        {"z": [False, None, -17]},
        original["language_profiles"][0]["coverage"],
    ):
        calculated, direct = connection.execute(
            length_query,
            dict(request="a" * 64, identity="b" * 64, coverage=encoded(coverage)),
        ).one()
        assert calculated == direct == len(encoded(coverage).encode())
    receipt = {
        "checks": passed,
        "independent_length_cases": 4,
        "preserved_hash_depth_integer_UTF8_and_131072_byte_boundary": True,
        "real_calls": 0,
        "production": False,
    }
    (output / "language-canonical-reuse.json").write_text(
        json.dumps(receipt, indent=2) + "\n", encoding="utf-8"
    )
    return receipt
