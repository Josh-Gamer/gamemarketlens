"""One Linux cleanup process. Its private socket has no listener or reconnect.

The web process provides the already bound service principal, session proof,
manifest, public client identifier and two scoped capabilities. The peer never
receives the Twitch client secret, operator login or the rest of the service
environment. It can only seal once, clean up and close. No key export.
"""

from __future__ import annotations

import contextlib
import os
import select
import socket
import struct
import subprocess
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
from time import monotonic, sleep
from uuid import UUID

from pydantic import SecretStr, TypeAdapter
from sqlalchemy import Engine

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
)
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.services.experiment_availability import Review
from game_market_intel.services.experiment_cleanup_agent import Status
from game_market_intel.services.experiment_turn import Unconfirmed
from game_market_intel.services.lookup_snapshot import Manifest
from game_market_intel.storage.postgresql.configuration import parse_postgresql_url
from game_market_intel.storage.postgresql.disposition_catalog import (
    CONTRACT as DISPOSITION,
)
from game_market_intel.storage.postgresql.engine import create_postgresql_engine
from game_market_intel.storage.postgresql.lookup_catalog import CONTRACT
from game_market_intel.storage.postgresql.product_observation_catalog import (
    CONTRACT as PRODUCT,
)
from game_market_intel.storage.postgresql.provider_catalog import CONTRACT as PROVIDER
from game_market_intel.storage.postgresql.search_catalog import CONTRACT as OBSERVED
from game_market_intel.storage.postgresql.standing_catalog import (
    CONTRACT as STANDING,
)

from .bff_application_database import admit_application_database
from .bff_lookup_cleanup import Cleaner
from .bff_lookup_exchange import Exchange, Grant
from .bff_lookup_register import Register
from .bff_lookup_store import Store

_MANIFEST = TypeAdapter(Manifest)
_STATUS = TypeAdapter(Status)
_CATALOGS = (CONTRACT, PROVIDER, OBSERVED, PRODUCT, STANDING, DISPOSITION)
_MAXIMUM = 131072


class _Session(Frozen):
    owner: UUID
    session: UUID
    contract: str
    credential_digest: str
    deadline: datetime
    policy: str
    idle: datetime | None


def _send(peer: socket.socket, data: bytes) -> None:
    if not 0 < len(data) <= _MAXIMUM:
        raise Unconfirmed()
    peer.sendall(struct.pack("!I", len(data)) + data)


def _read(peer: socket.socket, cap: int = _MAXIMUM) -> bytes:
    def exact(n: int) -> bytes:
        data = bytearray()
        while len(data) < n:
            chunk = peer.recv(n - len(data))
            if not chunk:
                raise Unconfirmed()
            data.extend(chunk)
        return bytes(data)

    n = int.from_bytes(exact(4))
    if not 0 < n <= cap:
        raise Unconfirmed()
    return exact(n)


def _wait_until(cleaner: Cleaner, *, reserve: int) -> float:
    view = cleaner.channel.register.store.current()
    expires = next(row.expires for row in view.facts if row.stage == "receiving")
    if expires is None:
        raise Unconfirmed()
    limit = min(expires, view.source_end or expires) if reserve else expires
    return max(0.0, min(300.0, (limit - view.at).total_seconds() - reserve))


def _armed(peer: socket.socket, channel: Exchange) -> None:
    # Queue time cannot consume a promise to accept a grant.
    peer.settimeout(100)
    expected = channel.register.store.manifest.order.clearance.encode("ascii")
    if _read(peer, 64) != expected:
        raise Unconfirmed()
    snapshot = channel.read()
    if (
        snapshot.journal.events[-1].phase != "reserved"
        or not snapshot.control.enabled
        or not snapshot.control.cleanup
    ):
        raise Unconfirmed()
    peer.settimeout(15)
    _send(peer, expected)


def _finished(peer: socket.socket, cleaner: Cleaner) -> bool:
    reserve = cleaner.channel.register.store.manifest.order.cleanup_seconds
    while True:
        wait = _wait_until(cleaner, reserve=reserve)
        if wait <= 0:
            return False
        if select.select([peer], [], [], min(wait, 0.5))[0]:
            peer.settimeout(min(wait, 0.5))
            return _read(peer, 6) == b"finish"


def _serve(peer: socket.socket, cleaner: Cleaner) -> None:
    _armed(peer, cleaner.channel)
    delivered = False
    try:
        use = cleaner.channel.register.store.manifest.clearance.decision.use
        measured = use in ("discovery", "reference")
        offset = 16 if measured else 12
        packet = _read(peer, 4096 + offset)
        seconds, size = struct.unpack("!QI", packet[:12])
        if not 0 < size <= 8192 or len(packet) <= offset:
            raise Unconfirmed()
        elapsed = int.from_bytes(packet[12:16], "big") if measured else None
        cleaner.accept(Grant(packet[offset:], seconds, size, elapsed))
        delivered = True
    except Exception:
        pass
    finally:
        packet = b""
    complete = False
    if delivered:
        try:
            _send(peer, b"sealed")
            complete = _finished(peer, cleaner)
        except Exception:
            pass
    # EOF, issuer termination and a lost seal acknowledgement all transfer
    # cleanup only. The journal and claim still have to authorize it.
    status = None
    with contextlib.suppress(Exception):
        status = cleaner.complete()
    if not status:
        # Retain uncertain revocation. This path only destroys after expiry.
        sleep(_wait_until(cleaner, reserve=0))
        cleaner.expire()
        raise Unconfirmed()
    if not complete:
        raise Unconfirmed()
    _send(peer, _STATUS.dump_json(status))


def _connect(peer: socket.socket) -> Engine:
    from .render_entry import CA_BUNDLE

    url = parse_postgresql_url(SecretStr(_read(peer, 8192).decode("utf8")))
    if (
        not url.host
        or not url.host.endswith(".neon.tech")
        or "-pooler" in url.host
        or url.query.get("sslmode") != "verify-full"
        or "sslrootcert" in url.query
    ):
        raise Unconfirmed()
    # The sterile child has no PGSSLROOTCERT. Use the same trusted root as
    # the Render parent without inheriting its environment or a caller's CA.
    pinned = url.update_query_dict({"sslrootcert": CA_BUNDLE})
    return create_postgresql_engine(pinned)


def _host(peer: socket.socket) -> None:
    peer.settimeout(15)
    first_frame = _read(peer)
    if first_frame == b"check-admission":
        engine = _connect(peer)
        try:
            if admit_application_database(engine, "authenticated") not in _CATALOGS:
                raise Unconfirmed()
        finally:
            engine.dispose()
        _send(peer, b"admitted")
        return
    manifest = _MANIFEST.validate_json(first_frame)
    manifest.verify()
    review = Review.model_validate_json(_read(peer))
    session = _Session.model_validate_json(_read(peer, 2048))
    proof = BusinessSessionAuthorization(
        session.owner,
        session.session,
        bytes.fromhex(session.credential_digest),
        session.deadline,
        session.policy,
        session.idle,
    )
    client = _read(peer, 255).decode("ascii")
    first, second = _read(peer, 32), _read(peer, 32)
    order = manifest.order
    if (
        sha256(first).hexdigest() != order.executor
        or sha256(second).hexdigest() != order.custodian
    ):
        raise Unconfirmed()
    engine = _connect(peer)
    try:
        contract = admit_application_database(engine, "authenticated")
        if contract not in _CATALOGS or contract != session.contract:
            raise Unconfirmed()
        db = Store(engine, proof, manifest, contract)
        channel = Exchange(Register(db), review, client)
        _send(peer, b"ready")
        _serve(peer, Cleaner(channel, first, second))
    finally:
        engine.dispose()


@dataclass(repr=False)
class Remote:
    peer: socket.socket
    process: subprocess.Popen[bytes]
    accepted: bool = False
    finished: bool = False
    armed_until: float | None = None

    def arm(self, clearance: str) -> None:
        if self.armed_until is not None or self.process.poll() is not None:
            raise Unconfirmed()
        self.armed_until = 0.0
        challenge = clearance.encode("ascii")
        start = monotonic()
        self.peer.settimeout(4)
        _send(self.peer, challenge)
        if _read(self.peer, 64) != challenge:
            raise Unconfirmed()
        self.peer.settimeout(30)
        # Reserve seven seconds for the four-second grant and transfer.
        self.armed_until = start + 8

    def live(self) -> bool:
        return (
            self.process.poll() is None
            and not select.select([self.peer], [], [], 0)[0]
            and not self.finished
        )

    def ready(self) -> bool:
        return (
            self.armed_until is not None
            and monotonic() < self.armed_until
            and self.live()
            and not self.accepted
        )

    def accept(self, grant: Grant) -> None:
        if self.accepted or self.finished or not 0 < len(grant.value) <= 4096:
            raise Unconfirmed()
        self.accepted = True
        frame = struct.pack("!QI", grant.lifetime, grant.received)
        if grant.elapsed_ms is not None:
            frame += struct.pack("!I", grant.elapsed_ms)
        _send(self.peer, frame + grant.value)
        if _read(self.peer, 6) != b"sealed":
            raise Unconfirmed()

    def complete(self) -> Status:
        if not self.accepted or self.finished:
            raise Unconfirmed()
        self.finished = True
        _send(self.peer, b"finish")
        result = _STATUS.validate_json(_read(self.peer, 1024))
        if result.stage != "destroyed" or not result.revoked or not result.destroyed:
            raise Unconfirmed()
        return result


def _start(
    peer: socket.socket,
    process: subprocess.Popen[bytes],
    channel: Exchange,
    first: bytes,
    second: bytes,
    authenticated: SecretStr,
) -> Remote:
    store = channel.register.store
    proof = store.proof
    store.manifest.verify()
    order = store.manifest.order
    if (
        parse_postgresql_url(authenticated) != store.engine.url
        or len(first) != 32
        or len(second) != 32
        or sha256(first).hexdigest() != order.executor
        or sha256(second).hexdigest() != order.custodian
        or admit_application_database(store.engine, "authenticated") != store.contract
    ):
        raise Unconfirmed()
    session = _Session(
        owner=proof.owner,
        session=proof.session,
        contract=store.contract,
        credential_digest=proof.credential_digest.hex(),
        deadline=proof.deadline,
        policy=proof.policy_version,
        idle=proof.idle_deadline,
    )
    peer.settimeout(30)
    _send(peer, _MANIFEST.dump_json(store.manifest))
    _send(peer, channel.review.model_dump_json().encode())
    _send(peer, session.model_dump_json().encode())
    _send(peer, channel.client.encode("ascii"))
    _send(peer, first)
    _send(peer, second)
    _send(peer, authenticated.get_secret_value().encode())
    if _read(peer, 5) != b"ready":
        raise Unconfirmed()
    return Remote(peer, process)


@contextlib.contextmanager
def _child() -> Iterator[tuple[socket.socket, subprocess.Popen[bytes]]]:
    """One sterile interpreter. Never kill a pending cleanup."""
    if not sys.platform.startswith("linux"):
        raise Unconfirmed()
    local, remote = socket.socketpair()
    with local, remote:
        process = subprocess.Popen(
            [sys.executable, "-I", "-B", "-m", __name__],
            stdin=remote.fileno(),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            close_fds=True,
            env={},
        )
        remote.close()
        try:
            yield local, process
        finally:
            local.close()
            if process.wait(timeout=45) != 0:
                raise Unconfirmed()


def check_admission(authenticated: SecretStr) -> None:
    """Held boot only. No session, token, custody capabilities or supplier."""
    with _child() as (peer, _):
        peer.settimeout(30)
        _send(peer, b"check-admission")
        _send(peer, authenticated.get_secret_value().encode())
        if _read(peer, 8) != b"admitted":
            raise Unconfirmed()


@contextlib.contextmanager
def launch(
    channel: Exchange, first: bytes, second: bytes, authenticated: SecretStr
) -> Iterator[Remote]:
    """Start before entering the short source lease."""
    with _child() as (local, process):
        yield _start(local, process, channel, first, second, authenticated)


def _main() -> None:
    try:
        if (
            sys.platform != "linux"
            or not sys.flags.isolated
            or not sys.dont_write_bytecode
        ):
            raise Unconfirmed()
        import resource

        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        with socket.socket(fileno=0) as control:
            _host(peer=control)
    except BaseException:
        os._exit(1)


if __name__ == "__main__":
    _main()
