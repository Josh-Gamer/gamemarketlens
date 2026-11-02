"""Exact SQL composition for the shared source queue, not fresh-call authority."""

from collections.abc import Callable

import pytest

from game_market_intel.storage.postgresql import (
    commercial_product_definitions as commercial,
)
from game_market_intel.storage.postgresql import (
    competition_source_schedule as competition,
)
from game_market_intel.storage.postgresql import news_product_definitions as news
from game_market_intel.storage.postgresql import official_web_phase_access as access
from game_market_intel.storage.postgresql import official_web_source_schedule as web
from game_market_intel.storage.postgresql import (
    product_job_execution_install as execution,
)
from game_market_intel.storage.postgresql import product_job_source as source
from game_market_intel.storage.postgresql import source_schedule_binding as binding
from game_market_intel.storage.postgresql import source_schedule_schema as queue
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

SOURCE = access.source_operation(
    commercial.TRANSFORMS[source.SOURCE_SIGNATURE](
        news.TRANSFORMS[source.SOURCE_SIGNATURE](source.SOURCE)
    )
)
PARENT = commercial.TRANSFORMS[binding.PARENT_SIGNATURE](
    news.TRANSFORMS[binding.PARENT_SIGNATURE](competition.parent_body(binding.PARENT))
)
COMMAND = commercial.TRANSFORMS[queue.SIGNATURE](
    news.TRANSFORMS[queue.SIGNATURE](
        replace_once(
            competition.command_body(binding.BOUND_COMMAND),
            "\nBEGIN\n",
            "\nBEGIN\n" + dict(execution.HOOKS)[queue.SIGNATURE],
        )
    )
)
PREDECESSORS = (
    (source.SOURCE_SIGNATURE, web.source, SOURCE),
    (binding.PARENT_SIGNATURE, web.parent, PARENT),
    (queue.SIGNATURE, web.command, COMMAND),
)


@pytest.mark.parametrize(
    "signature,transform,previous", PREDECESSORS, ids=["source", "parent", "command"]
)
def test_exact_composition_keeps_existing_protection(
    signature: str, transform: Callable[[str], str], previous: str
) -> None:
    assert signature
    changed = transform(previous)
    with pytest.raises(ValueError):
        transform(changed)
    with pytest.raises(ValueError):
        transform("SELECT true")
    if transform is web.command:
        for guard in (
            "gmi.require_product_job_source(",
            "gmi.password_business_guard",
            "source_queue_duplicate",
            "source_queue_full",
            "source_owner_queue_full",
            "state='running')>=2",
            "state='waiting')>=12",
            "interval '90 seconds'",
            "item.credential_digest IS DISTINCT FROM",
            "p_step='gamalytic-detail'",
            "p_step ~ '^news-[0-5]$'",
            "p_step ~ '^competition-history-[0-5]$'",
        ):
            assert guard in previous and guard in changed
        assert changed.index("Web source step unavailable.") < changed.index(
            "source_schedule_control WHERE singleton=1 FOR UPDATE"
        )


def test_queue_is_not_a_new_money_or_dispatch_path() -> None:
    assert "gmi.require_product_job_source_phase(job,'news')" in web.REQUIRE
    for forbidden in (
        "research_cost_control",
        "lock_official_web_money_internal",
        "INSERT INTO",
        "GRANT ",
        "CREATE TABLE",
    ):
        assert forbidden not in web.REQUIRE
    assert "source_one_provider" not in web.DDL  # Existing unique lane is unchanged.
    assert "tavily" in web.DDL and "official-web-extract" in web.DDL
