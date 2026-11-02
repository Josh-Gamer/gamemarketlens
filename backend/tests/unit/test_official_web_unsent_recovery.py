"""Recovery successors preserve installed headers and reject predecessor drift."""

from collections.abc import Callable

import pytest

from game_market_intel.storage.postgresql import daily_product_expiry_schema as daily
from game_market_intel.storage.postgresql import event_product_definitions as inventory
from game_market_intel.storage.postgresql import (
    official_web_execution_rules as execution,
)
from game_market_intel.storage.postgresql import official_web_unsent_recovery as unsent
from game_market_intel.storage.postgresql import product_job_accounting as accounting
from game_market_intel.storage.postgresql import product_job_recovery as jobs
from game_market_intel.storage.postgresql.event_product_transforms import (
    installed_successor,
)


@pytest.mark.parametrize(
    "body,transform,delimiter",
    [
        (jobs.RECONCILE, unsent.reconcile, "$job_reconcile$"),
        (daily.REAP, unsent.expiry, "$daily_reap$"),
        (accounting.GUARD, execution.daily_admission, "$product_job_daily_guard$"),
    ],
)
def test_frozen_successor_accepts_installed_postgres_format_only_once(
    body: str, transform: Callable[[str], str], delimiter: str
) -> None:
    installed = (
        body.lstrip()
        .replace("CREATE FUNCTION ", "CREATE OR REPLACE FUNCTION ", 1)
        .replace(delimiter, "$function$")
    )
    expected = (
        transform(body)
        .lstrip()
        .replace("CREATE FUNCTION ", "CREATE OR REPLACE FUNCTION ", 1)
        .replace(delimiter, "$function$")
    )
    assert installed_successor(installed, transform) == expected
    with pytest.raises(ValueError):
        installed_successor(expected, transform)
    with pytest.raises(ValueError):
        installed_successor("CREATE OR REPLACE FUNCTION drift()", transform)


def test_unsent_recovery_has_no_new_runtime_or_operator_entry() -> None:
    assert dict(inventory.FUNCTIONS)[unsent.SIGNATURE] == unsent.REAP
    assert unsent.SIGNATURE not in inventory.RUNTIME_SIGNATURES
    assert unsent.SIGNATURE not in inventory.OPERATOR_SIGNATURES
    assert len(inventory.RUNTIME_SIGNATURES) == 10
    assert len(inventory.OPERATOR_SIGNATURES) == 8
    assert len(inventory.TABLES) == 7
