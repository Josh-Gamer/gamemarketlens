"""Explicit operator CLI for one expired private-image cache; never scheduled."""

from __future__ import annotations

import argparse
import getpass
import json
import os
import re
import sys
import warnings
from datetime import UTC, datetime
from pathlib import Path
from typing import NoReturn, TextIO

import certifi
from sqlalchemy import URL, create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.pool import NullPool

from game_market_intel.publication.visual_configuration import (
    VISUAL_KEY,
    load_visual_configuration,
)
from tools.saved_visual_cleanup_protocol import CleanupOrder, SavedVisualCleanup


class SafeParser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        raise ValueError("Invalid cleanup arguments.")


def utc(value: str) -> datetime:
    result = datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
    if result.strftime("%Y-%m-%dT%H:%M:%SZ") != value:
        raise ValueError("Invalid UTC time.")
    return result


def password(label: str) -> str:
    if not sys.stdin.isatty() or not sys.stderr.isatty():
        raise ValueError("A private terminal is required.")
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        value = getpass.getpass(label + " password (memory only): ")
    if not value:
        raise ValueError("Missing input.")
    return value


def engine(
    host: str, database: str, user: str, secret: str, connect_timeout: int = 15
) -> Engine:
    # No DSN/environment discovery, parameter echo, pooling, health probe or retry.
    if connect_timeout not in (15, 20, 25, 30):
        raise ValueError("Invalid connection timeout.")
    return create_engine(
        URL.create(
            "postgresql+psycopg",
            host=host,
            port=5432,
            database=database,
            username=user,
            password=secret,
        ),
        connect_args={
            "connect_timeout": connect_timeout,
            "sslmode": "verify-full",
            "sslrootcert": certifi.where(),
            "channel_binding": "require",
            "application_name": "gml-exact-visual-cleanup",
            "options": "-c statement_timeout=5000 -c lock_timeout=250 "
            "-c idle_in_transaction_session_timeout=10000",
        },
        poolclass=NullPool,
        hide_parameters=True,
        echo=False,
    )


def append_receipt(stream: TextIO, value: dict[str, object]) -> None:
    stream.write(json.dumps(value, sort_keys=True) + "\n")
    stream.flush()
    os.fsync(stream.fileno())


def main() -> int:
    engines: list[Engine] = []
    result: dict[str, object] = {
        "outcome": "input_unavailable",
        "verified_cleared": False,
        "transaction": "not_attempted",
    }
    try:
        parser = SafeParser(description=__doc__)
        parser.add_argument("mode", choices=("close", "readback"))
        parser.add_argument("--selector", type=Path, required=True)
        parser.add_argument("--window-start", type=utc, required=True)
        parser.add_argument("--window-end", type=utc, required=True)
        parser.add_argument("--host", required=True)
        parser.add_argument("--database", required=True)
        parser.add_argument("--migration-user", required=True)
        parser.add_argument("--operator-user", required=True)
        parser.add_argument(
            "--connect-timeout", type=int, choices=(15, 20, 25, 30), default=15
        )
        parser.add_argument("--receipt", type=Path, required=True)
        args = parser.parse_args()
        for value, pattern in (
            (args.host, r"[A-Za-z0-9](?:[A-Za-z0-9.-]{0,251}[A-Za-z0-9])?"),
            (args.database, r"[A-Za-z0-9_-]{1,63}"),
            (args.migration_user, r"[A-Za-z0-9_-]{1,63}"),
            (args.operator_user, r"[A-Za-z0-9_-]{1,63}"),
        ):
            if not re.fullmatch(pattern, value):
                raise ValueError("Invalid target.")
        if not args.selector.is_absolute() or not args.receipt.is_absolute():
            raise ValueError("Absolute private paths are required.")
        with args.selector.open("rb") as source:
            raw = source.read(2049)
        if len(raw) > 2048:
            raise ValueError("Selector too large.")
        config = load_visual_configuration({VISUAL_KEY: raw.decode("utf-8")})
        if config is None:
            raise ValueError("Explicit durable selector required.")
        order = CleanupOrder(config, args.window_start, args.window_end)
        order.validate()
        now = datetime.now(UTC)
        if (
            not order.permits(now)
            or (order.ends_at - now).total_seconds() < args.connect_timeout
        ):
            result["outcome"] = "outside_window"
            return 2
        # Reserve a new private receipt before any credential input or SQL.
        with args.receipt.open("x", encoding="utf-8", newline="\n") as output:
            append_receipt(
                output,
                {
                    "receipt_version": "saved-visual-cleanup-v1",
                    "admission_id": str(config.admission_id),
                    "outcome": "started_no_final_receipt",
                    "verified_cleared": False,
                },
            )
            migration = engine(
                args.host,
                args.database,
                args.migration_user,
                password("Migration"),
                args.connect_timeout,
            )
            engines.append(migration)
            operator = engine(
                args.host,
                args.database,
                args.operator_user,
                password("Operator") if args.mode == "close" else "",
                args.connect_timeout,
            )
            engines.append(operator)
            result = SavedVisualCleanup(migration, operator, args.connect_timeout).run(
                order, args.mode
            )
            append_receipt(output, result)
        return 0 if result["verified_cleared"] is True else 2
    except SystemExit as error:
        return int(error.code) if isinstance(error.code, int) else 2
    except BaseException:
        # Preserve the last known SQL state if the receipt write fails.
        result["outcome"] = (
            "receipt_write_unknown"
            if result.get("verified_cleared") is True
            else "unavailable"
        )
        return 3
    finally:
        for item in engines:
            item.dispose()
        # Only the minimized receipt, never raw exception/target/input, is printed.
        print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    raise SystemExit(main())
