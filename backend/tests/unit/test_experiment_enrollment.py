"""Reviewed enrollment is independent of execution and operator permissions."""

from dataclasses import replace
from hashlib import sha256

import pytest
from test_experiment_bridge import NOW, service

from game_market_intel.services.experiment_bridge import Bridge
from game_market_intel.services.experiment_enrollment import Mandate
from game_market_intel.storage.postgresql import evaluation_enrollment as sql


def fixture(worker: Bridge) -> Mandate:
    pin = worker.approval
    return Mandate(
        version="controlled-enrollment-v1",
        owner=pin.scope.owner,
        trial=pin.trial,
        deployment=pin.scope.release,
        rules=pin.rules,
        seal=pin.scope.seal,
        scope=pin.order,
        decision=worker.registration.order.approval,
        budget=pin.budget,
        day=pin.day,
        reviewers=pin.reviewers,
    )


def key(data: Mandate) -> str:
    return sha256(data.model_dump_json().encode()).hexdigest()


def test_only_reviewed_configuration_can_stage_once() -> None:
    worker, db, transactions = service()
    config = fixture(worker)
    raw = config.model_dump_json().encode()
    expected = key(config)
    validated = Mandate.read(raw, expected=expected)
    assert validated == config
    assert (
        validated.check(
            worker.registration, expected=expected, at=NOW, release=worker.release()
        )
        == worker.approval
    )
    validated.stage(worker, expected=expected)
    assert len(db) == 1
    db[0].execute.assert_called_once()
    transactions[0].commit.assert_called_once_with()
    query, params = db[0].execute.call_args.args
    assert str(query).startswith("SELECT * FROM gmi.study_stage(")
    assert params["a6"] == worker.registration.order.approval
    assert params["a7"] == worker.approval.day
    assert params["a8"] == worker.registration.pack()
    with pytest.raises(ValueError):
        worker.apply("stage", *tuple(params.values())[4:])
    assert len(db) == 1


def test_equal_packet_cannot_replace_independent_authority() -> None:
    worker, db, _ = service()
    config = fixture(worker)
    expected = key(config)
    raw = config.model_dump_json().encode()
    for data in (
        raw + b" ",
        b"invalid",
        b"x" * 8193,
        raw.replace(b"controlled-enrollment-v1", b"controlled-enrollment-v2"),
    ):
        with pytest.raises(ValueError) as exc:
            Mandate.read(data, expected=sha256(data).hexdigest())
        assert exc.value.__context__ is None
    with pytest.raises(ValueError):
        Mandate.read(raw, expected="0" * 64)
    for diff in (
        {"day": None},
        {"budget": "0" * 64},
        {"owner": config.trial},
        {"trial": config.owner},
        {"scope": "3" * 64},
        {"seal": "9" * 64},
        {"decision": "7" * 64},
        {"deployment": "a" * 40},
        {"reviewers": config.reviewers[::-1]},
    ):
        altered = config.model_copy(update=diff)
        for digest in (key(altered), expected):
            with pytest.raises(ValueError):
                altered.stage(worker, expected=digest)
    with pytest.raises(ValueError):
        config.stage(
            replace(worker, clock=lambda: worker.registration.order.closes),
            expected=expected,
        )
    assert not db


def test_narrow_insert_only_role_and_no_policy_update() -> None:
    body = sql.storage()
    assert body.count("INSERT INTO gmi.evaluation_mandates") == 1
    assert "BEGIN ATOMIC" in body
    assert "TO gmi_auth_function_owner;" in body
    assert "TO gmi_authenticated_runtime" not in body
    gate = sql.gate()
    assert "gmi.evaluation_policy_active()" in gate
    assert "gmi.private_research_member(p_owner,p_trial)" in gate
    assert "gmi.designated_test_account(p_owner)" in gate
    assert "gmi.password_business_guard(p_owner)" in gate
    assert "TO gmi_authenticated_runtime;" in gate
    for forbidden in (
        "TO gmi_operator_runtime",
        "UPDATE gmi.",
        "DELETE FROM",
        "gmi.study_decide(",
        "gmi.evaluation_register(",
        "gmi.evaluation_enter(",
    ):
        assert forbidden not in body + gate
