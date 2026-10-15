"""Synthetic C excerpt custody; no provider calls or event assertions."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError

from game_market_intel.research_reports.news_evidence import (
    NewsExcerptUse,
    RetainedNewsExcerpt,
    news_model_input,
    retain_news_excerpts,
)
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.sources.steam_news import (
    SteamNewsRequest,
    SteamNewsSnapshot,
    project_steam_news,
)

NOW = datetime(2030, 1, 30, tzinfo=UTC)
OWNER = "11111111-1111-4111-8111-111111111111"
OTHER = "22222222-2222-4222-8222-222222222222"
REQUEST = "33333333-3333-4333-8333-333333333333"


def snapshot() -> SteamNewsSnapshot:
    request = SteamNewsRequest(
        subject_id="target",
        steam_app_id=123,
        window_start=NOW - timedelta(days=90),
        window_end=NOW,
    )
    rows = [
        {
            "appid": 123,
            "gid": str(99001 + index),
            "title": f"Synthetic publication {index}",
            "url": f"https://example.com/news/{index}",
            "author": "Unverified author",
            "contents": content,
            "date": int((NOW - timedelta(days=2)).timestamp()),
            "is_external_url": True,
            "feedname": "synthetic_news",
            "feedlabel": "Synthetic feed",
        }
        for index, content in enumerate(
            ("An update is planned next month.", "Unapproved private excerpt.")
        )
    ]
    body = json.dumps({"appnews": {"appid": 123, "newsitems": rows}}).encode()
    return project_steam_news(body, request, NOW)


def grant(
    saved: SteamNewsSnapshot, index: int = 0, /, **changes: object
) -> NewsExcerptUse:
    value: dict[str, object] = {
        "owner_user_id": OWNER,
        "product_request_id": REQUEST,
        "request_sha256": fingerprint(saved.request.model_dump(mode="json")),
        "item_sha256": fingerprint(saved.items[index].model_dump(mode="json")),
        "gid": saved.items[index].gid,
        "authorization_reference": "synthetic-excerpt-purpose-v1",
        "storage": True,
        "model_text": True,
        "display": False,
        "export": True,
        "synthetic": True,
        "custody": "report_manual_deletion",
        "retention_until": None,
    }
    value.update(changes)
    return NewsExcerptUse.model_validate(value)


def allow(saved: SteamNewsSnapshot, uses: tuple[NewsExcerptUse, ...]) -> None:
    assert saved.request.steam_app_id == 123
    assert all(
        row.authorization_reference == "synthetic-excerpt-purpose-v1" for row in uses
    )


def retained(**changes: object) -> RetainedNewsExcerpt:
    saved = snapshot()
    return retain_news_excerpts(
        saved,
        (grant(saved, **changes),),
        owner_user_id=OWNER,
        product_request_id=REQUEST,
        synthetic=True,
        now=NOW,
        check=allow,
    )[0]


def test_exact_excerpt_projection_and_independent_times() -> None:
    record = retained()
    evidence = record.evidence(OWNER, NOW)
    assert evidence.statement == "An update is planned next month."
    assert evidence.nature == "testimony"
    assert evidence.reading_extent == "bounded_excerpt"
    assert evidence.observed_at == NOW and evidence.time_basis == "retrieved_snapshot"
    assert record.item.published_at == NOW - timedelta(days=2)
    assert evidence.original_sha256 == record.sha256 != record.response_sha256
    assert (
        evidence.content_sha256
        == hashlib.sha256(evidence.statement.encode()).hexdigest()
    )
    assert evidence.locator == "/item/excerpt"
    value = news_model_input((record,), owner_user_id=OWNER, now=NOW)[0]
    publication = value["publication"]
    assert isinstance(publication, dict)
    assert publication["published_at"] == record.item.published_at.isoformat()
    assert all(
        publication[key] is None for key in ("occurred_at", "planned_for", "updated_at")
    )
    assert publication["publisher_verified"] is False
    assert publication["reported_url_kind"] == "external"
    assert publication["capture_extent"] == "bounded_projection_only"
    assert publication["source_locator"] == "/appnews/newsitems/0/contents"
    assert RetainedNewsExcerpt.model_validate_json(record.model_dump_json()) == record


def test_ungranted_text_and_title_are_not_retained() -> None:
    record = retained()
    serialized = record.model_dump_json()
    assert "Unapproved private excerpt" not in serialized
    assert "Synthetic publication 1" not in serialized
    assert record.item.gid == "99001"


def test_storage_model_web_and_pdf_permissions_are_independent() -> None:
    record = retained(model_text=False, display=True, export=False)
    evidence = record.evidence(OWNER, NOW)
    assert (
        not evidence.model_allowed and evidence.web_allowed and not evidence.pdf_allowed
    )
    assert news_model_input((record,), owner_user_id=OWNER, now=NOW) == ()
    permitted = retained()
    evidence = permitted.evidence(OWNER, NOW)
    assert evidence.model_allowed and not evidence.web_allowed and evidence.pdf_allowed
    assert len(news_model_input((permitted,), owner_user_id=OWNER, now=NOW)) == 1


def test_manual_custody_is_readable_after_execution_without_fake_deadline() -> None:
    record = retained()
    later = NOW + timedelta(days=400)
    assert record.use.retention_until is None
    assert record.evidence(OWNER, later).statement == record.item.excerpt
    assert news_model_input((record,), owner_user_id=OWNER, now=later)


def test_external_custody_expires_without_renewal() -> None:
    deadline = NOW + timedelta(days=1)
    record = retained(custody="external_deadline", retention_until=deadline)
    assert record.evidence(OWNER, deadline - timedelta(microseconds=1))
    for when in (deadline, deadline + timedelta(days=1)):
        with pytest.raises(ValueError, match="retention"):
            record.evidence(OWNER, when)
        with pytest.raises(ValueError, match="retention"):
            news_model_input((record,), owner_user_id=OWNER, now=when)
    assert record.use.retention_until == deadline


@pytest.mark.parametrize(
    "when", [NOW, NOW - timedelta(seconds=1)], ids=["at", "before"]
)
def test_cannot_create_already_expired_custody(when: datetime) -> None:
    with pytest.raises(ValidationError, match="custody mismatch"):
        retained(custody="external_deadline", retention_until=when)


@pytest.mark.parametrize(
    "changes",
    [
        {"custody": "external_deadline", "retention_until": None},
        {
            "custody": "report_manual_deletion",
            "retention_until": NOW + timedelta(days=1),
        },
        {"storage": False},
        {"retention_until": NOW.replace(tzinfo=None)},
    ],
    ids=[
        "missing-external",
        "fake-manual-deadline",
        "storage-denied",
        "naive-deadline",
    ],
)
def test_custody_requires_explicit_valid_permission(changes: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        grant(snapshot(), **changes)


@pytest.mark.parametrize(
    "changes",
    [
        {"owner_user_id": OTHER},
        {"product_request_id": OTHER},
        {"synthetic": False},
        {"gid": "99999"},
        {"request_sha256": "0" * 64},
        {"item_sha256": "0" * 64},
    ],
    ids=["owner", "request", "live", "unknown-gid", "request-hash", "item-hash"],
)
def test_exact_request_and_content_binding(changes: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        retained(**changes)


def test_current_permission_callback_can_reject_without_releasing_data() -> None:
    saved = snapshot()
    uses = (grant(saved),)
    called = []

    def reject(value: SteamNewsSnapshot, decisions: tuple[NewsExcerptUse, ...]) -> None:
        called.append((value, decisions))
        raise PermissionError("Current purpose revoked")

    with pytest.raises(PermissionError, match="revoked"):
        retain_news_excerpts(
            saved,
            uses,
            owner_user_id=OWNER,
            product_request_id=REQUEST,
            synthetic=True,
            now=NOW,
            check=reject,
        )
    assert called == [(saved, uses)]


def test_retention_rechecked_at_current_capture_decision() -> None:
    saved = snapshot()
    deadline = NOW + timedelta(seconds=1)
    uses = (grant(saved, custody="external_deadline", retention_until=deadline),)
    with pytest.raises(ValueError, match="retention"):
        retain_news_excerpts(
            saved,
            uses,
            owner_user_id=OWNER,
            product_request_id=REQUEST,
            synthetic=True,
            now=deadline,
            check=allow,
        )


def test_empty_and_ordered_selection_without_invented_evidence() -> None:
    saved = snapshot()
    empty = retain_news_excerpts(
        saved,
        (),
        owner_user_id=OWNER,
        product_request_id=REQUEST,
        synthetic=True,
        now=NOW,
        check=allow,
    )
    assert news_model_input(empty, owner_user_id=OWNER, now=NOW) == ()
    selected = retain_news_excerpts(
        saved,
        (grant(saved, 1), grant(saved, 0)),
        owner_user_id=OWNER,
        product_request_id=REQUEST,
        synthetic=True,
        now=NOW,
        check=allow,
    )
    assert [row.item.ordinal for row in selected] == [0, 1]


@pytest.mark.parametrize("count", [2, 21])
def test_duplicate_and_oversized_grants_rejected(count: int) -> None:
    saved = snapshot()
    with pytest.raises(ValueError, match="Duplicate or oversized"):
        retain_news_excerpts(
            saved,
            (grant(saved),) * count,
            owner_user_id=OWNER,
            product_request_id=REQUEST,
            synthetic=True,
            now=NOW,
            check=allow,
        )


@pytest.mark.parametrize("count", [2, 21])
def test_duplicate_and_oversized_model_inputs_rejected(count: int) -> None:
    with pytest.raises(ValueError, match="Duplicate or oversized"):
        news_model_input((retained(),) * count, owner_user_id=OWNER, now=NOW)


def test_model_inputs_cannot_mix_runs_or_synthetic_authority() -> None:
    first = retained()
    saved = snapshot()
    for changes in ({"product_request_id": OTHER}, {"synthetic": False}):
        use = grant(saved, 1, **changes)
        second = retain_news_excerpts(
            saved,
            (use,),
            owner_user_id=OWNER,
            product_request_id=use.product_request_id,
            synthetic=use.synthetic,
            now=NOW,
            check=allow,
        )[0]
        with pytest.raises(ValueError, match="cannot mix"):
            news_model_input((first, second), owner_user_id=OWNER, now=NOW)


@pytest.mark.parametrize("model_text", [False, True])
def test_owner_and_retention_checks_precede_permission_filtering(
    model_text: bool,
) -> None:
    record = retained(model_text=model_text)
    for owner, when in ((OTHER, NOW), (OWNER, NOW - timedelta(seconds=1))):
        with pytest.raises(ValueError, match="retention"):
            news_model_input((record,), owner_user_id=owner, now=when)


def test_even_empty_reads_require_aware_time() -> None:
    with pytest.raises(ValueError):
        news_model_input((), owner_user_id=OWNER, now=NOW.replace(tzinfo=None))


def test_content_binding_rejects_tampered_saved_metadata() -> None:
    record = retained()
    value = record.model_dump(mode="python")
    value["item"]["title"] = "Unbound replacement title"
    with pytest.raises(ValidationError, match="custody mismatch"):
        RetainedNewsExcerpt.model_validate(value)


def test_stable_item_identity_does_not_conflate_different_retained_versions() -> None:
    original = retained()
    limited = retained(
        custody="external_deadline", retention_until=NOW + timedelta(days=1)
    )
    assert original.publication_id == limited.publication_id
    assert original.evidence_id != limited.evidence_id
    assert original.sha256 != limited.sha256
    values = news_model_input((original, limited), owner_user_id=OWNER, now=NOW)
    assert len(values) == 2
    assert values[0]["evidence"] != values[1]["evidence"]
