"""A declared URL becomes a search filter only under independently verified custody."""

import asyncio
import logging
from datetime import timedelta
from typing import TYPE_CHECKING, Any

import pytest

from game_market_intel.research_reports.official_site_verification import (
    VerifiedOfficialSite,
)
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.research_reports.uniform_research_policy import (
    CollectionPermission,
)
from game_market_intel.sources.official_site_metadata import https_candidate
from game_market_intel.sources.official_web_request import OfficialWebSearch

if TYPE_CHECKING:
    from test_automatic_official_web_search import case, prepare
    from test_official_web_page_permission import permission
    from test_owned_official_web import Probe
    from test_strategy_core import NOW
else:
    from tests.unit.test_automatic_official_web_search import case, prepare
    from tests.unit.test_official_web_page_permission import permission
    from tests.unit.test_owned_official_web import Probe
    from tests.unit.test_strategy_core import NOW


DECLARED = "http://www.stardewvalley.net"
FINAL = "https://www.stardewvalley.net/"


def page_use() -> CollectionPermission:
    return permission(
        authorization_reference="synthetic-site-permission", retention_until=None
    )


def verification(**changes: Any) -> dict[str, Any]:
    return {
        "identity_stream": "wikidata",
        "provider_source_id": "Q42",
        "declared_url": DECLARED,
        "final_url": FINAL,
        "checked_at": NOW - timedelta(days=1),
        "valid_until": NOW + timedelta(days=1),
        "certificate_not_after": NOW + timedelta(days=2),
        "certificate_sha256": "a" * 64,
        "page_sha256": "b" * 64,
        "subject_evidence_sha256": "c" * 64,
        "page_permission_sha256": fingerprint(page_use().model_dump(mode="json")),
        "authorization_reference": page_use().authorization_reference,
        "site_permission_sha256": "d" * 64,
        "synthetic": True,
    } | changes


def test_scheduled_search_and_replay_bind_verified_declaration() -> None:
    value = case(
        (DECLARED,), page_permission=page_use(), origin_verifications=(verification(),)
    )
    first = prepare(value)
    assert first == prepare(value, elapsed=90)
    assert first.binding is not None and first.selection is not None
    assert isinstance(first.binding.request, OfficialWebSearch)
    assert first.binding.request.scope.official_hosts == ("www.stardewvalley.net",)
    assert first.binding.page_permissions == ()
    assert first.selection.verification_gaps == ()
    assert len(value[0].attempt.source_charges) == 2
    assert DECLARED.encode() in value[0].original_bytes
    without = case((DECLARED,), selected_sites=True)
    assert prepare(without).binding is None
    other = prepare(
        case(
            (DECLARED,),
            page_permission=page_use(),
            origin_verifications=(verification(page_sha256="f" * 64),),
        )
    )
    assert other.binding is not None
    assert other.binding.request.sha256 != first.binding.request.sha256


@pytest.mark.parametrize(
    ("changes", "gap"),
    (
        ({"provider_source_id": "Q99"}, "site_verification_missing"),
        (
            {"declared_url": DECLARED + "/events", "final_url": FINAL + "events"},
            "site_verification_missing",
        ),
        (
            {"checked_at": NOW - timedelta(days=2), "valid_until": NOW},
            "site_verification_outside_window",
        ),
        ({"checked_at": NOW + timedelta(hours=1)}, "site_verification_outside_window"),
    ),
)
def test_skipped_http_candidate_preserves_independent_https(
    changes: dict[str, Any], gap: str
) -> None:
    result = prepare(
        case(
            (DECLARED, "https://studio.example.org/events"),
            page_permission=page_use(),
            origin_verifications=(verification(**changes),),
        )
    )
    assert result.binding is not None and result.selection is not None
    assert isinstance(result.binding.request, OfficialWebSearch)
    assert result.binding.request.scope.official_hosts == ("studio.example.org",)
    assert [
        (entry.locator, entry.reason) for entry in result.selection.verification_gaps
    ] == [("/official_websites/0", gap)]


@pytest.mark.parametrize(
    "change",
    (
        {"final_url": FINAL + "other"},
        {"final_url": "https://stardewvalley.net/"},
        {"final_url": DECLARED},
        {"certificate_not_after": NOW},
        {"certificate_sha256": "missing"},
        {"identity_stream": "igdb"},
    ),
)
def test_inconsistent_receipt_is_rejected(change: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        VerifiedOfficialSite.model_validate(verification(**change))


def test_site_specific_permission_is_required() -> None:
    for change in (
        {"display": False},
        {"export": False},
        {"model_text": False},
        {"authorization_reference": "other"},
    ):
        with pytest.raises(ValueError):
            case(
                (DECLARED,),
                page_permission=page_use().model_copy(update=change),
                origin_verifications=(verification(),),
            )
    result = prepare(case((DECLARED,), origin_verifications=()))
    assert result.binding is None and result.selection is not None
    assert (
        result.selection.verification_gaps[0].reason == "site_page_rights_unavailable"
    )


@pytest.mark.parametrize("other_host", [False, True])
def test_worker_records_omission_and_preserves_other_sources(
    caplog: pytest.LogCaptureFixture, other_host: bool
) -> None:
    urls = (DECLARED, "https://studio.example.com/game") if other_host else (DECLARED,)
    probe = Probe(case(urls, page_permission=page_use(), origin_verifications=()))
    with probe.scope(), caplog.at_level(logging.INFO):
        result = asyncio.run(probe.run())
    assert "reason=site_verification_missing declarations=1" in caplog.text
    assert DECLARED not in caplog.text
    assert probe.attempt.original == probe.captured.attempt.original
    if other_host:
        assert result.omission is None
        assert len(probe.calls) == 2
        assert probe.calls[0]["include_domains"] == ["studio.example.com"]
    else:
        assert result.omission == "no_eligible_official_host"
        assert not probe.calls


def test_tls_target_preserves_query_and_path() -> None:
    assert https_candidate(DECLARED) == FINAL
    assert https_candidate(DECLARED + "?edition=pc") == FINAL + "?edition=pc"
    assert https_candidate(DECLARED + "/en/news?q=1") == FINAL + "en/news?q=1"
    assert https_candidate(DECLARED + "#") is None
    assert https_candidate(DECLARED + "/?api_key=example") is None
    assert https_candidate("http://127.0.0.1/") is None
