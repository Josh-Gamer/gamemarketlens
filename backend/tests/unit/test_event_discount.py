"""Exercise dated, source-bound discounts without changing saved role inputs."""

from typing import TYPE_CHECKING, Literal
from uuid import UUID

import pytest

from game_market_intel.research_reports.event_wording import EventWording
from game_market_intel.research_reports.news_agents import generate_news_events
from game_market_intel.research_reports.news_presentation import NewsEventPresentation
from game_market_intel.research_reports.news_review import (
    NewsEventArtifact,
    publishable_events,
)
from game_market_intel.research_reports.strategy_contract import Wording

if TYPE_CHECKING:
    from test_event_semantic_review import semantic_artifact
    from test_news_agents import Client
    from test_news_events import event
    from test_news_evidence import NOW, OWNER, REQUEST
    from test_news_relations import record
else:
    from tests.unit.test_event_semantic_review import semantic_artifact
    from tests.unit.test_news_agents import Client
    from tests.unit.test_news_events import event
    from tests.unit.test_news_evidence import NOW, OWNER, REQUEST
    from tests.unit.test_news_relations import record

OFFER = "Synthetic Steam promotion: 50% off."


def run_review(previous: NewsEventArtifact) -> NewsEventArtifact:
    client = Client((previous.draft, previous.review))
    result = generate_news_events(
        previous.records,
        owner_user_id=OWNER,
        product_request_id=REQUEST,
        synthetic=True,
        analysis_id=UUID(int=1),
        client=client,
        model="synthetic-model",
        clock=lambda: NOW,
        check=lambda: None,
        subjects=previous.subjects,
    )
    assert len(client.calls) == 2
    assert result.roles == previous.roles
    assert result.draft == previous.draft and result.review == previous.review
    return NewsEventArtifact.model_validate_json(result.model_dump_json())


@pytest.mark.parametrize("channel", ["web", "pdf", "model"])
@pytest.mark.parametrize(
    "cn,tw", [("五折", "五折"), ("半价", "半價"), ("50%折扣", "五折")]
)
def test_half_price_needs_the_reviewed_quote_and_preserves_old_receipts(
    channel: Literal["web", "pdf", "model"], cn: str, tw: str
) -> None:
    source = record(text=OFFER, export=True)
    reason = EventWording(en=OFFER, zh_cn=f"Steam {cn}。", zh_tw=f"Steam {tw}。")
    candidate = event(source)
    old = semantic_artifact(
        (source,), (candidate,), ({"reason": reason, "status": "supported"},)
    )
    before = old.model_dump_json()
    assert "review_number_rule" not in before
    with pytest.raises(ValueError):
        Wording.model_validate(reason.model_dump())
    current = run_review(old)
    restored = NewsEventArtifact.model_validate_json(before)
    for artifact, count in ((current, 1), (restored, 0)):
        shown = publishable_events(
            artifact, owner_user_id=OWNER, channel=channel, now=NOW, check=lambda: None
        )
        assert len(shown) == count
        if shown:
            assert shown[0].review.reason == reason
            assert shown[0].review.checked_record_sha256 == (source.sha256,)
            view = NewsEventPresentation(
                event=shown[0].event,
                evidence_ids=(source.evidence_id,),
                review_status="supported",
                review_reason=reason,
            )
            assert view.event.quotes == candidate.quotes
    assert old.model_dump_json() == before


@pytest.mark.parametrize(
    "quote,en,cn,tw",
    [
        ("40% off", OFFER, "五折", "半價"),
        ("50% growth", OFFER, "五折", "半價"),
        ("Up to 50% off", OFFER, "五折", "半價"),
        ("150% off", OFFER, "五折", "半價"),
        ("10.50% off", OFFER, "五折", "半價"),
        (OFFER, "50 copies", "五折", "半價"),
        (OFFER, "50% voted", "五折", "半價"),
        (OFFER, "Not 50% off", "五折", "半價"),
        (OFFER, "40% off", "五折", "半價"),
        (OFFER, OFFER, "五折", "八五折"),
        (OFFER, OFFER, "五折", "五折起"),
        (OFFER, OFFER, "最高五折", "半價"),
        (OFFER, OFFER, "半价", "不到五折"),
        (OFFER, OFFER, "五折", "增長50%"),
        (OFFER, OFFER, "五折五折", "半價"),
        (OFFER, OFFER, "五折", "半價加送50件"),
        (OFFER, "50% off for 7 days", "半价6天", "半價7天"),
        (OFFER, "50% off for 7 days", "7天半价", "半價7天"),
    ],
)
def test_discount_exception_cannot_hide_other_claims(
    quote: str, en: str, cn: str, tw: str
) -> None:
    wording = EventWording(en=en, zh_cn=cn, zh_tw=tw)
    with pytest.raises(ValueError):
        wording.require_review_numbers((), (quote,))


def test_price_words_beside_an_unrelated_count_keep_legacy_validation() -> None:
    reason = EventWording(
        en="Half price on 50 games.", zh_cn="50 款游戏半价。", zh_tw="50 款遊戲半價。"
    )
    assert not reason.mentions_half_price()
    reason.require_review_numbers((), ("Half price on 50 games.",))
    sale = EventWording(en="50% off for 7 days", zh_cn="半价7天", zh_tw="五折7天")
    sale.require_review_numbers((), (OFFER,))


def test_preserve_bound_day_and_reject_a_discount_from_a_sibling() -> None:
    reason = EventWording(
        en="50% off on 2026-03-04", zh_cn="2026-03-04 半价", zh_tw="2026-03-04 五折"
    )
    reason.require_review_numbers(("2026-03-04",), (OFFER,))
    with pytest.raises(ValueError):
        reason.require_review_numbers(("2026-03-05",), (OFFER,))
    other = record(gid="99002", text="Only 40% off.")
    source = record(text=OFFER)
    previous = semantic_artifact(
        (source, other),
        (event(source), event(other, event_id="other")),
        ({}, {"reason": EventWording(en=OFFER, zh_cn="半价", zh_tw="五折")}),
    )
    assert run_review(previous).excluded_review_ids == {"other"}
