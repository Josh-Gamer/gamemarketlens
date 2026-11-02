"""Deterministic publication associations, never automatic event equivalence."""

from __future__ import annotations

from datetime import datetime
from itertools import combinations
from typing import Literal

from pydantic import Field, field_validator

from game_market_intel.research_reports.event_evidence import (
    MAX_EVENT_RECORDS,
    RetainedEventExcerpt,
    event_text_hashes,
    event_truncated,
    event_url,
    require_event_inventory,
)
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.news_evidence import RetainedNewsExcerpt
from game_market_intel.research_reports.strategy_contract import Hash, Key, fingerprint
from game_market_intel.sources.itad_projection import Closed

Channel = Literal["model", "web", "pdf"]
Basis = Literal["same_app_news_id", "same_exact_url", "same_retained_excerpt"]


class NewsPublicationRelation(Closed):
    record_sha256: tuple[Hash, Hash]
    bases: tuple[Basis, ...] = Field(min_length=1, max_length=3)
    observed_content_difference: bool
    # Comparing snapshots cannot identify when or why a publisher edited content.
    source_updated_at: None = None


class NewsPublicationGroup(Closed):
    method_version: Literal["exact-publication-relations-v1"] = (
        "exact-publication-relations-v1"
    )
    group_id: Key
    record_sha256: tuple[Hash, ...] = Field(min_length=1, max_length=MAX_EVENT_RECORDS)
    relations: tuple[NewsPublicationRelation, ...] = Field(
        max_length=MAX_EVENT_RECORDS * (MAX_EVENT_RECORDS - 1) // 2
    )
    first_retrieved_at: datetime
    last_retrieved_at: datetime
    interpretation: Literal["publication_association_only"] = (
        "publication_association_only"
    )
    # These groups cannot be counted as distinct events or independent witnesses.
    event_equivalence_verified: Literal[False] = False
    publisher_independence_verified: Literal[False] = False
    _utc = field_validator("first_retrieved_at", "last_retrieved_at")(utc)


def _permitted(record: RetainedEventExcerpt, channel: Channel) -> bool:
    if channel == "model":
        return record.use.model_text
    if channel == "web":
        return record.use.display
    if channel == "pdf":
        return record.use.export
    raise ValueError("Unsupported news publication channel.")


def _relation(
    left: RetainedEventExcerpt, right: RetainedEventExcerpt
) -> NewsPublicationRelation | None:
    bases: list[Basis] = []
    if (
        isinstance(left, RetainedNewsExcerpt)
        and isinstance(right, RetainedNewsExcerpt)
        and (left.request.steam_app_id, left.item.gid)
        == (right.request.steam_app_id, right.item.gid)
    ):
        bases.append("same_app_news_id")
    if event_url(left) == event_url(right):
        bases.append("same_exact_url")
    left_hashes, right_hashes = event_text_hashes(left), event_text_hashes(right)
    if (
        not event_truncated(left)
        and not event_truncated(right)
        and left_hashes[0] == right_hashes[0]
    ):
        # Equal retained text does not prove a reprint or a full article.
        bases.append("same_retained_excerpt")
    if not bases:
        return None
    return NewsPublicationRelation(
        record_sha256=(left.sha256, right.sha256),
        bases=tuple(bases),
        observed_content_difference=left_hashes != right_hashes,
    )


def publication_groups(
    records: tuple[RetainedEventExcerpt, ...],
    *,
    owner_user_id: str,
    product_request_id: str,
    synthetic: bool,
    channel: Channel,
    now: datetime,
) -> tuple[NewsPublicationGroup, ...]:
    """Keep every distinct permitted snapshot and only proven association edges.

    Exact replays collapse by full retained-record hash. Permission filtering
    precedes association, so a restricted record cannot bridge public groups or
    expose its hash. Each supplied record still needs valid ownership/custody.
    Same titles, feed names, similar wording and URL guesses are not evidence of
    dependency. Different news IDs with equal text remain separate snapshots.
    Source correction, reprint status, event identity and independent testimony
    need semantic review; these groups establish none of those claims.
    """
    utc(now)
    if channel not in ("model", "web", "pdf"):
        raise ValueError("Unsupported news publication channel.")
    require_event_inventory(records)
    permitted: dict[str, RetainedEventExcerpt] = {}
    for record in records:
        record.require_retained(owner_user_id, now)
        if (
            record.use.product_request_id != product_request_id
            or record.use.synthetic != synthetic
        ):
            raise ValueError("Publication associations cannot mix owned requests.")
        if _permitted(record, channel):
            permitted[record.sha256] = record
    keys = sorted(permitted)
    edges = []
    neighbours: dict[str, set[str]] = {key: set() for key in keys}
    for left_key, right_key in combinations(keys, 2):
        edge = _relation(permitted[left_key], permitted[right_key])
        if edge is not None:
            edges.append(edge)
            neighbours[left_key].add(right_key)
            neighbours[right_key].add(left_key)
    result = []
    visited: set[str] = set()
    for key in keys:
        if key in visited:
            continue
        pending = [key]
        members: set[str] = set()
        while pending:
            current = pending.pop()
            if current in members:
                continue
            members.add(current)
            pending.extend(neighbours[current] - members)
        visited.update(members)
        ordered = tuple(sorted(members))
        times = [permitted[member].retrieved_at for member in ordered]
        result.append(
            NewsPublicationGroup(
                group_id="news-group-" + fingerprint(ordered)[:24],
                record_sha256=ordered,
                relations=tuple(
                    edge for edge in edges if edge.record_sha256[0] in members
                ),
                first_retrieved_at=min(times),
                last_retrieved_at=max(times),
            )
        )
    return tuple(result)
