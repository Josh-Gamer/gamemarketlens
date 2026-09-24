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
    ManagementConfiguration,
    ManagementPasswordClient,
    PasswordRevalidationUnavailable,
)
from game_market_intel.storage.postgresql.configuration import parse_postgresql_url


class PasswordRevalidationGateway:
    """No engine pool, retained DB lock, retry, detached worker or raw profile."""

    def __init__(
        self,
        url: SecretStr,
        configuration: ManagementConfiguration,
        client: ManagementPasswordClient,
    ) -> None:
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
        from psycopg import AsyncConnection

        connection = None

        async def transaction() -> object:
            nonlocal connection
            connection = await AsyncConnection.connect(**self._parameters)
            if self._closed:
                raise PasswordRevalidationUnavailable()
            cursor = await connection.execute(sql, values)
            row = await cursor.fetchone()
            if row is None:
                raise PasswordRevalidationUnavailable()
            result: object = row[0]
            await connection.commit()
            return result

        work = asyncio.create_task(transaction())
        try:
            # asyncio.wait never propagates caller cancellation into psycopg.
            await asyncio.wait({work})
            return work.result()
        finally:
            # Spend only the reserved cleanup budget on server cancellation.
            if connection is not None and not work.done():
                try:
                    async with asyncio.timeout(0.075):
                        await connection.cancel_safe(timeout=0.05)
                        await asyncio.wait({work}, timeout=0.02)
                except Exception:
                    pass
            # Remove the owned socket from the selector before closing it.
            # must never poll a closed descriptor while the task drains.
            if connection is not None:
                if not connection.closed:
                    loop = asyncio.get_running_loop()
                    loop.remove_reader(connection.pgconn.socket)
                    loop.remove_writer(connection.pgconn.socket)
                await connection.close()
            if not work.done():
                work.cancel()
            await asyncio.gather(work, return_exceptions=True)

    async def ensure_async(self, owner: UUID) -> None:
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
        remaining = deadline - monotonic() - 0.1
        if remaining <= 0:
            raise PasswordRevalidationUnavailable()
        try:
            async with asyncio.timeout(remaining):
                claim = await self._command(
                    "SELECT gmi.claim_password_revalidation(%s,%s,%s,%s,%s)",
                    (
                        owner,
                        request,
                        self._configuration.client_id,
                        proof[1] if proof else None,
                        proof[2] if proof else None,
                    ),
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
                    confirmed = await self._command(
                        "SELECT gmi.confirm_password_revalidation(%s)",
                        (UUID(claim["request_id"]),),
                    )
                    if confirmed is True:
                        return
                    raise PasswordRevalidationUnavailable()
                if (
                    claim.keys()
                    != {
                        "outcome",
                        "subject",
                        "issuer",
                        "started_at",
                        "deadline",
                        "valid_until",
                    }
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
                    result = await self._command(
                        "SELECT gmi.permit_password_revalidation(%s,%s)",
                        (request, kind),
                    )
                    if result is not True or monotonic() >= deadline:
                        raise PasswordRevalidationUnavailable()

                observed = await self._client.observe(
                    claim["subject"], deadline=deadline, permit=permit
                )
                accepted = await self._command(
                    "SELECT gmi.complete_password_revalidation(%s,%s,%s,%s,%s,%s)",
                    (
                        request,
                        observed.reset_text,
                        observed.reset_value,
                        observed.cutoff_second,
                        observed.received_at,
                        observed.digest,
                    ),
                )
                if accepted is not True:
                    raise PasswordRevalidationUnavailable()
                # A separate transaction confirms the committed observation.
                # An unknown commit never returns success.
                confirmed = await self._command(
                    "SELECT gmi.confirm_password_revalidation(%s)", (request,)
                )
                if confirmed is not True or monotonic() >= deadline:
                    raise PasswordRevalidationUnavailable()
        except (asyncio.CancelledError, SessionAuthorizationRequired):
            raise
        except Exception:
            raise PasswordRevalidationUnavailable() from None

    def ensure(self, owner: UUID) -> None:
        # Existing synchronous owners invoke this before acquiring their DB locks.
        # A selector loop is required by psycopg on Windows; no background thread.
        with asyncio.Runner(
            loop_factory=asyncio.SelectorEventLoop if sys.platform == "win32" else None
        ) as runner:
            runner.run(self.ensure_async(owner))
