"""Bind a pre-news site observation to the exact original, owner and frozen plan."""

from __future__ import annotations

import asyncio
import sys
from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING
from unittest.mock import patch
from uuid import UUID

import pytest

from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.research_reports.automatic_news_inputs import AutomaticNewsInput
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.official_site_verification import (
    RequestSiteReceipt,
)
from game_market_intel.sources.official_web_request import OfficialWebSearch
from tools.diagnostics import official_site_receipt
from tools.diagnostics.official_site_receipt import SavedCheckContext, issue_saved

if TYPE_CHECKING:
    from test_automatic_official_web_search import case, prepare
    from test_commercial_product_phases import checkpoint
    from test_official_site_receipt import evidence
    from test_owned_official_web import Probe
    from test_strategy_core import NOW
    from test_verified_official_sites import DECLARED, page_use
else:
    from tests.unit.test_automatic_official_web_search import case, prepare
    from tests.unit.test_commercial_product_phases import checkpoint
    from tests.unit.test_official_site_receipt import evidence
    from tests.unit.test_owned_official_web import Probe
    from tests.unit.test_strategy_core import NOW
    from tests.unit.test_verified_official_sites import DECLARED, page_use


def saved_request(owner: int = 71) -> tuple[SavedCheckContext, bytes]:
    captured, quote, _, worker = case(
        (DECLARED,), owner=owner, page_permission=page_use(), origin_verifications=()
    )
    ref = captured.attempt.original
    assert ref is not None
    attempt = ProductAttempt.model_validate(
        captured.attempt.model_dump() | {"original": None}
    ).bind_original(ref.report_id, ref.content_sha256, NOW + timedelta(seconds=12))
    return (
        SavedCheckContext(
            owner_user_id=worker.product.owner_user_id,
            attempt_id=worker.product.attempt_id,
            request_sha256=worker.product.request_sha256,
            plan=captured.execution,
            current_policy=captured.execution.policy,
            quote=quote,
            checkpoint=checkpoint(captured.execution, prefix=1),
            attempt=attempt,
        ),
        captured.original_bytes,
    )


def issue(
    state: SavedCheckContext,
    raw: bytes,
    *,
    observed_second: int = 14,
    provider_id: str = "Q42",
    grant_seconds: int = 3600,
) -> RequestSiteReceipt:
    _, review, page, grant, _ = evidence()
    return issue_saved(
        state,
        raw,
        review.model_copy(
            update={"identity_stream": "wikidata", "provider_source_id": provider_id}
        ),
        page.model_copy(
            update={"checked_at": NOW + timedelta(seconds=observed_second)}
        ),
        grant.model_copy(
            update={
                "permission": grant.permission.model_copy(
                    update={"expires_at": NOW + timedelta(seconds=grant_seconds)}
                )
            }
        ),
        now=NOW + timedelta(seconds=16),
        valid_until=NOW + timedelta(hours=2),
    )


def test_original_replay_binds_the_same_request_and_keeps_the_policy() -> None:
    state, raw = saved_request()
    sealed = state.model_dump_json()
    first = issue(state, raw)
    reopened = issue(SavedCheckContext.model_validate_json(sealed), raw)
    assert first == reopened
    assert RequestSiteReceipt.model_validate_json(first.model_dump_json()) == first
    assert first.binding.plan_sha256 == state.plan.sha256
    source = JointReportExport.model_validate_json(raw).report.source_records[0]
    assert first.binding.source_id == source.source_id
    assert first.binding.declaration.source_sha256 == source.content_sha256
    assert first.binding.locator == "/official_websites/0"
    assert first.verification.declared_url == DECLARED
    other, same_raw = saved_request(72)
    assert same_raw == raw
    other_receipt = issue(other, same_raw)
    assert other_receipt.verification == first.verification
    assert other_receipt.binding.operation_id != first.binding.operation_id
    assert other_receipt.binding.owner_user_id != first.binding.owner_user_id
    assert state.model_dump_json() == sealed


@pytest.mark.parametrize(
    "fault",
    [
        "other_owner",
        "wrong_original",
        "news_already_entered",
        "stale_observation",
        "wrong_game",
        "closed",
        "root_not_saved",
        "policy_replaced",
    ],
)
def test_ineligible_origin_inputs_do_not_issue_a_request_receipt(fault: str) -> None:
    state, raw = saved_request()
    if fault == "other_owner":
        state = state.model_copy(update={"owner_user_id": UUID(int=812)})
    elif fault == "wrong_original":
        raw += b" "
    elif fault == "news_already_entered":
        _, _, news, _ = case(
            (DECLARED,), owner=71, page_permission=page_use(), origin_verifications=()
        )
        state = state.model_copy(update={"checkpoint": news})
    elif fault == "closed":
        attempt = state.attempt.model_copy(update={"closed_at": NOW})
        state = state.model_copy(update={"attempt": attempt})
    elif fault == "root_not_saved":
        attempt = state.attempt.model_copy(update={"original": None})
        state = state.model_copy(update={"attempt": attempt})
    elif fault == "policy_replaced":
        other = state.plan.policy.model_copy(
            update={"revision": state.plan.policy.revision + 1}
        )
        state = state.model_copy(update={"current_policy": other})
    with pytest.raises(ValueError):
        issue(
            state,
            raw,
            observed_second=10 if fault == "stale_observation" else 14,
            provider_id="Q123" if fault == "wrong_game" else "Q42",
        )


@pytest.mark.parametrize("expiry", [255, 256, 257])
def test_grant_covers_both_planned_web_windows(expiry: int) -> None:
    state, raw = saved_request()
    if expiry <= 256:
        with pytest.raises(ValueError, match="collection window"):
            issue(state, raw, grant_seconds=expiry)
    else:
        proof = issue(state, raw, grant_seconds=expiry)
        assert proof.verification.valid_until == NOW + timedelta(seconds=expiry)


def test_cli_reopens_saved_inputs_without_overwriting_a_receipt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    state, raw = saved_request()
    _, review, page, grant, _ = evidence()
    review = review.model_copy(
        update={"identity_stream": "wikidata", "provider_source_id": "Q42"}
    )
    page = page.model_copy(update={"checked_at": NOW + timedelta(seconds=14)})
    (tmp_path / "original").write_bytes(raw)
    for name, serialized in (
        ("saved-context", state.model_dump_json()),
        ("subject", review.model_dump_json()),
        ("transport", page.model_dump_json()),
        ("license", grant.model_dump_json()),
    ):
        (tmp_path / name).write_text(serialized, encoding="utf-8")
    argv = ["receipt", "--valid-until", page.certificate_not_after.isoformat()]
    for name in ("saved-context", "original", "subject", "transport", "license"):
        argv.extend(["--" + name, str(tmp_path / name)])
    first, second = tmp_path / "first", tmp_path / "second"
    with patch.object(official_site_receipt, "datetime", wraps=datetime) as clock:
        clock.now.return_value = NOW + timedelta(seconds=16)
        for output in (first, second):
            monkeypatch.setattr(sys, "argv", [*argv, "--output", str(output)])
            official_site_receipt.main()
        with pytest.raises(FileExistsError):
            official_site_receipt.main()
    recorded = first.read_bytes()
    assert second.read_bytes() == recorded
    receipt = RequestSiteReceipt.model_validate_json(recorded)
    assert receipt.binding.owner_user_id == state.owner_user_id
    assert receipt.binding.plan_sha256 == state.plan.sha256
    assert receipt.verification.page_sha256 == review.page_sha256


def test_saved_receipt_drives_the_owned_search_and_extraction() -> None:
    state, raw = saved_request()
    proof = issue(state, raw)
    captured, quote, news, worker = case(
        (DECLARED,), owner=71, page_permission=page_use(), origin_verifications=()
    )
    request_input = replace(captured, attempt=state.attempt, site_receipt=proof)
    value = (request_input, quote, news, worker)
    first = prepare(value)
    assert first.binding is not None
    assert isinstance(first.binding.request, OfficialWebSearch)
    assert first.binding.request.scope.official_hosts == ("www.stardewvalley.net",)
    assert prepare(value, elapsed=90) == first
    probe = Probe(value)
    probe.search_result_host = "www.stardewvalley.net"
    with probe.scope():
        result = asyncio.run(probe.run())
    assert result.search is not None and result.extraction is not None
    assert probe.calls[0]["include_domains"] == ["www.stardewvalley.net"]
    assert probe.calls[1]["urls"] == [
        f"https://www.stardewvalley.net/news/{i}" for i in range(3)
    ]
    assert probe.captures == [4, 8] and len(probe.journals) == 2
    assert probe.attempt.original == state.attempt.original
    assert probe.attempt.spent_units == state.attempt.spent_units
    assert len(probe.attempt.source_charges) == len(state.attempt.source_charges) == 2
    assert all(row.actual_usd_nano is None for row in probe.journals.values())
    assert sum(row.held_usd_nano for row in probe.journals.values()) == sum(
        row.reservation.reserved_units for row in state.attempt.source_charges
    )
    finished_attempt = probe.attempt
    journals = dict(probe.journals)
    with probe.scope(), pytest.raises(ValueError, match="requires recovery"):
        asyncio.run(probe.run())
    assert len(probe.calls) == 2 and probe.journals == journals
    assert probe.attempt == finished_attempt
    web = captured.execution.policy.official_web
    assert web is not None and not web.origin_verifications


@pytest.mark.parametrize(
    "fault", ["other_owner", "root_digest", "source_digest", "window", "rights"]
)
def test_news_revalidates_the_saved_request_receipt(fault: str) -> None:
    state, raw = saved_request()
    proof = issue(state, raw, grant_seconds=257 if fault == "window" else 3600)
    owner = 72 if fault == "other_owner" else 71
    captured, quote, news, worker = case(
        (DECLARED,), owner=owner, page_permission=page_use(), origin_verifications=()
    )
    if fault == "root_digest":
        wrong_root = proof.binding.model_copy(update={"original_sha256": "9" * 64})
        proof = proof.model_copy(update={"binding": wrong_root})
    elif fault == "source_digest":
        wrong = proof.binding.declaration.model_copy(update={"source_sha256": "9" * 64})
        wrong_source = proof.binding.model_copy(update={"declaration": wrong})
        proof = proof.model_copy(update={"binding": wrong_source})
    elif fault == "rights":
        wrong_grant = proof.verification.model_copy(
            update={"page_permission_sha256": "9" * 64}
        )
        proof = proof.model_copy(update={"verification": wrong_grant})
    item = replace(captured, site_receipt=proof)
    if fault in {"source_digest", "window"}:
        result = prepare((item, quote, news, worker))
        assert result.binding is None and result.omission == "no_eligible_official_host"
        assert result.selection is not None
        assert result.selection.verification_gaps[0].reason == (
            "site_verification_outside_window"
            if fault == "window"
            else "site_verification_missing"
        )
    else:
        with pytest.raises(ValueError, match="request or grant"):
            prepare((item, quote, news, worker))


def test_capture_rejects_changed_site_receipt_bytes() -> None:
    state, raw = saved_request()
    proof = issue(state, raw)
    captured, quote, news, worker = case(
        (DECLARED,), owner=71, page_permission=page_use(), origin_verifications=()
    )
    probe = Probe((replace(captured, site_receipt=proof), quote, news, worker))
    with probe.unit:
        document, *_ = probe.capture(captured.execution)
    assert isinstance(document, dict)
    assert AutomaticNewsInput.capture(document).site_receipt == proof
    entry = document["site_receipt"]
    changed = dict(document, site_receipt=dict(entry, content=entry["content"] + "20"))
    with pytest.raises(ValueError, match="receipt bytes"):
        AutomaticNewsInput.capture(changed)
