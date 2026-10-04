"""Atomic operator enrollment of the eight reviewed identities; no credentials/IO."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.test_account_catalog import (
    admit_test_account_catalog,
)


@dataclass(frozen=True, slots=True, repr=False)
class TestAccountBinding:
    slot: int
    owner: UUID
    identity: UUID
    issuer: str
    subject: str

    def __post_init__(self) -> None:
        if (
            type(self.slot) is not int
            or not 1 <= self.slot <= 8
            or any(
                type(value) is not UUID or value.int == 0
                for value in (self.owner, self.identity)
            )
            or type(self.issuer) is not str
            or not 1 <= len(self.issuer.encode("utf-8")) <= 2048
            or type(self.subject) is not str
            or not 1 <= len(self.subject.encode("utf-8")) <= 512
        ):
            raise ValueError("Test account binding is invalid.")

    def __repr__(self) -> str:
        return "TestAccountBinding()"


def enroll_test_accounts(
    connection: Connection,
    trial: UUID,
    bindings: tuple[TestAccountBinding, ...],
    *,
    service_quiesced: bool,
) -> None:
    """Caller supplies privately reviewed identities and owns commit/readback.

    This is an operator procedure, never a Web endpoint or migration side effect.
    Existing private research grants retain the source, concurrency, uncertainty
    and actual accounting gates. No source allowance or spent counter is reset.
    """
    if (
        service_quiesced is not True
        or type(trial) is not UUID
        or trial.int == 0
        or type(bindings) is not tuple
        or len(bindings) != 8
        or any(type(binding) is not TestAccountBinding for binding in bindings)
        or {binding.slot for binding in bindings} != set(range(1, 9))
        or len({binding.owner for binding in bindings}) != 8
        or len({binding.identity for binding in bindings}) != 8
        or len({(binding.issuer, binding.subject) for binding in bindings}) != 8
    ):
        raise ValueError("Eight reviewed test account bindings are required.")
    # Even if the caller catches a failure and commits, no partial batch survives.
    try:
        with connection.begin_nested():
            admit_test_account_catalog(connection)
            for binding in sorted(bindings, key=lambda item: item.slot):
                _enroll_one(connection, trial, binding)
    except Exception:
        # Driver errors can contain privately reviewed identity parameters.
        raise ValueError("Test account enrollment failed; batch rolled back.") from None


def _enroll_one(
    connection: Connection, trial: UUID, binding: TestAccountBinding
) -> None:
    parameters = {
        "slot": binding.slot,
        "owner": binding.owner,
        "identity": binding.identity,
        "issuer": binding.issuer,
        "subject": binding.subject,
    }
    configured = connection.scalar(
        text(
            "SELECT gmi.configure_test_account("
            "'grant',:slot,:owner,:identity,:issuer,:subject)"
        ),
        parameters,
    )
    if configured != {
        "outcome": "configured",
        "slot": binding.slot,
        "enabled": True,
    }:
        raise ValueError("Test account enrollment was not confirmed.")
    research = connection.scalar(
        text("SELECT gmi.configure_private_research('grant',:trial,:owner)"),
        {"trial": trial, "owner": binding.owner},
    )
    if research != {
        "outcome": "authorized",
        "report_retention": "until_manual_deletion",
        "saved_limit": 5,
    }:
        raise ValueError("Test account research qualification was not confirmed.")
    # The historical private-grant receipt's five slots describe its predecessor.
    # Current capacity comes from the separate product policy.
