"""Result-free registration, external pins and fail-closed readback."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from hashlib import sha256
from uuid import uuid4

import pytest

from game_market_intel.research_reports.quality_pair.experiment_admission import (
    MAX_BYTES,
    Registration,
)
from game_market_intel.storage.postgresql import evaluation_admission, evaluation_lane
from tools.verification.experiment_admission_probe import registration

NOW = datetime(2026, 11, 11, 11, 11, tzinfo=UTC)


def test_exact_packet_and_deployment_before_registration() -> None:
    item = registration(NOW)
    wire = item.pack()
    assert b"Fixture 1" in wire
    assert all(
        field not in wire
        for field in (b'"output":', b'"publication":', b'"first_visible":', b'"vote":')
    )
    assert "Fixture 1" not in repr(item)
    assert item.seal == sha256(wire).hexdigest()
    recovered = Registration.restore(
        wire,
        seal=item.seal,
        owner=item.order.owner,
        trial=item.trial,
        deployment=item.deployment,
        scope=item.order.key,
    )
    assert recovered == item
    assert recovered.pack() == wire
    rules = item.order.rules
    for changed in (
        "",
        "control",
        "candidate",
        "protocol",
        "old",
        "new",
        "seal",
        "time",
    ):

        def check(change: str) -> None:
            recovered.require_current(
                expected="0" * 64 if change == "seal" else item.seal,
                at=item.order.closes if change == "time" else NOW,
                review="0" * 64 if change == "protocol" else rules.review_protocol,
                control="0" * 40 if change == "control" else rules.control,
                candidate="0" * 40 if change == "candidate" else rules.candidate,
                control_config="0" * 64 if change == "old" else rules.control_config,
                candidate_config="0" * 64
                if change == "new"
                else rules.candidate_config,
            )

        if not changed:
            check(changed)
        else:
            with pytest.raises(ValueError):
                check(changed)


@pytest.mark.parametrize(
    "change",
    [
        "seal",
        "owner",
        "trial",
        "deployment",
        "scope",
        "noncanonical",
        "oversized",
        "malformed",
        "retarget",
        "foreign",
    ],
)
def test_independent_receipts_and_sanitized_errors(change: str) -> None:
    item = registration(NOW)
    wire = item.pack()
    raw = {
        "noncanonical": wire + b" ",
        "oversized": b"X" * (MAX_BYTES + 1),
        "malformed": b'{"Fixture 1":"private"}',
        "retarget": wire.replace(b"Fixture 1", b"Not approved"),
        "foreign": registration(NOW + timedelta(seconds=1)).pack(),
    }.get(change, wire)
    with pytest.raises(ValueError, match=r"^Unverified registration\.$") as exc:
        Registration.restore(
            raw,
            seal="a" * 64 if change == "seal" else sha256(raw).hexdigest(),
            owner=uuid4() if change == "owner" else item.order.owner,
            trial=uuid4() if change == "trial" else item.trial,
            deployment="d" * 40 if change == "deployment" else item.deployment,
            scope="f" * 64 if change == "scope" else item.scope,
        )
    assert exc.value.__context__ is None
    assert "Fixture" not in str(exc.value)


def test_cannot_reseal_mixed_or_over_budget_declaration() -> None:
    item = registration(NOW)
    for change in (
        {"targets": item.targets[::-1]},
        {"targets": item.targets[:1]},
        {"trial": item.order.owner},
        {"scope": "e" * 64},
        {"targets": (item.targets[0], item.targets[0])},
    ):
        with pytest.raises(ValueError):
            item.model_copy(update=change).pack()
    bigger = item.order.model_copy(
        update={
            "research_nano": item.order.research_nano + 1,
            "total_nano": item.order.total_nano + 1,
        }
    )
    with pytest.raises(ValueError):
        item.model_copy(update={"order": bigger, "scope": bigger.key}).pack()


def test_internal_admission_has_no_public_or_runtime_grant() -> None:
    ddl = evaluation_admission.definitions() + evaluation_lane.definitions()
    assert "SECURITY DEFINER" not in ddl
    for signature in (
        evaluation_admission.CONTROL,
        evaluation_admission.REGISTER,
        evaluation_lane.ENTER,
        evaluation_lane.HEADROOM,
        evaluation_lane.ACTIVE,
    ):
        assert f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC;" in ddl
        assert (
            f"GRANT EXECUTE ON FUNCTION gmi.{signature} TO gmi_auth_function_owner;"
            in ddl
        )
    assert "TO gmi_operator_runtime" not in ddl
    assert "TO gmi_authenticated_runtime" not in ddl
    assert "DELETE FROM" not in ddl
