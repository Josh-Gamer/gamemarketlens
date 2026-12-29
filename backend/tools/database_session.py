"""One process, one attested Neon target, one fresh connection per read."""

from __future__ import annotations

import asyncio
import os
import re
from contextlib import AbstractContextManager, nullcontext
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from time import monotonic
from typing import TYPE_CHECKING
from urllib.parse import unquote
from uuid import UUID
from weakref import WeakSet

import certifi
import psycopg

from tools.database_diagnostics import Denied, Outcome, Role, Stage, Trace, diagnose
from tools.database_plan import PAIRED, Authority, Purpose, Scope, digest
from tools.database_readback import CONTRACT, REVISION, readback
from tools.database_resolution import ResolutionChannel
from tools.project_credentials import _use

if TYPE_CHECKING:
    from tools.database_migration import Receipt, Upgrade


class Reason(StrEnum):
    """Reason for the independently measured setup budget."""

    DEFAULT = "default"
    CONNECT = "measured_connect"
    TLS = "measured_tls"
    WAKE = "observed_wake"


@dataclass(frozen=True, repr=False)
class Target:
    project: str
    branch: str
    host: str
    database: str
    migration: str
    operator: str
    owner: str

    def __post_init__(self) -> None:
        logins = {self.login(role) for role in Role}
        if (
            len(logins) != 3
            or not re.fullmatch(r"[a-z0-9-]{3,80}", self.project)
            or not re.fullmatch(r"br-[a-z0-9-]{3,80}", self.branch)
            or not re.fullmatch(
                r"ep-[a-z0-9-]{3,60}(?:\.[a-z0-9-]{1,63}){1,5}\.neon\.tech", self.host
            )
            or "pooler" in self.host
            or any(
                not re.fullmatch("[a-z_][a-z_0-9]{0,62}", s)
                for s in (*logins, self.database)
            )
        ):
            raise Denied

    def login(self, role: Role) -> str:
        return {
            Role.MIGRATION: self.migration,
            Role.OPERATOR: self.operator,
            Role.OWNER: self.owner,
        }[role]


@dataclass(frozen=True, repr=False, eq=False)
class Permit:
    target: Target
    role: Role
    until: datetime
    wait: int = 15
    reason: Reason = Reason.DEFAULT
    _end: float = field(init=False)
    _created: float = field(default_factory=monotonic, init=False)

    def __post_init__(self) -> None:
        if (
            not isinstance(self.role, Role)
            or self.until.tzinfo is not UTC
            or type(self.wait) is not int
            or self.wait not in (15, 20, 25, 30)
            or not isinstance(self.reason, Reason)
            or (self.wait == 15) != (self.reason is Reason.DEFAULT)
        ):
            raise Denied
        object.__setattr__(self, "_end", monotonic() + self._remaining())

    def _remaining(self) -> float:
        return (self.until - datetime.now(UTC)).total_seconds()

    def remaining(self) -> float:
        return min(self._remaining(), self._end - monotonic())


def _password(target: Target, role: Role, url: str) -> bytearray:
    # Do not feed secrets into urlsplit's process-wide cache or libpq's DSN
    # parser. Reconstruct the connection from the independently bound target.
    match = re.fullmatch(
        r"postgres(?:ql)?://"
        + re.escape(target.login(role))
        + r":((?:[A-Za-z0-9._~!$&'()*+,=;-]|%[0-9A-Fa-f]{2})+)@"
        + re.escape(target.host)
        + r"(?::5432)?/"
        + re.escape(target.database)
        + r"(?:\?([^#]+))?",
        url,
    )
    if not match:
        raise Denied
    seen: set[str] = set()
    for item in match[2].split("&") if match[2] else ():
        key = item.partition("=")[0]
        if key in seen or item not in (
            "sslmode=require",
            "sslmode=verify-full",
            "channel_binding=require",
        ):
            raise Denied
        seen.add(key)
    try:
        value = unquote(match[1], errors="strict")
    except UnicodeError:
        raise Denied from None
    if not value.isprintable() or len(value) > 1024:
        raise Denied
    return bytearray(value, "utf-8")


async def _address(
    host: str, environment: str, channel: ResolutionChannel | None = None
) -> str:
    if environment != "neon-production":
        raise Denied
    if channel is None:
        channel = ResolutionChannel.current()
    return await channel.resolve(host)


async def _open(
    permit: Permit, address: str, value: bytearray
) -> psycopg.AsyncConnection[tuple[object, ...]]:
    target = permit.target
    return await psycopg.AsyncConnection.connect(
        host=target.host,
        hostaddr=address,
        port=5432,
        dbname=target.database,
        user=target.login(permit.role),
        password=value.decode(),
        connect_timeout=permit.wait,
        sslmode="verify-full",
        sslrootcert=certifi.where(),
        sslcertmode="disable",
        gssencmode="disable",
        channel_binding="require",
        passfile=os.devnull,
        application_name="gml-independent-readback",
        autocommit=True,
        options="-c default_transaction_read_only=on -c search_path=pg_catalog "
        "-c statement_timeout=10000 -c lock_timeout=1500 "
        "-c idle_in_transaction_session_timeout=12000 -c transaction_timeout=70000",
    )


class Session:
    """No broker, external command source, credential getter or connection pool."""

    def __init__(
        self,
        target: Target,
        authority: Authority,
        *,
        upgrade: Upgrade | None = None,
        use_vault: bool = False,
    ) -> None:
        scope = authority.scope
        if scope.target_hash != digest(vars(target)):
            raise Denied
        if upgrade is None:
            if scope.purpose not in (Purpose.READ, *PAIRED) or (
                scope.revision,
                scope.contract,
            ) != (REVISION, CONTRACT):
                raise Denied
        else:
            from tools.database_migration import Upgrade

            if (
                type(upgrade) is not Upgrade
                or scope.environment != "isolated"
                or target.project != "isolated"
                or target.host != "ep-example.test.neon.tech"
                or not re.fullmatch("gmi_g16w_[a-f0-9]{12}", target.database)
                or target.branch != "br-" + target.database[-12:]
                or target.migration != "gmi_g16k_migration_" + target.database[-12:]
                or target.operator != "gmi_g16k_operator_" + target.database[-12:]
                or target.owner != "gmi_g16w_admin_" + target.database[-12:]
            ):
                raise Denied
            upgrade.validate(authority)
        if use_vault and scope.environment != "neon-production" and upgrade is None:
            raise Denied
        self._vault = use_vault
        self._blocked: set[Role] = set()
        self._upgrade = upgrade
        self._connected: set[UUID] = set()
        self.connect_traces: list[str] = []
        self.resolution = ResolutionChannel()
        self._authority = authority
        self._pid = os.getpid()
        self._target = target
        self._values: dict[Role, bytearray] = {}
        self._active: asyncio.Task[object] | None = None
        self._closed = False
        self._used: WeakSet[Permit] = WeakSet()
        self._switched = float("-inf")

    def adopt_rehearsal(self, scope: Scope, pin: str) -> Authority:
        """A separately authorized preflight. Never refresh the current permit."""
        self._check()
        if self._active or self._upgrade is None:
            raise Denied
        self._upgrade.validate(self._authority)
        self._authority = self._authority.next_rehearsal(self._target, scope, pin)
        return self._authority

    def adopt(self, pin: str) -> Authority:
        """Switch read plans without exposing any loaded role."""
        self._check()
        if self._active:
            raise Denied
        self._authority = self._authority.successor(self._target, pin)
        self._switched = monotonic()
        return self._authority

    def __getstate__(self) -> None:
        raise Denied

    def _check(self) -> None:
        if self._closed or os.getpid() != self._pid:
            raise Denied
        if self._authority.revoked:
            self.close()
            raise Denied

    def loaded(self, role: Role) -> bool:
        self._check()
        return role in self._values

    def supply(self, role: Role, url: str) -> None:
        self._check()
        if (
            self._vault
            or self._active
            or not isinstance(role, Role)
            or role in self._values
        ):
            raise Denied
        if role not in self._authority.scope.roles:
            raise Denied
        password = _password(self._target, role, url)
        if any(password == other for other in self._values.values()):
            password[:] = bytes(len(password))
            raise Denied
        self._values[role] = password

    def _access(self, role: Role) -> AbstractContextManager[bytearray]:
        self._check()
        if self._active is not asyncio.current_task() or role in self._blocked:
            raise Denied
        if self._vault:
            return _use(self._target, role)
        return nullcontext(self._values[role])

    def cancel(self) -> None:
        if self._active:
            self._active.cancel()

    def forget(self, role: Role) -> None:
        self.cancel()
        if self._vault:
            self._blocked.add(role)
        self._discard(role)

    def _discard(self, role: Role) -> None:
        value = self._values.pop(role, None)
        if value is not None:
            value[:] = bytes(len(value))

    def close(self) -> None:
        self._closed = True
        self._authority.revoke()
        self.cancel()
        for role in Role:
            self._discard(role)

    async def migrate(self, wait: int = 15, reason: Reason = Reason.DEFAULT) -> Receipt:
        """One fixed local rehearsal. No caller-provided adapter or SQL."""
        from tools.database_migration import Coordinator

        self._check()
        plan = self._upgrade
        if (
            plan is None
            or self._active
            or self._blocked
            or (not self._vault and set(self._values) != set(Role))
            or any(k.upper().startswith("PG") for k in os.environ)
        ):
            raise Denied
        plan.validate(self._authority)
        target = self._target
        Permit(target, Role.OWNER, self._authority.scope.valid_until, wait, reason)
        from tools.verification.offline_isolation import attest_offline_cli_guards

        attest_offline_cli_guards()
        # The fixed harness has its own test-only dependency tree.
        if TYPE_CHECKING:
            from collections.abc import Callable

            from tools.database_migration import Adapter

            FixtureAdapter: Callable[
                [
                    Target,
                    Authority,
                    Upgrade,
                    Callable[[Role, datetime], psycopg.Connection[tuple[object, ...]]],
                ],
                Adapter,
            ]
        else:
            from tools.verification.session_upgrade import FixtureAdapter

        def connect(
            role: Role, until: datetime
        ) -> psycopg.Connection[tuple[object, ...]]:
            self._check()
            if self._active is not asyncio.current_task() or (
                not self._vault and role not in self._values
            ):
                raise Denied
            ticket, step = self._authority.in_flight(target, role, until)
            if (
                ticket in self._connected
                or (until - datetime.now(UTC)).total_seconds() <= wait
            ):
                raise Denied
            self._connected.add(ticket)
            writing = step in ("pause", "restore", "upgrade")
            if writing and role is Role.OWNER:
                raise Denied
            trace = Trace(role, wait)
            trace.enter(Stage.CONNECT)
            try:
                # Only the attested loopback fixture. Never use a Neon endpoint
                # or the production connector in the offline namespace.
                with self._access(role) as password:
                    connection = psycopg.connect(
                        host="127.0.0.1",
                        hostaddr="127.0.0.1",
                        port=5432,
                        user=target.login(role),
                        dbname=target.database,
                        password=password.decode(),
                        connect_timeout=wait,
                        passfile=os.devnull,
                        options=(
                            "-c statement_timeout=10000 -c lock_timeout=1500 "
                            "-c idle_in_transaction_session_timeout=12000 "
                            "-c transaction_timeout=70000 "
                            "-c search_path=pg_catalog,public "
                            "-c default_transaction_read_only="
                            + ("off" if writing else "on")
                        ),
                    )
            except (psycopg.Error, OSError) as exc:
                trace.failure(exc)
                outcome, state = diagnose(exc, Stage.CONNECT)
                self.connect_traces.append(f"{reason} " + trace.finish(outcome, state))
                if outcome is Outcome.AUTH:
                    self.forget_after_authentication(role)
                raise Denied from None
            self.connect_traces.append(f"{reason} " + trace.finish(Outcome.OK, "-"))
            return connection

        self._active = asyncio.current_task()
        try:
            adapter = FixtureAdapter(target, self._authority, plan, connect)
            return await Coordinator(target, self._authority, plan, adapter).run()
        finally:
            self._active = None

    def forget_after_authentication(self, role: Role) -> None:
        if self._vault:
            self._blocked.add(role)
        self._discard(role)

    async def run(self, permit: Permit) -> str:
        self._check()
        if (
            self._upgrade is not None
            or permit.target is not self._target
            or self._active
            or permit.role in self._blocked
            or (not self._vault and permit.role not in self._values)
            or permit in self._used
            or permit._created <= self._switched
            or any(k.upper().startswith("PG") for k in os.environ)
            or psycopg.pq.version() < 180000
        ):
            raise Denied
        purpose = self._authority.scope.purpose
        paired = purpose in PAIRED
        ticket = self._authority.issue(
            self._target,
            permit.role,
            purpose,
            permit.until,
            PAIRED.get(purpose, "readback"),
        )
        inventory = None
        self._active = asyncio.current_task()
        trace = Trace(permit.role, permit.wait)
        self._used.add(permit)
        self.resolution.latest = None
        result, code = Outcome.OK, "-"
        try:
            if permit.remaining() <= permit.wait:
                raise TimeoutError
            async with asyncio.timeout(permit.remaining()):
                trace.enter(Stage.DNS)
                until = asyncio.get_running_loop().time() + permit.wait
                async with asyncio.timeout_at(until):
                    address = await _address(
                        self._target.host,
                        self._authority.scope.environment,
                        self.resolution,
                    )
                    self._check()
                    trace.enter(Stage.CONNECT)
                    self._authority.scope.check(
                        self._target, permit.role, purpose, permit.until
                    )
                    with self._access(permit.role) as password:
                        if (
                            asyncio.get_running_loop().time() >= until
                            or permit.remaining() <= 0
                        ):
                            raise TimeoutError
                        db = await _open(permit, address, password)
                try:
                    self._check()
                    info = db.info
                    if (
                        not db.pgconn.ssl_in_use
                        or info.host != self._target.host
                        or info.hostaddr != address
                        or info.port != 5432
                        or info.dbname != self._target.database
                        or info.user != self._target.login(permit.role)
                        or info.transaction_status != psycopg.pq.TransactionStatus.IDLE
                    ):
                        raise Denied
                    if permit.remaining() <= 0:
                        raise TimeoutError
                    inventory = await readback(db, permit.role, trace, purpose)
                finally:
                    await db.close()
            self._check()
            if permit.remaining() <= 0:
                raise TimeoutError
        except (Exception, asyncio.CancelledError) as exc:
            if isinstance(exc, TimeoutError) and permit.remaining() <= 0:
                result, code = Outcome.WINDOW, "-"
            else:
                result, code = diagnose(exc, trace.stage)
            if result is Outcome.AUTH:
                self.forget_after_authentication(permit.role)
        finally:
            self._active = None
        if result is not Outcome.OK:
            inventory = None
        elif paired:
            if inventory is None:
                result = Outcome.DENIED
            elif not all(map(all, inventory)):
                result = Outcome.INCOMPLETE
        self._authority.finish(ticket, result, inventory=inventory)
        report = f"{ticket.hex[:10]} {permit.reason} " + trace.finish(result, code)
        try:
            if self.resolution.latest is not None:
                return f"{report} dns_detail={self.resolution.latest!r}"
        except Exception:
            return report + " dns_detail=unknown"
        return report
