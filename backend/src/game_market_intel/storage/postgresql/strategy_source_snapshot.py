"""Batch C custody reads without changing their restricted SQL or transaction.

Only fixed function calls are combined. Each retained family still runs its
existing live authorization/custody checks; no cache, commit or new grants.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.research_reports.automatic_collection_run import (
    parse_collection_run,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.event_absence import EventAbsenceSeal
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.saved_events import EventJournalSeal
from game_market_intel.research_reports.saved_news import (
    NewsJournalSeal,
    NewsModelCompletion,
)
from game_market_intel.storage.commercial_strategy_snapshot import (
    StoredCommercialStrategySnapshot,
)
from game_market_intel.storage.competition_snapshot import StoredCompetitionSnapshot
from game_market_intel.storage.event_snapshot import StoredEventSnapshot
from game_market_intel.storage.news_snapshot import StoredNewsSnapshot
from game_market_intel.storage.news_strategy_snapshot import StoredNewsStrategySnapshot
from game_market_intel.storage.postgresql.daily_product import (
    PostgresqlDailyProductRepository,
)
from game_market_intel.storage.report_extension_snapshot import StoredStrategyPayload


def competition_snapshot(
    owner: UUID,
    report: str,
    payload: StoredStrategyPayload,
    raw: object,
    value: object,
) -> StoredCompetitionSnapshot:
    if (
        type(raw) is not bytes
        or not 1 <= len(raw) <= 1_048_576
        or type(value) is not dict
        or set(value) != {"receipt", "product_attempt_id", "product_request_sha256"}
    ):
        raise ResearchCostUnavailable()
    collection = parse_collection_run(json.dumps(value["receipt"]))
    product = ProductExecutionContext(
        owner, UUID(value["product_attempt_id"]), value["product_request_sha256"]
    )
    if (
        collection.owner_user_id != owner
        or collection.report_id != report
        or collection.run_id != payload.selected
    ):
        raise ResearchCostUnavailable()
    return StoredCompetitionSnapshot(payload, raw, collection, product)


def capture(
    session: Session,
    owner: UUID,
    active: Callable[[], None],
    report: str,
    payload: StoredStrategyPayload,
    *,
    shared_read: bool = False,
) -> StoredNewsStrategySnapshot:
    lookup = payload.news
    if lookup is None or lookup.context.owner_user_id != owner:
        raise ResearchCostUnavailable()
    active()
    # All branches are fixed SQL selected by bounded saved routing. Historical C
    # without commercial data does not resolve/call commercial-only functions.
    competition = (
        "gmi.read_competition_collection(:owner,:report,:strategy),"
        "gmi.read_competition_publication(:owner,:report,:strategy)"
        if payload.competition
        else "NULL::bytea,NULL::jsonb"
    )
    execution = (
        "gmi.read_automatic_research_plan(:owner,:attempt)"
        if not payload.competition or payload.commercial
        else "NULL::bytea"
    )
    commercial = (
        "commercial.phases,commercial.contents"
        if payload.commercial
        else "NULL::text[],NULL::bytea[]"
    )
    commercial_join = (
        " CROSS JOIN LATERAL (SELECT array_agg(phase ORDER BY ordinal) AS phases,"
        "array_agg(content ORDER BY ordinal) AS contents "
        "FROM gmi.read_saved_gamalytic_phases(:owner,:report,:attempt,:execution) "
        "WITH ORDINALITY AS saved(phase,content,ordinal)) AS commercial"
        if payload.commercial
        else ""
    )
    # Function scans return one sealed news row; missing or multiple rows fail.
    # Array aggregation preserves commercial order and does not duplicate the
    # large news or competition bytes for each commercial phase.
    row = session.execute(
        text(
            "SELECT news.content,news.seal,news.model_completion,"
            + competition
            + ","
            + execution
            + ","
            + commercial
            + " FROM gmi.read_saved_news_outcome(:owner,:report,:news) AS news"
            + commercial_join
        ),
        dict(
            owner=owner,
            report=report,
            strategy=payload.selected,
            news=lookup.run_id,
            attempt=lookup.context.attempt_id,
            execution=lookup.execution_sha256,
        ),
    ).one()
    raw, seal_value, completion_value, comp_raw, comp_value, plan, phases, contents = (
        row
    )
    products = PostgresqlDailyProductRepository(session, owner, active)
    read_attempt = products.read_saved if shared_read else products.read
    attempt = read_attempt(lookup.context.attempt_id)
    if not isinstance(raw, (bytes, memoryview)) or attempt is None:
        raise ResearchCostUnavailable()
    completion = (
        NewsModelCompletion.model_validate_json(json.dumps(completion_value))
        if completion_value is not None
        else None
    )
    if not isinstance(seal_value, dict):
        raise ResearchCostUnavailable()
    version = seal_value.get("version")
    news: StoredNewsSnapshot | StoredEventSnapshot
    if version in {"news-journal-seal-v2", "event-absence-seal-v1"}:
        seal = (
            EventJournalSeal.model_validate_json(json.dumps(seal_value))
            if version == "news-journal-seal-v2"
            else EventAbsenceSeal.model_validate_json(json.dumps(seal_value))
        )
        news = StoredEventSnapshot.capture(
            bytes(raw),
            owner=owner,
            report_id=report,
            context=lookup.context,
            seal=seal,
            attempt=attempt,
            model_completion=completion,
        )
    else:
        news = StoredNewsSnapshot.capture(
            bytes(raw),
            owner=owner,
            report_id=report,
            context=lookup.context,
            seal=NewsJournalSeal.model_validate_json(json.dumps(seal_value)),
            attempt=attempt,
            model_completion=completion,
        )
    collection = (
        competition_snapshot(owner, report, payload, comp_raw, comp_value)
        if payload.competition
        else None
    )
    if (not payload.competition or payload.commercial) and (
        type(plan) is not bytes or not 1 <= len(plan) <= 65536
    ):
        raise ResearchCostUnavailable()
    saved_commercial = None
    if payload.commercial:
        if type(phases) is not list or type(contents) is not list:
            raise ResearchCostUnavailable()
        saved_commercial = StoredCommercialStrategySnapshot.capture(
            lookup.context,
            lookup.execution_sha256,
            tuple(zip(phases, contents, strict=True)),
        )
    return StoredNewsStrategySnapshot(payload, news, collection, plan, saved_commercial)
