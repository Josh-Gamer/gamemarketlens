"""Short independently privileged transactions around lock-free supplier I/O."""

from __future__ import annotations

import asyncio
import sys
from datetime import UTC, datetime
from time import monotonic
from typing import Any, Literal
from uuid import UUID, uuid4

from pydantic import SecretStr

from game_market_intel.authentication.password_revalidation import (
    CHECK_SECONDS,
    AbsentPasswordObservation,
    ManagementConfiguration,
    ManagementPasswordClient,
    PasswordEvidenceUnavailable,
    PasswordRevalidationUnavailable,
)
from game_market_intel.authentication.password_revalidation_capacity import permit_delay
from game_market_intel.storage.postgresql import (
    password_revalidation_diagnostics as diagnostics,
)
from game_market_intel.storage.postgresql.configuration import parse_postgresql_url


class PasswordRevalidationGateway:
    """No engine pool, retained DB lock, retry, detached worker or raw profile."""

    def __init__(
        self,
        url: SecretStr,
        configuration: ManagementConfiguration,
        client: ManagementPasswordClient,
        *,
        shared_probe: bool = False,
    ) -> None:
        if type(shared_probe) is not bool:
            raise ValueError("Password probe capability must be explicit.")
        self._shared_probe = shared_probe
        parsed = parse_postgresql_url(url)
        self._parameters: dict[str, Any] = {
            "host": parsed.host,
            "port": parsed.port or 5432,
            "dbname": parsed.database,
            "user": parsed.username,
            "password": parsed.password,
            "connect_timeout": 5,
            "sslmode": parsed.query.get("sslmode", "require"),
            "options": "-c statement_timeout=2000 -c lock_timeout=1000",
        }
        self._configuration = configuration
        self._client = client
        self._closed = False

    def __repr__(self) -> str:
        return "PasswordRevalidationGateway()"

    def close(self) -> None:
        self._closed = True
        self._client.close()

    async def _command(self, sql: str, values: tuple[object, ...]) -> object:
        from psycopg import AsyncConnection, Error

        from game_market_intel.authentication.business_session import (
            SessionAuthorizationRequired,
        )

        connection = None
        trace = diagnostics.current()

        async def transaction() -> object:
            nonlocal connection
            # Each command is exactly one atomic SQL function call. Let its
            # implicit transaction finish server-side before the result arrives;
            # a CPU-busy application must not retain the tenant mutex while it
            # schedules a separate COMMIT. Unknown results still never retry.
            trace.step("connect")
            connection = await AsyncConnection.connect(
                **self._parameters, autocommit=True
            )
            if self._closed:
                raise PasswordRevalidationUnavailable()
            trace.step("execute")
            cursor = await connection.execute(sql, values)
            trace.step("fetch")
            row = await cursor.fetchone()
            if row is None:
                raise PasswordRevalidationUnavailable()
            result: object = row[0]
            return result

        work = asyncio.create_task(transaction())
        failed = False
        refused = False

        async def release() -> None:
            if connection is None:
                return
            try:
                if not work.done():
                    # Spend only the reserved budget on server cancellation.
                    async with asyncio.timeout(0.075):
                        await connection.cancel_safe(timeout=0.05)
                        await asyncio.wait({work}, timeout=0.02)
            except Exception:
                pass
            finally:
                # A second cancellation cannot skip either unregister or close.
                try:
                    if not connection.closed:
                        loop = asyncio.get_running_loop()
                        socket = connection.pgconn.socket
                        try:
                            loop.remove_reader(socket)
                        except Exception as reader_error:
                            trace.failure(reader_error)
                            raise
                        finally:
                            loop.remove_writer(socket)
                except Exception as selector_error:
                    trace.failure(selector_error)
                    raise
                finally:
                    await connection.close()

        try:
            # asyncio.wait never propagates caller cancellation into psycopg.
            await asyncio.wait({work})
            result = work.result()
            # Keep a definitive refusal even if releasing its connection fails.
            refused = (
                trace.operation in {"probe", "claim"}
                and type(result) is dict
                and result == {"outcome": "invalid_session"}
            )
            if refused:
                trace.step("result")
                trace.failure(SessionAuthorizationRequired())
        except BaseException as error:
            failed = True
            # A completed driver error can precede the caller's cancellation.
            first = work.exception() if work.done() and not work.cancelled() else None
            trace.failure(first if first is not None else error)
            if not isinstance(error, Error):
                raise
            if error.sqlstate == "GM401":
                raise SessionAuthorizationRequired() from None
            raise PasswordRevalidationUnavailable() from None
        finally:
            trace.step("cleanup")
            try:
                await release()
            except (Exception, asyncio.CancelledError) as cleanup:
                if not failed and (
                    not refused or isinstance(cleanup, asyncio.CancelledError)
                ):
                    failed = True
                    trace.failure(cleanup)
                    raise
            finally:
                if not work.done():
                    work.cancel()
                try:
                    await asyncio.gather(work, return_exceptions=True)
                except (Exception, asyncio.CancelledError) as drain:
                    if not failed and (
                        not refused or isinstance(drain, asyncio.CancelledError)
                    ):
                        trace.failure(drain)
                        raise
        trace.step("result")
        return result

    async def _claim(self, values: tuple[object, ...], deadline: float) -> object:
        if monotonic() >= deadline:
            raise PasswordRevalidationUnavailable()
        trace = diagnostics.current()
        if self._shared_probe:
            trace.enter("probe")
            result = await self._command(
                "SELECT gmi.check_password_revalidation(%s,%s,%s,%s,%s)", values
            )
            if monotonic() >= deadline:
                raise PasswordRevalidationUnavailable()
            if (
                type(result) is not dict
                or result.keys() != {"outcome"}
                or type(result["outcome"]) is not str
            ):
                raise PasswordRevalidationUnavailable()
            if result["outcome"] in {
                "fresh",
                "disabled",
                "invalid_session",
                "unavailable",
            }:
                return result
            if result["outcome"] != "claim_required":
                raise PasswordRevalidationUnavailable()
            # The read-only probe transaction has ended. Recheck all guards in
            # the existing atomic claim; never upgrade a held shared mutex.
        joined: str | None = None
        while True:
            if monotonic() >= deadline:
                raise PasswordRevalidationUnavailable()
            trace.enter("claim")
            result = await self._command(
                "SELECT gmi.claim_password_revalidation(%s,%s,%s,%s,%s)", values
            )
            if monotonic() >= deadline:
                raise PasswordRevalidationUnavailable()
            if type(result) is not dict or result.get("outcome") != "pending":
                # A waiter never takes over an uncertain request or starts new I/O.
                if (
                    joined is not None
                    and type(result) is dict
                    and result.get("outcome") == "claimed"
                ):
                    raise PasswordRevalidationUnavailable()
                return result
            if result.keys() != {"outcome", "request_id", "deadline"}:
                raise PasswordRevalidationUnavailable()
            UUID(result["request_id"])
            if joined is not None and joined != result["request_id"]:
                raise PasswordRevalidationUnavailable()
            joined = result["request_id"]
            remaining = (
                datetime.fromisoformat(result["deadline"]) - datetime.now(UTC)
            ).total_seconds()
            deadline = min(deadline, monotonic() + remaining)
            if deadline <= monotonic():
                raise PasswordRevalidationUnavailable()
            # Every poll rechecks this waiter's own session and current identity.
            trace.step("wait")
            await asyncio.sleep(min(0.25, deadline - monotonic()))

    async def ensure_async(self, owner: UUID) -> None:
        with diagnostics.monitoring() as trace:
            await self._ensure(owner, trace)

    async def _ensure(self, owner: UUID, trace: diagnostics.Check) -> None:
        if type(owner) is not UUID or self._closed:
            raise PasswordRevalidationUnavailable()
        from game_market_intel.authentication.business_session import (
            SessionAuthorizationRequired,
        )
        from game_market_intel.authentication.password_revalidation_scope import (
            check_deadline,
            checking_session,
        )

        proof = checking_session()
        if proof is not None and proof[0] != owner:
            raise SessionAuthorizationRequired()
        request = uuid4()
        deadline = check_deadline(CHECK_SECONDS)
        trace.outer = deadline
        remaining = deadline - monotonic() - 0.1
        if remaining <= 0:
            raise PasswordRevalidationUnavailable()
        try:
            async with asyncio.timeout(remaining) as timer:
                trace.timer = timer
                claim = await self._claim(
                    (
                        owner,
                        request,
                        self._configuration.client_id,
                        proof[1] if proof else None,
                        proof[2] if proof else None,
                    ),
                    deadline,
                )
                if claim == {"outcome": "invalid_session"}:
                    raise SessionAuthorizationRequired()
                if type(claim) is not dict:
                    raise PasswordRevalidationUnavailable()
                if claim in ({"outcome": "disabled"}, {"outcome": "fresh"}):
                    return
                if claim.get("outcome") == "confirm" and claim.keys() == {
                    "outcome",
                    "request_id",
                }:
                    trace.enter("confirm")
                    confirmed = await self._command(
                        "SELECT gmi.confirm_password_revalidation(%s)",
                        (UUID(claim["request_id"]),),
                    )
                    if confirmed is True:
                        return
                    raise PasswordRevalidationUnavailable()
                absence_enabled = claim.get("absence_enabled", False)
                keys = {
                    "outcome",
                    "subject",
                    "issuer",
                    "started_at",
                    "deadline",
                    "valid_until",
                }
                if "absence_enabled" in claim:
                    keys.add("absence_enabled")
                if (
                    type(absence_enabled) is not bool
                    or claim.keys() != keys
                    or claim["outcome"] != "claimed"
                    or claim["issuer"] != self._configuration.issuer
                    or type(claim["subject"]) is not str
                ):
                    raise PasswordRevalidationUnavailable()
                remaining = (
                    datetime.fromisoformat(claim["deadline"]) - datetime.now(UTC)
                ).total_seconds()
                deadline = min(deadline, monotonic() + remaining)

                async def permit(kind: Literal["token", "user"]) -> None:
                    while monotonic() < deadline:
                        trace.enter("permit")
                        result = await self._command(
                            "SELECT gmi.permit_password_revalidation(%s,%s)",
                            (request, kind),
                        )
                        delay = permit_delay(result, kind)
                        if monotonic() >= deadline:
                            raise PasswordRevalidationUnavailable()
                        if delay is None:
                            trace.enter("observe")
                            return
                        if delay >= deadline - monotonic():
                            raise PasswordRevalidationUnavailable()
                        # Only an explicit no-charge wait can be repeated.
                        # Unknown commits, exhaustion and HTTP failures never retry.
                        trace.step("wait")
                        await asyncio.sleep(delay)
                    raise PasswordRevalidationUnavailable()

                trace.enter("observe")
                observed = await self._client.observe(
                    claim["subject"], deadline=deadline, permit=permit
                )
                if isinstance(observed, AbsentPasswordObservation):
                    if not absence_enabled:
                        # Predecessors receive only their original numeric wire.
                        raise PasswordRevalidationUnavailable()
                    reset, value, cutoff = None, None, None
                else:
                    reset = observed.reset_text
                    value = observed.reset_value
                    cutoff = observed.cutoff_second
                trace.enter("complete")
                accepted = await self._command(
                    "SELECT gmi.complete_password_revalidation(%s,%s,%s,%s,%s,%s)",
                    (
                        request,
                        reset,
                        value,
                        cutoff,
                        observed.received_at,
                        observed.digest,
                    ),
                )
                if accepted is not True:
                    trace.evidence(claim["valid_until"])
                    if (
                        accepted is False
                        and isinstance(observed, AbsentPasswordObservation)
                        and monotonic() < deadline
                    ):
                        # Do not infer a never-reset account or a particular SQL
                        # predicate. A false completion is not an outage either.
                        raise PasswordEvidenceUnavailable()
                    raise PasswordRevalidationUnavailable()
                # A separate transaction confirms the committed observation.
                # An unknown commit never returns success.
                trace.enter("confirm")
                confirmed = await self._command(
                    "SELECT gmi.confirm_password_revalidation(%s)", (request,)
                )
                if confirmed is not True or monotonic() >= deadline:
                    trace.evidence(claim["valid_until"])
                    raise PasswordRevalidationUnavailable()
        except (
            asyncio.CancelledError,
            SessionAuthorizationRequired,
            PasswordEvidenceUnavailable,
        ):
            raise
        except Exception as error:
            trace.failure(error)
            raise PasswordRevalidationUnavailable() from None

    def ensure(self, owner: UUID) -> None:
        # Existing synchronous owners invoke this before acquiring their DB locks.
        # A selector loop is required by psycopg on Windows; no background thread.
        with asyncio.Runner(
            loop_factory=asyncio.SelectorEventLoop if sys.platform == "win32" else None
        ) as runner:
            runner.run(self.ensure_async(owner))
