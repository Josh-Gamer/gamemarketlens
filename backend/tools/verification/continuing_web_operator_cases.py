"""SC48 continuing configuration through the existing restricted operator.

Finite audit bytes and revision binding remain; no supplier or production IO.
"""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy.exc import DBAPIError

from game_market_intel.research_reports.official_web_allowance import (
    ContinuingWebAllowancePolicy,
    WebAllowance,
    WebAllowancePolicy,
)
from game_market_intel.storage.postgresql.automatic_collection import canonical
from tools.verification.event_allowance_operator_cases import ACTOR, CONFIGURE, READ
from tools.verification.event_allowance_operator_cases import verify as finite_cases


def verify(resources: tuple[Any, ...]) -> list[str]:
    admin, runtime, *_rest, owners = resources
    passed = finite_cases(resources)
    stamp = datetime.now(UTC)
    finite = WebAllowancePolicy(
        revision=1,
        enabled=True,
        account_sha256="8" * 64,
        authority_sha256="d" * 64,
        period_starts_at=stamp - timedelta(hours=1),
        period_ends_at=stamp + timedelta(hours=1),
        verified_at=stamp,
        allocated_credits=Decimal(2),
        request_limit=2,
    )
    actor = dict(actor=str(owners[0]))

    def read() -> list[Any]:
        with admin.connect() as connection:
            return list(
                connection.execute(READ, dict(account=finite.account_sha256)).all()
            )

    def configure(policy: WebAllowance, *, commit: bool = True) -> None:
        with runtime.operator_engine.connect() as connection:
            transaction = connection.begin()
            try:
                connection.execute(ACTOR, actor)
                assert (
                    connection.scalar(
                        CONFIGURE,
                        dict(revision=policy.revision - 1, content=canonical(policy)),
                    )
                    == policy.sha256
                )
                if commit:
                    transaction.commit()
            finally:
                if transaction.is_active:
                    transaction.rollback()

    def reject(payload: bytes, expected: int) -> None:
        before = read()
        with runtime.operator_engine.connect() as connection:
            transaction = connection.begin()
            try:
                connection.execute(ACTOR, actor)
                try:
                    connection.execute(
                        CONFIGURE, dict(revision=expected, content=payload)
                    )
                except DBAPIError as error:
                    assert getattr(error.orig, "sqlstate", None) == "P0001"
                else:
                    raise AssertionError("Invalid continuing authorization accepted.")
            finally:
                transaction.rollback()
        assert read() == before

    configure(finite)
    original = read()
    continuing = ContinuingWebAllowancePolicy(
        revision=2,
        enabled=True,
        account_sha256=finite.account_sha256,
        authority_sha256=finite.authority_sha256,
        starts_at=stamp,
        verified_at=stamp,
        allocated_credits=finite.allocated_credits,
        request_limit=finite.request_limit,
    )
    reject(canonical(continuing), 1)
    passed.append("finite-to-continuing requires a distinct audited authorization")
    continuing = continuing.model_copy(update={"authority_sha256": "e" * 64})
    configure(continuing)
    configure(continuing)
    adopted = read()
    assert len(adopted) == 2 and adopted[0] == original[0]
    assert tuple(adopted[1]) == (owners[0], 2, continuing.sha256, canonical(continuing))
    assert "period_ends_at" not in continuing.model_dump()
    passed.append("new continuing audit commits once; finite bytes remain exact")
    disabled = continuing.model_copy(update={"revision": 3, "enabled": False})
    reject(canonical(disabled), 1)
    configure(disabled, commit=False)
    assert read() == adopted
    configure(disabled)
    assert len(read()) == 3 and read()[:2] == adopted
    passed.append("revocation is append-only; stale CAS and rollback conserve rows")
    next_policy = disabled.model_copy(update={"revision": 4, "enabled": True})
    for changes in (
        {"starts_at": stamp - timedelta(seconds=1)},
        {"verified_at": stamp - timedelta(seconds=1)},
        {"verified_at": stamp + timedelta(days=1)},
        {"window_seconds": 3600},
        {"billing_basis": "free"},
    ):
        reject(canonical(next_policy.model_copy(update=changes)), 3)
    reject(
        canonical(next_policy)[:-1] + b',"period_ends_at":"2099-01-01T00:00:00Z"}',
        3,
    )
    passed.append("basis/start/time/window/extra-field changes cannot reset allocation")
    return passed
