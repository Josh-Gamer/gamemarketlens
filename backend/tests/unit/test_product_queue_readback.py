"""Readback correction: serialized facts, not computed JSON properties.

These are synthetic snapshots, not reconstructed evidence from an ended batch.
"""

import json
from copy import deepcopy
from datetime import timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any
from unittest.mock import MagicMock
from uuid import UUID

import pytest

from game_market_intel.daily_product_usage import DailyUsage, ProductAttempt
from tools.verification import product_queue_readback as readback
from tools.verification.product_queue_readback import capture, verify

if TYPE_CHECKING:
    from test_daily_product_usage import NOW, OWNER, attempt, run_stages, successful
else:
    from tests.unit.test_daily_product_usage import (
        NOW,
        OWNER,
        attempt,
        run_stages,
        successful,
    )


def snapshot_for(values: list[ProductAttempt], states: list[str]) -> dict[str, Any]:
    jobs, rows, reports = [], [], {}
    for value, state in zip(values, states, strict=True):
        raw = json.loads(value.model_dump_json())
        jobs.append(
            dict(
                owner_user_id=str(value.owner_user_id),
                request_id=str(value.attempt_id),
                request_sha256=value.request_sha256,
                kind=value.kind,
                state=state,
                closed_at=raw["closed_at"],
                report_id=None if value.original is None else value.original.report_id,
            )
        )
        rows.append(
            dict(
                owner_user_id=str(value.owner_user_id),
                attempt_id=str(value.attempt_id),
                day=value.window.day.isoformat(),
                state=raw,
            )
        )
        if value.original is not None:
            reports[value.original.report_id] = dict(
                owner_user_id=str(value.owner_user_id),
                report_id=value.original.report_id,
                lifecycle_state="active",
                artifact_count=2,
                artifacts_valid=True,
                json_sha256=value.original.content_sha256,
            )
    usage = DailyUsage.from_attempts(OWNER, values[0].window, values)
    return dict(
        format="offline-product-readback-v1",
        requests=[str(value.attempt_id) for value in values],
        jobs=jobs,
        attempts=rows,
        days=[
            dict(
                owner_user_id=str(OWNER),
                day=usage.window.day.isoformat(),
                usage=json.loads(usage.model_dump_json()),
            )
        ],
        reports=list(reports.values()),
    )


@pytest.fixture
def mixed_snapshot() -> dict[str, Any]:
    complete = successful(attempt(seed=1))
    # All calls can settle while semantic/language completion still fails.
    partial = (
        run_stages(attempt(seed=2))
        .bind_original("report-000000000002", "b" * 64, NOW + timedelta(seconds=10))
        .fail_after_fencing(NOW + timedelta(seconds=20))
    )
    failed = (
        attempt(seed=3)
        .dispatch("extraction", NOW)
        .fail_after_fencing(NOW + timedelta(seconds=1))
    )
    return snapshot_for([complete, partial, failed], ["completed", "partial", "failed"])


def test_stored_structure_and_three_outcomes(mixed_snapshot: dict[str, Any]) -> None:
    before = deepcopy(mixed_snapshot)
    assert all("successful_report" not in row["state"] for row in before["attempts"])
    # Mirrors the bad query's silent exclusion: absent property is not false.
    assert (
        sum(row["state"].get("successful_report") is True for row in before["attempts"])
        == 0
    )
    result = verify(mixed_snapshot)
    assert (result["complete"], result["partial"], result["failed"]) == (1, 1, 1)
    assert result["complete_report_successes"] == result["daily_successes"] == 1
    assert result["saved_reports_checked"] == 2
    assert result["missing_fields_defaulted"] is False
    assert mixed_snapshot == before  # No fee, receipt or report repair.
    failed = ProductAttempt.model_validate_json(
        json.dumps(before["attempts"][2]["state"])
    )
    assert failed.held_units == 10  # Unknown dispatch liability is preserved.


@pytest.mark.parametrize("kind", ["complete", "partial", "failed"])
def test_each_outcome_including_real_zero(kind: str) -> None:
    value = successful(attempt())
    state = "completed"
    if kind == "partial":
        raw = value.model_dump()
        raw["result"] = None
        value = ProductAttempt.model_validate(raw)
        state = "partial"
    elif kind == "failed":
        value = attempt().fail_after_fencing(NOW + timedelta(seconds=1))
        state = "failed"
    result = verify(snapshot_for([value], [state]))
    assert result["daily_successes"] == int(kind == "complete")


@pytest.mark.parametrize("field", ["result", "original", "closed_at", "kind", "stages"])
def test_missing_attempt_field_is_not_zero(
    mixed_snapshot: dict[str, Any], field: str
) -> None:
    del mixed_snapshot["attempts"][1]["state"][field]
    with pytest.raises(ValueError, match="missing stored field"):
        verify(mixed_snapshot)


@pytest.mark.parametrize("mode", ["field", "row", "null", "wrong", "boolean"])
def test_missing_or_wrong_daily_count_fails(
    mixed_snapshot: dict[str, Any], mode: str
) -> None:
    usage = mixed_snapshot["days"][0]["usage"]
    if mode == "row":
        mixed_snapshot["days"] = []
    elif mode == "field":
        del usage["successful_reports"]
    else:
        usage["successful_reports"] = {"null": None, "wrong": 2, "boolean": True}[mode]
    with pytest.raises(ValueError):
        verify(mixed_snapshot)


@pytest.mark.parametrize(
    "mode",
    [
        "partial_counted",
        "false_complete",
        "failed_has_saved",
        "artifact",
        "hash",
        "report_owner",
        "task_owner",
        "missing_job",
        "missing_report",
        "receipt_owner",
        "receipt_hash",
        "unsettled_stage",
    ],
)
def test_cross_source_disagreement_fails(
    mixed_snapshot: dict[str, Any], mode: str
) -> None:
    if mode == "partial_counted":
        mixed_snapshot["jobs"][0]["state"] = "partial"
    elif mode == "false_complete":
        mixed_snapshot["jobs"][1]["state"] = "completed"
    elif mode == "failed_has_saved":
        mixed_snapshot["jobs"][1]["state"] = "failed"
    elif mode == "artifact":
        mixed_snapshot["reports"][0]["artifacts_valid"] = False
    elif mode == "hash":
        mixed_snapshot["reports"][0]["json_sha256"] = "f" * 64
    elif mode == "report_owner":
        mixed_snapshot["reports"][0]["owner_user_id"] = str(UUID(int=999))
    elif mode == "task_owner":
        mixed_snapshot["jobs"][0]["owner_user_id"] = str(UUID(int=999))
    elif mode == "missing_job":
        mixed_snapshot["jobs"].pop()
    elif mode == "receipt_owner":
        mixed_snapshot["attempts"][0]["state"]["result"]["owner_user_id"] = str(
            UUID(int=999)
        )
    elif mode == "receipt_hash":
        mixed_snapshot["attempts"][0]["state"]["result"]["content_sha256"] = "f" * 64
    elif mode == "unsettled_stage":
        mixed_snapshot["attempts"][0]["state"]["stages"][0]["state"] = "uncertain"
    else:
        mixed_snapshot["reports"].pop()
    with pytest.raises(ValueError):
        verify(mixed_snapshot)


def test_day_count_includes_other_requests_but_not_translation_success(
    mixed_snapshot: dict[str, Any],
) -> None:
    extra = snapshot_for(
        [successful(attempt(seed=4, kind="translation"))], ["completed"]
    )
    mixed_snapshot["attempts"].extend(extra["attempts"])
    mixed_snapshot["requests"] = mixed_snapshot["requests"][:1]
    mixed_snapshot["jobs"] = mixed_snapshot["jobs"][:1]
    mixed_snapshot["reports"] = mixed_snapshot["reports"][:1]
    assert verify(mixed_snapshot)["daily_successes"] == 1


def test_capture_uses_only_readonly_scoped_snapshot(
    mixed_snapshot: dict[str, Any],
) -> None:
    engine, connection = MagicMock(), MagicMock()
    scoped = engine.connect.return_value.execution_options.return_value
    scoped.__enter__.return_value = connection
    connection.scalar.return_value = "gmi_g16w_123456abcdef"
    responses = [MagicMock(), MagicMock()]
    for key in ("jobs", "attempts", "days", "reports"):
        response = MagicMock()
        response.mappings.return_value.__iter__.return_value = mixed_snapshot[key]
        responses.append(response)
    connection.execute.side_effect = responses
    result = capture(
        engine, [UUID(value) for value in mixed_snapshot["requests"]], "123456abcdef"
    )
    assert verify(result)["daily_successes"] == 1
    sql = [str(call.args[0]) for call in connection.execute.call_args_list]
    assert sql[:2] == ["SET TRANSACTION READ ONLY", "SET LOCAL statement_timeout='10s'"]
    assert all(statement.startswith("SELECT ") for statement in sql[2:])
    assert all(
        call.args[1]["requests"]
        == [UUID(value) for value in mixed_snapshot["requests"]]
        for call in connection.execute.call_args_list[2:]
    )
    connection.commit.assert_not_called()
    connection.rollback.assert_not_called()


@pytest.mark.parametrize("valid", [True, False])
def test_snapshot_retained_before_validation_and_never_overwritten(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    mixed_snapshot: dict[str, Any],
    valid: bool,
) -> None:
    if not valid:
        del mixed_snapshot["attempts"][0]["state"]["result"]
    monkeypatch.setattr(readback, "capture", lambda *_args: mixed_snapshot)
    path = tmp_path / "readback.json"
    args = (MagicMock(), [UUID(int=1)], "123456abcdef", path)
    if valid:
        assert readback.record(*args)["passed"] is True
    else:
        with pytest.raises(ValueError, match="missing stored field"):
            readback.record(*args)
    assert json.loads(path.read_bytes()) == mixed_snapshot
    result = path.with_suffix(".result.json").read_bytes()
    assert json.loads(result)["passed"] is valid
    before = path.read_bytes()
    with pytest.raises(ValueError, match="preserve"):
        readback.record(*args)
    assert path.read_bytes() == before
    assert path.with_suffix(".result.json").read_bytes() == result


def test_capture_refuses_wrong_database_before_reading_rows() -> None:
    engine, connection = MagicMock(), MagicMock()
    scoped = engine.connect.return_value.execution_options.return_value
    scoped.__enter__.return_value = connection
    connection.scalar.return_value = "unrelated_database"
    with pytest.raises(ValueError, match="exact offline batch"):
        capture(engine, [UUID(int=1)], "123456abcdef")
    assert connection.execute.call_count == 2
