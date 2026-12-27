"""Bind a single blind failure to the independent reader's short-lived key."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from hashlib import sha256
from uuid import UUID, uuid5

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa

from game_market_intel.daily_product_usage import require_utc


def public_key(encoded: str) -> rsa.RSAPublicKey:
    if not re.fullmatch("[0-9a-f]{844}", encoded):
        raise ValueError("Invalid audit key.")
    der = bytes.fromhex(encoded)
    key = serialization.load_der_public_key(der)
    if (
        not isinstance(key, rsa.RSAPublicKey)
        or key.key_size != 3072
        or key.public_numbers().e != 65537
        or key.public_bytes(
            serialization.Encoding.DER,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        != der
    ):
        raise ValueError("Different audit key.")
    return key


@dataclass(frozen=True, slots=True, repr=False)
class Binding:
    ticket: UUID
    operation: UUID
    contact: UUID
    attempt: str
    fingerprint: str

    def label(self) -> bytes:
        if (
            not re.fullmatch("[a-f0-9]{32}", self.attempt)
            or not re.fullmatch("[a-f0-9]{64}", self.fingerprint)
            or not self.contact.int
            or len({self.ticket, self.contact, self.operation}) != 3
        ):
            raise ValueError("Invalid failure association.")
        return b"".join(
            (
                b"blind-failure-v1/",
                self.ticket.bytes,
                self.operation.bytes,
                self.contact.bytes,
                bytes.fromhex(self.attempt),
                bytes.fromhex(self.fingerprint),
            )
        )

    def scheme(self) -> padding.OAEP:
        return padding.OAEP(
            mgf=padding.MGF1(algorithm=hashes.SHA256()),
            algorithm=hashes.SHA256(),
            label=self.label(),
        )


@dataclass(frozen=True, slots=True, repr=False)
class SealedId:
    binding: Binding
    ciphertext: bytes


@dataclass(frozen=True, slots=True, repr=False)
class FailureAudit:
    """Issued only inside a verified successor Worker. No private key here."""

    ticket: UUID
    encoded: str
    until: datetime
    clock: Callable[[], datetime]
    write: Callable[[SealedId], None]
    authorize: Callable[[], None]
    _key: rsa.RSAPublicKey = field(init=False)

    def __post_init__(self) -> None:
        require_utc(self.until)
        object.__setattr__(self, "_key", public_key(self.encoded))

    def current(self) -> bool:
        self.authorize()
        now = self.clock()
        require_utc(now)
        return now < self.until

    def check(self, task: UUID | None, operation: UUID, slot: int | None) -> None:
        if (
            not self.current()
            or self.ticket != task
            or type(slot) is not int
            or not any(
                slot == 24 + (i - 1) % 9 + 9 * ((i - 1) // 18)
                and uuid5(self.ticket, f"blind-v1/{i}") == operation
                for i in range(4, 37)
            )
        ):
            raise PermissionError("Out-of-scope audit channel.")

    def seal(
        self, operation: UUID, contact: UUID, attempt: str, value: str
    ) -> SealedId:
        if not self.current() or not re.fullmatch("req_[A-Za-z0-9_-]{1,160}", value):
            raise ValueError("Unusable failure reference.")
        fingerprint = sha256(bytes.fromhex(self.encoded)).hexdigest()
        binding = Binding(self.ticket, operation, contact, attempt, fingerprint)
        ciphertext = self._key.encrypt(value.encode("ascii"), binding.scheme())
        return SealedId(binding, ciphertext)
