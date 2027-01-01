"""Synthetic SC189 wire and the historical SC183–188 SQL read-key contract."""

import json
import pickle
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from threading import Barrier
from types import MappingProxyType
from uuid import UUID

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from game_market_intel.api import bff_zero_witness as zero
from game_market_intel.services.experiment_turn import Unconfirmed

_START = datetime(2026, 1, 1, tzinfo=UTC)
_END = _START + timedelta(minutes=10)
_META = b"synthetic-approved-metadata"
_OWNER = UUID(int=101)
_OLD = ("r6pz0214", "gml-security-v183-position-zero")


def _pin(n: int) -> str:
    return f"{n:064x}"


def _registration() -> dict[str, object]:
    return dict(
        revision="r6rp0220",
        contract="gml-security-v189-standing-replacement",
        approval=_pin(1),
        release="a" * 40,
        deployment=_pin(2),
        bundle=_pin(3),
        owner=str(_OWNER),
        request=str(UUID(int=102)),
        scope=_pin(4),
        origin=_pin(5),
        predecessor_seal=_pin(6),
        ledger_pin=_pin(7),
        issuer=_pin(8),
        executor=_pin(9),
        reader=_pin(8),
        opens="2026-01-01T00:00:00.000000Z",
        cutoff="2026-01-01T00:10:00.000000Z",
        position=0,
        track="protected",
        limits="v4",
        D0_cap=262144,
        D1_cap=262144,
        V_cap=524288,
        ballot_limit=524288,
    )


def _receipt(step: str, **changes: object) -> dict[str, object]:
    r = _registration()
    row: dict[str, object] = dict(
        request=r["request"],
        scope=r["scope"],
        release=r["release"],
        position=0,
        until=_END.isoformat(),
        issued=_pin(10),
        step=step,
        claimed=step != "issued",
        taken=step == "taken",
        completed=False,
        revoked=False,
        expired=False,
        completion=None,
        check={"issued": None, "claimed": _pin(11), "taken": _pin(12)}[step],
        result=None,
    )
    row.update(changes)
    return row


class _Pair:
    def __init__(self) -> None:
        self.key = Ed25519PrivateKey.generate()
        self.registration = _registration()
        self.binding = zero.Binding(
            "https://service.example",
            self.registration,
            self.key.public_key().public_bytes_raw(),
            _pin(17),
            sha256(_META).hexdigest(),
        )
        self.now = _START
        self.access = zero.Access(_OWNER, _pin(9), _pin(19), 103, 104, _END, True)
        self.host = zero.Witness(
            self.binding, authority=lambda: self.access, clock=lambda: self.now
        )

    def frame(self, body: bytes) -> bytes:
        return self.key.sign(body) + body

    def open(self) -> None:
        data = zero.registration_message(self.binding, now=self.now)
        self.host.open(self.frame(data), metadata=_META)

    def send(self, step: str, pid: int = 101, **changes: object) -> zero.Step:
        data = zero.message(
            self.binding,
            _receipt(step, **changes),
            reader_pid=pid,
            now=self.now,
        )
        return self.host.accept(self.frame(data))


def test_read_key_preserves_sql_field_order_and_old_history_only() -> None:
    reg = _registration()
    for row in (
        reg,
        dict(reg, revision="r6ex0219", contract="gml-security-v188-standing-expired"),
        dict(
            reg, revision="r6su0218", contract="gml-security-v187-standing-successions"
        ),
        dict(reg, revision="r6tw0217", contract="gml-security-v186-standing-twelfth"),
        dict(reg, revision="r6el0216", contract="gml-security-v185-standing-eleventh"),
        dict(reg, revision="r6tn0215", contract="gml-security-v184-standing-tenth"),
        dict(reg, revision=_OLD[0], contract=_OLD[1]),
    ):
        flat = "zero-issued-v1/" + "/".join(map(str, row.values()))
        assert zero.read_key(row) == sha256(flat.encode()).hexdigest()
        if row is not reg:
            with pytest.raises(Unconfirmed, match="binding"):
                replace(_Pair().binding, registration=row)
    with pytest.raises(Unconfirmed):
        zero.read_key(dict(reversed(reg.items())))


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("revision", _OLD[0]),
        ("revision", "r6ex0219"),
        ("contract", "gml-security-v188-standing-expired"),
        ("revision", "r6su0218"),
        ("contract", "gml-security-v187-standing-successions"),
        ("revision", "r6tw0217"),
        ("contract", "gml-security-v186-standing-twelfth"),
        ("owner", str(UUID(int=102))),
        ("executor", _pin(8)),
        ("position", False),
        ("limits", "v3"),
        ("V_cap", 524289),
        ("D1_cap", 262145),
        ("D0_cap", True),
        ("cutoff", "2026-01-01T00:10:00.000001Z"),
        ("opens", "2026-01-01T00:00:00.000000"),
        ("unapproved", _pin(24)),
    ],
)
def test_unbound_registration(name: str, value: object) -> None:
    with pytest.raises(Unconfirmed):
        zero.read_key({**_registration(), name: value})


def test_original_receipt_and_session_separation() -> None:
    p = _Pair()
    p.registration["scope"] = _pin(65)
    p.open()
    for i, name in enumerate(("issued", "claimed", "taken")):
        p.now += timedelta(seconds=1)
        frame = p.send(name, pid=200 + i)
        assert frame.step == name
        assert frame.receipt == _receipt(name)
        assert frame.check == frame.receipt["check"]
        data = zero.message(p.binding, frame.receipt, reader_pid=101, now=p.now)
        assert p.access.session_pin.encode() not in data and _META not in data
        assert b"handle" not in data
        p.host.guard()
    for obj in (p.host, p.binding, p.access, frame):
        with pytest.raises(TypeError):
            pickle.dumps(obj)
        assert _pin(9) not in repr(obj)
    p.host.close()
    assert p.host.closed and p.host.failure is None
    with pytest.raises(Unconfirmed, match="closed"):
        p.send("taken")


@pytest.mark.parametrize("change", ["boot", "origin", "metadata", "cap", "signature"])
def test_verify_registration_before_issue(change: str) -> None:
    p = _Pair()
    b = p.binding
    payload = _META
    if change == "boot":
        b = replace(b, boot=_pin(25))
    elif change == "origin":
        b = replace(b, origin="https://other.example")
    elif change == "metadata":
        payload += b"!"
    elif change == "cap":
        b = replace(b, registration=dict(b.registration, V_cap=524287))
    data = p.frame(zero.registration_message(b, now=p.now))
    if change == "signature":
        data = data[1:]
    if change != "metadata":
        with pytest.raises(Unconfirmed, match="source"):
            zero.verify_source(p.binding, data)
        with pytest.raises(Unconfirmed, match="source"):
            p.host.open(data, metadata=payload)
        assert not p.host.closed and p.host.failure is None
        p.open()
        return
    assert zero.verify_source(p.binding, data) == "open"
    with pytest.raises(Unconfirmed, match="registration"):
        p.host.open(data, metadata=payload)
    assert p.host.closed and p.host.failure == "registration"
    with pytest.raises(Unconfirmed, match="closed"):
        p.open()
    assert p.host.failure == "registration"


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("handle", _pin(22)),
        ("position", False),
        ("step", "completed"),
        ("check", None),
        ("check", _pin(10)),
        ("issued", zero.read_key(_registration())),
        ("revoked", True),
        ("expired", True),
        ("taken", 1),
        ("claimed", False),
        ("completion", _pin(21)),
        ("result", {}),
        ("until", _START.isoformat()),
        ("scope", _pin(13)),
        ("request", str(UUID(int=90))),
    ],
)
def test_resigned_unusable_sql_receipt_still_rejected(key: str, value: object) -> None:
    p = _Pair()
    p.open()
    p.send("issued")
    p.send("claimed")
    packet = zero.message(p.binding, _receipt("taken"), reader_pid=101, now=p.now)
    parts = json.loads(packet)
    parts[-1][key] = value
    altered = json.dumps(parts, separators=(",", ":"), sort_keys=True).encode()
    with pytest.raises(Unconfirmed):
        p.host.accept(p.frame(altered))
    assert p.host.closed


@pytest.mark.parametrize("pid", [103, 104])
def test_operator_must_use_a_separate_connection(pid: int) -> None:
    p = _Pair()
    p.open()
    with pytest.raises(Unconfirmed, match="authority"):
        p.send("issued", pid=pid)


def test_order_and_different_check_for_projection() -> None:
    p = _Pair()
    with pytest.raises(Unconfirmed, match="order"):
        p.send("issued")
    p = _Pair()
    p.open()
    with pytest.raises(Unconfirmed, match="order"):
        p.send("claimed")
    p = _Pair()
    p.open()
    p.send("issued")
    with pytest.raises(Unconfirmed, match="issued"):
        p.send("claimed", issued=_pin(99))
    p = _Pair()
    p.open()
    p.send("issued")
    p.send("claimed")
    with pytest.raises(Unconfirmed, match="check"):
        p.send("taken", check=_pin(11))


def test_concurrent_handoff_releases_one_check_and_stops() -> None:
    p = _Pair()
    p.open()
    p.send("issued")
    barrier = Barrier(2, timeout=5)

    def consume() -> str:
        barrier.wait()
        try:
            return p.send("claimed").step
        except Unconfirmed:
            return "refused"

    with ThreadPoolExecutor(max_workers=2) as pool:
        calls = [pool.submit(consume) for _ in range(2)]
        assert sorted(f.result() for f in calls) == ["claimed", "refused"]
    assert p.host.closed and p.host.failure == "order"


def test_recheck_login_before_every_transition() -> None:
    base = _Pair().access
    for access in (
        replace(base, active=False),
        replace(base, owner=UUID(int=4)),
        replace(base, executor=_pin(13)),
        replace(base, session_pin=_pin(22)),
        replace(base, executor_pid=20),
        replace(base, live_pid=21),
        replace(base, cutoff=_START),
    ):
        p = _Pair()
        p.open()
        p.send("issued")
        p.access = access
        with pytest.raises(Unconfirmed):
            p.send("claimed")
        assert p.host.closed


def test_no_extension_by_clock_rollback_or_relaxing_earlier_cutoff(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tick = 20.0
    monkeypatch.setattr(zero, "monotonic", lambda: tick)
    for source in ("system", "local", "reversal"):
        p = _Pair()
        p.access = replace(p.access, cutoff=_START + timedelta(seconds=5))
        p.open()
        p.access = replace(p.access, cutoff=_END)
        if source == "system":
            p.now += timedelta(seconds=5)
        elif source == "local":
            tick += 5
        else:
            p.now -= timedelta(microseconds=1)
        with pytest.raises(Unconfirmed, match="deadline"):
            p.host.guard()
        assert p.host.failure == "deadline"


def test_unknown_authority_does_not_disclose_or_reopen() -> None:
    p = _Pair()

    def unavailable() -> zero.Access:
        raise RuntimeError("private fixture")

    p.host = zero.Witness(p.binding, authority=unavailable, clock=lambda: p.now)
    with pytest.raises(Unconfirmed, match="authority") as caught:
        p.open()
    assert caught.value.__context__ is None
    assert "private fixture" not in repr(caught.value)
    assert p.host.failure == "authority" and p.host.closed


def test_reject_pair_sequence_before_duplicate_field_can_disappear() -> None:
    p = _Pair()
    pairs = [("position", 2), *p.registration.items()]
    with pytest.raises(Unconfirmed, match="registration"):
        replace(p.binding, registration=json.loads(json.dumps(pairs)))
    wrapped = MappingProxyType(p.registration)
    copy = replace(p.binding, registration=wrapped)
    p.registration["position"] = 2
    assert copy.registration["position"] == 0


def test_foreign_or_forged_frame_cannot_stop_a_live_instance() -> None:
    p = _Pair()
    calls = 0

    def observe() -> zero.Access:
        nonlocal calls
        calls += 1
        return p.access

    p.host = zero.Witness(p.binding, authority=observe, clock=lambda: p.now)
    p.open()
    p.send("issued")

    def body(b: zero.Binding) -> bytes:
        return zero.message(b, _receipt("claimed"), reader_pid=101, now=p.now)

    legitimate = body(p.binding)
    other = replace(p.binding, boot=_pin(25))
    changed = replace(p.binding, registration=dict(p.registration, bundle=_pin(43)))
    for data in (
        _Pair().frame(legitimate),
        p.frame(body(other)),
        p.frame(body(changed)),
        p.frame(legitimate.replace(b"zero-readback-v1", b"zero-readback-v2")),
        p.frame(legitimate + b" "),
        p.frame(b"{}"),
        b"",
    ):
        with pytest.raises(Unconfirmed, match="source"):
            zero.verify_source(p.binding, data)
        with pytest.raises(Unconfirmed, match="source"):
            p.host.accept(data)
        assert not p.host.closed and p.host.failure is None and calls == 2
    data = p.frame(legitimate)
    assert zero.verify_source(p.binding, data) == "accept"
    assert p.host.accept(data).step == "claimed"
    assert p.send("taken").step == "taken"


def test_valid_source_does_not_grant_time_or_order() -> None:
    for reason in ("order", "deadline"):
        p = _Pair()
        p.open()
        step = "claimed" if reason == "order" else "issued"
        body = zero.message(p.binding, _receipt(step), reader_pid=101, now=p.now)
        data = p.frame(body)
        if reason == "deadline":
            p.now = _END
        assert zero.verify_source(p.binding, data) == "accept"
        with pytest.raises(Unconfirmed, match=reason):
            p.host.accept(data)
        assert p.host.closed and p.host.failure == reason
