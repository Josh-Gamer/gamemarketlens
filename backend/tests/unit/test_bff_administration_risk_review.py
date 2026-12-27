"""Normal session and CSRF binding for the local reservation review."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING
from uuid import UUID

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from game_market_intel.api.bff_administration_incidents import INCIDENT_PATH

if TYPE_CHECKING:
    from test_bff_administration_http import key as key
    from test_bff_administration_incidents import administrator, auth, enabled
else:
    from tests.unit.test_bff_administration_http import key as key
    from tests.unit.test_bff_administration_incidents import (
        administrator,
        auth,
        enabled,
    )

REQUEST = UUID(int=73)
PAGE = {"request_id": str(REQUEST), "page": 1}
STATUS = "risk-review-status"
WRITE = "risk-review"
RECEIPT = {
    **PAGE,
    "state": "complete",
    "started_at": "2026-10-11T01:00:00Z",
    "observed_at": "2026-10-11T01:00:01Z",
    "reviewed": 2,
    "posted": 1,
    "exceptions": 0,
    "remaining": 1,
    "cap": 4000,
    "held": 100,
    "available": 3900,
    "released": 80,
}


@pytest.mark.parametrize(
    "case,operation,status",
    [
        ("posting", WRITE, 200),
        ("missing", STATUS, 200),
        ("bound", STATUS, 200),
        ("latest", STATUS, 200),
        ("predecessor", WRITE, 404),
        ("predecessor", STATUS, 404),
        ("ordinary", WRITE, 403),
        ("ordinary", STATUS, 403),
        ("csrf", WRITE, 403),
        ("origin", WRITE, 403),
        ("invalid_page", WRITE, 400),
        ("forged_amount", WRITE, 400),
        ("forged_actor", STATUS, 400),
        ("different_request", STATUS, 503),
        ("different_page", WRITE, 503),
        ("missing_release", WRITE, 503),
    ],
)
def test_reservation_review_boundary(
    monkeypatch: pytest.MonkeyPatch,
    key: rsa.RSAPrivateKey,
    case: str,
    operation: str,
    status: int,
) -> None:
    async def run() -> None:
        memory, provider, factory = enabled(
            monkeypatch, key, risk_inventory=case != "predecessor"
        )
        data: dict[str, object] = dict(PAGE) if operation == WRITE else {}
        data["request_id"] = str(REQUEST)
        saved = dict(RECEIPT)
        if case == "latest":
            data.clear()
        elif case == "invalid_page":
            data["page"] = 0
        elif case == "forged_amount":
            data["released"] = 99
        elif case == "forged_actor":
            data["owner"] = str(UUID(int=42))
        elif case == "different_request":
            saved["request_id"] = str(UUID(int=81))
        elif case == "different_page":
            saved["page"] = 2
        elif case == "missing_release":
            del saved["released"]
        factory.return_value.scalar.return_value = None if case == "missing" else saved
        async with auth.client_for(memory, provider) as client:
            assert (await auth.login(client, provider)).status_code == 303
            if case != "ordinary":
                administrator(memory)
            headers = {
                **auth.SAME_ORIGIN,
                "X-GMI-CSRF": (await auth.bootstrap(client))["csrf_token"],
            }
            if case == "csrf":
                del headers["X-GMI-CSRF"]
            if case == "origin":
                headers["Origin"] = "https://foreign.example.invalid"
            before = [row.projection for row in memory.rows.values()]
            provider_calls = len(provider.calls)
            result = await client.post(
                f"{INCIDENT_PATH}/{operation}", headers=headers, json=data
            )
            assert result.status_code == status, result.text
            assert result.headers["cache-control"] == "no-store"
            assert "set-cookie" not in result.headers
            assert [row.projection for row in memory.rows.values()] == before
            assert len(provider.calls) == provider_calls
            if status in {400, 403, 404}:
                factory.assert_not_called()
                return
            factory.assert_called_once()
            statement, bound = factory.return_value.scalar.call_args.args
            assert bound["owner"] == before[0].user_id
            assert bound["request"] == (None if case == "latest" else REQUEST)
            if operation == WRITE:
                assert bound["page"] == 1
                assert "gmi.review_administration_risk(" in str(statement)
            else:
                assert "gmi.read_administration_risk_review(" in str(statement)
            if status == 200:
                assert result.json()["data"] == {
                    "receipt": None if case == "missing" else RECEIPT
                }
            else:
                scope = factory.return_value.begin.return_value
                assert scope.__exit__.call_args.args[0] is not None

    asyncio.run(run())  # Includes legacy receipts.


def test_shared_assessments_include_other_accounts_exactly_once() -> None:
    """Check the aggregate in isolation. The role test uses actual PostgreSQL."""
    import sqlite3
    from contextlib import closing

    from game_market_intel.storage.postgresql import (
        administration_risk_inventory as inventory,
    )
    from game_market_intel.storage.postgresql import (
        administration_risk_review as review,
    )

    # Run the actual balances projection against tiny numeric fixtures.
    # SQLite accepts neither PostgreSQL's empty target list nor :: casts.
    projection = inventory.INVENTORY_172.split("), balances AS (", 1)[1].split(
        "), totals AS (", 1
    )[0]
    assert projection in inventory.READ_172 and projection in review.APPLY_172
    assert projection not in inventory.READ and projection not in review.APPLY
    query = projection.replace("SELECT FROM ", "SELECT 1 FROM ").replace("::bigint", "")
    with closing(sqlite3.connect(":memory:")) as db:
        db.row_factory = sqlite3.Row
        db.executescript("""
            ATTACH DATABASE ':memory:' AS gmi;
            CREATE TABLE gmi.research_cost_control(singleton,held_units,assessed_units);
            CREATE TABLE gmi.research_cost_owners(
                owner_user_id,held_units,assessed_units
            );
            CREATE TABLE gmi.model_risk_control(singleton,max_held_units);
            CREATE TABLE gmi.daily_product_days(owner_user_id,day,usage);
            CREATE TABLE evaluation_days(owner_user_id,account_day,held,protected);
            CREATE TABLE evaluation_open(valid);
            CREATE TABLE evaluation_totals(protected);
            CREATE TABLE owner_items(owner_user_id,subtotal,protected);
            INSERT INTO gmi.model_risk_control VALUES(1,2000);
            INSERT INTO gmi.research_cost_control VALUES(1,11,630);
            INSERT INTO gmi.research_cost_owners VALUES(1,11,600),(2,0,30);
            INSERT INTO owner_items VALUES(1,11,500);
            INSERT INTO evaluation_totals VALUES(500);
        """)
        for delta in (0, -1, 1):
            db.execute(
                "UPDATE gmi.research_cost_control SET assessed_units=?", (630 + delta,)
            )
            row = db.execute(query).fetchone()
            assert row["owners_balanced"] == int(delta == 0)
            assert row["protected"] == 500 and row["held"] == 11


@pytest.mark.parametrize("assessed", [False, True])
def test_experiment_inventory_read_only(
    monkeypatch: pytest.MonkeyPatch,
    key: rsa.RSAPrivateKey,
    assessed: bool,
) -> None:
    async def run() -> None:
        memory, provider, factory = enabled(monkeypatch, key, risk_inventory=True)
        day = "2026-10-10T00:00:00Z"
        reason = "evaluation_assessed" if assessed else "evaluation_held"
        row = {
            "provider": "openai",
            "kind": "evaluation",
            "stage": "reservation",
            "reason": reason,
            "owner_user_id": str(UUID(int=51)),
            "attempt_id": None,
            "case_id": None,
            "review_at": None,
            "ended": None,
            "observed_from": day,
            "date_basis": "account_day",
            "units": 255_076_000,
        }
        rows: list[dict[str, object]] = [
            {
                **row,
                "operation_id": str(UUID(int=(0xEA17 << 112) + i)),
                "observed_from": day if i < 2 else "2026-10-11T00:00:00Z",
            }
            for i in range(5)
        ]
        normal = {
            **row,
            "kind": "research",
            "stage": "synthesis",
            "operation_id": str(UUID(int=61)),
            "reason": "operation_active",
            "units": 90,
            "date_basis": "reservation",
            "ended": False,
        }
        protected = 1_275_380_000 if assessed else 0
        total = 1_275_380_090
        snapshot: dict[str, object] = {
            "observed_at": RECEIPT["observed_at"],
            "cap": 3_000_000_000,
            "held": total - protected,
            "evaluation_assessed": protected,
            "available": 3_000_000_000 - total,
            "count": 6,
            "item_total": total - protected,
            "balanced": True,
            "oldest_observed": day,
            "undated": 0,
            "proxy_dates": 0,
            "items": [*rows, normal],
            "has_more": False,
        }
        async with auth.client_for(memory, provider) as client:
            assert (await auth.login(client, provider)).status_code == 303
            administrator(memory)
            headers = {
                **auth.SAME_ORIGIN,
                "X-GMI-CSRF": (await auth.bootstrap(client))["csrf_token"],
            }
            calls = len(provider.calls)

            async def read(
                page: dict[str, object],
                status: int,
                after: dict[str, object] | None = None,
            ) -> None:
                factory.return_value.scalar.return_value = page
                result = await client.post(
                    f"{INCIDENT_PATH}/risk-inventory",
                    headers=headers,
                    json={"after": after},
                )
                assert result.status_code == status
                if status == 200:
                    assert result.json()["data"] == page
                else:
                    assert "ea17" not in result.text

            await read(snapshot, 200)
            await read({**snapshot, "balanced": False}, 200)
            await read({**snapshot, "available": 3_000_000_000}, 503)
            await read({**snapshot, "items": [*rows, rows[-1]]}, 503)
            for change in (
                {"case_id": str(REQUEST)},
                {"attempt_id": str(REQUEST)},
                {"ended": True},
                {"observed_from": RECEIPT["observed_at"]},
                {"reason": "dispatch_evidence_needed"},
                {"operation_id": str(REQUEST)},
                {"ticket": "synthetic"},
            ):
                invalid = [{**rows[0], **change}, *rows[1:], normal]
                await read({**snapshot, "items": invalid}, 503)
            cursor = {k: rows[-1][k] for k in ("kind", "operation_id", "stage")}
            await read({**snapshot, "items": [normal]}, 200, cursor)
            await read({**snapshot, "items": [rows[-1]]}, 503, cursor)
            await read(snapshot, 400, {**cursor, "operation_id": str(REQUEST)})
            assert len(provider.calls) == calls
            for call in factory.return_value.scalar.call_args_list:
                assert "gmi.read_administration_risk_inventory(" in str(call.args[0])

    asyncio.run(run())
