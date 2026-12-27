"""Read one SC172 failure in restricted local memory. No persistence or retries.

The caller supplies a dedicated Operator connection authorized to clear, live
permission to inspect, and an independent post-transaction ledger/row reader.
Only Receipt is suitable for reporting. A match is not a billing decision.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Callable
from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import datetime, timedelta
from hashlib import sha256
from hmac import compare_digest
from secrets import token_bytes
from threading import Lock
from typing import Literal
from uuid import UUID, uuid5

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from sqlalchemy.engine import Connection

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.services.experiment_panel_audit import Binding

_ROLE = """
SELECT current_user = session_user AND NOT pg_catalog.pg_is_in_recovery()
 AND pg_catalog.current_setting('transaction_isolation')='read committed'
 AND pg_catalog.pg_current_xact_id_if_assigned() IS NULL
 AND r.rolcanlogin AND NOT (r.rolsuper OR r.rolreplication OR r.rolbypassrls
                            OR r.rolcreaterole OR r.rolcreatedb)
 AND (SELECT count(*) = 1 AND bool_and(g.rolname='gmi_operator_runtime'
      AND m.inherit_option AND NOT m.admin_option AND NOT m.set_option)
      FROM pg_catalog.pg_auth_members m JOIN pg_catalog.pg_roles g ON g.oid=m.roleid
      WHERE m.member=r.oid)
FROM pg_catalog.pg_roles r WHERE r.rolname=session_user
"""
_TAKE = "SELECT attempt,opaque,cutoff FROM gmi.take_panel_failure(%s,%s,%s,%s,%s,%s)"
_ERASE = "SELECT count(*) FROM gmi.take_panel_failure(%s,%s,%s,%s,%s,true)"
_PREFIX = b"panel-witness-v2/"
type Connect = Callable[[], AbstractContextManager[Connection]]
type Commit = Literal["not_attempted", "unknown", "acknowledged"]


@dataclass(frozen=True, slots=True, repr=False)
class Target:
    ticket: UUID
    operation: UUID
    contact: UUID
    attempt: str | None
    provider_tag: str | None
    cutoff: datetime

    def valid(self) -> bool:
        require_utc(self.cutoff)
        ids = (self.ticket, self.operation, self.contact)
        return (
            all(type(i) is UUID and i.int for i in ids)
            and len(set(ids)) == 3
            and any(
                self.operation == uuid5(self.ticket, f"blind-v1/{i}")
                for i in range(4, 37)
            )
        )


@dataclass(frozen=True, slots=True, repr=False)
class Clearance:
    """Fresh independent observation, including all original ledger checks."""

    ticket: UUID
    operation: UUID
    contact: UUID
    attempt: str
    cutoff: datetime
    fingerprint: str
    reader: str
    queued: datetime
    cleared: datetime | None
    empty: bool
    books_match: bool

    def confirms(self, t: Target, fingerprint: str, reader: str) -> bool:
        if self.cleared is None:
            return False
        require_utc(self.cleared)
        return (
            self.empty is True
            and self.queued <= self.cleared
            and self.bound(t, fingerprint, reader)
        )

    def bound(self, t: Target, fingerprint: str, reader: str) -> bool:
        for at in (self.queued, self.cutoff):
            require_utc(at)
        return (
            self.books_match is True
            and (self.ticket, self.operation, self.contact, self.cutoff)
            == (t.ticket, t.operation, t.contact, t.cutoff)
            and _tagged(self.attempt)
            and (t.attempt is None or self.attempt == t.attempt)
            and self.fingerprint == fingerprint
            and self.reader == reader
            and self.queued < self.cutoff <= self.queued + timedelta(days=1)
        )


@dataclass(frozen=True, slots=True)
class Receipt:
    status: str
    commit: Commit
    verified_clear: bool


def _tagged(value: object) -> bool:
    return type(value) is str and re.fullmatch("[0-9a-f]{32}", value) is not None


def _wipe(value: bytearray) -> None:
    value[:] = b"\0" * len(value)


def _private_der(key: rsa.RSAPrivateKey) -> bytes:
    return key.private_bytes(
        serialization.Encoding.DER,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    )


class Witness:
    """One local attempt. The SQL singleton enforces uniqueness across processes."""

    __slots__ = (
        "_encoded",
        "_fingerprint",
        "_reader",
        "_private",
        "_portable",
        "_can_export_cleanup",
        "_lock",
    )

    @property
    def encoded(self) -> str:
        return self._encoded

    @property
    def fingerprint(self) -> str:
        return self._fingerprint

    @property
    def reader(self) -> str:
        return self._reader

    def __init__(self, key: rsa.RSAPrivateKey, proof: bytearray, *, portable: bool):
        public = key.public_key().public_bytes(
            serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo
        )
        self._encoded = public.hex()
        self._fingerprint = sha256(public).hexdigest()
        self._reader = sha256(sha256(proof).digest()).hexdigest()
        self._can_export_cleanup = portable
        self._private: tuple[rsa.RSAPrivateKey, bytearray] | None = key, proof
        self._portable = portable
        self._lock = Lock()

    def _claim(self) -> tuple[rsa.RSAPrivateKey, bytearray] | None:
        with self._lock:
            private, self._private = self._private, None
            return private

    def close(self) -> None:
        private = self._claim()
        if private:
            _wipe(private[1])

    def transfer_cleanup(self, protect: Callable[[memoryview], None]) -> None:
        """Export the independent erase-only token once, before transfer()."""
        with self._lock:
            if not self._can_export_cleanup or self._private is None:
                raise ValueError("Cleanup transfer unavailable.")
            self._can_export_cleanup = False
            token = bytearray(sha256(self._private[1]).digest())
        try:
            with memoryview(token) as view:
                protect(view)
            return
        except Exception:
            pass
        finally:
            _wipe(token)
        raise ValueError("Cleanup protection failed.")

    def transfer(self, protect: Callable[[memoryview], None]) -> None:
        """Move initial reader material once to the host's memory protector."""
        if not self._portable or (private := self._claim()) is None:
            raise ValueError("Witness transfer unavailable.")
        data = bytearray(_PREFIX)
        try:
            data.extend(private[1])
            data.extend(_private_der(private[0]))
            with memoryview(data) as view:
                protect(view)
            return
        except Exception:
            pass
        finally:
            _wipe(private[1])
            _wipe(data)
        raise ValueError("Witness protection failed.")

    def consume(
        self,
        target: Target,
        *,
        connect: Connect,
        authorize: Callable[[Target], bool],
        readback: Callable[[Target], Clearance | None],
        clock: Callable[[], datetime],
        destroy: bool = False,
    ) -> Receipt:
        """Take or erase once. Never restore an attempted token on any error."""
        private = self._claim()
        if private is None:
            return Receipt("spent", "not_attempted", False)
        key, proof = private

        def permitted() -> bool:
            try:
                if (
                    destroy is not False
                    or not _tagged(target.attempt)
                    or not _tagged(target.provider_tag)
                    or authorize(target) is not True
                ):
                    return False
                now = clock()
                require_utc(now)
                return now < target.cutoff
            except Exception:
                return False

        return _Relay(self.fingerprint, self.reader).run(
            target, proof, connect, readback, key=key, permitted=permitted
        )


@dataclass(frozen=True, slots=True, repr=False)
class _Relay:
    fingerprint: str
    reader: str

    def run(
        self,
        target: Target,
        proof: bytearray,
        connect: Connect,
        readback: Callable[[Target], Clearance | None],
        *,
        key: rsa.RSAPrivateKey | None = None,
        permitted: Callable[[], bool] = lambda: False,
        before: Clearance | None = None,
    ) -> Receipt:
        stage = "target"
        commit: Commit = "not_attempted"
        failure = None
        row = None
        erase = True
        try:
            if type(target) is not Target or not target.valid():
                return Receipt(stage, commit, False)
            stage = "operator"
            with connect() as db:
                if (
                    db.engine.hide_parameters is not True
                    or db.engine.echo
                    or db.engine.logger.isEnabledFor(logging.INFO)
                    or db.in_transaction()
                    or getattr(db.connection.driver_connection, "autocommit", None)
                    is not False
                    or db.exec_driver_sql(_ROLE).scalar_one() is not True
                ):
                    return Receipt(stage, commit, False)
                erase = key is None or not permitted()
                subject = target.ticket, target.operation, target.contact
                if erase and key is not None:
                    proof[:] = sha256(proof).digest()
                args = (*subject, self.fingerprint, memoryview(proof))
                if erase:
                    stage = "erase"
                    if db.exec_driver_sql(_ERASE, args).scalar_one() != 0:
                        raise ValueError("Unexpected cleanup output.")
                else:
                    stage = "take"
                    row = db.exec_driver_sql(_TAKE, (*args, False)).one_or_none()
                stage = "commit"
                commit = "unknown"
                db.commit()
                commit = "acknowledged"
                stage = "close"
        except Exception:
            if stage == "target":
                return Receipt(stage, commit, False)
            failure = stage
        finally:
            _wipe(proof)

        verified = False
        try:
            evidence = readback(target)
            if type(evidence) is Clearance:
                verified = evidence.confirms(
                    target, self.fingerprint, self.reader
                ) and (before is None or evidence.queued == before.queued)
        except Exception:
            evidence = None
        if failure or commit != "acknowledged":
            return Receipt(failure or "commit", commit, verified)
        if not verified or evidence is None:
            return Receipt("unconfirmed", commit, False)
        if row is None:
            return Receipt("cleared", commit, True)
        if (
            key is None
            or erase
            or evidence.cleared is None
            or evidence.cleared >= target.cutoff
            or not permitted()
        ):
            return Receipt("withheld", commit, True)
        try:
            attempt, opaque, cutoff = row
            require_utc(cutoff)
            if (
                attempt != target.attempt
                or cutoff != target.cutoff
                or type(opaque) is not bytes
                or len(opaque) != 384
            ):
                return Receipt("binding", commit, True)
            binding = Binding(
                target.ticket,
                target.operation,
                target.contact,
                attempt,
                self.fingerprint,
            )
            matches = _matches(key, binding, opaque, target.provider_tag)
        except Exception:
            return Receipt("binding", commit, True)
        if not permitted():
            return Receipt("withheld", commit, True)
        return Receipt("matched" if matches else "mismatch", commit, True)


def _matches(
    key: rsa.RSAPrivateKey, binding: Binding, opaque: bytes, expected: str | None
) -> bool:
    """Check the independently observed wire tag without returning the ID."""
    value = bytearray(key.decrypt(opaque, binding.scheme()))
    try:
        if not expected or not re.fullmatch(rb"req_[A-Za-z0-9_-]{1,160}", value):
            return False
        operation = sha256(
            f"panel-http-v1/operation/{binding.operation}".encode("ascii")
        ).hexdigest()[:32]
        digest = sha256(f"panel-http-v1/provider/{operation}/".encode("ascii"))
        digest.update(value)
        return compare_digest(digest.hexdigest()[:32], expected)
    finally:
        _wipe(value)


def cleanup(
    target: Target,
    token: bytearray,
    *,
    fingerprint: str,
    reader: str,
    connect: Connect,
    readback: Callable[[Target], Clearance | None],
) -> Receipt:
    """After fencing the reader, reconcile first. This path has no decryption key."""
    if type(token) is not bytearray:
        return Receipt("token", "not_attempted", False)
    stage = "token"
    try:
        if (
            len(token) != 32
            or not any(token)
            or type(fingerprint) is not str
            or not re.fullmatch("[0-9a-f]{64}", fingerprint)
            or fingerprint in ("0" * 64, reader)
            or type(reader) is not str
            or not compare_digest(sha256(token).hexdigest(), reader)
        ):
            return Receipt(stage, "not_attempted", False)
        stage = "target"
        if type(target) is not Target or not target.valid():
            return Receipt(stage, "not_attempted", False)
        stage = "reconcile"
        prior = readback(target)
        if type(prior) is not Clearance or not prior.bound(target, fingerprint, reader):
            return Receipt(stage, "not_attempted", False)
        if prior.confirms(target, fingerprint, reader):
            return Receipt("already_cleared", "not_attempted", True)
        if prior.cleared is not None or prior.empty is not False:
            return Receipt(stage, "not_attempted", False)
        return _Relay(fingerprint, reader).run(
            target, token, connect, readback, before=prior
        )
    except Exception:
        return Receipt(stage, "not_attempted", False)
    finally:
        _wipe(token)


def create() -> Witness:
    key = rsa.generate_private_key(key_size=3072, public_exponent=65537)
    return Witness(key, bytearray(token_bytes(32)), portable=True)


def restore(payload: bytearray, *, fingerprint: str, reader: str) -> Witness:
    """Consume host-unprotected bytes against two independently pinned digests."""
    if type(payload) is not bytearray:
        raise ValueError("Mutable witness buffer required.")
    proof = bytearray()
    try:
        if not (payload.startswith(_PREFIX) and 1024 < len(payload) < 4096):
            raise ValueError
        split = len(_PREFIX) + 32
        proof = payload[len(_PREFIX) : split]
        with memoryview(payload)[split:] as der:
            key = serialization.load_der_private_key(der, password=None)
            if (
                not isinstance(key, rsa.RSAPrivateKey)
                or key.key_size != 3072
                or key.public_key().public_numbers().e != 65537
                or not compare_digest(_private_der(key), der)
            ):
                raise ValueError
        witness = Witness(key, proof, portable=False)
        if compare_digest(witness.fingerprint, fingerprint) and compare_digest(
            witness.reader, reader
        ):
            proof = bytearray()
            return witness
    except Exception:
        pass
    finally:
        _wipe(payload)
        _wipe(proof)
    raise ValueError("Witness verification failed.")
