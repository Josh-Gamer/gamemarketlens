"""Read-only, fail-closed accounting cross-check for synthetic queue batches.

This tool does not dispatch, publish, repair counters or reconstruct lost data.
Only explicit terminal report requests in a task-owned database are supported.
Saved-content integrity and the verified receipt are checked independently of
job labels; this does not repeat semantic validation of every report section.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import Any
from uuid import UUID

from sqlalchemy import Engine, text

from game_market_intel.daily_product_usage import DailyUsage, ProductAttempt

_SCOPE = """
SELECT owner_user_id,day FROM gmi.daily_product_attempts
WHERE attempt_id=ANY(:requests)
"""


def capture(engine: Engine, request_ids: Sequence[UUID], suffix: str) -> dict[str, Any]:
    """One repeatable, read-only snapshot; no service or mutation functions."""
    if not re.fullmatch(r"[a-f0-9]{12}", suffix):
        raise ValueError("Invalid offline batch identity.")
    requests = [UUID(str(value)) for value in request_ids]
    if not 1 <= len(requests) <= 100 or len(set(requests)) != len(requests):
        raise ValueError("An explicit unique request scope is required.")
    params = dict(requests=requests)
    with engine.connect().execution_options(isolation_level="REPEATABLE READ") as c:
        with c.begin():
            c.execute(text("SET TRANSACTION READ ONLY"))
            c.execute(text("SET LOCAL statement_timeout='10s'"))
            if c.scalar(text("SELECT current_database()")) != "gmi_g16w_" + suffix:
                raise ValueError("Readback is restricted to the exact offline batch.")

            def rows(sql: str) -> list[dict[str, Any]]:
                return [dict(row) for row in c.execute(text(sql), params).mappings()]

            jobs = rows(
                "SELECT owner_user_id::text,request_id::text,kind,state,"
                "request_sha256,report_id,closed_at::text FROM gmi.product_jobs "
                "WHERE request_id=ANY(:requests) ORDER BY owner_user_id,request_id"
            )
            attempts = rows(
                "SELECT owner_user_id::text,attempt_id::text,day::text,state "
                "FROM gmi.daily_product_attempts WHERE (owner_user_id,day) IN ("
                + _SCOPE
                + ") ORDER BY owner_user_id,attempt_id"
            )
            days = rows(
                "SELECT owner_user_id::text,day::text,usage "
                "FROM gmi.daily_product_days WHERE (owner_user_id,day) IN ("
                + _SCOPE
                + ") ORDER BY owner_user_id,day"
            )
            reports = rows(
                "SELECT r.owner_user_id::text,r.report_id,r.lifecycle_state,"
                "count(a.*) AS artifact_count,"
                "bool_and(a.sha256=encode(sha256(a.content),'hex') "
                "AND a.byte_count=octet_length(a.content)) AS artifacts_valid,"
                "max(a.sha256) FILTER (WHERE a.artifact_kind='json') AS json_sha256 "
                "FROM gmi.automatic_reports r "
                "LEFT JOIN gmi.automatic_report_artifacts a "
                "ON a.owner_user_id=r.owner_user_id AND a.report_id=r.report_id "
                "WHERE (r.owner_user_id,r.report_id) IN ("
                "SELECT owner_user_id,state#>>'{original,report_id}' "
                "FROM gmi.daily_product_attempts WHERE attempt_id=ANY(:requests)) "
                "GROUP BY r.owner_user_id,r.report_id,r.lifecycle_state "
                "ORDER BY r.owner_user_id,r.report_id"
            )
    return dict(
        format="offline-product-readback-v1",
        requests=[str(value) for value in requests],
        jobs=[dict(row) for row in jobs],
        attempts=[dict(row) for row in attempts],
        days=[dict(row) for row in days],
        reports=[dict(row) for row in reports],
    )


def record(
    engine: Engine, request_ids: Sequence[UUID], suffix: str, destination: Path
) -> dict[str, Any]:
    """Retain snapshot before validation; never overwrite a previous result."""
    result_path = destination.with_suffix(".result.json")
    if destination.exists() or result_path.exists():
        raise ValueError("Readback evidence already exists; preserve it.")
    snapshot = capture(engine, request_ids, suffix)
    payload = json.dumps(snapshot, indent=2).encode("utf-8") + b"\n"
    with destination.open("xb") as output:
        output.write(payload)
    evidence_hash = hashlib.sha256(payload).hexdigest()
    try:
        result = verify(snapshot)
    except ValueError:
        with result_path.open("x", encoding="utf-8") as output:
            json.dump(dict(passed=False, snapshot_sha256=evidence_hash), output)
            output.write("\n")
        raise
    result["snapshot_sha256"] = evidence_hash
    with result_path.open("x", encoding="utf-8") as output:
        json.dump(result, output, indent=2)
        output.write("\n")
    return result


def required(value: Any, keys: Iterable[str], label: str) -> None:
    if not isinstance(value, dict) or not set(keys) <= value.keys():
        raise ValueError(label + ": missing stored field; not zero.")


def verify(snapshot: dict[str, Any]) -> dict[str, Any]:
    """Validate actual stored keys before models can supply optional defaults."""
    required(
        snapshot,
        ("format", "requests", "jobs", "attempts", "days", "reports"),
        "snapshot",
    )
    if snapshot["format"] != "offline-product-readback-v1":
        raise ValueError("Unsupported snapshot.")
    requested = snapshot["requests"]
    if not requested or len(set(requested)) != len(requested):
        raise ValueError("Missing or duplicate request scope.")
    attempts: dict[tuple[str, str], ProductAttempt] = {}
    totals: Counter[tuple[str, str]] = Counter()
    groups: set[tuple[str, str]] = set()
    for row in snapshot["attempts"]:
        required(row, ("owner_user_id", "attempt_id", "day", "state"), "attempt row")
        raw = row["state"]
        required(
            raw, ("kind", "result", "original", "closed_at", "stages"), "attempt JSON"
        )
        attempt = ProductAttempt.model_validate_json(json.dumps(raw))
        key = (row["owner_user_id"], row["attempt_id"])
        day = (row["owner_user_id"], row["day"])
        if key in attempts or key != (
            str(attempt.owner_user_id),
            str(attempt.attempt_id),
        ):
            raise ValueError("Duplicate or foreign attempt binding.")
        if row["day"] != attempt.window.day.isoformat():
            raise ValueError("Attempt day differs from its stored window.")
        # The model above validates stages, timestamps and original/result links.
        # The count itself uses persisted inputs, not an invented JSON property.
        success = raw["kind"] == "report" and raw["result"] is not None
        if success != attempt.successful_report:
            raise ValueError("Stored success rule differs from the model.")
        totals[day] += int(success)
        groups.add(day)
        attempts[key] = attempt
    seen_days = set()
    for row in snapshot["days"]:
        required(row, ("owner_user_id", "day", "usage"), "daily row")
        required(row["usage"], ("successful_reports",), "daily usage JSON")
        usage = DailyUsage.model_validate_json(json.dumps(row["usage"]))
        key = (row["owner_user_id"], row["day"])
        if key in seen_days or key not in groups:
            raise ValueError("Duplicate or unscoped daily counter.")
        if key != (str(usage.owner_user_id), usage.window.day.isoformat()):
            raise ValueError("Daily counter owner/window differs.")
        if usage.successful_reports != totals[key]:
            raise ValueError(
                "Stored daily success count differs from validated receipts."
            )
        seen_days.add(key)
    if seen_days != groups:
        raise ValueError("Missing daily counter; not zero.")
    reports = {}
    for row in snapshot["reports"]:
        required(
            row,
            (
                "owner_user_id",
                "report_id",
                "lifecycle_state",
                "artifact_count",
                "artifacts_valid",
                "json_sha256",
            ),
            "report",
        )
        key = (row["owner_user_id"], row["report_id"])
        if key in reports:
            raise ValueError("Duplicate saved report.")
        reports[key] = row
    seen_jobs: set[str] = set()
    outcomes: Counter[str] = Counter()
    for job in snapshot["jobs"]:
        required(
            job,
            (
                "owner_user_id",
                "request_id",
                "kind",
                "state",
                "request_sha256",
                "report_id",
                "closed_at",
            ),
            "job",
        )
        request = job["request_id"]
        if request not in requested or request in seen_jobs:
            raise ValueError("Duplicate or unscoped job.")
        if job["kind"] != "report" or job["state"] not in {
            "completed",
            "partial",
            "failed",
        }:
            raise ValueError("Readback requires complete/partial/failed report jobs.")
        key = (job["owner_user_id"], request)
        if key not in attempts:
            raise ValueError("Missing dispatched attempt; not zero.")
        attempt = attempts[key]
        if (
            attempt.kind != job["kind"]
            or attempt.request_sha256 != job["request_sha256"]
        ):
            raise ValueError("Task and attempt binding differ.")
        if attempt.closed_at is None or job["closed_at"] is None:
            raise ValueError("Terminal task lacks a closed journal.")
        original = attempt.original
        saved = None if original is None else reports.get((key[0], original.report_id))
        usable = saved is not None and saved["lifecycle_state"] == "active"
        if original is not None and job["report_id"] != original.report_id:
            raise ValueError("Task and saved original differ.")
        if original is None and job["report_id"] is not None:
            raise ValueError("Task report lacks its original binding.")
        if original is not None and saved is None:
            raise ValueError("Missing saved report row; not an inferred deletion.")
        if usable:
            assert saved is not None and original is not None
            if (
                saved["artifact_count"] != 2
                or saved["artifacts_valid"] is not True
                or saved["json_sha256"] != original.content_sha256
            ):
                raise ValueError(
                    "Saved report bytes do not match the verified original."
                )
        if job["state"] == "completed":
            if attempt.result is None or not usable:
                raise ValueError("Completed task lacks a verified saved result.")
        elif attempt.result is not None:
            raise ValueError("Non-complete task incorrectly consumes full success.")
        elif (job["state"] == "partial") != usable:
            raise ValueError("Partial/failed task differs from usable saved evidence.")
        outcomes[job["state"]] += 1
        seen_jobs.add(request)
    if seen_jobs != set(requested):
        raise ValueError("Missing scoped task; not zero.")
    return dict(
        passed=True,
        scope="terminal report jobs and all attempts in their owner/day counters",
        jobs=len(seen_jobs),
        complete=outcomes["completed"],
        partial=outcomes["partial"],
        failed=outcomes["failed"],
        complete_report_successes=outcomes["completed"],
        daily_successes=sum(totals.values()),
        daily_counters_checked=len(seen_days),
        saved_reports_checked=len(reports),
        missing_fields_defaulted=False,
    )
