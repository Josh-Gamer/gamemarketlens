"""Rollback-only schema drift probes on the exclusive synthetic joint database."""

from __future__ import annotations

from typing import Any

import pytest
from sqlalchemy import text

from game_market_intel.storage.postgresql.password_recovery_catalog import (
    admit_password_catalog,
)


def verify(admin: Any, gates: list[str]) -> None:
    probes = (
        "ALTER TABLE gmi.joint_source_permits DISABLE ROW LEVEL SECURITY",
        "GRANT SELECT ON gmi.joint_source_grants TO PUBLIC",
        "ALTER FUNCTION gmi.read_joint_sources(uuid,uuid,text) "
        "SET search_path=pg_catalog,public",
        "ALTER TABLE gmi.joint_runs ADD COLUMN synthetic_overflow integer",
    )
    for statement in probes:
        with admin.connect() as connection:
            admit_password_catalog(connection, revision="r4jg0020")
            transaction = connection.begin_nested()
            try:
                connection.execute(text(statement))
                with pytest.raises(ValueError, match="catalog is incompatible"):
                    admit_password_catalog(connection, revision="r4jg0020")
            finally:
                transaction.rollback()
            admit_password_catalog(connection, revision="r4jg0020")
    gates.append("joint_RLS_ACL_search_path_and_column_drift_refused_rollback_restored")
    print(gates[-1] + ": PASS", flush=True)
