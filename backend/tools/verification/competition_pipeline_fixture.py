"""Fresh SC32 full-product fixtures; synthetic transports under socket isolation."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta

import httpx
from sqlalchemy import text

from game_market_intel.research_reports.collection_receipt import CollectionReceipt
from game_market_intel.research_reports.competition_budget import CompetitionBudget
from game_market_intel.research_reports.competition_plan import CompetitionPlan
from game_market_intel.research_reports.strategy_plan import StrategyPlan
from game_market_intel.sources.itad_history_contract import HistoryRequest, HistoryUse
from game_market_intel.sources.itad_projection import ItadBinding
from tools.verification import postgresql_foundation as pg
from tools.verification.daily_product_pg import verify as bootstrap
from tools.verification.itad_fixtures import ITAD_ID
from tools.verification.private_research_failures import PrivateFixtures


def install(resources, output):
    bootstrap(resources, output / "predecessor", catalog_only=True)
    admin, _, url, roles, *_ = resources
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        with admin.begin() as connection:
            connection.exec_driver_sql(
                "CREATE ROLE gmi_administration_runtime NOLOGIN NOSUPERUSER "
                "NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS"
            )
        with migration.connect() as connection:
            pg._run_alembic(connection, "upgrade", "r6bp0063")
    finally:
        migration.dispose()


class Sources(PrivateFixtures):
    def __init__(self):
        super().__init__()
        self.now = datetime.now(UTC) - timedelta(seconds=1)
        self.history_requests = []

    def transport(self, stream):
        original = super().transport(stream)

        async def wire(request):
            if request.url.path != "/games/history/v2":
                return await original.handle_async_request(request)
            assert stream == "itad"
            assert request.method == "GET"
            self.history_requests.append(request.url.path)
            rows = []
            for days, amount in ((3, 100), (2, None), (1, 0)):
                rows.append(
                    dict(
                        timestamp=(self.now - timedelta(days=days)).isoformat(),
                        shop=dict(id=61, name="Steam"),
                        deal=None
                        if amount is None
                        else dict(
                            price=dict(
                                amount=amount, amountInt=amount * 100, currency="USD"
                            ),
                            regular=dict(amount=100, amountInt=10000, currency="USD"),
                            cut=100 - amount,
                        ),
                    )
                )
            return httpx.Response(200, json=rows)

        return httpx.MockTransport(wire)


def activate(resources, selection, sources):
    admin, runtime, *_, owners = resources
    owner = owners[0]
    with admin.connect() as connection:
        raw = connection.scalar(
            text("SELECT plan FROM gmi.strategy_control WHERE owner_user_id=:o"),
            dict(o=owner),
        )
    model = StrategyPlan.model_validate_json(json.dumps(raw))
    history = HistoryRequest(
        binding=ItadBinding(
            igdb_id=selection["igdb_id"],
            steam_app_id=sources.itad.app_id,
            itad_id=ITAD_ID,
            selection_revision=selection["research_object_revision"],
        ),
        window_start=sources.now - timedelta(days=30),
        window_end=sources.now,
    )
    use = HistoryUse(
        request_sha256=history.sha256,
        authorization_reference="fictional-full-product-history",
        expires_at=model.expires_at,
        retention_until=sources.now + timedelta(days=1),
        collection=True,
        storage=True,
        model_metrics=True,
        display=True,
        export=True,
        # Exercise ordinary runtime composition; mock_source_sockets intercepts
        # its HTTP transport and the canonical isolation blocks all external IO.
        synthetic=False,
    )
    plan = CompetitionPlan.model_validate_json(
        json.dumps(
            dict(
                version="strategic-competition-plan-v2",
                model_plan=model.model_dump(mode="json"),
                collection_authorization_reference="fictional-full-product",
                source_charge="explicitly-included-no-incremental-charge",
                profiles=[],
                histories=[
                    dict(
                        request=history.model_dump(mode="json"),
                        use=use.model_dump(mode="json"),
                    )
                ],
                deadline_seconds=CompetitionBudget(0, 1).strategy_seconds,
            )
        )
    )
    receipts = [
        CollectionReceipt(call=call).model_dump(mode="json") for call in plan.calls
    ]
    with runtime.operator_engine.begin() as connection:
        assert connection.scalar(
            text(
                "SELECT gmi.configure_competition_collection("
                ":o,CAST(:p AS jsonb),CAST(:r AS jsonb),true)"
            ),
            dict(o=owner, p=plan.model_dump_json(), r=json.dumps(receipts)),
        )
    return plan
