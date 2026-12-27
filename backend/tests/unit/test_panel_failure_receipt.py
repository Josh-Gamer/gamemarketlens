"""Test local custody with synthetic Worker envelopes and injected transactions."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from secrets import token_bytes
from unittest.mock import MagicMock, patch
from uuid import uuid4, uuid5

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from sqlalchemy.engine import Connection

from game_market_intel.services.experiment_panel_audit import FailureAudit
from game_market_intel.services.experiment_panel_wire import _tag
from tools import panel_failure_receipt as local

_NOW = datetime(2026, 1, 1, tzinfo=UTC)
_END = _NOW + timedelta(seconds=20)
_SYNTHETIC = "req_OnlySynthetic-123"
_ATTEMPT = "a" * 32


@pytest.fixture(scope="module")
def key() -> rsa.RSAPrivateKey:
    return rsa.generate_private_key(public_exponent=65537, key_size=3072)


class Scenario:
    def __init__(self, witness: local.Witness) -> None:
        self.witness = witness
        ticket, contact = uuid4(), uuid4()
        op = uuid5(ticket, "blind-v1/4")
        provider = _tag("provider", _tag("operation", op) + "/" + _SYNTHETIC)
        self.target = local.Target(ticket, op, contact, _ATTEMPT, provider, _END)
        worker = FailureAudit(
            ticket, witness.encoded, _END, lambda: _NOW, lambda _: None, lambda: None
        )
        self.opaque = worker.seal(op, contact, _ATTEMPT, _SYNTHETIC).ciphertext
        self.clearance = local.Clearance(
            ticket,
            op,
            contact,
            _ATTEMPT,
            _END,
            witness.fingerprint,
            witness.reader,
            _NOW - timedelta(seconds=1),
            _NOW,
            True,
            True,
        )
        self.db = MagicMock(spec=Connection)
        self.db.__enter__.return_value = self.db
        self.db.engine = MagicMock()
        self.db.engine.echo = False
        self.db.engine.hide_parameters = True
        self.db.engine.logger.isEnabledFor.return_value = False
        self.db.in_transaction.return_value = False
        self.db.connection.driver_connection.autocommit = False
        self.db.exec_driver_sql.side_effect = self.execute
        self.role = True
        self.taken: list[bool] = []
        self.rejected = False
        self.connect = MagicMock(return_value=self.db)
        self.authorize = MagicMock(return_value=True)
        self.readback = MagicMock(return_value=self.clearance)
        self.clock = MagicMock(return_value=_NOW)

    def execute(self, statement: str, params: tuple[object, ...] = ()) -> MagicMock:
        result = MagicMock()
        if statement == local._ROLE:
            result.scalar_one.return_value = self.role
            return result
        assert statement in (local._TAKE, local._ERASE)
        assert "gmi.take_panel_failure(" in statement
        assert params[:4] == (
            self.target.ticket,
            self.target.operation,
            self.target.contact,
            self.witness.fingerprint,
        )
        proof = params[4]
        assert isinstance(proof, memoryview) and len(proof) == 32
        if statement == local._ERASE:
            assert len(params) == 5 and statement.endswith(",true)")
            assert sha256(proof).hexdigest() == self.witness.reader
            self.taken.append(True)
            result.scalar_one.return_value = 0
            return result
        assert len(params) == 6 and params[-1] is False
        assert sha256(sha256(proof).digest()).hexdigest() == self.witness.reader
        self.taken.append(False)
        result.one_or_none.return_value = (
            None if self.rejected else (_ATTEMPT, self.opaque, _END)
        )
        return result

    def run(self, *, destroy: bool = False) -> local.Receipt:
        return self.witness.consume(
            self.target,
            connect=self.connect,
            authorize=self.authorize,
            readback=self.readback,
            clock=self.clock,
            destroy=destroy,
        )


@pytest.fixture
def case(key: rsa.RSAPrivateKey) -> Scenario:
    return Scenario(local.Witness(key, bytearray(token_bytes(32)), portable=False))


def test_host_handoff_then_exactly_one_confirmed_match(
    caplog: pytest.LogCaptureFixture,
) -> None:
    first = local.create()
    protected = bytearray()
    first.transfer(protected.extend)
    with pytest.raises(ValueError):
        first.transfer(protected.extend)
    restored = local.restore(
        protected, fingerprint=first.fingerprint, reader=first.reader
    )
    assert not any(protected)
    assert restored.encoded == first.encoded
    with pytest.raises(ValueError):
        restored.transfer(protected.extend)
    scenario = Scenario(restored)
    with patch.object(local, "_matches", wraps=local._matches) as inspect:

        def check(target: local.Target) -> local.Clearance:
            assert target is scenario.target
            scenario.db.commit.assert_called_once_with()
            scenario.db.__exit__.assert_called_once()
            inspect.assert_not_called()
            return scenario.clearance

        scenario.readback.side_effect = check
        result = scenario.run()
        assert result == local.Receipt("matched", "acknowledged", True)
        inspect.assert_called_once()
    assert scenario.run() == local.Receipt("spent", "not_attempted", False)
    assert scenario.taken == [False]
    scenario.connect.assert_called_once()
    scenario.readback.assert_called_once()
    assert not any(scenario.db.exec_driver_sql.call_args.args[1][4])
    observed = (
        repr((scenario.target, scenario.clearance, result, restored)) + caplog.text
    )
    for private in (
        _SYNTHETIC,
        _ATTEMPT,
        str(scenario.target.operation),
        restored.reader,
        restored.fingerprint,
        restored.encoded,
    ):
        assert private not in observed


def test_host_failure_is_sanitized_and_local_buffer_wiped() -> None:
    initial = local.create()
    views: list[memoryview] = []

    def interrupted(data: memoryview) -> None:
        views.append(data[:])
        raise RuntimeError(_SYNTHETIC)

    with pytest.raises(ValueError, match="protection failed") as failure:
        initial.transfer(interrupted)
    assert failure.value.__context__ is None
    assert not any(views[0])
    assert Scenario(initial).run().status == "spent"


@pytest.mark.parametrize("wrong", ["public", "reader", "truncated", "extra"])
def test_restore_rejects_unbound_material(key: rsa.RSAPrivateKey, wrong: str) -> None:
    temp = local.Witness(key, bytearray(token_bytes(32)), portable=True)
    blob = bytearray()
    temp.transfer(blob.extend)
    if wrong == "truncated":
        del blob[-1]
    if wrong == "extra":
        blob.append(1)
    with pytest.raises(ValueError, match="verification failed") as failure:
        local.restore(
            blob,
            fingerprint="f" * 64 if wrong == "public" else temp.fingerprint,
            reader="f" * 64 if wrong == "reader" else temp.reader,
        )
    assert not any(blob)
    assert failure.value.__context__ is None


@pytest.mark.parametrize(
    "mode", ["explicit", "expiry", "revoked", "unknown", "no_tag", "no_attempt"]
)
def test_cleanup_only(case: Scenario, mode: str) -> None:
    if mode == "expiry":
        case.clock.return_value = _END
    if mode == "revoked":
        case.authorize.return_value = False
    if mode == "unknown":
        case.authorize.side_effect = RuntimeError(_SYNTHETIC)
    if mode == "no_tag":
        case.target = replace(case.target, provider_tag=None)
    if mode == "no_attempt":
        case.target = replace(case.target, attempt=None)
    with patch.object(local, "_matches") as check:
        assert case.run(destroy=mode == "explicit") == local.Receipt(
            "cleared", "acknowledged", True
        )
        check.assert_not_called()
    assert case.taken == [True]
    case.db.commit.assert_called_once()


@pytest.mark.parametrize("mode", ["revoked", "late", "db_expired", "no_row"])
def test_access_changed_during_transaction(case: Scenario, mode: str) -> None:
    if mode == "revoked":
        case.authorize.side_effect = [True, False]
    if mode == "late":
        case.clock.side_effect = [_END - timedelta(microseconds=1), _END]
    if mode == "db_expired":
        case.readback.return_value = replace(case.clearance, cleared=_END)
    case.rejected = mode == "no_row"
    with patch.object(local, "_matches") as check:
        expected = "cleared" if case.rejected else "withheld"
        assert case.run() == local.Receipt(expected, "acknowledged", True)
        check.assert_not_called()
    assert case.taken == [False]
    case.readback.assert_called_once()


@pytest.mark.parametrize("mode", ["take", "commit", "close"])
def test_unknown_or_masked_result_never_opens(
    case: Scenario, mode: str, caplog: pytest.LogCaptureFixture
) -> None:
    error = RuntimeError(_SYNTHETIC)
    if mode == "take":
        case.db.exec_driver_sql.side_effect = [case.execute(local._ROLE), error]
        case.readback.return_value = None
    elif mode == "commit":
        case.db.commit.side_effect = error
        case.db.__exit__.side_effect = ValueError("cleanup")
    else:
        case.db.__exit__.side_effect = error
    with patch.object(local, "_matches") as check:
        result = case.run()
        assert result.status == mode
        assert (
            result.commit
            == {"take": "not_attempted", "commit": "unknown", "close": "acknowledged"}[
                mode
            ]
        )
        assert result.verified_clear is (mode != "take")
        assert case.run().status == "spent"
        check.assert_not_called()
    case.readback.assert_called_once()
    case.connect.assert_called_once()
    assert case.db.commit.call_count == int(mode != "take")
    assert _SYNTHETIC not in repr(result) + caplog.text


@pytest.mark.parametrize(
    "invalid",
    [
        None,
        RuntimeError(_SYNTHETIC),
        {"ticket": uuid4()},
        {"contact": uuid4()},
        {"operation": uuid4()},
        {"cutoff": _NOW},
        {"fingerprint": "0" * 64},
        {"reader": "0" * 64},
        {"attempt": "b" * 32},
        {"books_match": False},
        {"empty": False},
        {"queued": _END},
        {"cleared": _NOW - timedelta(minutes=1)},
    ],
)
def test_independent_confirmation_required(case: Scenario, invalid: object) -> None:
    if isinstance(invalid, dict):
        case.readback.return_value = replace(case.clearance, **invalid)
    elif isinstance(invalid, Exception):
        case.readback.side_effect = invalid
    else:
        case.readback.return_value = invalid
    with patch.object(local, "_matches") as check:
        assert case.run() == local.Receipt("unconfirmed", "acknowledged", False)
        check.assert_not_called()
    assert case.taken == [False]
    case.db.commit.assert_called_once()


@pytest.mark.parametrize("mode", ["operation", "ciphertext", "tag", "expired_after"])
def test_cannot_relabel_a_reference(case: Scenario, mode: str) -> None:
    if mode == "operation":
        other = uuid5(case.target.ticket, "blind-v1/36")
        case.target = replace(case.target, operation=other)
        case.readback.return_value = replace(case.clearance, operation=other)
    elif mode == "ciphertext":
        case.opaque = b"x" * 384
    elif mode == "tag":
        case.target = replace(case.target, provider_tag="f" * 32)
    else:
        case.clock.side_effect = [_NOW, _NOW, _END]
    expected = {
        "operation": "binding",
        "ciphertext": "binding",
        "tag": "mismatch",
        "expired_after": "withheld",
    }[mode]
    assert case.run() == local.Receipt(expected, "acknowledged", True)
    assert case.taken == [False]


@pytest.mark.parametrize("mode", ["role", "logging", "debug", "active", "autocommit"])
def test_no_broad_operator_or_unsafe_connection(case: Scenario, mode: str) -> None:
    if mode == "role":
        case.role = False
    elif mode == "logging":
        case.db.engine.hide_parameters = False
    elif mode == "debug":
        case.db.engine.logger.isEnabledFor.return_value = True
    elif mode == "active":
        case.db.in_transaction.return_value = True
    else:
        case.db.connection.driver_connection.autocommit = True
    assert case.run() == local.Receipt("operator", "not_attempted", False)
    assert not case.taken
    case.db.commit.assert_not_called()


@pytest.mark.parametrize("position", [1, 2, 3, 37])
def test_only_new_positions(case: Scenario, position: int) -> None:
    op = uuid5(case.target.ticket, f"blind-v1/{position}")
    case.target = replace(case.target, operation=op)
    assert case.run() == local.Receipt("target", "not_attempted", False)
    case.connect.assert_not_called()


def test_closed_key_cannot_start(case: Scenario) -> None:
    for _ in range(2):
        case.witness.close()
    assert case.run().status == "spent"
    case.connect.assert_not_called()


class Eraser:
    def __init__(self, key: rsa.RSAPrivateKey) -> None:
        witness = local.Witness(key, bytearray(token_bytes(32)), portable=True)
        self.token = bytearray()
        witness.transfer_cleanup(self.token.extend)
        assert sha256(self.token).hexdigest() == witness.reader
        with pytest.raises(ValueError):
            witness.transfer_cleanup(self.token.extend)
        self.scenario = Scenario(witness)
        self.pending = replace(self.scenario.clearance, empty=False, cleared=None)
        self.scenario.readback.side_effect = [self.pending, self.scenario.clearance]

    def erase(self) -> local.Receipt:
        case = self.scenario
        with patch.object(local, "_matches") as unlock:
            result = local.cleanup(
                case.target,
                self.token,
                fingerprint=case.witness.fingerprint,
                reader=case.witness.reader,
                connect=case.connect,
                readback=case.readback,
            )
            unlock.assert_not_called()
        assert not any(self.token)
        return result


def test_fenced_reader_loss_and_late_cleanup(key: rsa.RSAPrivateKey) -> None:
    eraser = Eraser(key)
    case = eraser.scenario
    protected = bytearray()
    case.witness.transfer(protected.extend)
    reader = local.restore(
        protected, fingerprint=case.witness.fingerprint, reader=case.witness.reader
    )
    with pytest.raises(ValueError):
        reader.transfer_cleanup(protected.extend)
    reader.close()  # Simulate the loss of all local reader-only state.
    case.readback.side_effect = [
        eraser.pending,
        replace(case.clearance, cleared=_END + timedelta(seconds=1)),
    ]
    assert eraser.erase() == local.Receipt("cleared", "acknowledged", True)
    assert case.taken == [True]
    assert case.readback.call_count == 2
    case.db.commit.assert_called_once()
    assert eraser.erase() == local.Receipt("token", "not_attempted", False)
    case.connect.assert_called_once()


@pytest.mark.parametrize("mode", ["spent", "ledger", "binding", "unknown", "absent"])
def test_erase_precheck_prevents_replay_or_wrong_target(
    key: rsa.RSAPrivateKey, mode: str
) -> None:
    eraser = Eraser(key)
    case = eraser.scenario
    case.witness.close()
    cases = {
        "spent": case.clearance,
        "ledger": replace(eraser.pending, books_match=False),
        "binding": replace(eraser.pending, attempt="b" * 32),
        "unknown": RuntimeError(_SYNTHETIC),
        "absent": None,
    }
    case.readback.side_effect = [cases[mode]]
    status = "already_cleared" if mode == "spent" else "reconcile"
    assert eraser.erase() == local.Receipt(status, "not_attempted", mode == "spent")
    case.connect.assert_not_called()
    case.readback.assert_called_once()


def test_cleanup_proof_is_not_reader_material(key: rsa.RSAPrivateKey) -> None:
    eraser = Eraser(key)
    case = eraser.scenario
    with pytest.raises(ValueError):
        local.restore(
            eraser.token.copy(),
            fingerprint=case.witness.fingerprint,
            reader=case.witness.reader,
        )
    eraser.token[0] ^= 1
    assert eraser.erase() == local.Receipt("token", "not_attempted", False)
    case.readback.assert_not_called()
    case.connect.assert_not_called()


@pytest.mark.parametrize("mode", ["erase", "commit", "close", "readback"])
def test_erase_failure_is_not_replayed(key: rsa.RSAPrivateKey, mode: str) -> None:
    eraser = Eraser(key)
    case = eraser.scenario
    case.witness.close()
    error = RuntimeError(_SYNTHETIC)
    if mode == "erase":
        case.db.exec_driver_sql.side_effect = [case.execute(local._ROLE), error]
        case.db.__exit__.side_effect = ValueError("cleanup")
        case.readback.side_effect = [eraser.pending, eraser.pending]
    elif mode == "commit":
        case.db.commit.side_effect = error
        case.db.__exit__.side_effect = ValueError("cleanup")
    elif mode == "close":
        case.db.__exit__.side_effect = error
    else:
        case.readback.side_effect = [eraser.pending, error]
    expected = {
        "erase": local.Receipt("erase", "not_attempted", False),
        "commit": local.Receipt("commit", "unknown", True),
        "close": local.Receipt("close", "acknowledged", True),
        "readback": local.Receipt("unconfirmed", "acknowledged", False),
    }[mode]
    assert eraser.erase() == expected
    assert eraser.erase().status == "token"
    assert case.readback.call_count == 2
    assert case.db.commit.call_count == int(mode != "erase")
    case.connect.assert_called_once()


def test_cleanup_export_is_single_use_even_on_protection_error(
    key: rsa.RSAPrivateKey,
) -> None:
    witness = local.Witness(key, bytearray(token_bytes(32)), portable=True)
    views: list[memoryview] = []

    def interrupted(data: memoryview) -> None:
        views.append(data[:])
        raise RuntimeError(_SYNTHETIC)

    with pytest.raises(ValueError) as error:
        witness.transfer_cleanup(interrupted)
    assert error.value.__context__ is None and _SYNTHETIC not in str(error.value)
    assert len(views) == 1 and not any(views[0])
    with pytest.raises(ValueError):
        witness.transfer_cleanup(interrupted)
    assert len(views) == 1
    witness.close()
