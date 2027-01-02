"""Single-purpose messages for a pre-bound private choice receiver."""

from __future__ import annotations

import json
import re
from datetime import datetime, timedelta
from hashlib import sha256
from typing import TYPE_CHECKING
from uuid import UUID

from pydantic import TypeAdapter

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.services.experiment_turn import Unconfirmed

from .bff_session_runtime import canonical_origin
from .bff_standing_handoff import SelectionEvent
from .bff_standing_observer import Installation

if TYPE_CHECKING:
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

PATH = "/api/v1/standing/profile-choice"
MIME = "application/octet-stream"
_VERSION = "gml-post-choice-v1"
_MAX = 2048
_INSTALLATION = TypeAdapter(Installation)


def _pack(values: list[object]) -> bytes:
    return json.dumps(values, separators=(",", ":"), allow_nan=False).encode("ascii")


def boot_receipt(origin: str, public: str, plan: str, boot: str) -> str:
    """Non-secret comparison value for the independent operator readback."""
    fields = (public, plan, boot)
    if (
        not canonical_origin(origin)
        or not origin.startswith("https://")
        or ":" in origin.removeprefix("https://")
        or not all(type(v) is str and re.fullmatch("[a-f0-9]{64}", v) for v in fields)
        or len({*fields, "0" * 64}) != 4
    ):
        raise Unconfirmed()
    return sha256(_pack([_VERSION, origin, PATH, *fields])).hexdigest()


def commitment(binding: Installation) -> str:
    """Commit to the independent launch record without publishing its contents."""
    if type(binding) is not Installation:
        raise Unconfirmed()
    binding.check()
    w = binding.window
    if (
        not binding.pair_cycle
        or not binding.client_delivery
        or binding.intake is None
        or w.uses != ("name", "profile")
        or w.turns != 4
        or w.period_seconds != 600
    ):
        raise Unconfirmed()
    data = _INSTALLATION.dump_json(binding, warnings="error")
    return sha256(b"gml-choice-receiver-v1\0" + data).hexdigest()


def _message(
    pin: str,
    origin: str,
    number: int,
    challenge: str,
    parent: UUID,
    now: datetime,
    cutoff: datetime,
) -> bytes:
    require_utc(now)
    require_utc(cutoff)
    if (
        not now < cutoff <= now + timedelta(seconds=8)
        or not canonical_origin(origin)
        or not origin.startswith("https://")
        or type(number) is not int
        or number not in (2, 4)
        or type(parent) is not UUID
        or not parent.int
        or type(challenge) is not str
        or re.fullmatch("0[0-9a-f]{63}", challenge) is None
        or re.fullmatch("[0-9a-f]{64}", pin) is None
    ):
        raise Unconfirmed()
    return _pack(
        [
            _VERSION,
            origin,
            PATH,
            pin,
            number,
            challenge,
            str(parent),
            now.isoformat(),
            cutoff.isoformat(),
        ]
    )


def request_bytes(
    binding: Installation,
    origin: str,
    number: int,
    challenge: str,
    parent: UUID,
    now: datetime,
    *,
    cutoff: datetime,
) -> bytes:
    pin = commitment(binding)
    if not binding.window.starts <= now < cutoff <= binding.window.ends:
        raise Unconfirmed()
    return _message(pin, origin, number, challenge, parent, now, cutoff)


def verify_request(
    data: bytes, key: Ed25519PublicKey, pin: str, origin: str
) -> tuple[int, str, UUID, datetime, datetime]:
    """Authenticate the exact bytes before parsing. Never log the body."""
    try:
        if type(data) is not bytes or not 64 < len(data) <= _MAX:
            raise Unconfirmed()
        message = data[64:]
        key.verify(data[:64], message)
        _, _, _, _, number, challenge, task, stamp, end = json.loads(message)
        parent, issued = UUID(task), datetime.fromisoformat(stamp)
        cutoff = datetime.fromisoformat(end)
        if message == _message(pin, origin, number, challenge, parent, issued, cutoff):
            return number, challenge, parent, issued, cutoff
    except Exception:
        pass
    raise Unconfirmed()


def encode_reply(event: SelectionEvent, message: bytes) -> bytes:
    require_utc(event.witnessed)
    _, _, _, _, _, challenge, parent, _, _ = json.loads(message)
    if (
        challenge != event.challenge
        or parent != str(event.parent)
        or (event.game, event.candidate) not in event.pairs
    ):
        raise Unconfirmed()
    fields: list[object] = [
        sha256(message).hexdigest(),
        event.pairs,
        event.game,
        event.candidate,
        event.witnessed.isoformat(),
    ]
    if event.qualification is not None:
        if (
            type(event.qualification) is not str
            or not re.fullmatch("[0-9a-f]{64}", event.qualification)
            or event.qualification == "0" * 64
        ):
            raise Unconfirmed()
        fields.append(event.qualification)
    return _pack(fields)


def decode_reply(data: bytes, message: bytes) -> SelectionEvent:
    """TLS authenticates the service. Independently recheck the ordered receipt."""
    from .bff_standing_handoff import _valid

    try:
        if type(data) is not bytes or not 0 < len(data) <= _MAX:
            raise Unconfirmed()
        _, _, _, _, _, challenge, parent, _, _ = json.loads(message)
        _, rows, game, candidate, instant, *proof = json.loads(data)
        pairs = tuple(tuple(row) for row in rows)
        if _valid(pairs) and type(game) is int and type(candidate) is str:
            value = SelectionEvent(
                challenge,
                UUID(parent),
                pairs,
                game,
                candidate,
                datetime.fromisoformat(instant),
                proof[0] if proof else None,
            )
            if encode_reply(value, message) == data:
                return value
    except Exception:
        pass
    raise Unconfirmed()
