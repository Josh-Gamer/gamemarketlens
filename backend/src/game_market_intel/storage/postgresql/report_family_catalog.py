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
    "r4oc0019": "8801956c0c962895e27362115b2cfd64c71b9ce946862a2b495367452e24e3e5",
    "r4jg0020": "113b91f87878f1edc7ce505b8d952543d164525cb5a723db1e8e8c5fa413f11d",
    "r5su0021": "113b91f87878f1edc7ce505b8d952543d164525cb5a723db1e8e8c5fa413f11d",
    "r5ir0022": "113b91f87878f1edc7ce505b8d952543d164525cb5a723db1e8e8c5fa413f11d",
    "r5pc0023": "113b91f87878f1edc7ce505b8d952543d164525cb5a723db1e8e8c5fa413f11d",
    "r5pt0024": "113b91f87878f1edc7ce505b8d952543d164525cb5a723db1e8e8c5fa413f11d",
    "r5ae0025": "113b91f87878f1edc7ce505b8d952543d164525cb5a723db1e8e8c5fa413f11d",
    "r5ri0026": "113b91f87878f1edc7ce505b8d952543d164525cb5a723db1e8e8c5fa413f11d",
    "r5na0027": "113b91f87878f1edc7ce505b8d952543d164525cb5a723db1e8e8c5fa413f11d",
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


def report_family_catalog_digest(connection: Connection) -> str:
    rows = [list(row) for row in connection.execute(text(REPORT_CHECK_SQL))]
    return hashlib.sha256(
        json.dumps(rows, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    ).hexdigest()


def admit_report_family_catalog(connection: Connection, revision: str) -> None:
    digest = report_family_catalog_digest(connection)
    if (
        revision not in REPORT_CHECK_PROFILES
        or digest != REPORT_CHECK_PROFILES[revision]
    ):
        raise ValueError("Report family catalog is incompatible.")
