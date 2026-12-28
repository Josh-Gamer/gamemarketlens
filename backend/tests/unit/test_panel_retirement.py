"""SC173. Exercise the actual coordinator with offline role and journal receipts."""

import asyncio
import json
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING
from unittest.mock import Mock
from uuid import UUID, uuid4, uuid5

import pytest
from alembic.config import Config
from sqlalchemy import Connection

from game_market_intel.research_reports.quality_pair.experiment_panel_risk import UNIT
from game_market_intel.storage.postgresql import panel_retirement_catalog as sc173
from game_market_intel.storage.postgresql.panel_retirement_scope import Withdrawal
from tools.database_diagnostics import Denied, Role
from tools.database_hosting import Verified
from tools.database_migration import (
    PANEL_RETIREMENT,
    Catalog,
    Coordinator,
    Observation,
    PanelRetirementUpgrade,
    RetirementObservation,
    adapter_pin,
)
from tools.database_plan import digest

if TYPE_CHECKING:
    from test_database_plan import PANEL_RENEWAL, TARGET, Transition, hosted
else:
    from tests.unit.test_database_plan import PANEL_RENEWAL, TARGET, Transition, hosted

AFTER = Catalog(
    sc173.REVISION,
    sc173.CONTRACT,
    sc173.FULL_SHA256,
    sc173.COMPACT_SHA256,
    digest("withdrawal readback"),
)


def _scope() -> Withdrawal:
    def canonical(obj: object) -> str:
        return json.dumps(obj, separators=(",", ":"))

    day = "2026-01-03"
    ticket = uuid4()
    positions = [str(uuid5(ticket, f"blind-v1/{i}")) for i in range(1, 5)]
    row = [
        str(uuid4()),
        str(ticket),
        positions[3],
        str(uuid4()),
        day,
        *(digest(i) for i in range(5)),
        digest("version")[:40],
        *(digest(i) for i in range(5, 10)),
        str(uuid4()),
        str(uuid4()),
        1,
        [digest(i) for i in range(10, 13)],
        positions[:3],
        day + "T23:59:59.999999Z",
        "2026-01-04T00:00:00.000000Z",
    ]
    balance = [UNIT, 7, 5 * UNIT, 1]
    days = [
        ["2026-01-01", [0, 3, 2 * UNIT]],
        ["2026-01-02", [0, 4, 3 * UNIT]],
        [day, [UNIT, 0, 0]],
    ]
    return Withdrawal(
        uuid4(),
        digest("old rows"),
        digest("isolation"),
        digest("decision"),
        digest("sources"),
        canonical(row),
        canonical([balance, balance, days]),
    )


def test_immutable_positions_and_times() -> None:
    plan = _scope()
    plan.validate()
    values = json.loads(plan.sixth)
    for index, value in (
        (2, str(uuid4())),
        (20, values[20][::-1]),
        (21, "2026-01-04T00:00:00.000000Z"),
        (22, "2026-01-03T23:59:59.999998Z"),
        (22, "2026-01-04T00:00:00Z"),
    ):
        row = values.copy()
        row[index] = value
        with pytest.raises(ValueError):
            replace(plan, sixth=json.dumps(row, separators=(",", ":"))).validate()


class Writer(Transition):
    """Coordinate the withdrawal with signed fixture observations."""

    plan: PanelRetirementUpgrade

    async def observe(self, role: Role, until: datetime) -> Observation:
        _, step = self.auth.in_flight(TARGET, role, until)
        base = await super().observe(role, until)
        if self.fault == "absent" and step == "precheck":
            return base
        after = base.catalog == AFTER
        pin = self.plan.final_journal if after else self.plan.prior_journal
        if step == "postcheck" and self.fault == "stale":
            pin = self.plan.prior_journal
        full = digest(["full", after and self.fault != "unchanged"])
        if self.fault == step:
            full = digest("other row")
        return RetirementObservation(**vars(base), journal=pin, complete=full)

    async def change(
        self, action: str, ticket: UUID, previous: Observation, until: datetime
    ) -> Verified | None:
        if action == "upgrade" and self.fault != "unbound":
            conn = Mock(spec=Connection, closed=False, invalidated=False)
            conn.in_transaction.return_value = True
            cfg = Config()
            cfg.attributes["connection"] = conn
            bind = self.plan.bind_panel_retirement
            with pytest.raises(Denied):
                self.auth.bind_panel_renewal(TARGET, ticket, until)
            with pytest.raises(Denied):
                bind(cfg, self.auth, TARGET, uuid4(), until)
            cfg.attributes["gmi_panel_renewal_preview"] = "unrelated"
            with pytest.raises(Denied):
                bind(cfg, self.auth, TARGET, ticket, until)
            del cfg.attributes["gmi_panel_renewal_preview"]
            bind(cfg, self.auth, TARGET, ticket, until)
            assert cfg.attributes.pop(PANEL_RETIREMENT) == (self.plan.withdrawal, until)
            with pytest.raises(Denied):
                bind(cfg, self.auth, TARGET, ticket, until)
        return await super().change(action, ticket, previous, until)


@pytest.mark.parametrize(
    ("fault", "writes"),
    [
        ("", 5),
        ("absent", 0),
        ("drain", 1),
        ("unbound", 3),
        ("upgrade", 3),
        ("stale", 3),
        ("unchanged", 3),
        ("conservation", 3),
        ("readiness", 4),
        ("final", 5),
    ],
)
def test_withdrawal_has_one_ticket_and_two_journals(
    tmp_path: Path, fault: str, writes: int
) -> None:
    writer = Writer(fault)
    base = hosted(PANEL_RENEWAL, AFTER, adapter_pin(writer))
    plan = PanelRetirementUpgrade(
        **vars(base),
        withdrawal=_scope(),
        prior_journal=digest("before"),
        final_journal=digest("after"),
    )
    writer.plan = plan
    auth = writer.bind(tmp_path / "plan.jsonl", plan)
    for other in (
        replace(plan, final_journal=plan.prior_journal),
        replace(plan, withdrawal=replace(plan.withdrawal, owner=uuid4())),
        replace(plan, withdrawal=replace(plan.withdrawal, books="[]")),
    ):
        with pytest.raises(Denied):
            other.validate(auth)
    runner = Coordinator(TARGET, auth, plan, writer, scope_pin=auth.scope.key)
    if fault:
        with pytest.raises(Denied):
            asyncio.run(runner.run())
    else:
        asyncio.run(runner.run())
    assert auth.revoked and not auth.panel_renewal_bound
    assert auth.panel_retirement_bound is (writes >= 3 and fault != "unbound")
    expected = ["pause", "suspend", "upgrade", "resume", "restore"]
    assert writer.writes == expected[:writes]
    if fault in ("upgrade", "unbound"):
        assert runner.uncertain == "upgrade"
        assert writer.reads[-1] is Role.OWNER
    with pytest.raises(Denied):
        asyncio.run(runner.run())
    assert len(writer.writes) == writes
