"""Narrow receipt reconciliation callable; no DSN, environment or HTTP endpoint.

A separately authorized operator supplies an already admitted receiver connection
factory and the exact delivery UUID/body SHA-256. No list, subject lookup, mutation
or resend is exposed. A missing receipt does not prove that Auth0 did not reset.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

import psycopg


@dataclass(frozen=True, slots=True)
class PasswordReceiptInspection:
    found: bool
    outcome: str | None = None
    decision_at: str | None = None


def inspect_receipt(
    connect: Callable[[], psycopg.Connection[Any]],
    delivery: UUID,
    body_sha256: bytes,
) -> PasswordReceiptInspection:
    if type(delivery) is not UUID or delivery.version != 4:
        raise ValueError("Receipt reference invalid.")
    if type(body_sha256) is not bytes or len(body_sha256) != 32:
        raise ValueError("Receipt reference invalid.")
    try:
        with connect() as connection:
            connection.execute("BEGIN READ ONLY")
            connection.execute("SET LOCAL statement_timeout='5s'")
            connection.execute("SET LOCAL lock_timeout='2s'")
            cursor = connection.execute(
                "SELECT gmi.inspect_password_change(%s,%s)",
                (delivery, body_sha256),
            )
            row = cursor.fetchone()
            connection.rollback()
            if row is None or len(row) != 1:
                raise ValueError
            value = row[0]
            if value is None:
                return PasswordReceiptInspection(False)
            if type(value) is not dict or set(value) != {"outcome", "decision_at"}:
                raise ValueError
            if (
                value["outcome"]
                not in {
                    "applied",
                    "stale",
                    "unorderable",
                    "unknown_identity",
                    "account_unavailable",
                }
                or type(value["decision_at"]) is not str
            ):
                raise ValueError
            stamp = datetime.fromisoformat(value["decision_at"])
            if stamp.tzinfo is None:
                raise ValueError
            return PasswordReceiptInspection(
                True,
                value["outcome"],
                value["decision_at"],
            )
    except Exception:
        raise RuntimeError("Receipt inspection unavailable.") from None
