"""One signed READY notice per approved step. No task or lease authority."""

from __future__ import annotations

import json
import re
from datetime import datetime, timedelta
from hashlib import sha256

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.services.experiment_turn import Unconfirmed

from .bff_choice_presence import SIGNED_SECONDS
from .bff_tenth_wait import CONTINUATION_CYCLES, SUCCESSOR_CYCLES

# Decision 32500 narrows 29820. Each actual round still needs its own approval.
READY_CYCLES = (*(n for n in SUCCESSOR_CYCLES if n >= 31), *CONTINUATION_CYCLES)
PREFIX = b"gml-choice-ready-v1."


def message(receipt: str, step: int, issued: datetime, until: datetime) -> bytes:
    require_utc(issued)
    require_utc(until)
    if (
        type(receipt) is not str
        or not re.fullmatch("[0-9a-f]{64}", receipt)
        or receipt == "0" * 64
        or type(step) is not int
        or step not in (1, 4)
        or not timedelta() < until - issued <= timedelta(seconds=SIGNED_SECONDS)
    ):
        raise Unconfirmed()
    sequence = 1 if step == 1 else 2
    fields = [receipt, sequence, step, issued.isoformat(), until.isoformat()]
    return PREFIX + json.dumps(fields, separators=(",", ":")).encode("ascii")


def read(
    data: bytes, key: Ed25519PublicKey, receipt: str
) -> tuple[int, datetime, datetime]:
    """Authenticate first, then enforce the exact canonical form and binding."""
    try:
        if (
            type(data) is not bytes
            or not 64 < len(data) <= 512
            or not data.startswith(PREFIX, 64)
            or not isinstance(key, Ed25519PublicKey)
        ):
            raise Unconfirmed()
        body = data[64:]
        key.verify(data[:64], body)
        _, _, step, stamp, end = json.loads(body[len(PREFIX) :])
        issued, until = datetime.fromisoformat(stamp), datetime.fromisoformat(end)
        if body == message(receipt, step, issued, until):
            return step, issued, until
    except Exception:
        pass
    raise Unconfirmed()


def acknowledgement(message: bytes) -> bytes:
    return sha256(b"gml-choice-ready-accepted-v1." + message).digest()
