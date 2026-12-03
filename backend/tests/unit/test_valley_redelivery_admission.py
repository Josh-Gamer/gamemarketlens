"""Web and operator readers must select the fingerprint for the actual catalog."""

from types import ModuleType
from unittest.mock import Mock, call

import pytest
from sqlalchemy.engine import Connection

from game_market_intel.account_disablement import DisablementError
from game_market_intel.storage.postgresql import (
    account_disablement,
    administration_operator_catalog,
    controlled_policy_catalog,
    model_capacity_catalog,
    password_recovery_catalog,
    security_contract,
    valley_pdf_delivery_catalog,
    valley_redelivery_catalog,
    valley_review_catalog,
    wait_verification_catalog,
)


@pytest.mark.parametrize(
    ("chosen", "other"),
    [
        (valley_review_catalog, valley_redelivery_catalog),
        (valley_redelivery_catalog, valley_pdf_delivery_catalog),
        (valley_pdf_delivery_catalog, valley_redelivery_catalog),
    ],
)
def test_web_readers_use_one_exact_catalog(
    monkeypatch: pytest.MonkeyPatch, chosen: ModuleType, other: ModuleType
) -> None:
    connection = Mock(spec=Connection)
    gate, other_gate = Mock(), Mock()
    marker = f"SELECT '{chosen.CONTRACT}'::text"
    assert security_contract.marker_profile(marker) == chosen.CONTRACT
    monkeypatch.setattr(
        security_contract, "latest_security_profile", lambda _: chosen.CONTRACT
    )
    monkeypatch.setattr(chosen, "admit_catalog", gate)
    monkeypatch.setattr(other, "admit_catalog", other_gate)
    for admit in (
        controlled_policy_catalog.admit_administration_version,
        model_capacity_catalog.admit_product_job_catalog,
        wait_verification_catalog.admit_supported_web_wait_catalog,
        lambda conn: password_recovery_catalog.admit_password_catalog(
            conn, revision=chosen.CONTRACT
        ),
    ):
        gate.reset_mock()
        gate.side_effect = None
        admit(connection)
        gate.assert_called_once_with(connection)
        gate.side_effect = ValueError("changed fingerprint")
        with pytest.raises(ValueError, match="changed fingerprint"):
            admit(connection)
        assert gate.call_args_list == [call(connection), call(connection)]
        other_gate.assert_not_called()


@pytest.mark.parametrize(
    "chosen",
    [valley_review_catalog, valley_redelivery_catalog, valley_pdf_delivery_catalog],
)
def test_operator_uses_full_query_inventory_and_rejects_a_changed_catalog(
    chosen: ModuleType,
) -> None:
    connection = Mock()
    connection.execute.return_value.fetchall.return_value = []
    connection.execute.return_value.fetchone.return_value = {"empty": None}
    with pytest.raises(DisablementError):
        account_disablement._password_catalog(connection, chosen.CONTRACT)
    full = chosen.CATALOG_SQL.replace(":tables", "%(tables)s").replace(
        ":functions", "%(functions)s"
    )
    assert connection.execute.call_args_list == [
        call(chosen.RELATIONS_SQL),
        call(chosen.FUNCTION_NAMES_SQL),
        call(full, {"tables": [], "functions": []}),
        call(chosen.EXTRA_TYPES_SQL),
        call(chosen.SCHEMA_SQL),
        call(chosen.TRIGGERS_SQL),
    ]


@pytest.mark.parametrize("older", ["valley_review", "valley_pdf_delivery"])
def test_operator_rejects_ambiguous_catalog_before_reading(older: str) -> None:
    connection = Mock()
    with pytest.raises(ValueError, match="ambiguous"):
        administration_operator_catalog.admit_operator_administration_catalog(
            connection, valley_redelivery=True, **{older: True}
        )
    connection.execute.assert_not_called()
