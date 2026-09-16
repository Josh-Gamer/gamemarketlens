"""Phase 6G — R4 author-local single-account disable / read-only inspect CLI."""

from __future__ import annotations

import argparse
import getpass
import json
import sys
import warnings
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Literal, NoReturn, TextIO

from game_market_intel.account_disablement import (
    DisablementError,
    DisablementRequest,
    DisablementResult,
    InspectionResult,
    utc_now,
)
from game_market_intel.storage.postgresql.account_disablement import (
    CommittedDisablementError,
    PostgresqlAccountDisablement,
    connect_operator,
)


class SafeParser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        raise DisablementError("invalid_request")


def load_request(path: Path) -> DisablementRequest:
    try:
        with path.open("rb") as stream:
            raw = stream.read(16_385)
        if len(raw) > 16_384:
            raise DisablementError("invalid_request")

        def unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
            value = dict(pairs)
            if len(value) != len(pairs):
                raise DisablementError("invalid_request")
            return value

        json.loads(raw, object_pairs_hook=unique)
        request = DisablementRequest.model_validate_json(raw)
        request.validate_at(utc_now())
        return request
    except Exception:
        raise DisablementError("invalid_request") from None


def read_password() -> str:
    if not sys.stdin.isatty() or not sys.stderr.isatty():
        raise DisablementError("invalid_request")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            password = getpass.getpass("Operator password (not recorded): ")
        if not password:
            raise DisablementError("invalid_request")
        return password
    except (EOFError, OSError, getpass.GetPassWarning):
        raise DisablementError("invalid_request") from None


def _emit(stream: TextIO, value: dict[str, object]) -> None:
    stream.write(json.dumps(value, sort_keys=True) + "\n")
    stream.flush()


def main(
    argv: Sequence[str] | None = None,
    *,
    password_input: Callable[[], str] = read_password,
) -> int:
    result: DisablementResult | InspectionResult | None = None
    operation_id: str | None = None
    try:
        parser = SafeParser(
            description=(
                "Author-local single-user access disablement with data preservation. "
                "A target UUID is not operator authentication. Real operations need "
                "separate exact authorization. Inspect never repeats the mutation."
            )
        )
        parser.add_argument("mode", choices=("disable", "inspect"))
        parser.add_argument(
            "--request",
            type=Path,
            required=True,
            help="Private strict JSON, never a password or DSN.",
        )
        args = parser.parse_args(argv)
        mode: Literal["disable", "inspect"] = args.mode
        request = load_request(args.request)
        operation_id = str(request.operation_id)
        password = password_input()
        service = PostgresqlAccountDisablement(
            lambda: connect_operator(request, password)
        )
        result = service.run(request, mode)
        payload = result.model_dump(mode="json")
        payload["transaction"] = (
            "commit_confirmed" if mode == "disable" else "read_only"
        )
        _emit(sys.stdout, payload)
        return 0
    except BaseException as error:
        if isinstance(error, SystemExit):
            return int(error.code) if isinstance(error.code, int) else 2
        if isinstance(error, CommittedDisablementError):
            result = error.result
        confirmed = isinstance(result, DisablementResult)
        outcome = (
            "committed_receipt_incomplete"
            if confirmed
            else error.outcome
            if isinstance(error, DisablementError)
            else "unavailable"
        )
        failure: dict[str, object] = {"outcome": outcome}
        if operation_id is not None:
            failure["operation_id"] = operation_id
        if confirmed:
            failure["transaction"] = "commit_confirmed"
        try:
            _emit(sys.stderr, failure)
        except BaseException:
            pass
        return 3 if confirmed else 4 if outcome == "commit_uncertain" else 2


if __name__ == "__main__":
    raise SystemExit(main())
