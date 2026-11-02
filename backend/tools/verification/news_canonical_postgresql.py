"""Offline exact parity and timing for the scalar canonical successor."""

import json
import time
from hashlib import sha256
from statistics import median

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.storage.postgresql.news_binding_values import CANONICAL
from game_market_intel.storage.postgresql.news_canonical_concurrency import canonical


def verify(engine, output):
    samples = [
        None,
        True,
        False,
        0,
        -1,
        10**30,
        "",
        'line\n"quote"\\slash\t',
        {"短": "繁體 / 简体 / English", "Z": [1, None, False], "a": {}},
        ["é", "é", "😀", "\u0001", "/", []],
    ]
    for index in range(64):
        samples.append(
            {"z": [index, -index, bool(index % 2)], "a": {"x": str(index), "b": None}}
        )
    nested = 1
    for _ in range(24):
        nested = [nested]
    samples.append(nested)
    large = {
        "rows": [
            {
                "name": "語" * 70 + str(i),
                "native": "語" * 70,
                "supported": True,
                "kind": 1,
                "id": i,
            }
            for i in range(192)
        ]
    }
    samples.append(large)
    invalid = [
        ("1.0", 0),
        ("1e-1", 0),
        ("[1.0]", 0),
        ('{"a":1.5}', 0),
        (json.dumps([nested]), 0),
        ("null", -1),
        ("null", 25),
        ("null", None),
        (None, 0),
        (json.dumps("a" * 2097152), 0),
        (json.dumps(["a" * 2097152]), 0),
    ]
    query = text("SELECT gmi.news_binding_canonical(CAST(:value AS jsonb),:depth)")
    results = []
    with engine.begin() as connection:
        connection.exec_driver_sql("CREATE SCHEMA gmi")
        connection.exec_driver_sql("SET LOCAL statement_timeout='5s'")
        for label, body in (("before", CANONICAL), ("after", canonical(CANONICAL))):
            connection.exec_driver_sql(
                body.replace("CREATE FUNCTION", "CREATE OR REPLACE FUNCTION", 1)
            )
            digests = []
            for sample in samples:
                wire = json.dumps(
                    sample, ensure_ascii=False, separators=(",", ":"), sort_keys=True
                )
                value = bytes(connection.scalar(query, dict(value=wire, depth=0)))
                assert value == wire.encode(), label
                digests.append(sha256(value).hexdigest())
            rejected = []
            for wire, depth in invalid:
                with connection.begin_nested() as point:
                    try:
                        connection.scalar(query, dict(value=wire, depth=depth))
                    except DBAPIError as error:
                        rejected.append(error.orig.sqlstate)
                        point.rollback()
                    else:
                        raise AssertionError(
                            (label, "invalid canonical input accepted")
                        )
            wire = json.dumps(large, ensure_ascii=False)
            elapsed = []
            for _ in range(5):
                start = time.perf_counter()
                connection.scalar(query, dict(value=wire, depth=0))
                elapsed.append(time.perf_counter() - start)
            results.append(
                dict(
                    version=label,
                    accepted_sha256=digests,
                    rejections=rejected,
                    seconds=elapsed,
                    median_seconds=median(elapsed),
                )
            )
        assert results[0]["accepted_sha256"] == results[1]["accepted_sha256"]
        assert results[0]["rejections"] == results[1]["rejections"]
        connection.exec_driver_sql(
            CANONICAL.replace("CREATE FUNCTION", "CREATE OR REPLACE FUNCTION", 1)
        )
    receipt = dict(
        results=results,
        samples=len(samples),
        rejected=len(invalid),
        real_calls=0,
        production=False,
        restored_predecessor=True,
    )
    (output / "canonical-parity.json").write_text(
        json.dumps(receipt, indent=2) + "\n", encoding="utf-8"
    )
    print(
        json.dumps({key: value for key, value in receipt.items() if key != "results"}),
        flush=True,
    )
    print(
        json.dumps(
            [
                dict(version=r["version"], median_seconds=r["median_seconds"])
                for r in results
            ]
        ),
        flush=True,
    )
