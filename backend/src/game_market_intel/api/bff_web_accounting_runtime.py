"""Lifecycle composition for the separately admitted SC49 receipt worker."""

from __future__ import annotations

from typing import TYPE_CHECKING

from game_market_intel.api.bff_http_common import BffWorkerExecutor
from game_market_intel.research_reports.official_web_accounting_wait import (
    OfficialWebAccountingWait,
)
from game_market_intel.research_reports.official_web_wait_claim import (
    WebAccountingClaim,
)
from game_market_intel.services.official_web_wait_background import (
    OfficialWebWaitBackground,
)
from game_market_intel.services.official_web_wait_lookup import (
    run_official_web_wait_lookup,
)
from game_market_intel.storage.postgresql.official_web_wait_fee_store import (
    PostgresqlOfficialWebWaitFeeStore,
)
from game_market_intel.storage.postgresql.official_web_wait_store import (
    PostgresqlOfficialWebWaitStore,
)

if TYPE_CHECKING:
    from game_market_intel.api.bff_application_config import BffApplicationConfiguration
    from game_market_intel.api.bff_application_resources import BffApplicationFactories


def build_web_accounting_background(
    config: BffApplicationConfiguration,
    factories: BffApplicationFactories,
    store: PostgresqlOfficialWebWaitStore,
) -> OfficialWebWaitBackground:
    keys, account = config.joint_key_source, config.official_web_log_account_sha256
    controlled = config.controlled_research
    transport = factories.official_web_transport
    if (
        keys is None
        or account is None
        or not config.product_queue_enabled
        or controlled is None
        or controlled.mode != "joint_trial"
        or factories.joint_synthetic != (transport is not None)
    ):
        raise RuntimeError("Web accounting background resources are unavailable.")
    executor = BffWorkerExecutor()
    fees = PostgresqlOfficialWebWaitFeeStore(store)

    async def lookup(claim: WebAccountingClaim) -> OfficialWebAccountingWait:
        return await run_official_web_wait_lookup(
            store,
            fees,
            executor,
            claim,
            authenticated_account_sha256=account,
            api_key=keys.official_web,
            clock=factories.utc_clock,
            transport=transport() if transport is not None else None,
        )

    return OfficialWebWaitBackground(store, executor, lookup, clock=factories.utc_clock)
