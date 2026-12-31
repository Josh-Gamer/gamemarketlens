"""SC187 requires both startup profiles and a fully visible empty register."""

from dataclasses import replace
from pathlib import Path
from unittest.mock import Mock

import pytest
import test_review_preparation_coordinator as preparation
import test_standing_twelfth_control as prior
from test_database_plan import Transition, hosted

from game_market_intel.storage.postgresql import position_zero_upgrade
from game_market_intel.storage.postgresql import standing_followon_upgrade as standing
from game_market_intel.storage.postgresql import standing_successions_catalog as catalog
from game_market_intel.storage.postgresql import standing_successions_upgrade as upgrade
from tools.database_diagnostics import Denied
from tools.database_migration import (
    STANDING_SUCCESSIONS,
    Catalog,
    StandingSuccessionsUpgrade,
    StandingTwelfthUpgrade,
    adapter_pin,
)
from tools.database_plan import digest

_AFTER = Catalog(
    catalog.REVISION,
    catalog.CONTRACT,
    catalog.FULL_SHA256,
    catalog.COMPACT_SHA256,
    digest("standing successions access"),
)
_LAB_AFTER = replace(
    _AFTER, full=catalog.DISABLED.full, compact=catalog.DISABLED.compact
)


def _plan(writer: Transition) -> StandingSuccessionsUpgrade:
    lab = hosted(prior._LAB_AFTER, _LAB_AFTER, adapter_pin(writer))
    return StandingSuccessionsUpgrade(
        **vars(replace(lab, before=prior._AFTER, after=_AFTER)),
        history=preparation._HISTORY,
    )


def test_current_requires_twelfth_and_both_disabled_startups(tmp_path: Path) -> None:
    writer = Transition()
    plan = _plan(writer)
    auth = writer.bind(tmp_path / "successions", plan)
    assert plan.before.revision == "r6tw0217"
    assert plan.after.contract == "gml-security-v187-standing-successions"
    assert auth.scope.successor == plan.after.revision == "r6su0218"
    assert STANDING_SUCCESSIONS == "gmi_standing_successions"
    plan.validate(auth)
    # A different witness must not validate under the original authority.
    drift = replace(plan, history=replace(plan.history, followon=digest("drift")))
    with pytest.raises(Denied):
        drift.validate(auth)
    for index, changed in enumerate(
        (
            StandingTwelfthUpgrade(**vars(plan)),
            replace(plan, before=prior._LAB_AFTER),
            replace(plan, after=_LAB_AFTER),
            replace(plan, lifecycle=prior._plan(writer).lifecycle),
            replace(plan, compatibility=prior._plan(writer).compatibility),
        )
    ):
        other = writer.bind(tmp_path / f"wrong-{index}", changed)
        with pytest.raises(Denied):
            changed.validate(other)
        assert not other.events
    assert not auth.events


@pytest.mark.parametrize(
    ("visible", "nonempty", "error"),
    (
        (False, False, "visibility"),
        (None, False, "visibility"),
        (True, True, "approved"),
        (True, False, None),
    ),
)
def test_visibility_before_count(
    visible: bool | None,
    nonempty: bool,
    error: str | None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    c = Mock()
    value = c.exec_driver_sql.return_value
    value.scalar_one_or_none.return_value = visible
    value.scalar_one.return_value = nonempty
    witness = Mock()
    live = Mock()
    monkeypatch.setattr(position_zero_upgrade, "verify_readback", witness)
    monkeypatch.setattr(standing, "_live", live)
    deadline = Mock()
    args = c, preparation._HISTORY, deadline, "final"
    if error:
        with pytest.raises(ValueError, match=error):
            upgrade.verify_readback(*args)
        live.assert_not_called()
    else:
        upgrade.verify_readback(*args)
        live.assert_called_once_with(c, deadline)
    witness.assert_called_once_with(*args)
    assert "provider_successions" in c.exec_driver_sql.call_args_list[0].args[0]
    assert value.scalar_one.call_count == int(visible is True)
