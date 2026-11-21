"""Offline source-boundary cases; no key, network, model, or runtime admission."""

import json
from datetime import UTC, datetime
from decimal import Decimal

import pytest

from game_market_intel.sources.itad_prices import bounded_json
from game_market_intel.sources.official_web_projection import (
    OfficialWebInvalid,
    WebExtractSnapshot,
    WebSearchSnapshot,
    project_web_extract,
    project_web_search,
)
from game_market_intel.sources.official_web_request import (
    WEB_EXTRACT_BYTES,
    OfficialWebScope,
    OfficialWebSearch,
    web_url,
)

NOW = datetime(2026, 10, 30, tzinfo=UTC)


def search() -> OfficialWebSearch:
    return OfficialWebSearch(
        scope=OfficialWebScope(
            subject_id="target",
            game_title="Example Game",
            identity_sha256="a" * 64,
            official_hosts=("studio.example.com",),
            host_binding_sha256="b" * 64,
        )
    )


def wire(value: object) -> bytes:
    return json.dumps(value, ensure_ascii=True).encode("utf-8")


def discovery() -> WebSearchSnapshot:
    request = search()
    payload = {
        "query": request.query,
        "results": [
            {
                "title": f"Announcement {i}",
                "url": f"https://studio.example.com/news/{i}",
            }
            for i in range(3)
        ],
        "usage": {"credits": 1},
    }
    return project_web_search(wire(payload), request, NOW)


def test_discovery_does_not_promote_search_answers_or_snippets() -> None:
    request = search()
    parameters = request.parameters
    assert parameters["search_depth"] == "basic"
    assert parameters["auto_parameters"] is False
    assert parameters["include_domains_mode"] == "restrict"
    assert parameters["include_domains"] == ["studio.example.com"]
    for key in ("include_answer", "include_raw_content", "include_images"):
        assert parameters[key] is False
    payload = {
        "query": request.query,
        "answer": "UNTRUSTED_ANSWER",
        "results": [
            {
                "title": "Update",
                "url": "https://studio.example.com/news/1",
                "content": "UNTRUSTED_SNIPPET",
                "raw_content": "UNREQUESTED_RAW",
                "published_date": "2099-01-01",
                "score": 1,
            }
        ],
    }
    result = project_web_search(wire(payload), request, NOW)
    saved = result.model_dump_json()
    assert result.candidates[0].evidence_eligible is False
    assert all(
        text not in saved
        for text in (
            "UNTRUSTED_ANSWER",
            "UNTRUSTED_SNIPPET",
            "UNREQUESTED_RAW",
            "2099-01-01",
            "score",
        )
    )
    assert result.usage.status == "not_reported"
    assert result.usage.reported_credits is None
    assert WebSearchSnapshot.model_validate_json(saved) == result


@pytest.mark.parametrize(
    "host",
    (
        "*.example.com",
        "studio.example.com:443",
        "127.0.0.1",
        "2130706433",
        "foo.local",
        "foo.internal",
        "studio.example.com.",
        "Studio.example.com",
        "a..com",
    ),
)
def test_scope_rejects_non_exact_or_local_host(host: str) -> None:
    value = search().scope.model_dump(mode="json")
    value["official_hosts"] = [host]
    with pytest.raises(ValueError):
        OfficialWebScope.model_validate_json(json.dumps(value))


@pytest.mark.parametrize(
    "url",
    (
        "http://studio.example.com/news",
        "https://studio.example.com.evil.test/news",
        "https://sub.studio.example.com/news",
        "https://studio.example.com:443/news",
        "https://user@studio.example.com/news",
        "https://studio.example.com/news#part",
        "https://studio.example.com/news?token=private",
        "https://127.0.0.1/news",
    ),
)
def test_scope_does_not_broaden_to_lookalike_subdomain_or_private_url(url: str) -> None:
    with pytest.raises(ValueError):
        web_url(url, search().scope.official_hosts)


@pytest.mark.parametrize("omit_phrase_quotes", (False, True))
def test_supplier_echo_keeps_bound_identity_and_host_scope(
    omit_phrase_quotes: bool,
) -> None:
    request = search()
    echo = request.query.replace('"', "") if omit_phrase_quotes else request.query
    result = project_web_search(
        wire(
            {
                "query": echo,
                "results": [
                    {"title": "Update", "url": "https://studio.example.com/news/1"},
                    {"title": "Other game", "url": "https://other.example.com/news/1"},
                ],
            }
        ),
        request,
        NOW,
    )
    assert result.request == request
    assert result.request.parameters["query"] == request.query
    assert result.request.scope.identity_sha256 == "a" * 64
    assert len(result.candidates) == 1
    assert result.candidates[0].evidence_eligible is False
    assert result.omissions[0].reason == "outside_hosts"
    assert result.extraction((0,)).search == request
    assert WebSearchSnapshot.model_validate_json(result.model_dump_json()) == result


@pytest.mark.parametrize(
    "query",
    (
        "Different Game official updates developer announcements",
        "Example Game unofficial updates developer announcements",
        "Example Game official updates developer announcements site:other.example.com",
        "Example Game official updates developer announcements ",
        "Example  Game official updates developer announcements",
        "ExampleGame official updates developer announcements",
        '"Example Game official updates developer announcements',
        None,
        ["Example Game official updates developer announcements"],
    ),
)
def test_supplier_query_changes_remain_rejected(query: object) -> None:
    with pytest.raises(OfficialWebInvalid):
        project_web_search(wire({"query": query, "results": []}), search(), NOW)


def test_bad_candidates_and_duplicates_do_not_discard_valid_discovery() -> None:
    """A query match does not promote malformed or out-of-scope results."""
    request = search()
    payload = {
        "query": request.query,
        "results": [
            {"title": "Good", "url": "https://studio.example.com/news/1"},
            {"title": "Other", "url": "https://other.example.com/news/2"},
            {"title": "Same", "url": "https://studio.example.com/news/1"},
            {"title": "", "url": "https://studio.example.com/news/4"},
        ],
    }
    result = project_web_search(wire(payload), request, NOW)
    assert [p.ordinal for p in result.candidates] == [0]
    assert [p.reason for p in result.omissions] == [
        "outside_hosts",
        "duplicate_url",
        "invalid_candidate",
    ]
    with pytest.raises(ValueError):
        result.extraction((1,))


def test_extraction_selection_is_explicit_unique_and_finite() -> None:
    snapshot = discovery()
    request = snapshot.extraction((2, 0))
    assert [p.ordinal for p in request.pages] == [2, 0]
    assert request.search_response_sha256 == snapshot.response_sha256
    assert request.parameters["urls"] == [p.url for p in request.pages]
    assert request.parameters["include_images"] is False
    assert request.parameters["include_usage"] is True
    # No reranked snippet treated as full text.
    assert "query" not in request.parameters
    assert request.maximum_batch_credits == 1
    for ordinals in ((), (1, 1), (0, 1, 2, 3), (4,), (True,)):
        with pytest.raises(ValueError):
            snapshot.extraction(ordinals)


def test_partial_extraction_keeps_independent_page_and_exact_request_order() -> None:
    request = discovery().extraction((2, 0, 1))
    payload = {
        "results": [
            {"url": request.pages[1].url, "raw_content": "Developer statement."},
            {"url": request.pages[0].url, "raw_content": " "},
        ],
        "failed_results": [
            {"url": request.pages[2].url, "error": "PRIVATE_DIAGNOSTIC"}
        ],
        "usage": {"credits": 0},
    }
    result = project_web_extract(wire(payload), request, NOW)
    assert [p.status for p in result.pages] == [
        "invalid_content",
        "extracted",
        "provider_failed",
    ]
    page = result.pages[1]
    assert page.excerpt == "Developer statement."
    assert page.subject_relevance == "unreviewed"
    assert page.publisher_authorship == "unverified"
    assert page.published_at is None
    assert result.usage.reported_credits == Decimal(0)
    assert result.usage.cost_settled is False
    assert "PRIVATE_DIAGNOSTIC" not in result.model_dump_json()
    assert WebExtractSnapshot.model_validate_json(result.model_dump_json()) == result


def test_duplicate_conflict_and_unbound_rows_cannot_fabricate_page_success() -> None:
    request = discovery().extraction((0, 1, 2))
    payload = {
        "results": [
            {"url": request.pages[0].url, "raw_content": "Ambiguous."},
            {"url": request.pages[1].url, "raw_content": "Independent."},
            {"url": "https://other.example.com/news/3", "raw_content": "Wrong source."},
        ],
        "failed_results": [{"url": request.pages[0].url}],
    }
    result = project_web_extract(wire(payload), request, NOW)
    assert [p.status for p in result.pages] == [
        "conflicting_response",
        "extracted",
        "not_returned",
    ]
    assert result.unbound_rows == 1
    assert "Wrong source." not in result.model_dump_json()


def test_all_failed_is_no_material_even_with_successful_http_payload() -> None:
    request = discovery().extraction((0, 1, 2))
    payload = {
        "results": [],
        "failed_results": [{"url": page.url} for page in request.pages],
    }
    result = project_web_extract(wire(payload), request, NOW)
    assert all(
        p.status == "provider_failed" and p.excerpt is None for p in result.pages
    )
    assert result.usage.reported_credits is None


def test_long_text_is_bounded_with_exact_extent_and_hashes() -> None:
    request = discovery().extraction((0,))
    text = "保留来源文字。" * 1000
    payload = {
        "results": [{"url": request.pages[0].url, "raw_content": text}],
        "failed_results": [],
    }
    result = project_web_extract(wire(payload), request, NOW)
    page = result.pages[0]
    assert page.excerpt == text[:4000]
    assert page.received_characters == len(text)
    assert page.locally_truncated is True
    assert page.received_content_sha256 != page.excerpt_sha256
    saved = result.model_dump(mode="json")
    saved["pages"][0]["excerpt_sha256"] = "c" * 64
    with pytest.raises(ValueError):
        WebExtractSnapshot.model_validate_json(json.dumps(saved))


@pytest.mark.parametrize("characters", [65_537, 262_144, 262_145, 1_000_000])
def test_one_oversized_page_does_not_discard_other_valid_text(characters: int) -> None:
    request = discovery().extraction((0, 1))
    payload = {
        "results": [
            {"url": request.pages[0].url, "raw_content": "x" * characters},
            {"url": request.pages[1].url, "raw_content": "Valid other page."},
        ],
        "failed_results": [],
    }
    result = project_web_extract(wire(payload), request, NOW)
    assert [p.status for p in result.pages] == ["invalid_content", "extracted"]
    assert result.pages[1].excerpt == "Valid other page."


def test_oversized_metadata_keeps_its_envelope_limit() -> None:
    request = discovery().extraction((0,))
    body = wire(
        {
            "results": [{"url": request.pages[0].url, "raw_content": "Small page."}],
            "failed_results": [],
            "metadata": {"raw_content": "x" * 262_145},
        }
    )
    with pytest.raises(OfficialWebInvalid):
        project_web_extract(body, request, NOW)


@pytest.mark.parametrize(
    "usage", (None, {}, {"credits": True}, {"credits": -1}, {"credits": "0"})
)
def test_invalid_usage_never_silently_becomes_zero(usage: object) -> None:
    request = discovery().extraction((0,))
    payload = {
        "results": [{"url": request.pages[0].url, "raw_content": "Valid text."}],
        "failed_results": [],
        "usage": usage,
    }
    result = project_web_extract(wire(payload), request, NOW)
    assert result.pages[0].status == "extracted"
    assert result.usage.status == "invalid"
    assert result.usage.reported_credits is None


@pytest.mark.parametrize(
    "body",
    (
        b'{"results": [], "results": [], "failed_results": []}',
        b'{"results": NaN, "failed_results": []}',
        b'{"results": [], "failed_results": {}}',
        b"[]",
        b"\xff",
        b"[" * 17 + b"0" + b"]" * 17,
    ),
)
def test_malformed_envelopes_fail_without_disclosing_payload(body: bytes) -> None:
    with pytest.raises(
        OfficialWebInvalid, match="^Invalid bounded official web response.$"
    ):
        project_web_extract(body, discovery().extraction((0,)), NOW)


def test_response_size_and_old_json_limit_are_preserved() -> None:
    request = discovery().extraction((0,))
    with pytest.raises(OfficialWebInvalid):
        project_web_extract(b" " * (WEB_EXTRACT_BYTES + 1), request, NOW)
    body = wire({"text": "x" * 4097})
    with pytest.raises(ValueError):
        bounded_json(body)
    assert bounded_json(body, maximum_string_characters=5000)["text"] == "x" * 4097
    for limit in (0, -1, 262145, True):
        with pytest.raises(ValueError):
            bounded_json(body, maximum_string_characters=limit)
