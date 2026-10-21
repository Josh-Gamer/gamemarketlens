"""Observe one synthetic HTTP submission without turning response loss into refusal."""

import time
from collections.abc import Callable
from typing import Any
from uuid import UUID

import httpx


def observe_submission(
    request_call: Callable[..., httpx.Response],
    path: str,
    *,
    owner: int,
    command: dict[str, Any],
    request: UUID,
) -> dict[str, Any]:
    began = time.monotonic()
    try:
        response = request_call(
            "POST", path, owner=owner, body=command, request=request
        )
    except httpx.TransportError as error:
        # A lost response is not evidence of rejection or non-dispatch.
        # Keep every observation; the caller's acceptance gate still fails.
        return dict(
            owner=owner,
            request_id=str(request),
            status=None,
            elapsed=time.monotonic() - began,
            data=None,
            server_state="unknown",
            transport_error=type(error).__name__,
        )
    return dict(
        owner=owner,
        request_id=str(request),
        status=response.status_code,
        elapsed=time.monotonic() - began,
        data=response.json()["data"],
        warnings=response.json()["warnings"],
        errors=response.json()["errors"],
    )


def observe_readable_result(
    request_call: Callable[..., httpx.Response],
    *,
    owner: int,
    request: UUID,
    expected_state: str,
    report_id: str | None,
    submitted_at: float,
) -> dict[str, Any]:
    """Measure owner-visible HTTP completion, including failed observations.

    Time ends after response bytes arrive and includes observation polling lag.
    A database closure or a failed GET alone never proves a readable report.
    """
    began = time.monotonic()
    observation: dict[str, Any] = dict(
        owner=owner,
        request_id=str(request),
        expected_state=expected_state,
        report_id=report_id,
        submitted_at=submitted_at,
        began=began,
        reads=[],
        terminal_verified=False,
        report_readable=False,
    )
    try:
        routes = [("status", "/api/v1/research-products/" + str(request))]
        if report_id is not None:
            routes.append(("report", "/api/v1/reports/" + report_id))
        for kind, route in routes:
            tick = time.monotonic()
            read: dict[str, Any] = dict(kind=kind, began=tick, status=None)
            observation["reads"].append(read)
            response = request_call("GET", route, owner=owner)
            ended = time.monotonic()
            read.update(ended=ended, elapsed=ended - tick, status=response.status_code)
            if response.status_code != 200:
                raise ValueError("HTTP result is not readable.")
            if response.headers.get("cache-control") != "no-store":
                raise ValueError("Private result caching changed.")
            payload = response.json()
            data = payload["data"]
            if payload["errors"] or payload["warnings"]:
                raise ValueError("Result envelope contains errors or warnings.")
            if kind == "status":
                if (
                    data["operation"] != "research_job_status"
                    or data["request_id"] != str(request)
                    or data["state"] != expected_state
                    or data["report_id"] != report_id
                    or data["closed_at"] is None
                ):
                    raise ValueError("Terminal result binding differs.")
                observation["terminal_verified"] = True
                observation["submission_to_terminal_seconds"] = ended - submitted_at
            elif (
                data["summary"]["report_id"] != report_id
                or not isinstance(data["markdown"], str)
                or not data["markdown"]
                or not isinstance(data["json_export"], dict)
                or not data["json_export"]
            ):
                raise ValueError("Saved result content is unavailable.")
            else:
                observation["report_readable"] = True
        if expected_state in {"completed", "partial"} and report_id is None:
            raise ValueError("Successful result lacks a saved report.")
        observation["ended"] = ended
        if observation["report_readable"]:
            observation["submission_to_readable_seconds"] = ended - submitted_at
    except (httpx.TransportError, ValueError, KeyError, TypeError) as error:
        # Retain only a safe error category, never credentials or response input.
        observation["observation_error"] = type(error).__name__
        observation["failed_at"] = time.monotonic()
    return observation
