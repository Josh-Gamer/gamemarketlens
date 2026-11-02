"""Typed C dates from retained publisher metadata and reviewed source quotations.

This pure projection grants no execution or current access authority. Its owner
must fence dispatch/read access separately; re-projection validates saved proofs.
Relative dates stay in source prose and never inherit publication/retrieval time.
"""

from __future__ import annotations

from datetime import datetime

from game_market_intel.research_reports.event_evidence import event_text_hashes
from game_market_intel.research_reports.news_events import NewsEventTime
from game_market_intel.research_reports.news_evidence import RetainedNewsExcerpt
from game_market_intel.research_reports.news_review import publishable_events
from game_market_intel.research_reports.strategy_news_bundle import NewsStrategyBundle
from game_market_intel.research_reports.strategy_numeric_facts import (
    NumericFact,
    NumericMeaning,
    NumericQualification,
)


def news_numeric_facts(
    bundle: NewsStrategyBundle, *, now: datetime
) -> tuple[NumericFact, ...]:
    bundle.require_retained(now)
    artifact = bundle.news_view.artifact
    if artifact is None:
        return ()
    records = {row.sha256: row for row in bundle.records if row.use.model_text}
    titles = {row.subject_id: row.title for row in bundle.scope_for("model").subjects}
    facts = [
        NumericFact(
            subject_id=record.request.subject_id,
            subject_title=titles[record.request.subject_id],
            evidence_id=record.evidence_id,
            evidence_sha256=record.item.excerpt_sha256,
            meaning="news_publication_time",
            value=record.item.published_at,
            unit="utc_timestamp",
            observed_at=record.retrieved_at,
            scope="Steam news / publisher timestamp",
            qualification="publication_not_occurrence",
        )
        for record in records.values()
        if isinstance(record, RetainedNewsExcerpt)
    ]
    # No callback grants dispatch here: this is deterministic stored-data replay.
    reviewed = publishable_events(
        artifact,
        owner_user_id=str(bundle.news.context.owner_user_id),
        channel="model",
        now=now,
        check=lambda: None,
    )
    for reviewed_event in reviewed:
        event = reviewed_event.event
        kinds: tuple[
            tuple[NewsEventTime | None, NumericMeaning, NumericQualification], ...
        ] = (
            (event.occurred, "news_occurrence_date", "reported_event_date"),
            (event.planned, "news_planned_date", "planned_not_occurred"),
            (event.updated, "news_updated_date", "reported_update_date"),
        )
        for value, meaning, qualification in kinds:
            if value is None or value.calendar is None:
                continue
            record = records[value.quote.record_sha256]
            facts.append(
                NumericFact(
                    subject_id=event.subject_id,
                    subject_title=titles[event.subject_id],
                    evidence_id=record.evidence_id,
                    evidence_sha256=event_text_hashes(record)[0],
                    meaning=meaning,
                    value=value.calendar,
                    unit="calendar_period",
                    observed_at=record.retrieved_at,
                    scope=(
                        f"Steam news / {event.event_id}"
                        if isinstance(record, RetainedNewsExcerpt)
                        else f"Official web excerpt / {event.event_id}"
                    ),
                    qualification=qualification,
                )
            )
    return tuple(facts)
