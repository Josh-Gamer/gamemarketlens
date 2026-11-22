"""The accounting-only reader must reconstruct the same frozen selection as dispatch."""

from unittest.mock import Mock

import pytest
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import (
    official_site_accounting_upgrade as upgrade,
)
from game_market_intel.storage.postgresql.administration_upgrade import PASSWORD_HELPERS
from game_market_intel.storage.postgresql.official_site_catalog import CONTRACT
from game_market_intel.storage.postgresql.official_site_policy import POLICY_PATH
from game_market_intel.storage.postgresql.official_web_wait_custody import (
    INPUT,
    INPUT_SIGNATURE,
)


def test_installer_changes_only_site_derivation_in_the_accounting_reader(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    connection = Mock(spec=Connection)
    monkeypatch.setattr(upgrade, "admit_selected_sites_catalog", Mock())
    definitions = {INPUT_SIGNATURE: INPUT}
    for signature in PASSWORD_HELPERS:
        definitions[signature] = f"gmi.security_contract_version()<>'{CONTRACT}'"
    connection.scalar.side_effect = lambda _sql, parameters: definitions[
        parameters["s"]
    ]

    upgrade.install(connection)

    old_call = (
        "gmi.derive_official_web_search(decode(input->>'original','hex'),started)"
    )
    new_call = (
        "gmi.derive_selected_site_search(decode(input->>'original','hex'),"
        f"started,{POLICY_PATH})"
    )
    (reader,) = [
        str(call.args[0])
        for call in connection.execute.call_args_list
        if "FUNCTION gmi.read_event_accounting_input_internal(" in str(call.args[0])
    ]
    assert reader.count(new_call) == 1
    assert old_call not in reader
    assert reader.replace(new_call, old_call) == INPUT
