"""One bounded, independently authenticated notification transaction."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from pydantic import SecretStr

from game_market_intel.authentication.password_recovery_security import (
    PasswordChangeConfiguration,
    VerifiedPasswordChange,
)
from game_market_intel.storage.postgresql.configuration import parse_postgresql_url

if TYPE_CHECKING:
    from psycopg import AsyncConnection


class PasswordRecoveryUnavailable(RuntimeError):
    def __init__(self) -> None:
        super().__init__("Password notification persistence unavailable.")


def reset_value(event: VerifiedPasswordChange) -> Decimal | None:
    if event.cutoff_second is None or event.reset_text is None:
        return None
    whole, _, fraction = event.reset_text[:-1].partition(".")
    seconds = int(datetime.fromisoformat(whole).replace(tzinfo=UTC).timestamp())
    return Decimal(seconds) + (Decimal("0." + fraction) if fraction else Decimal(0))


class PasswordRecoveryGateway:
    """No pool, retry, background work or public arbitrary-query interface."""

    def __init__(
        self,
        url: SecretStr,
        configuration: PasswordChangeConfiguration,
    ) -> None:
        parsed = parse_postgresql_url(url)
        self._parameters: dict[str, Any] = {
            "host": parsed.host,
            "port": parsed.port or 5432,
            "dbname": parsed.database,
            "user": parsed.username,
            "password": parsed.password,
            "connect_timeout": 2,
            "sslmode": parsed.query.get("sslmode", "require"),
            "options": "-c statement_timeout=5000 -c lock_timeout=2000",
        }
        self._configuration = configuration
        self._closed = False
        self._connections: set[AsyncConnection[Any]] = set()

    def __repr__(self) -> str:
        return "PasswordRecoveryGateway()"

    async def aclose(self) -> None:
        self._closed = True
        for connection in tuple(self._connections):
            await connection.close()

    async def apply(self, event: VerifiedPasswordChange, deadline: float) -> str:
        from psycopg import AsyncConnection

        loop = asyncio.get_running_loop()
        if self._closed or deadline - loop.time() <= 0.25:
            raise PasswordRecoveryUnavailable()
        connection: AsyncConnection[Any] | None = None

        async def transaction() -> str:
            nonlocal connection
            connection = await AsyncConnection.connect(**self._parameters)
            self._connections.add(connection)
            if self._closed:
                raise PasswordRecoveryUnavailable()
            cfg = self._configuration
            cursor = await connection.execute(
                "SELECT gmi.apply_password_change(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                (
                    event.delivery_id,
                    event.digest,
                    event.issuer,
                    cfg.tenant,
                    cfg.connection_id,
                    cfg.target_origin,
                    event.subject,
                    event.reset_text,
                    reset_value(event),
                    event.cutoff_second,
                    event.sent_at,
                    event.received_at,
                ),
            )
            row = await cursor.fetchone()
            if row is None or type(row[0]) is not dict:
                raise PasswordRecoveryUnavailable()
            result = row[0]
            outcome = result.get("outcome")
            if outcome not in {
                "inactive",
                "conflict",
                "applied",
                "stale",
                "unorderable",
                "unknown_identity",
                "account_unavailable",
            }:
                raise PasswordRecoveryUnavailable()
            await connection.commit()
            return str(outcome)

        work = asyncio.create_task(transaction())
        try:
            done, _ = await asyncio.wait(
                {work}, timeout=max(0, deadline - loop.time() - 0.25)
            )
            if not done:
                raise PasswordRecoveryUnavailable()
            return work.result()
        except asyncio.CancelledError:
            raise
        except Exception:
            raise PasswordRecoveryUnavailable() from None
        finally:
            # Close the socket before cancellation. This avoids psycopg's separate
            # five-second cancel negotiation and ends the actual owned resource.
            if connection is not None:
                await connection.close()
                self._connections.discard(connection)
            if not work.done():
                work.cancel()
            await asyncio.gather(work, return_exceptions=True)
