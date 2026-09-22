"""Exact observable CHECK profiles without version-table grants."""

from __future__ import annotations

import hashlib
import json

from sqlalchemy import text
from sqlalchemy.engine import Connection

OLD_CHECKS_SHA256 = "9130ac0662990e653641c426c4f5f3ee0d54af59846608f241bc4b004b094fa3"
ITAD_CHECKS_SHA256 = "e1be4d2bc09df1a48c8edf7b62cdf0ec23f7878fab1652424162835681a8659e"
REPORT_CHECK_PROFILES = {
    "g17aj0013": OLD_CHECKS_SHA256,
    "g18m0014": OLD_CHECKS_SHA256,
    "r4ad0015": OLD_CHECKS_SHA256,
    "r4it0016": ITAD_CHECKS_SHA256,
    "r5ps0017": ITAD_CHECKS_SHA256,
    "r1lm0018": ITAD_CHECKS_SHA256,
}
REPORT_CHECK_SQL = """
SELECT conname,pg_catalog.pg_get_constraintdef(c.oid),convalidated
FROM pg_catalog.pg_constraint c
JOIN pg_catalog.pg_class t ON t.oid=c.conrelid
JOIN pg_catalog.pg_namespace n ON n.oid=t.relnamespace
WHERE n.nspname='gmi' AND t.relname='automatic_reports' AND c.contype='c'
  AND conname IN ('ck_automatic_reports_operation_family',
                  'ck_automatic_reports_public_contract')
ORDER BY conname LIMIT 3
"""


def admit_report_family_catalog(connection: Connection, revision: str) -> None:
    rows = [list(row) for row in connection.execute(text(REPORT_CHECK_SQL))]
    digest = hashlib.sha256(
        json.dumps(rows, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    ).hexdigest()
    if (
        revision not in REPORT_CHECK_PROFILES
        or digest != REPORT_CHECK_PROFILES[revision]
    ):
        raise ValueError("Report family catalog is incompatible.")
