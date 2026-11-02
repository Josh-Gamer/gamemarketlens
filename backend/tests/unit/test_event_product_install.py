"""Integration regressions over exact predecessors, not only isolated SQL pieces."""

from collections.abc import Callable

import pytest
from test_official_web_checkpoint import PREDECESSORS as CHECKPOINT
from test_official_web_execution_rules import PREDECESSORS as EXECUTION
from test_official_web_phase_access import PREDECESSORS as PHASES

from game_market_intel.storage.postgresql import event_model_fees as fees
from game_market_intel.storage.postgresql import (
    event_product_definitions as definitions,
)
from game_market_intel.storage.postgresql import news_cost_concurrency as concurrency
from game_market_intel.storage.postgresql import news_model_lifecycle as legacy
from game_market_intel.storage.postgresql.event_product_transforms import (
    TRANSFORMS,
    exact_source,
    function_source,
    installed_successor,
)


@pytest.mark.parametrize(
    "signature,transform,previous", (*CHECKPOINT, *EXECUTION, *PHASES)
)
def test_inventory_reaches_the_existing_checked_successor(
    signature: str, transform: Callable[[str], str], previous: str
) -> None:
    expected = transform(previous)
    actual = TRANSFORMS[signature](previous)
    if signature == "require_product_job_source(uuid,uuid,text)":
        # The shared source-turn gate is composed after the phase extension.
        assert "gmi.require_official_web_source_turn" in actual
        assert "Official web" not in expected
    else:
        assert actual == expected
    with pytest.raises(ValueError):
        TRANSFORMS[signature]("SELECT true")


def test_event_fees_preserve_installed_single_capture_and_old_operation_binding() -> (
    None
):
    previous = concurrency.command(legacy.COMMAND)
    updated = fees.command(previous)
    assert "News requires its bound product operation." in updated
    assert (
        "gmi.require_product_job_operation(p_owner,'news',p_operation,true)"
        not in updated
    )
    assert updated.count("records:=gmi.read_running_news_model_input") == 1
    assert (
        updated.count("read_event_model_input_internal(p_owner,item.attempt_id,0)") == 1
    )
    assert "item.binding->'scope' IS DISTINCT FROM input->'scope'" in updated
    with pytest.raises(ValueError):
        fees.command(updated)


def test_exact_body_adapter_preserves_catalog_header_and_rejects_drift() -> None:
    prior = concurrency.command(legacy.COMMAND)
    after = fees.command(prior)
    adapt = exact_source(prior, after)
    reformatted = prior.replace("CREATE FUNCTION ", "CREATE OR REPLACE FUNCTION ", 1)
    assert adapt(reformatted) == after.replace(
        "CREATE FUNCTION ", "CREATE OR REPLACE FUNCTION ", 1
    )
    assert function_source(adapt(reformatted)) == function_source(after)
    with pytest.raises(ValueError):
        adapt(
            prior.replace(
                "News requires its bound product operation.", "Changed guard."
            )
        )
    with pytest.raises(ValueError):
        adapt(after)


def test_installed_header_adapter_keeps_body_and_rejects_unknown_header() -> None:
    previous = concurrency.command(legacy.COMMAND)
    previous = previous.lstrip().replace(
        "CREATE FUNCTION ", "CREATE OR REPLACE FUNCTION ", 1
    )
    actual = installed_successor(previous, fees.command)
    assert function_source(actual) == function_source(fees.command(previous))
    with pytest.raises(ValueError):
        installed_successor("SELECT true", fees.command)
    with pytest.raises(ValueError):
        installed_successor(actual, fees.command)


def test_new_inventory_has_no_implicit_public_or_operator_grants() -> None:
    pairs = definitions.FUNCTIONS
    assert all(function_source(body).strip() for _, body in pairs)
    signatures = {signature for signature, _ in pairs}
    assert len(signatures) == len(pairs)
    assert not signatures & TRANSFORMS.keys()
    assert len(definitions.RUNTIME_SIGNATURES) == 10
    assert set(definitions.RUNTIME_SIGNATURES) <= signatures
    assert {
        "read_official_web_credits(uuid,uuid,text)",
        "complete_official_web_credits(uuid,integer,bytea,bytea,integer,bytea)",
        "read_official_web_budget(uuid,uuid,text)",
        "complete_official_web_budget(uuid,integer,bytea,bytea,integer,bytea)",
    } <= set(definitions.RUNTIME_SIGNATURES)
    assert len(definitions.TABLES) == 7
    assert set(definitions.OPERATOR_SIGNATURES) <= signatures
    assert len(definitions.OPERATOR_SIGNATURES) == 8
    assert not set(definitions.OPERATOR_SIGNATURES) & set(
        definitions.RUNTIME_SIGNATURES
    )
    assert not any(
        "CREATE TABLE gmi.saved_news_outcomes" in sql for sql in definitions.DDL
    )
    assert not any("DROP TABLE" in sql for sql in definitions.DDL)
    assert all("search_path=pg_catalog" in body for _, body in pairs)
    assert not any("GRANT " in body for _, body in pairs)
    assert not any(
        "INSERT INTO gmi.uniform_research" in value for value in definitions.DDL
    )
