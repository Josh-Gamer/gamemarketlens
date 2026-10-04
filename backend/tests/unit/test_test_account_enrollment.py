"""Private enrollment inputs are bounded, exact and secret-safe on failure."""

import traceback
from dataclasses import replace
from unittest.mock import Mock
from uuid import UUID

import pytest

from game_market_intel.storage.postgresql import test_account_enrollment as enrollment

CANARY = "PRIVATE-ENROLLMENT-CANARY"
BINDINGS = tuple(
    enrollment.TestAccountBinding(
        index,
        UUID(int=index),
        UUID(int=index + 10),
        "https://identity.example.invalid/",
        f"synthetic|{index}",
    )
    for index in range(1, 9)
)


@pytest.mark.parametrize(
    "members",
    [
        BINDINGS[:7],
        BINDINGS + (replace(BINDINGS[0], slot=8),),
        (*BINDINGS[:7], BINDINGS[0]),
        (*BINDINGS[:7], replace(BINDINGS[7], identity=BINDINGS[0].identity)),
        (*BINDINGS[:7], replace(BINDINGS[7], owner=BINDINGS[0].owner)),
        (*BINDINGS[:7], replace(BINDINGS[7], subject=BINDINGS[0].subject)),
    ],
)
def test_incomplete_or_duplicate_batch_never_opens_transaction(
    members: tuple[enrollment.TestAccountBinding, ...],
) -> None:
    connection = Mock()
    with pytest.raises(ValueError, match="Eight reviewed"):
        enrollment.enroll_test_accounts(
            connection, UUID(int=100), members, service_quiesced=True
        )
    connection.begin_nested.assert_not_called()


def test_enrollment_needs_explicit_quiescence() -> None:
    connection = Mock()
    with pytest.raises(ValueError, match="Eight reviewed"):
        enrollment.enroll_test_accounts(
            connection, UUID(int=100), BINDINGS, service_quiesced=False
        )
    connection.begin_nested.assert_not_called()


def test_driver_error_never_discloses_private_identity(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    connection = Mock()
    savepoint = Mock()
    savepoint.__enter__ = Mock(return_value=savepoint)
    savepoint.__exit__ = Mock(return_value=False)
    connection.begin_nested.return_value = savepoint
    monkeypatch.setattr(enrollment, "admit_test_account_catalog", lambda _: None)
    connection.scalar.side_effect = RuntimeError(CANARY)
    with pytest.raises(ValueError, match="batch rolled back") as caught:
        enrollment.enroll_test_accounts(
            connection, UUID(int=100), BINDINGS, service_quiesced=True
        )
    assert CANARY not in "".join(traceback.format_exception(caught.value))
    savepoint.__exit__.assert_called_once()
    assert all(str(binding.owner) not in repr(binding) for binding in BINDINGS)
