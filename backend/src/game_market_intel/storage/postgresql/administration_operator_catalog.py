"""Exact SC26 metadata adapter for the existing psycopg operator connection."""

from game_market_intel.storage.postgresql import administration_catalog as catalog
from game_market_intel.storage.postgresql.account_export import Connection
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)


def admit_operator_administration_catalog(connection: Connection) -> None:
    relations = [
        list(row.values())
        for row in connection.execute(catalog.RELATIONS_SQL).fetchall()
    ]
    functions = [
        row["proname"]
        for row in connection.execute(catalog.FUNCTION_NAMES_SQL).fetchall()
    ]
    statement = catalog.CATALOG_SQL.replace(":tables", "%(tables)s").replace(
        ":functions", "%(functions)s"
    )
    row = connection.execute(
        statement,
        {
            "tables": [name for name, kind in relations if kind != "i"],
            "functions": functions,
        },
    ).fetchone()
    extra = connection.execute(catalog.EXTRA_TYPES_SQL).fetchone()
    if row is None or extra is None:
        raise ValueError("Administration operator catalog is unavailable.")
    snapshot = {
        "relations": relations,
        "schema": [
            list(row.values())
            for row in connection.execute(catalog.SCHEMA_SQL).fetchall()
        ],
        "extra_types": next(iter(extra.values())),
        "catalog": next(iter(row.values())),
        "triggers": [
            list(row.values())
            for row in connection.execute(catalog.TRIGGERS_SQL).fetchall()
        ],
    }
    if catalog_fingerprint(snapshot) != catalog.ADMINISTRATION_SHA256:
        raise ValueError("Administration operator catalog is incompatible.")
