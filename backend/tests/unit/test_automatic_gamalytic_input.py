"""Owned commercial snapshots; no SQL custody, provider calls or fee mutations."""

from __future__ import annotations

import hashlib
import json
from datetime import timedelta
from typing import TYPE_CHECKING, Any

import pytest

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.product_job_commands import (
    COMMAND_BYTES,
    STEAM_PROJECTION_BYTES,
    canonical_json,
)
from game_market_intel.research_reports.automatic_gamalytic_input import (
    AutomaticGamalyticTargetInput,
)

if TYPE_CHECKING:
    from test_automatic_gamalytic_target import Inputs, inputs
    from test_automatic_news_planning import root_finished
    from test_strategy_core import NOW
else:
    from tests.unit.test_automatic_gamalytic_target import Inputs, inputs
    from tests.unit.test_automatic_news_planning import root_finished
    from tests.unit.test_strategy_core import NOW

_BYTE_FIELDS = ("execution", "quote", "checkpoint", "command")
_SAFE_ERROR = "Owned commercial input is unavailable."
_PRIVATE = "synthetic-private-input-must-not-appear"


def snapshot(case: Inputs | None = None) -> dict[str, Any]:
    case = inputs() if case is None else case
    return {
        "execution": canonical_json(case.execution.model_dump(mode="json")).hex(),
        "execution_sha256": case.execution.sha256,
        "attempt": case.attempt.model_dump(mode="json"),
        "command": case.stored.encoded().hex(),
        "command_sha256": case.stored.sha256,
        "quote": canonical_json(case.quote.model_dump(mode="json")).hex(),
        "quote_sha256": case.quote.sha256,
        "checkpoint": canonical_json(case.checkpoint.model_dump(mode="json")).hex(),
        "checkpoint_sha256": hashlib.sha256(
            canonical_json(case.checkpoint.model_dump(mode="json"))
        ).hexdigest(),
    }


def replace_bytes(value: dict[str, Any], field: str, content: bytes) -> None:
    value[field] = content.hex()
    value[f"{field}_sha256"] = hashlib.sha256(content).hexdigest()


def rejected(value: object) -> None:
    with pytest.raises(ValueError) as error:
        AutomaticGamalyticTargetInput.capture(value)
    assert str(error.value) == _SAFE_ERROR
    assert _PRIVATE not in str(error.value)
    assert error.value.__cause__ is None
    assert error.value.__suppress_context__ is True


@pytest.mark.parametrize("translate", [False, True])
def test_complete_canonical_snapshot_prepares_the_same_owned_target(
    translate: bool,
) -> None:
    case = inputs(translate=translate)
    value = snapshot(case)
    captured = AutomaticGamalyticTargetInput.capture(value)
    assert captured.execution == case.execution
    assert captured.quote == case.quote
    assert captured.checkpoint == case.checkpoint
    assert captured.stored == case.stored
    assert captured.attempt == case.attempt
    result = captured.prepare(
        case.context,
        case.current_policy,
        authorization=case.authorization,
        now=NOW,
    )
    assert result == case.bind()
    assert result.collection is not None
    assert result.collection.parent_execution_sha256 == case.execution.sha256
    assert result.collection.context == case.context
    assert result.command_sha256 == case.stored.sha256
    assert captured.attempt.original is None
    assert captured.attempt.result is None
    assert all(stage.state == "planned" for stage in captured.attempt.stages)
    assert snapshot(case) == value


@pytest.mark.parametrize(
    "field",
    [
        "execution",
        "execution_sha256",
        "attempt",
        "command",
        "command_sha256",
        "quote",
        "quote_sha256",
        "checkpoint",
        "checkpoint_sha256",
    ],
)
def test_missing_record_is_not_an_empty_or_zero_call_result(field: str) -> None:
    value = snapshot()
    del value[field]
    rejected(value)


@pytest.mark.parametrize("value", [None, False, 0, [], _PRIVATE])
def test_snapshot_itself_must_be_an_exact_mapping(value: object) -> None:
    rejected(value)


def test_unknown_snapshot_field_is_rejected_without_exposing_its_value() -> None:
    value = snapshot()
    value["unrecognized"] = _PRIVATE
    rejected(value)


@pytest.mark.parametrize("field", _BYTE_FIELDS)
@pytest.mark.parametrize("value", [None, False, 0, {}, b"private-bytes"])
def test_byte_records_require_hex_strings(field: str, value: object) -> None:
    data = snapshot()
    data[field] = value
    rejected(data)


@pytest.mark.parametrize("field", _BYTE_FIELDS)
@pytest.mark.parametrize("encoding", ["empty", "uppercase", "malformed"])
def test_hex_encoding_has_one_canonical_form(field: str, encoding: str) -> None:
    value = snapshot()
    if encoding == "empty":
        value[field] = ""
    elif encoding == "uppercase":
        changed = value[field].upper()
        assert changed != value[field]
        value[field] = changed
    else:
        value[field] = _PRIVATE
    rejected(value)


@pytest.mark.parametrize("field", _BYTE_FIELDS)
def test_oversize_byte_records_are_rejected_before_parsing(field: str) -> None:
    value = snapshot()
    maximum = (
        COMMAND_BYTES + STEAM_PROJECTION_BYTES + 1024 if field == "command" else 65536
    )
    value[field] = "00" * (maximum + 1)
    rejected(value)


@pytest.mark.parametrize("field", ["execution", "quote", "command"])
@pytest.mark.parametrize("encoding", ["whitespace", "duplicate_key", "invalid_json"])
def test_valid_hash_does_not_authorize_noncanonical_json(
    field: str, encoding: str
) -> None:
    value = snapshot()
    content = bytes.fromhex(value[field])
    if encoding == "whitespace":
        content += b"\n"
    elif encoding == "duplicate_key":
        version = json.loads(content)["version"]
        content = b'{"version":' + canonical_json(version) + b"," + content[1:]
    else:
        content = b'{"private":' + _PRIVATE.encode("ascii")
    replace_bytes(value, field, content)
    rejected(value)


@pytest.mark.parametrize("field", _BYTE_FIELDS)
def test_retained_digest_must_match_the_complete_record(field: str) -> None:
    value = snapshot()
    value[f"{field}_sha256"] = "0" * 64
    rejected(value)


@pytest.mark.parametrize("value", [None, False, [], _PRIVATE])
def test_attempt_is_a_complete_object_not_a_json_string(value: object) -> None:
    data = snapshot()
    data["attempt"] = value
    rejected(data)


@pytest.mark.parametrize(
    "field",
    [
        "owner_user_id",
        "attempt_id",
        "request_sha256",
        "window",
        "stages",
        "execution_budget",
        "closed_at",
        "original",
        "result",
    ],
)
def test_attempt_fields_are_not_silently_defaulted(field: str) -> None:
    value = snapshot()
    del value["attempt"][field]
    rejected(value)


@pytest.mark.parametrize("field", ["state", "execution", "actual_units"])
def test_attempt_stage_fields_are_not_silently_defaulted(field: str) -> None:
    value = snapshot()
    del value["attempt"]["stages"][0][field]
    rejected(value)


def test_attempt_size_and_private_validation_errors_are_bounded() -> None:
    value = snapshot()
    value["attempt"]["request_sha256"] = _PRIVATE
    rejected(value)
    value["attempt"]["request_sha256"] = _PRIVATE * 3000
    rejected(value)


@pytest.mark.parametrize("record", ["execution", "quote", "checkpoint", "attempt"])
def test_valid_foreign_records_cannot_be_rebound_to_the_original_request(
    record: str,
) -> None:
    case = inputs()
    value = snapshot(case)
    foreign = snapshot(inputs(owner=2, request=101))
    value[record] = foreign[record]
    if record in {"execution", "quote", "checkpoint"}:
        value[f"{record}_sha256"] = foreign[f"{record}_sha256"]
    captured = AutomaticGamalyticTargetInput.capture(value)
    with pytest.raises(ValueError):
        captured.prepare(
            case.context,
            case.current_policy,
            authorization=case.authorization,
            now=NOW,
        )


@pytest.mark.parametrize("saved", ["command_parent", "attempt_original"])
def test_existing_parent_or_saved_root_cannot_restart_the_pre_report_phase(
    saved: str,
) -> None:
    case = inputs()
    value = snapshot(case)
    if saved == "command_parent":
        command = case.stored.model_dump(mode="json")
        command["command"]["parent"] = {
            "report_id": "report-000000000001",
            "original_sha256": "b" * 64,
        }
        replace_bytes(value, "command", canonical_json(command))
    else:
        value["attempt"] = root_finished(case.attempt).model_dump(mode="json")
    captured = AutomaticGamalyticTargetInput.capture(value)
    with pytest.raises(ValueError, match="untouched owned first phase"):
        captured.prepare(
            case.context,
            case.current_policy,
            authorization=case.authorization,
            now=NOW,
        )


def test_capture_is_not_session_or_dispatch_authority() -> None:
    case = inputs()
    captured = AutomaticGamalyticTargetInput.capture(snapshot(case))
    with pytest.raises(SessionAuthorizationRequired):
        captured.prepare(case.context, case.current_policy, authorization=None, now=NOW)
    with pytest.raises(ValueError, match="untouched owned first phase"):
        captured.prepare(
            case.context,
            case.current_policy,
            authorization=case.authorization,
            now=NOW + timedelta(seconds=150),
        )
