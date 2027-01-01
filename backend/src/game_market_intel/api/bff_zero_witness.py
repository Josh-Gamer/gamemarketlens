"""One signed handoff for the restricted position-zero service.

The host supplies a verified launch binding, not values discovered on this
channel. Only the local witness signs. Its private key, the authenticated
session and the executor handle never cross the channel. No route or grant
is created here. SQL owns durable consumption and final independent readback.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from threading import Event, RLock
from time import monotonic
from types import MappingProxyType
from typing import Literal, Never
from uuid import UUID

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.services.experiment_turn import Unconfirmed

from .bff_session_runtime import canonical_origin

_CURRENT = ("r6rp0220", "gml-security-v189-standing-replacement")
_READABLE = (
    _CURRENT,
    ("r6ex0219", "gml-security-v188-standing-expired"),
    ("r6su0218", "gml-security-v187-standing-successions"),
    ("r6tw0217", "gml-security-v186-standing-twelfth"),
    ("r6el0216", "gml-security-v185-standing-eleventh"),
    ("r6tn0215", "gml-security-v184-standing-tenth"),
    ("r6pz0214", "gml-security-v183-position-zero"),
)
_ORDER = tuple(
    (
        "revision contract approval release deployment bundle owner request scope "
        "origin predecessor_seal ledger_pin issuer executor reader opens cutoff "
        "position track limits D0_cap D1_cap V_cap ballot_limit"
    ).split()
)
_RECEIPT = frozenset(
    (
        "position request scope release until step issued claimed taken completed "
        "revoked expired completion check result"
    ).split()
)
_STEPS = ("issued", "claimed", "taken")
MAX_FRAME = 4096


class _Rejected(Unconfirmed):
    """Fixed, non-sensitive rejection codes only."""


def _require(condition: bool, stage: str) -> None:
    if not condition:
        raise _Rejected(stage)


def _pin(value: object, width: int = 64) -> bool:
    return (
        type(value) is str
        and len(value) == width
        and re.fullmatch("[0-9a-f]+", value) is not None
        and value != "0" * width
    )


def _pid(value: object) -> bool:
    return type(value) is int and 0 < value < 2**31


def _utc(text: object) -> datetime:
    if type(text) is str:
        try:
            value = datetime.fromisoformat(text)
            require_utc(value)
            if text == value.isoformat(timespec="microseconds").replace("+00:00", "Z"):
                return value
        except ValueError:
            pass
    raise _Rejected("timestamp")


def read_key(registration: Mapping[str, object]) -> str:
    """SQL review_zero_receipt key from the independently verified pre-issue row."""
    r = registration
    _require(
        type(r) in (dict, MappingProxyType)
        and all(type(k) is str for k in r)
        and tuple(r) == _ORDER,
        "registration",
    )
    _require(
        (r["revision"], r["contract"]) in _READABLE
        and r["track"] == "protected"
        and r["limits"] == "v4"
        and type(r["position"]) is int
        and r["position"] == 0
        and all(type(r[k]) is str for k in (*_ORDER[:17], "track", "limits"))
        and _pin(r["release"], 40)
        and all(_pin(r[k]) for k in ("approval", "deployment", "bundle", *_ORDER[8:15]))
        and r["owner"] != r["request"]
        and r["executor"] not in (r["issuer"], r["reader"]),
        "registration",
    )
    for name in ("owner", "request"):
        text = str(r[name])
        _require(
            re.fullmatch("[a-f0-9]{8}(-[a-f0-9]{4}){3}-[a-f0-9]{12}", text) is not None
            and UUID(text).int != 0,
            "identity",
        )
    for name, limit in zip(_ORDER[-4:], (262144, 262144, 524288, 524288), strict=True):
        cap = r[name]
        _require(type(cap) is int and 0 < cap <= limit, "limit")
    span = _utc(r["cutoff"]) - _utc(r["opens"])
    _require(timedelta(0) < span <= timedelta(minutes=10), "interval")
    fields = ("zero-issued-v1", *(str(r[k]) for k in _ORDER))
    return sha256("/".join(fields).encode("ascii")).hexdigest()


class _Local:
    __slots__ = ()

    def __reduce__(self) -> Never:
        raise TypeError("Transient zero handoff.")


@dataclass(frozen=True, slots=True, repr=False)
class Binding(_Local):
    """Both hosts pin the origin, public key, fresh boot and approved metadata."""

    origin: str
    registration: Mapping[str, object]
    public_key: bytes
    boot: str
    metadata: str

    def __post_init__(self) -> None:
        # Never coerce a sequence of pairs (duplicate keys) into a registration.
        _require(type(self.registration) in (dict, MappingProxyType), "registration")
        snapshot = dict(self.registration)
        read_key(snapshot)
        r = MappingProxyType(snapshot)
        _require(
            (r["revision"], r["contract"]) == _CURRENT
            and canonical_origin(self.origin)
            and self.origin.startswith("https://")
            and ":" not in self.origin.removeprefix("https://")
            and type(self.public_key) is bytes
            and _pin(self.public_key.hex())
            and _pin(self.boot)
            and _pin(self.metadata)
            and len({self.boot, self.metadata, self.public_key.hex()}) == 3,
            "binding",
        )
        object.__setattr__(self, "registration", r)


@dataclass(frozen=True, slots=True, repr=False)
class Access(_Local):
    """Service-local fresh observation, including the earliest applicable cutoff."""

    owner: UUID
    executor: str
    session_pin: str
    executor_pid: int
    live_pid: int
    cutoff: datetime
    active: bool


@dataclass(frozen=True, slots=True, repr=False)
class Step(_Local):
    step: str
    check: str | None
    receipt: dict[str, object]


def _pack(values: object) -> bytes:
    return json.dumps(
        values, separators=(",", ":"), sort_keys=True, allow_nan=False
    ).encode("ascii")


def _envelope(binding: Binding, domain: str, now: datetime, *parts: object) -> bytes:
    require_utc(now)
    r = binding.registration
    _require(_utc(r["opens"]) <= now < _utc(r["cutoff"]), "deadline")
    stamp = now.isoformat(timespec="microseconds").replace("+00:00", "Z")
    data = _pack(
        (
            domain,
            stamp,
            binding.origin,
            binding.public_key.hex(),
            binding.boot,
            binding.metadata,
            *parts,
        )
    )
    _require(len(data) + 64 <= MAX_FRAME, "size")
    return data


def registration_message(binding: Binding, *, now: datetime) -> bytes:
    """Sign these bytes before issue. Preserve every typed SQL argument in order."""
    return _envelope(
        binding,
        "zero-registration-v1",
        now,
        tuple(binding.registration.items()),
    )


def message(
    binding: Binding,
    receipt: dict[str, object],
    *,
    reader_pid: int,
    now: datetime,
) -> bytes:
    """Sign only a freshly verified, committed, independent SQL observation."""
    r = binding.registration
    _require(type(receipt) is dict and receipt.keys() == _RECEIPT, "receipt")
    row = receipt.copy()
    step, check, issued = row["step"], row["check"], row["issued"]
    key = read_key(r)
    _require(
        _pid(reader_pid)
        and type(step) is str
        and step in _STEPS
        and _pin(issued)
        and issued != key
        and type(row["position"]) is int
        and row["position"] == 0
        and all(row[k] == r[k] for k in ("request", "scope", "release"))
        and row["claimed"] is (step != "issued")
        and row["taken"] is (step == "taken")
        and row["completed"] is row["expired"] is row["revoked"] is False
        and row["completion"] is row["result"] is None
        and (
            check is None
            if step == "issued"
            else _pin(check) and check not in (issued, key)
        ),
        "receipt",
    )
    until = row["until"]
    _require(
        type(until) is str
        and re.fullmatch(
            r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"
            r"(?:\.[0-9]{1,6})?(?:Z|\+00:00)",
            until,
        )
        is not None
        and datetime.fromisoformat(until) == _utc(r["cutoff"]),
        "receipt_deadline",
    )
    return _envelope(binding, "zero-readback-v1", now, key, reader_pid, row)


def verify_source(binding: Binding, data: bytes) -> Literal["open", "accept"]:
    """Check the sender before selecting a live host. No time or step admission."""
    try:
        if type(binding) is not Binding or type(data) is not bytes:
            raise _Rejected("source")
        if not 64 < len(data) <= MAX_FRAME:
            raise _Rejected("source")
        body = data[64:]
        key = Ed25519PublicKey.from_public_bytes(binding.public_key)
        key.verify(data[:64], body)
        parts = json.loads(body)
        if (
            type(parts) is list
            and parts[2:6]
            == [
                binding.origin,
                binding.public_key.hex(),
                binding.boot,
                binding.metadata,
            ]
            and body == _pack(parts)
        ):
            if (
                len(parts) == 7
                and parts[0] == "zero-registration-v1"
                and _pack(parts[6]) == _pack(tuple(binding.registration.items()))
            ):
                return "open"
            if (
                len(parts) == 9
                and parts[0] == "zero-readback-v1"
                and parts[6] == read_key(binding.registration)
            ):
                return "accept"
    except Exception:
        # No unauthenticated input may cancel a session or reach its authority.
        pass
    raise Unconfirmed("source")


def _now() -> datetime:
    return datetime.now(UTC)


class Witness(_Local):
    """One instance per reviewed launch. No replacement on a lost response.

    The service owns the original session and live guard. Call guard before
    each SQL operation. Close on expiry, revocation, uncertainty or completion
    even if no further frames arrive. Never return a Step to an HTTP client.
    """

    def __init__(
        self,
        binding: Binding,
        *,
        authority: Callable[[], Access],
        clock: Callable[[], datetime] = _now,
    ) -> None:
        self._lock = RLock()
        self._closed = Event()
        self._binding: Binding | None = binding
        self._authority: Callable[[], Access] | None = authority
        self._clock = clock
        self._last = self._signed = _utc(binding.registration["opens"])
        self._end = _utc(binding.registration["cutoff"])
        self._stop = monotonic() + 600
        self._identity: tuple[int, int, str] | None = None
        self._next = -1
        self._issued: object = None
        self._claimed: str | None = None
        self._failure: str | None = None

    @property
    def closed(self) -> bool:
        return self._closed.is_set()

    @property
    def failure(self) -> str | None:
        with self._lock:
            return self._failure

    def close(self) -> None:
        self._closed.set()
        with self._lock:
            self._binding = self._authority = self._identity = None
            self._issued = self._claimed = None

    def _current(self, binding: Binding, reader_pid: int | None) -> None:
        authority = self._authority
        if authority is None:
            raise Unconfirmed("closed")
        access = authority()
        r = binding.registration
        _require(
            type(access) is Access
            and access.active is True
            and type(access.owner) is UUID
            and str(access.owner) == r["owner"]
            and access.executor == r["executor"]
            and _pin(access.session_pin)
            and _pid(access.executor_pid)
            and _pid(access.live_pid)
            and access.executor_pid != access.live_pid
            and reader_pid not in (access.executor_pid, access.live_pid),
            "authority",
        )
        identity = (access.executor_pid, access.live_pid, access.session_pin)
        _require(self._identity in (None, identity), "changed")
        self._identity = identity
        require_utc(access.cutoff)
        self._end = min(self._end, access.cutoff)
        now = self._clock()
        require_utc(now)
        tick = monotonic()
        _require(
            not self.closed
            and max(self._signed, self._last) <= now < self._end
            and tick < self._stop,
            "deadline",
        )
        self._stop = min(self._stop, tick + (self._end - now).total_seconds())
        self._last = now

    def open(self, data: bytes, *, metadata: bytes) -> None:
        """Check the actual restricted metadata bytes before SQL issue."""
        with self._lock:
            self._receive("open", data, metadata=metadata)

    def guard(self) -> None:
        with self._lock:
            self._receive("guard", None)

    def accept(self, data: bytes) -> Step:
        with self._lock:
            result = self._receive("accept", data)
            if result is None:
                raise Unconfirmed("receipt")
            return result

    def _receive(
        self, action: str, data: bytes | None, *, metadata: bytes | None = None
    ) -> Step | None:
        binding = self._binding
        if binding is None or self.closed:
            raise Unconfirmed("closed")
        # Verify again at use, even if the host prefiltered the frame.
        if data is None and action != "guard":
            raise Unconfirmed("source")
        source = verify_source(binding, data) if data is not None else None
        stage = "order"
        try:
            if data is None:
                _require(self._next >= 0, stage)
                stage = "authority"
                self._current(binding, None)
                return None
            _require(action == source, stage)
            body = data[64:]
            stage = "frame"
            values = json.loads(body)
            signed = _utc(values[1])
            _require(signed >= self._signed, "order")
            self._signed = signed
            if action == "open":
                _require(self._next == -1, "order")
                _require(
                    type(metadata) is bytes
                    and bool(metadata)
                    and sha256(metadata).hexdigest() == binding.metadata
                    and body == registration_message(binding, now=signed),
                    "registration",
                )
                stage = "authority"
                self._current(binding, None)
                self._next = 0
                return None
            _require(0 <= self._next < len(_STEPS), "order")
            reader_pid, row = values[7:]
            _require(
                body == message(binding, row, reader_pid=reader_pid, now=signed),
                "receipt",
            )
            step, check = row["step"], row["check"]
            _require(step == _STEPS[self._next], "order")
            _require(self._issued in (None, row["issued"]), "issued")
            _require(step != "taken" or self._claimed != check, "check")
            stage = "authority"
            self._current(binding, reader_pid)
            self._issued = row["issued"]
            if step == "claimed":
                self._claimed = check
            self._next += 1
            return Step(step, check, row)
        except _Rejected as exc:
            stage = str(exc.args[0])
        except Exception:
            # No private exception text or chained traceback on this boundary.
            pass
        except BaseException:
            self._failure = stage
            self.close()
            raise
        self._failure = stage
        self.close()
        raise Unconfirmed(stage)
