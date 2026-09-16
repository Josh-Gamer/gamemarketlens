"""Explicit author-local entry; import/help never connects or discovers secrets."""

from __future__ import annotations

import argparse
import getpass
import json
import sys
import warnings
from collections.abc import Callable, Sequence
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import NoReturn, TextIO

from game_market_intel.account_export import (
    ExportError,
    ExportReceipt,
    ExportRequest,
    PublishedExportError,
    export_owner,
)
from game_market_intel.storage.postgresql.account_export import (
    PostgresqlAccountExportReader,
    remote_connection,
)


class SafeParser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        # argparse's default quotes the rejected argument, potentially private.
        raise ExportError("invalid_request")


def load_request(path: Path) -> ExportRequest:
    try:
        with path.open("rb") as stream:
            raw = stream.read(16_385)
        if len(raw) > 16_384:
            raise ExportError("invalid_request")

        def unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
            result = dict(pairs)
            if len(result) != len(pairs):
                raise ExportError("invalid_request")
            return result

        json.loads(raw, object_pairs_hook=unique_object)
        request = ExportRequest.model_validate_json(raw)
        request.validate_at(datetime.now(UTC))
        return request
    except Exception:
        raise ExportError("invalid_request") from None


def read_password() -> str:
    if not sys.stdin.isatty() or not sys.stderr.isatty():
        raise ExportError("invalid_request")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            password = getpass.getpass("Reader password (not recorded): ")
        if not password:
            raise ExportError("invalid_request")
        return password
    except (EOFError, OSError, getpass.GetPassWarning):
        raise ExportError("invalid_request") from None


def _emit(stream: TextIO, value: dict[str, object]) -> None:
    stream.write(json.dumps(value, sort_keys=True, default=str) + "\n")
    stream.flush()


def main(
    argv: Sequence[str] | None = None,
    *,
    password_input: Callable[[], str] = read_password,
) -> int:
    receipt: ExportReceipt | None = None
    try:
        parser = SafeParser(
            description=(
                "Author-assisted single-owner GMI export. Private JSON required; "
                "owner UUID is not authentication. Windows local NTFS output only. "
                "No production export is authorized merely by this tool's existence."
            )
        )
        parser.add_argument(
            "--request",
            required=True,
            type=Path,
            help="Explicit private request JSON; never contains a password/DSN.",
        )
        args = parser.parse_args(argv)
        request = load_request(args.request)
        password = password_input()
        reader = PostgresqlAccountExportReader(
            lambda: remote_connection(request.target, password),
        )
        receipt = export_owner(request, reader)
        _emit(sys.stdout, asdict(receipt))
        return 0
    except BaseException as error:
        if isinstance(error, PublishedExportError):
            receipt = error.receipt
        if isinstance(error, SystemExit) and receipt is None:
            return int(error.code) if isinstance(error.code, int) else 2
        if receipt is not None:
            failure: dict[str, object] = {
                "outcome": "published_receipt_incomplete",
                "export_id": str(receipt.export_id),
                "cleanup_pending": receipt.cleanup_pending,
                "record_count": receipt.record_count,
                "zip_bytes": receipt.zip_bytes,
                "zip_sha256": receipt.zip_sha256,
            }
        else:
            category = (
                error.category
                if isinstance(error, ExportError)
                else (
                    "interrupted"
                    if isinstance(error, KeyboardInterrupt)
                    else "unavailable"
                )
            )
            failure = {
                "outcome": "failed",
                "category": category,
                "cleanup_pending": isinstance(error, ExportError)
                and error.cleanup_pending,
            }
        try:
            _emit(sys.stderr, failure)
        except BaseException:
            # No retry/export/replacement. Exit status 3 distinguishes a published
            # file even when both receipt streams are unavailable.
            pass
        return 3 if receipt is not None else 2


if __name__ == "__main__":
    raise SystemExit(main())
