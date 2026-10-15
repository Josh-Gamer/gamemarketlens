"""Publication associations retain versions without claiming event equivalence."""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, cast

import pytest

from game_market_intel.research_reports.news_evidence import RetainedNewsExcerpt
from game_market_intel.research_reports.news_relations import (
    Channel,
    NewsPublicationGroup,
    publication_groups,
)
from game_market_intel.sources.steam_news import SteamNewsRequest, project_steam_news

if TYPE_CHECKING:
    from test_news_evidence import NOW, OTHER, OWNER, REQUEST, grant
else:
    from tests.unit.test_news_evidence import NOW, OTHER, OWNER, REQUEST, grant


def record(
    *,
    gid: str = "99001",
    text: str = "The synthetic release is planned next month.",
    url: str | None = None,
    app: int = 123,
    subject: str = "target",
    retrieved_at: datetime = NOW,
    **uses: object,
) -> RetainedNewsExcerpt:
    request = SteamNewsRequest(
        subject_id=subject,
        steam_app_id=app,
        window_start=NOW - timedelta(days=90),
        window_end=NOW,
    )
    row = {
        "appid": app,
        "gid": gid,
        "title": "Same synthetic headline",
        "url": url or f"https://example.com/{app}/news/{gid}",
        "author": "Unverified author",
        "contents": text,
        "date": int((NOW - timedelta(days=2)).timestamp()),
        "is_external_url": True,
        "feedname": "synthetic_news",
        "feedlabel": "Same synthetic feed",
    }
    body = json.dumps({"appnews": {"appid": app, "newsitems": [row]}}).encode()
    saved = project_steam_news(body, request, retrieved_at)
    permissions: dict[str, object] = {"display": True}
    permissions.update(uses)
    return RetainedNewsExcerpt(
        request=request,
        item=saved.items[0],
        use=grant(saved, **permissions),
        retrieved_at=retrieved_at,
        response_sha256=saved.response_sha256,
        response_bytes=saved.response_bytes,
    )


def groups(
    *records: RetainedNewsExcerpt,
    channel: Channel = "model",
    now: datetime = NOW,
) -> tuple[NewsPublicationGroup, ...]:
    return publication_groups(
        records,
        owner_user_id=OWNER,
        product_request_id=REQUEST,
        synthetic=True,
        channel=channel,
        now=now,
    )


def test_empty_manifest_does_not_assert_no_real_events() -> None:
    assert groups() == ()


def test_exact_replay_collapses_without_changing_original() -> None:
    source = record()
    original = source.model_dump_json()
    result = groups(source, source)
    assert len(result) == 1
    assert result[0].record_sha256 == (source.sha256,)
    assert result[0].relations == ()
    assert result[0].method_version == "exact-publication-relations-v1"
    assert not result[0].event_equivalence_verified
    assert not result[0].publisher_independence_verified
    assert source.model_dump_json() == original
    assert (
        NewsPublicationGroup.model_validate_json(result[0].model_dump_json())
        == result[0]
    )


def test_same_news_id_preserves_changed_snapshots_and_unknown_update_time() -> None:
    previous = record()
    current = record(
        text="The synthetic release is now postponed.",
        retrieved_at=NOW + timedelta(days=1),
    )
    result = groups(previous, current, now=NOW + timedelta(days=1))
    assert len(result) == 1
    grouped = result[0]
    assert set(grouped.record_sha256) == {previous.sha256, current.sha256}
    assert grouped.first_retrieved_at == NOW
    assert grouped.last_retrieved_at == NOW + timedelta(days=1)
    edge = grouped.relations[0]
    assert edge.bases == ("same_app_news_id", "same_exact_url")
    assert edge.observed_content_difference
    assert edge.source_updated_at is None
    assert previous.item.published_at == current.item.published_at
    assert grouped.interpretation == "publication_association_only"


def test_unchanged_news_seen_again_is_not_a_new_update() -> None:
    first = record()
    later = record(retrieved_at=NOW + timedelta(days=1))
    result = groups(first, later, now=NOW + timedelta(days=1))[0]
    assert len(result.record_sha256) == 2
    edge = result.relations[0]
    assert edge.bases == ("same_app_news_id", "same_exact_url", "same_retained_excerpt")
    assert not edge.observed_content_difference
    assert edge.source_updated_at is None


def test_identical_excerpt_links_distinct_reports_without_proving_reprint() -> None:
    first, copied = record(), record(gid="99002")
    result = groups(first, copied)[0]
    assert set(result.record_sha256) == {first.sha256, copied.sha256}
    assert result.relations[0].bases == ("same_retained_excerpt",)
    assert not result.publisher_independence_verified
    assert not result.event_equivalence_verified
    assert first.item.gid != copied.item.gid


def test_equal_truncated_prefix_does_not_prove_equal_received_content() -> None:
    first = record(text="x" * 1200 + "a" * 10)
    other = record(gid="99002", text="x" * 1200 + "b" * 10)
    assert first.item.excerpt_sha256 == other.item.excerpt_sha256
    assert first.item.received_content_sha256 != other.item.received_content_sha256
    result = groups(first, other)
    assert len(result) == 2 and all(not row.relations for row in result)


def test_same_link_keeps_a_difference_beyond_the_retained_prefix() -> None:
    first = record(text="x" * 1200 + "a" * 10)
    other = record(text="x" * 1200 + "b" * 10)
    edge = groups(first, other)[0].relations[0]
    assert edge.bases == ("same_app_news_id", "same_exact_url")
    assert edge.observed_content_difference


def test_transitive_group_keeps_only_observed_edges() -> None:
    first = record(text="Original excerpt.")
    bridge = record(gid="99002", url=first.item.url, text="Another excerpt.")
    third = record(gid="99003", text=bridge.item.excerpt)
    group = groups(first, bridge, third)[0]
    assert len(group.record_sha256) == 3
    edges = {frozenset(row.record_sha256): row.bases for row in group.relations}
    assert edges == {
        frozenset((first.sha256, bridge.sha256)): ("same_exact_url",),
        frozenset((bridge.sha256, third.sha256)): ("same_retained_excerpt",),
    }
    assert not group.event_equivalence_verified


def test_equal_titles_and_feeds_are_not_dependency_evidence() -> None:
    first = record(text="One event.")
    second = record(gid="99002", text="A separate event.")
    assert first.item.title == second.item.title
    assert first.item.feed_name == second.item.feed_name
    assert len(groups(first, second)) == 2


def test_same_gid_in_another_app_is_not_same_news_identity() -> None:
    first = record(text="One app event.")
    second = record(app=456, subject="reference", text="Another app event.")
    assert first.item.gid == second.item.gid
    assert len(groups(first, second)) == 2


def test_shared_news_does_not_replace_subject_identity() -> None:
    first = record()
    other_subject = record(subject="reference")
    result = groups(first, other_subject)[0]
    assert len(result.record_sha256) == 2
    assert first.request.subject_id != other_subject.request.subject_id
    assert not result.event_equivalence_verified


@pytest.mark.parametrize(
    "url",
    ["https://example.com/article?edition=2", "https://example.com/article#other"],
    ids=["query", "fragment"],
)
def test_url_similarity_is_not_canonical_equivalence(url: str) -> None:
    first = record(url="https://example.com/article", text="First body.")
    second = record(gid="99002", url=url, text="Second body.")
    assert len(groups(first, second)) == 2


def test_restricted_bridge_cannot_leak_into_reader_groups() -> None:
    first = record(text="First body.", export=False)
    hidden = record(gid="99002", url=first.item.url, text="Copied body.", display=False)
    third = record(gid="99003", text="Copied body.")
    assert len(groups(first, hidden, third)) == 1
    web = groups(first, hidden, third, channel="web")
    assert len(web) == 2
    web_json = json.dumps([row.model_dump(mode="json") for row in web])
    assert hidden.sha256 not in web_json
    pdf = groups(first, hidden, third, channel="pdf")
    assert len(pdf) == 1
    assert set(pdf[0].record_sha256) == {hidden.sha256, third.sha256}
    assert first.sha256 not in pdf[0].model_dump_json()


def test_model_denial_does_not_hide_web_or_pdf_permission() -> None:
    source = record(model_text=False)
    assert groups(source) == ()
    assert len(groups(source, channel="web")) == 1
    assert len(groups(source, channel="pdf")) == 1


@pytest.mark.parametrize(
    "uses",
    [{"owner_user_id": OTHER}, {"product_request_id": OTHER}, {"synthetic": False}],
    ids=["other-owner", "other-request", "live-authority"],
)
def test_unpermitted_input_still_requires_owned_request(
    uses: dict[str, object],
) -> None:
    value = record(model_text=False).model_dump(mode="python")
    value["use"].update(uses)
    source = RetainedNewsExcerpt.model_validate(value)
    with pytest.raises(ValueError):
        groups(source)


def test_expired_external_custody_cannot_participate_or_be_renewed() -> None:
    deadline = NOW + timedelta(seconds=1)
    source = record(custody="external_deadline", retention_until=deadline)
    assert groups(source, now=NOW)
    with pytest.raises(ValueError, match="retention"):
        groups(source, now=deadline)
    assert source.use.retention_until == deadline


def test_manual_custody_does_not_inherit_an_execution_deadline() -> None:
    source = record()
    assert groups(source, now=NOW + timedelta(days=400))
    assert source.use.retention_until is None


def test_record_bound_applies_before_deduplicating_replays() -> None:
    source = record()
    with pytest.raises(ValueError, match="bounded manifest"):
        groups(*((source,) * 21))


def test_input_order_does_not_change_groups_or_relation_order() -> None:
    first = record(text="First body.")
    second = record(gid="99002", text="Second body.", url=first.item.url)
    third = record(gid="99003", text="Second body.")
    assert groups(first, second, third) == groups(third, first, second)


def test_empty_input_still_requires_valid_channel_and_time() -> None:
    with pytest.raises(ValueError, match="channel"):
        groups(channel=cast(Channel, "unsupported"))
    with pytest.raises(ValueError, match="UTC"):
        groups(now=NOW.replace(tzinfo=None))
