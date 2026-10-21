"""Safe HTTP observations of interactive selection during synthetic research.

Record every response or transport failure; never persist selections, cookies,
source contents or error messages. A timeout is unknown, not a source refusal.
"""

import time
from collections.abc import Callable
from typing import Any

import httpx


def observe_interaction(
    request_call: Callable[..., httpx.Response],
    path: str,
    *,
    owner: int,
    kind: str,
    command: dict[str, Any],
    scheduled: float,
) -> dict[str, Any]:
    if kind not in {"search", "prepare"}:
        raise ValueError("Unsupported interaction observation.")
    began = time.monotonic()
    row: dict[str, Any] = dict(
        owner=owner,
        kind=kind,
        scheduled=scheduled,
        began=began,
        arrival_lag=began - scheduled,
        status=None,
        outcome="unknown",
    )
    try:
        response = request_call("POST", path, owner=owner, body=command)
        row["status"] = response.status_code
        row["private_no_store"] = response.headers.get("cache-control") == "no-store"
        envelope = response.json()
        if not isinstance(envelope, dict):
            raise ValueError("Invalid response envelope.")
        errors = envelope["errors"]
        warnings = envelope["warnings"]
        if not isinstance(errors, list) or not isinstance(warnings, list):
            raise ValueError("Missing structured errors or warnings.")
        codes = []
        for error in errors:
            code = error["code"]
            if not isinstance(code, str) or not 0 < len(code) <= 80:
                raise ValueError("Invalid response code.")
            if not all(c.isascii() and (c.isalnum() or c == "_") for c in code):
                raise ValueError("Unrecognized response code shape.")
            codes.append(code)
        row.update(error_codes=codes, warning_count=len(warnings))
        data = envelope["data"]
        if response.status_code == 200:
            if errors or not isinstance(data, dict):
                raise ValueError("Successful response has no valid result.")
            if kind == "search":
                if data.get("operation") != "trial_game_search":
                    raise ValueError("Search response has wrong operation.")
                if not isinstance(data.get("matches"), dict):
                    raise ValueError("Search result is absent.")
            elif not isinstance(data.get("selection"), dict):
                raise ValueError("Prepared selection is absent.")
            row["outcome"] = "available"
        else:
            if not errors:
                raise ValueError("Refusal has no explicit response code.")
            row["outcome"] = "refused"
    except httpx.TransportError as error:
        row["transport_error"] = type(error).__name__
    except (KeyError, TypeError, ValueError) as error:
        row["observation_error"] = type(error).__name__
    finally:
        row["ended"] = time.monotonic()
        row["elapsed"] = row["ended"] - began
    return row
