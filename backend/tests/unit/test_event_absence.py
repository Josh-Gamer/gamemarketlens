"""Mixed absence and saved gap reading; HTTP and durable source I/O are mocked."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from json import dumps
from pathlib import Path
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest

from game_market_intel.daily_product_usage import (
    DailyUsage,
    ProductAttempt,
    ProductExecutionBinding,
    VerifiedEventAbsence,
    VerifiedNewsAbsence,
)
from game_market_intel.research_reports.event_absence import (
    SAVED_EVENT_RESULT,
    EventAbsenceEvidence,
    SavedEventAbsence,
    verify_event_absence,
)
from game_market_intel.research_reports.model_execution import ModelRequestBinding
from game_market_intel.research_reports.official_web_daily import (
    apply_official_web_journal,
)

if TYPE_CHECKING:
    from test_automatic_official_web_search import case
    from test_event_model_input import acquire, steam, verified
    from test_official_web_page_permission import permission
    from test_owned_official_web import Probe
else:
    from tests.unit.test_automatic_official_web_search import case
    from tests.unit.test_event_model_input import acquire, steam, verified
    from tests.unit.test_official_web_page_permission import permission
    from tests.unit.test_owned_official_web import Probe


def fixture(
    mode: str = "search_failed",
    *,
    usable: bool = False,
    known: bool = True,
    posted: bool = True,
) -> tuple[Probe, EventAbsenceEvidence]:
    p = Probe(
        case(
            urls=None if mode == "no_web" else ("https://studio.example.com",),
            page_permission=permission(
                retention_until=None, model_text=mode != "model_denied"
            ),
        )
    )
    if mode == "search_failed":
        p.http_status["search"] = 503
    elif mode == "extract_failed":
        p.http_timeout = "extract"
    elif mode == "empty_search":
        p.empty_search = True
    raw = acquire(p)
    rows = tuple(r for r in (raw.search, raw.extraction) if r is not None)
    if known:
        confirmed = []
        for row in rows:
            result = verified(row)
            assert result is not None
            confirmed.append(result)
        rows = tuple(confirmed)
    journal, projections = steam(p, usable=usable)
    attempt = p.attempt
    if posted:
        for row in rows:
            assert row is not None
            attempt = apply_official_web_journal(
                attempt, row, policy_sha256=p.execution.policy.sha256, now=p.now()
            )
    return p, EventAbsenceEvidence(
        before=p.captured,
        policy=p.execution.policy,
        quote=p.quote,
        checkpoint=p.checkpoint,
        worker=p.worker,
        journal=journal,
        projections=projections,
        web=rows,
        attempt=attempt,
    )


@pytest.mark.parametrize(
    "mode",
    [
        "no_web",
        "search_failed",
        "extract_failed",
        "empty_search",
        "model_denied",
    ],
)
def test_known_absence_preserves_original_fees_and_only_skips_unused_pair(
    mode: str,
) -> None:
    p, e = fixture(mode)
    before = e.attempt
    source_bytes = tuple(r.model_dump_json() for r in e.web)
    proof = verify_event_absence(e, now=p.now())
    after = before.accept_news_absence(proof)
    assert isinstance(proof, VerifiedEventAbsence)
    assert after.accept_news_absence(proof) == after
    assert isinstance(
        ProductAttempt.model_validate_json(after.model_dump_json()).news_absence,
        VerifiedEventAbsence,
    )
    assert after.original == before.original == e.before.attempt.original
    assert (
        after.stages[:2] == before.stages[:2] and after.stages[4:] == before.stages[4:]
    )
    assert tuple(r.state for r in after.stages[2:4]) == ("no_evidence", "no_evidence")
    assert all(
        r.actual_units is None and r.execution is None for r in after.stages[2:4]
    )
    assert after.held_units == before.held_units - sum(
        r.reserved_units for r in before.stages[2:4]
    )
    assert after.spent_units == before.spent_units
    assert after.source_charges == before.source_charges
    assert after.result is None and not after.successful_report

    def usage(a: ProductAttempt) -> DailyUsage:
        return DailyUsage.from_attempts(a.owner_user_id, a.window, (a,))

    assert usage(after).paid_attempts == usage(before).paid_attempts == 1
    assert usage(after).successful_reports == 0
    assert tuple(r.model_dump_json() for r in e.web) == source_bytes
    assert all(r.credits is None for r in e.web)


@pytest.mark.parametrize(
    ("mode", "usable"),
    [
        ("no_web", True),
        ("success", False),
        ("success", True),
    ],
)
def test_any_substantive_independent_source_forbids_absence(
    mode: str, usable: bool
) -> None:
    p, e = fixture(mode, usable=usable)
    with pytest.raises(ValueError, match="Usable independent"):
        verify_event_absence(e, now=p.now())


@pytest.mark.parametrize(
    ("known", "posted", "message"),
    [
        (False, False, "fee recovery"),
        (True, False, "already posted"),
    ],
)
def test_unknown_and_unposted_source_money_remain_in_recovery(
    known: bool,
    posted: bool,
    message: str,
) -> None:
    p, e = fixture(known=known, posted=posted)
    before = e.attempt.model_dump_json()
    with pytest.raises(ValueError, match=message):
        verify_event_absence(e, now=p.now())
    assert e.attempt.model_dump_json() == before
    assert e.attempt.news_absence is None


@pytest.mark.parametrize(
    "change", ["missing", "duplicate", "foreign", "expired", "model_started"]
)
def test_missing_custody_or_execution_protection_cannot_become_absence(
    change: str,
) -> None:
    p, e = fixture("extract_failed")
    now = p.now()
    if change == "missing":
        e = replace(e, web=e.web[:1])
    elif change == "duplicate":
        e = replace(e, web=(e.web[0], e.web[0]))
    elif change == "foreign":
        foreign = UUID(int=999)
        e = replace(
            e,
            worker=replace(
                e.worker,
                product=replace(e.worker.product, owner_user_id=foreign),
                authorization=replace(e.worker.authorization, owner=foreign),
            ),
        )
    elif change == "expired":
        assert e.checkpoint.current is not None
        now = e.checkpoint.current.deadline_at
    else:
        assert e.policy.news is not None
        started = e.attempt.claim_bound(
            ProductExecutionBinding(
                kind="news",
                request=ModelRequestBinding(
                    operation_id=UUID(int=909),
                    stage="extraction",
                    model=e.policy.news.cost.model,
                    request_sha256="a" * 64,
                ),
            ),
            now,
        )
        e = replace(e, attempt=started)
    with pytest.raises(ValueError):
        verify_event_absence(e, now=now)


def test_steam_only_receipt_is_not_accepted_for_mixed_product() -> None:
    p, e = fixture()
    proof = verify_event_absence(e, now=p.now())
    legacy = VerifiedNewsAbsence.model_validate(
        proof.model_dump(exclude={"version", "scope"})
    )
    with pytest.raises(ValueError, match="complete product plan"):
        e.attempt.accept_news_absence(legacy)
    raw = e.attempt.accept_news_absence(proof).model_dump(mode="json")
    raw["news_absence"] = legacy.model_dump(mode="json")
    with pytest.raises(ValueError, match="complete product plan"):
        ProductAttempt.model_validate_json(dumps(raw))


def test_saved_absence_reopens_after_execution_expiry_without_claiming_success(
    tmp_path: Path,
) -> None:
    p, e = fixture("extract_failed")
    saved = SavedEventAbsence.capture(e, now=p.now())
    seal = saved.validate_creation(e)
    after = e.attempt.accept_news_absence(saved.proof)
    path = tmp_path / "absence.json"
    path.write_bytes(saved.to_bytes())
    reopened = SAVED_EVENT_RESULT.validate_json(path.read_bytes())
    assert isinstance(reopened, SavedEventAbsence)
    assert (
        reopened.validate_read(
            e.before.original_bytes,
            context=p.worker.product,
            seal=seal,
            attempt=after,
            now=after.expires_at + timedelta(days=365),
        )
        == saved
    )
    assert after.result is None and not after.successful_report
    assert all(r.credits is None for r in e.web)


@pytest.mark.parametrize(
    "change", ["owner", "seal", "ledger", "original", "future", "source_fee"]
)
def test_saved_gap_read_requires_its_independent_owner_original_and_fee_seal(
    change: str,
) -> None:
    p, e = fixture("extract_failed")
    saved = SavedEventAbsence.capture(e, now=p.now())
    after = e.attempt.accept_news_absence(saved.proof)
    options: dict[str, Any] = dict(
        context=p.worker.product,
        seal=saved.validate_creation(e),
        attempt=after,
        now=p.now(),
    )
    canonical = e.before.original_bytes
    if change == "owner":
        options["context"] = replace(p.worker.product, owner_user_id=UUID(int=999))
    elif change == "seal":
        options["seal"] = options["seal"].model_copy(
            update={"outcome_sha256": "f" * 64}
        )
    elif change == "ledger":
        options["attempt"] = e.attempt
    elif change == "original":
        canonical += b" "
    elif change == "future":
        options["now"] = p.started
    else:
        charges = list(after.source_charges)
        receipt = charges[0].receipt
        assert receipt is not None and receipt.money is not None
        charges[0] = charges[0].model_copy(
            update={
                "receipt": receipt.model_copy(
                    update={
                        "money": receipt.money.model_copy(
                            update={"evidence_sha256": "f" * 64}
                        ),
                    }
                ),
            }
        )
        options["attempt"] = after.model_copy(update={"source_charges": tuple(charges)})
    with pytest.raises(ValueError):
        saved.validate_read(canonical, **options)


@pytest.mark.parametrize(
    "state", ["dispatched", "returned", "web_permission", "web_request_rejected"]
)
def test_unresolved_or_permission_blocked_source_is_not_an_empty_result(
    state: str,
) -> None:
    from game_market_intel.sources.official_web_source import WebObservation

    p, e = fixture()
    current = e.web[0]
    row = type(current)(
        binding=current.binding,
        revision=1,
        state="reserved",
        updated_at=current.binding.created_at,
    ).dispatch(p.now())
    if state == "returned":
        row = row.observe(
            WebObservation(
                status_code=200,
                received_bytes=10,
                body_complete=True,
                elapsed_ms=1,
            ),
            p.now(),
        )
    elif state != "dispatched":
        row = row.observe(
            WebObservation(
                status_code=403 if state == "web_permission" else 400,
                received_bytes=10,
                body_complete=True,
                elapsed_ms=1,
            ),
            p.now(),
        ).fail(
            "web_permission" if state == "web_permission" else "web_request_rejected",
            p.now(),
        )
        known = verified(row)
        assert known is not None
        row = known
    changed = replace(e, web=(row,))
    with pytest.raises(ValueError, match="unfinished|fee recovery"):
        verify_event_absence(changed, now=p.now())


def test_saved_absence_creation_rechecks_records_not_only_the_claimed_digest() -> None:
    """A changed substantive projection defeats a superficially valid old seal."""
    p, e = fixture("no_web")
    saved = SavedEventAbsence.capture(e, now=p.now())
    journal, projections = steam(p, usable=True)
    changed = replace(e, journal=journal, projections=projections)
    with pytest.raises(ValueError, match="Usable independent"):
        saved.validate_creation(changed)
