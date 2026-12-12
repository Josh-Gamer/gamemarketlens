"""Independent raw-catalog to compact-row digest parity on installed PostgreSQL."""

import json
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Connection, Engine

from game_market_intel.storage.postgresql.commercial_product_catalog import (
    admit_commercial_catalog,
)


def verify(
    connection: Connection, full: dict[str, Any], compact: dict[str, Any]
) -> None:
    raw = full["catalog"]
    arrays = {name for name, value in raw.items() if type(value) is list}
    assert arrays == {
        "tables",
        "columns",
        "constraints",
        "indexes",
        "policies",
        "functions",
    }
    expected = connection.scalar(
        text(
            "WITH pieces AS (SELECT key,CASE WHEN jsonb_typeof(value)='array' "
            "THEN (SELECT jsonb_agg(encode(sha256(convert_to(item::text,'UTF8')), "
            "'hex') ORDER BY ordinal) FROM jsonb_array_elements(value) "
            "WITH ORDINALITY AS entries(item,ordinal)) ELSE value END AS value "
            "FROM jsonb_each(CAST(:raw AS jsonb))), combined AS "
            "(SELECT jsonb_object_agg(key,value) AS value FROM pieces) "
            "SELECT encode(sha256(convert_to(value::text,'UTF8')),'hex') FROM combined"
        ),
        {"raw": json.dumps(raw)},
    )
    assert compact["catalog"]["sha256"] == expected
    assert compact["catalog"]["counts"] == {name: len(raw[name]) for name in arrays}
    assert {k: v for k, v in full.items() if k != "catalog"} == {
        k: v for k, v in compact.items() if k != "catalog"
    }


def reject_body_change(admin: Engine) -> None:
    with admin.connect() as connection:
        transaction = connection.begin()
        definition = connection.scalar(
            text(
                "SELECT pg_get_functiondef("
                "'gmi.news_binding_canonical(jsonb,integer)'::regprocedure)"
            )
        )
        assert definition.count("BEGIN\n") == 1
        altered = definition.replace(
            "BEGIN\n", "BEGIN\n    -- altered body must invalidate admission\n"
        )
        connection.exec_driver_sql(altered)
        try:
            admit_commercial_catalog(connection)
        except ValueError:
            pass
        else:
            raise AssertionError("Changed function body admitted.")
        transaction.rollback()
        admit_commercial_catalog(connection)
