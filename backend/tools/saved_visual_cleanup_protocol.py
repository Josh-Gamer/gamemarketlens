"""One exact expired visual admission; independent readback, no automatic replay."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from typing import Literal

from sqlalchemy import text
from sqlalchemy.engine import Engine

from game_market_intel.publication.visual_configuration import (
    VISUAL_KEY,
    SavedReportVisualConfiguration,
    load_visual_configuration,
)
from game_market_intel.storage.postgresql.password_recovery_catalog import (
    admit_password_catalog,
)
from game_market_intel.storage.postgresql.visual_catalog import (
    DURABLE_VISUAL_CATALOG_SHA256,
    admit_visual_catalog,
)


@dataclass(frozen=True, repr=False)
class CleanupOrder:
    config: SavedReportVisualConfiguration
    starts_at: datetime
    ends_at: datetime

    def validate(self) -> datetime:
        cutoff = self.config.release_ends_at
        parsed = load_visual_configuration(
            {VISUAL_KEY: json.dumps(self.config.document())}
        )
        if (
            parsed != self.config
            or not self.config.durable
            or self.starts_at.tzinfo != UTC
            or self.ends_at.tzinfo != UTC
            or not 0 < (self.ends_at - self.starts_at).total_seconds() <= 3600
            or cutoff is None
            or self.starts_at < cutoff
        ):
            raise ValueError("Invalid cleanup order.")
        return cutoff

    def permits(self, now: datetime) -> bool:
        return self.starts_at <= now < self.ends_at


@dataclass(frozen=True)
class CacheState:
    observed_at: datetime
    database: str
    backend_pid: int
    exact: bool
    closed: bool
    web_null: bool
    pdf_null: bool
    web_bytes: int
    pdf_bytes: int
    claims_sha256: str

    @property
    def cleared(self) -> bool:
        return self.exact and self.closed and self.web_null and self.pdf_null

    def receipt(self) -> dict[str, object]:
        result = asdict(self)
        # Keep database identity and backend PID private to the comparison.
        del result["database"], result["backend_pid"]
        result["observed_at"] = self.observed_at.isoformat()
        return result


READ_STATE = """
SELECT clock_timestamp() AS observed_at, current_database() AS database,
 pg_backend_pid() AS backend_pid,
 (configuration=CAST(:document AS jsonb)
  AND owner_user_id=:owner AND report_id=:report
  AND starts_at=:starts AND ends_at=:ends AND display_ends_at=:cutoff) AS exact,
 closed, web_cache IS NULL AS web_null, pdf_cache IS NULL AS pdf_null,
 COALESCE(octet_length(web_cache),0) AS web_bytes,
 COALESCE(octet_length(pdf_cache),0) AS pdf_bytes,
 encode(sha256(convert_to(claims::text,'UTF8')),'hex') AS claims_sha256
FROM gmi.saved_report_visual_admissions WHERE admission_id=:id
"""


class SavedVisualCleanup:
    """Engines must be explicit same-target, TLS-verified, unpooled connections."""

    def __init__(
        self, migration: Engine, operator: Engine, connect_timeout: int = 15
    ) -> None:
        if connect_timeout not in (15, 20, 25, 30):
            raise ValueError("Invalid connection timeout.")
        self.migration = migration
        self.operator = operator
        self.connect_timeout = connect_timeout
        self.attempted = False

    def connection_fits(self, order: CleanupOrder) -> bool:
        return (
            order.ends_at - datetime.now(UTC)
        ).total_seconds() >= self.connect_timeout

    def read(self, order: CleanupOrder) -> CacheState:
        if not self.connection_fits(order):
            raise ValueError("Insufficient connection window.")
        c = order.config
        with self.migration.connect() as connection:
            connection.execute(text("SET TRANSACTION READ ONLY"))
            connection.execute(text("SET LOCAL statement_timeout = '5s'"))
            connection.execute(text("SET LOCAL lock_timeout = '250ms'"))
            connection.execute(text("SET LOCAL ROLE gmi_schema_owner"))
            admit_password_catalog(connection, revision="gml-security-v1")
            admit_visual_catalog(connection, durable=True)
            connection.execute(text("SET LOCAL ROLE gmi_auth_function_owner"))
            row = (
                connection.execute(
                    text(READ_STATE),
                    {
                        "id": c.admission_id,
                        "owner": c.owner_user_id,
                        "report": c.report_id,
                        "document": json.dumps(c.document()),
                        "starts": c.starts_at,
                        "ends": c.ends_at,
                        "cutoff": c.release_ends_at,
                    },
                )
                .mappings()
                .one()
            )
            return CacheState(**dict(row))

    def close(self, order: CleanupOrder, database: str) -> bool:
        if not self.connection_fits(order):
            return False
        with self.operator.begin() as connection:
            connection.execute(text("SET LOCAL statement_timeout = '1s'"))
            connection.execute(text("SET LOCAL lock_timeout = '250ms'"))
            # Recheck DB time at dispatch, after connectivity and all preflight.
            value = connection.scalar(
                text(
                    "SELECT CASE WHEN current_database()=:database "
                    "AND clock_timestamp()>=:cutoff "
                    "AND clock_timestamp()>=:starts AND clock_timestamp()<:ends "
                    "THEN gmi.configure_saved_report_visual("
                    "'close',CAST(:document AS jsonb)) ELSE false END"
                ),
                {
                    "database": database,
                    "cutoff": order.config.release_ends_at,
                    "starts": order.starts_at,
                    "ends": order.ends_at,
                    "document": json.dumps(
                        {"admission_id": str(order.config.admission_id)}
                    ),
                },
            )
        return value is True

    def run(
        self, order: CleanupOrder, mode: Literal["close", "readback"]
    ) -> dict[str, object]:
        result: dict[str, object] = {
            "receipt_version": "saved-visual-cleanup-v1",
            "outcome": "unavailable",
            "transaction": "not_attempted",
            "mutation_attempts": 0,
            "verified_cleared": False,
        }
        try:
            cutoff = order.validate()
            if mode not in ("close", "readback"):
                raise ValueError("Invalid cleanup mode.")
            c = order.config
            result.update(
                admission_id=str(c.admission_id),
                report_id=c.report_id,
                canonical_sha256=c.canonical_sha256,
                cutoff=cutoff.isoformat(),
                window_starts_at=order.starts_at.isoformat(),
                window_ends_at=order.ends_at.isoformat(),
                visual_catalog_sha256=DURABLE_VISUAL_CATALOG_SHA256,
            )
            # Reject early locally before any connection; DB time is authoritative too.
            if not order.permits(datetime.now(UTC)) or not self.connection_fits(order):
                result["outcome"] = "outside_window"
                return result
            before = self.read(order)
            result["before"] = before.receipt()
            if not before.exact or not order.permits(before.observed_at):
                result["outcome"] = "target_or_window_mismatch"
                return result
            if mode == "close" and not before.cleared:
                if self.attempted:
                    result["outcome"] = "attempt_already_used"
                    return result
                self.attempted = True
                result["mutation_attempts"] = 1
                result["transaction"] = "outcome_unknown"
                try:
                    closed = self.close(order, before.database)
                    result["transaction"] = (
                        "commit_confirmed" if closed else "guard_denied"
                    )
                except BaseException:
                    # Interruptions can also lose a commit response. Never replay.
                    pass
            after = self.read(order)
            result["after"] = after.receipt()
            unchanged = before.claims_sha256 == after.claims_sha256
            verified = (
                after.cleared
                and after.database == before.database
                and after.backend_pid != before.backend_pid
                and after.observed_at >= before.observed_at
                and order.permits(after.observed_at)
                and unchanged
            )
            result.update(
                claims_unchanged=unchanged,
                verified_cleared=verified,
                outcome="cleared_readback" if verified else "not_verified",
            )
        except BaseException:
            # Keep interruption/readback failures secret-safe and outcome-accurate.
            result["outcome"] = (
                "readback_unknown"
                if result["mutation_attempts"] == 1
                else "unavailable"
            )
        return result
