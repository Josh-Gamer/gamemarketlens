"""Frozen successor of SC9; no new permissions or learned production hashes."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.report_translation_catalog import (
    translation_catalog_snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

JOINT_RECOVERY_SECURITY_CONTRACT = "gml-security-v10-joint-recovery"
# Replaced only after independent review of the restricted task-PG projection.
JOINT_RECOVERY_CATALOG_SHA256 = (
    "d18dc573903ffbfefbecd08d7c61edc3a6fe45c0a4e7035b08285e3dfc6f9066"
)


def admit_joint_recovery_catalog(connection: Connection) -> None:
    if (
        catalog_fingerprint(translation_catalog_snapshot(connection))
        != JOINT_RECOVERY_CATALOG_SHA256
    ):
        raise ValueError("Joint recovery security catalog is incompatible.")
