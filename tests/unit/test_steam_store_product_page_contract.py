from __future__ import annotations

import asyncio
import hashlib
import json
from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest

from game_market_intel.sources import steam_store_transport as transport_module
from game_market_intel.sources.steam_store_html import (
    ABOUT_BYTES,
    ABOUT_SCALARS,
    SHORT_BYTES,
    SHORT_SCALARS,
    SteamStoreHtmlProjectionError,
    SteamStoreProductPageProjectionV1,
    project_steam_store_html,
)
from game_market_intel.sources.steam_store_product_page import (
    SteamStoreProductPageError,
    SteamStoreProductPageService,
)
from game_market_intel.sources.steam_store_transport import (
    STEAM_STORE_HEADERS,
    STEAM_STORE_MAX_BYTES,
    HttpxSteamStoreTransport,
    SteamStoreHttpResponse,
    SteamStoreTransportResponseError,
    SteamStoreTransportTimeoutError,
    SteamStoreTransportUpstreamError,
)
from tools.diagnostics import steam_store_html_structure_harness as diagnostic

_NOW = datetime(2026, 8, 7, tzinfo=UTC)
_FIXED_URL = "https://store.steampowered.com/app/1145360/"


def _page(
    *,
    html_open: str = '<html lang="en">',
    head: str | None = None,
    titles: Sequence[str] = ("Hades",),
    shorts: Sequence[str] = ("Short product description.",),
    abouts: Sequence[tuple[str, Sequence[str]]] = (
        ("About This Game", ("Bounded product copy.",)),
    ),
) -> str:
    resolved_head = (
        head
        if head is not None
        else (
            f'<link rel="canonical" href="{_FIXED_URL}">'
            f'<meta property="og:url" content="{_FIXED_URL}">'
        )
    )
    title_nodes = "".join(
        f'<div class="apphub_AppName">{title}</div>' for title in titles
    )
    short_nodes = "".join(
        f'<div class="game_description_snippet">{short}</div>' for short in shorts
    )
    about_nodes = "".join(
        f'<div id="game_area_description"><h2>{heading}</h2>{"".join(parts)}</div>'
        for heading, parts in abouts
    )
    return (
        f"<!doctype html>{html_open}<head>{resolved_head}</head><body>"
        f"{title_nodes}{short_nodes}{about_nodes}</body></html>"
    )


def _project(
    source: str, *, expected_title: str = "Hades"
) -> SteamStoreProductPageProjectionV1:
    return project_steam_store_html(
        source,
        steam_app_id=1_145_360,
        expected_title=expected_title,
        retrieved_at=_NOW,
    )


@pytest.mark.parametrize(
    ("titles", "accepted", "diagnostic_failure"),
    [
        (("Hades",), True, None),
        (("Hades", "Hades"), True, None),
        ((), False, diagnostic.FailureCategory.VISIBLE_TITLE_MISSING_OR_EMPTY),
        (
            ("Hades", "Hades", "Hades"),
            False,
            diagnostic.FailureCategory.VISIBLE_TITLE_DUPLICATE,
        ),
        (("",), False, diagnostic.FailureCategory.VISIBLE_TITLE_MISSING_OR_EMPTY),
        (
            ("Hades", "hades"),
            False,
            diagnostic.FailureCategory.VISIBLE_TITLE_MISMATCH_OR_AMBIGUOUS,
        ),
    ],
)
def test_g9a3_diagnostic_and_production_title_parity_corpus(
    titles: Sequence[str],
    accepted: bool,
    diagnostic_failure: diagnostic.FailureCategory | None,
) -> None:
    source = _page(titles=titles)
    observations = diagnostic.parse_structure(source)
    _count, first_failure, _outcome, _eligible = diagnostic.classify_structure(
        observations
    )

    assert observations.visible_title_stage_passed is accepted
    assert first_failure == diagnostic_failure
    if accepted:
        assert _project(source).validated_title == "Hades"
    else:
        with pytest.raises(SteamStoreHtmlProjectionError):
            _project(source)


@pytest.mark.parametrize(
    "candidate",
    [
        "http://store.steampowered.com/app/1145360/",
        "https://STORE.steampowered.com/app/1145360/",
        "https://user@store.steampowered.com/app/1145360/",
        "https://store.steampowered.com:443/app/1145360/",
        "https://store.steampowered.com/app/1145360/?cc=us",
        "https://store.steampowered.com/app/1145360/#about",
        "https://store.steampowered.com/app/1145360/%68ades/",
        "https://store.steampowered.com//app/1145360/",
        "https://store.steampowered.com/app/1145361/",
        "https://store.steampowered.com/app/1145360/not.safe/",
    ],
)
def test_canonical_and_og_urls_fail_closed_on_every_forbidden_shape(
    candidate: str,
) -> None:
    for kind in ("canonical", "og"):
        canonical = candidate if kind == "canonical" else _FIXED_URL
        og_url = candidate if kind == "og" else _FIXED_URL
        head = (
            f'<link rel="canonical" href="{canonical}">'
            f'<meta property="og:url" content="{og_url}">'
        )
        with pytest.raises(SteamStoreHtmlProjectionError, match="identity") as error:
            _project(_page(head=head))
        assert error.value.category == "source_identity_mismatch"


@pytest.mark.parametrize(
    "source",
    [
        _page(html_open='<div lang="en">'),
        _page(html_open='<html><html lang="en">'),
        _page(html_open="<html>"),
        _page(html_open='<html lang="">'),
        _page(html_open='<html lang="en" lang="en-US">'),
        _page(html_open='<html lang="fr">'),
        _page(head=f'<meta property="og:url" content="{_FIXED_URL}">'),
        _page(
            head=(
                f'<link rel="canonical" href="{_FIXED_URL}">'
                f'<link rel="canonical" href="{_FIXED_URL}">'
                f'<meta property="og:url" content="{_FIXED_URL}">'
            )
        ),
        _page(head=f'<link rel="canonical" href="{_FIXED_URL}">'),
        _page(shorts=()),
        _page(shorts=("",)),
        _page(shorts=("one", "two")),
        _page(abouts=()),
        _page(abouts=(("About This Game", ()),)),
        _page(
            abouts=(
                ("About This Game", ("one",)),
                ("About This Game", ("two",)),
            )
        ),
        _page(abouts=(("", ("copy",)),)),
        _page(abouts=(("About the game", ("copy",)),)),
        _page(abouts=(("About This Game", ("<h3>About This Game</h3>copy",)),)),
    ],
)
def test_every_required_html_structure_stage_is_exact(source: str) -> None:
    with pytest.raises(SteamStoreHtmlProjectionError) as error:
        _project(source)
    assert error.value.category == "source_structure_changed"


def test_entities_unicode_whitespace_blocks_and_hostile_subtrees_are_normalized() -> (
    None
):
    ignored = (
        "script",
        "style",
        "noscript",
        "svg",
        "form",
        "button",
        "input",
        "select",
        "option",
        "textarea",
        "iframe",
        "canvas",
        "video",
        "audio",
        "picture",
        "source",
    )
    hostile = "".join(f"<{tag}>HOSTILE-{tag}</{tag}>" for tag in ignored)
    source = _page(
        titles=("Hade\u0301s",),
        shorts=("  Rock&nbsp; &amp;\tRoll  ",),
        abouts=(
            (
                "About This Game",
                ("<p>First&nbsp; block</p>", hostile, "<div>Second   block</div>"),
            ),
        ),
    )

    projection = _project(source, expected_title="Hadés")

    assert projection.validated_title == "Hadés"
    assert projection.short_description == "Rock & Roll"
    assert projection.about_text == "First block\nSecond block"
    serialized = projection.canonical_content_text()
    assert "HOSTILE" not in serialized
    assert "About This Game" not in projection.about_text
    assert "<" not in projection.short_description + projection.about_text


def test_about_content_heading_is_projected_at_its_dom_position() -> None:
    projection = _project(
        _page(
            abouts=(
                (
                    "About This Game",
                    (
                        "<p>Intro.</p>",
                        "<h2>Feature One</h2>",
                        "<p>Details.</p>",
                    ),
                ),
            )
        )
    )

    assert projection.about_text == "Intro.\nFeature One\nDetails."
    assert "About This Game" not in projection.about_text


def test_about_content_headings_preserve_levels_duplicates_inline_text_and_order() -> (
    None
):
    projection = _project(
        _page(
            abouts=(
                (
                    "About This Game",
                    (
                        "<div>Opening.</div>",
                        "<h1>Level One</h1>",
                        "<p>First body.</p>",
                        "<h2><strong>Repeated</strong> Heading</h2>",
                        "<h3>Level Three</h3>",
                        "<h4>Repeated Heading</h4>",
                        "<h5>Level Five</h5>",
                        "<h6>Level Six</h6>",
                        "<ul><li>Closing item.</li></ul>",
                    ),
                ),
            )
        )
    )

    assert projection.about_text == (
        "Opening.\n"
        "Level One\n"
        "First body.\n"
        "Repeated Heading\n"
        "Level Three\n"
        "Repeated Heading\n"
        "Level Five\n"
        "Level Six\n"
        "Closing item."
    )


def test_empty_about_headings_do_not_create_placeholders_or_precede_the_marker() -> (
    None
):
    before_marker = _project(
        _page(
            abouts=(
                (
                    "",
                    (
                        "<h2>About This Game</h2>",
                        "<p>Intro.</p>",
                        "<h2></h2>",
                        "<h3>Feature</h3>",
                    ),
                ),
            )
        )
    )

    assert before_marker.about_text == "Intro.\nFeature"


@pytest.mark.parametrize(
    "about",
    [
        ("Feature", ("<p>Copy.</p>",)),
        ("About This Game", ("<h3>About This Game</h3><p>Copy.</p>",)),
        ("Preface", ("<h2>About This Game</h2><p>Copy.</p>",)),
        ("About this Game", ("<p>Copy.</p>",)),
        ("ABOUT THIS GAME", ("<p>Copy.</p>",)),
        ("About the Game", ("<p>Copy.</p>",)),
        ("About This Game:", ("<p>Copy.</p>",)),
    ],
)
def test_about_marker_missing_duplicate_preceded_or_varied_fails_closed(
    about: tuple[str, tuple[str, ...]],
) -> None:
    with pytest.raises(SteamStoreHtmlProjectionError) as error:
        _project(_page(abouts=(about,)))

    assert error.value.category == "source_structure_changed"
    assert error.value.message == "The Steam Store About heading contract changed."


def test_ignored_heading_children_and_headings_outside_about_do_not_leak() -> None:
    source = _page(
        abouts=(
            (
                "About This Game",
                (
                    "<p>Intro.</p>",
                    "<h2>Feature <script>HOSTILE</script><span>One</span></h2>",
                    "<p>Details.</p>",
                ),
            ),
        )
    ).replace(
        "<body>",
        "<body><h1>Outside About</h1>",
        1,
    )

    projection = _project(source)
    parser_outputs = projection.about_text + projection.canonical_content_text()

    assert projection.about_text == "Intro.\nFeature One\nDetails."
    assert "HOSTILE" not in parser_outputs
    assert "Outside About" not in parser_outputs


def test_about_heading_normalization_and_block_boundaries_are_exact() -> None:
    projection = _project(
        _page(
            abouts=(
                (
                    "About This Game",
                    (
                        "<p>Before.</p>",
                        "<h2> Cafe\u0301\u2003  Mode </h2>",
                        "<div>Middle.</div>",
                        "<h3>Final\tHeading</h3>",
                        "<p>After.</p>",
                    ),
                ),
            )
        )
    )

    assert projection.about_text == (
        "Before.\nCafé Mode\nMiddle.\nFinal Heading\nAfter."
    )


def test_about_content_heading_uses_the_existing_truncation_event() -> None:
    heading = "Feature " + ("界" * ABOUT_SCALARS)
    projection = _project(
        _page(abouts=(("About This Game", (f"<h2>{heading}</h2>",)),))
    )

    assert projection.about_text.endswith("…")
    assert [
        event.canonical_dict() for event in projection.projection_limitation_events
    ] == [
        {
            "available_bytes": len(heading.encode()),
            "available_scalars": len(heading),
            "field": "about_text",
            "maximum_bytes": ABOUT_BYTES,
            "maximum_scalars": ABOUT_SCALARS,
            "represented_bytes": len(projection.about_text.encode()),
            "represented_scalars": len(projection.about_text),
        }
    ]


def test_nested_about_headings_are_structurally_ambiguous_and_fail_closed() -> None:
    with pytest.raises(SteamStoreHtmlProjectionError) as error:
        _project(
            _page(
                abouts=(
                    (
                        "About This Game",
                        ("<h2>Outer<h3>Inner</h3></h2><p>Copy.</p>",),
                    ),
                )
            )
        )

    assert error.value.category == "source_structure_changed"
    assert error.value.message == "The Steam Store About heading contract changed."


@pytest.mark.parametrize(
    ("expected_title", "page_title"),
    [
        ("x" * 181, "x" * 181),
        ("界" * 181, "界" * 181),
    ],
)
def test_title_bounds_fail_closed_without_truncation(
    expected_title: str, page_title: str
) -> None:
    with pytest.raises(SteamStoreHtmlProjectionError) as error:
        _project(_page(titles=(page_title,)), expected_title=expected_title)
    assert error.value.category == "source_parser_contract"


@pytest.mark.parametrize(
    ("field_name", "value", "scalar_cap", "byte_cap"),
    [
        ("short_description", "界" * (SHORT_SCALARS + 4), SHORT_SCALARS, SHORT_BYTES),
        ("about_text", "界" * (ABOUT_SCALARS + 4), ABOUT_SCALARS, ABOUT_BYTES),
    ],
)
def test_text_truncation_uses_the_longest_bounded_prefix_and_exact_event(
    field_name: str, value: str, scalar_cap: int, byte_cap: int
) -> None:
    source = (
        _page(shorts=(value,))
        if field_name == "short_description"
        else _page(abouts=(("About This Game", (value,)),))
    )
    projection = _project(source)
    represented = getattr(projection, field_name)
    event = next(
        item
        for item in projection.projection_limitation_events
        if item.field == field_name
    )

    assert represented.endswith("…")
    assert len(represented) <= scalar_cap
    assert len(represented.encode()) <= byte_cap
    assert len((represented[:-1] + "界" + "…").encode()) > byte_cap or (
        len(represented) == scalar_cap
    )
    assert event.available_scalars == len(value)
    assert event.available_bytes == len(value.encode())
    assert event.represented_scalars == len(represented)
    assert event.represented_bytes == len(represented.encode())
    assert event.maximum_scalars == scalar_cap
    assert event.maximum_bytes == byte_cap


def test_canonical_json_has_exact_stable_keys_and_content_digest_inputs() -> None:
    projection = _project(_page())
    canonical = projection.canonical_content_text()
    parsed = json.loads(canonical)

    assert list(parsed) == sorted(parsed)
    assert set(parsed) == {
        "about_text",
        "canonical_source_url",
        "observed_language",
        "projection_limitation_events",
        "schema_version",
        "short_description",
        "steam_app_id",
        "validated_title",
    }
    assert "retrieved_at" not in parsed
    assert canonical == json.dumps(
        parsed,
        ensure_ascii=False,
        allow_nan=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    assert (
        hashlib.sha256(canonical.encode()).hexdigest()
        == hashlib.sha256(projection.canonical_content_text().encode()).hexdigest()
    )


@dataclass
class _StreamState:
    iterations: int = 0
    close_count: int = 0


class _ControlledStream(httpx.AsyncByteStream):
    def __init__(
        self,
        chunks: Sequence[bytes],
        *,
        state: _StreamState | None = None,
        error: Exception | None = None,
        gate: asyncio.Event | None = None,
    ) -> None:
        self._chunks = tuple(chunks)
        self._error = error
        self._gate = gate
        self.state = state or _StreamState()

    async def __aiter__(self) -> AsyncIterator[bytes]:
        self.state.iterations += 1
        for chunk in self._chunks:
            yield chunk
        if self._gate is not None:
            await self._gate.wait()
        if self._error is not None:
            raise self._error

    async def aclose(self) -> None:
        self.state.close_count += 1


@dataclass
class _TransportState:
    request_count: int = 0
    close_count: int = 0
    requests: list[httpx.Request] = field(default_factory=list)


class _ControlledTransport(httpx.AsyncBaseTransport):
    def __init__(
        self,
        *,
        status: int = 200,
        headers: dict[str, str] | None = None,
        chunks: Sequence[bytes] = (),
        request_error: Exception | None = None,
        stream_state: _StreamState | None = None,
        stream_error: Exception | None = None,
        gate: asyncio.Event | None = None,
    ) -> None:
        self.status = status
        self.headers = headers or {"Content-Type": "text/html"}
        self.chunks = tuple(chunks)
        self.request_error = request_error
        self.stream_state = stream_state or _StreamState()
        self.stream_error = stream_error
        self.gate = gate
        self.state = _TransportState()

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        self.state.request_count += 1
        self.state.requests.append(request)
        if self.request_error is not None:
            raise self.request_error
        return httpx.Response(
            self.status,
            headers=self.headers,
            stream=_ControlledStream(
                self.chunks,
                state=self.stream_state,
                error=self.stream_error,
                gate=self.gate,
            ),
            request=request,
        )

    async def aclose(self) -> None:
        self.state.close_count += 1


def _run_transport(transport: httpx.AsyncBaseTransport) -> SteamStoreHttpResponse:
    return asyncio.run(
        HttpxSteamStoreTransport(transport=transport).fetch_product_page(1_145_360)
    )


def test_transport_exact_request_timeout_headers_and_no_ambient_authority(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    body = _page().encode()
    controlled = _ControlledTransport(
        headers={
            "Content-Type": "text/html; charset=UTF-8",
            "Content-Encoding": "IDENTITY",
            "Content-Length": str(len(body)),
        },
        chunks=(body[:7], body[7:]),
    )
    for name in diagnostic.PROXY_ENV_NAMES:
        monkeypatch.setenv(name, "http://hostile.invalid:9999")

    response = _run_transport(controlled)

    assert response.body == body
    assert controlled.state.request_count == 1
    assert controlled.state.close_count == 1
    assert controlled.stream_state.iterations == 1
    assert controlled.stream_state.close_count == 1
    request = controlled.state.requests[0]
    assert request.method == "GET"
    assert str(request.url) == _FIXED_URL
    assert request.url.query == b""
    assert request.content == b""
    assert request.extensions["timeout"] == {
        "connect": 3.0,
        "read": 8.0,
        "write": 8.0,
        "pool": 3.0,
    }
    for name, value in STEAM_STORE_HEADERS.items():
        assert request.headers[name] == value
    assert all(
        name not in request.headers
        for name in ("Authorization", "Proxy-Authorization", "Cookie", "Referer")
    )


@pytest.mark.parametrize(
    ("content_length", "chunks"),
    [
        ("", (b"x",)),
        ("+1", (b"x",)),
        (" 1", (b"x",)),
        (str(STEAM_STORE_MAX_BYTES + 1), (b"x",)),
        ("2", (b"x",)),
        ("1", (b"xx",)),
        (None, (b"x" * STEAM_STORE_MAX_BYTES, b"x")),
    ],
)
def test_transport_rejects_invalid_declared_or_streamed_lengths(
    content_length: str | None,
    chunks: Sequence[bytes],
) -> None:
    headers = {"Content-Type": "text/html"}
    if content_length is not None:
        headers["Content-Length"] = content_length
    controlled = _ControlledTransport(headers=headers, chunks=chunks)

    with pytest.raises(SteamStoreTransportResponseError) as error:
        _run_transport(controlled)

    assert error.value.category == "source_response_too_large"
    assert controlled.state.request_count == 1


@pytest.mark.parametrize(
    ("content_type", "content_encoding", "category"),
    [
        (None, None, "source_content_type"),
        ("application/json", None, "source_content_type"),
        ("text/html; boundary=x", None, "source_content_type"),
        ("text/html; charset=utf-8; x=y", None, "source_content_type"),
        ("text/html; charset=iso-8859-1", None, "source_content_encoding"),
        ("text/html", "gzip", "source_content_encoding"),
        ("text/html", "identity, gzip", "source_content_encoding"),
    ],
)
def test_transport_rejects_mime_charset_and_encoding_drift(
    content_type: str | None,
    content_encoding: str | None,
    category: str,
) -> None:
    headers: dict[str, str] = {"Content-Length": "1"}
    if content_type is not None:
        headers["Content-Type"] = content_type
    if content_encoding is not None:
        headers["Content-Encoding"] = content_encoding
    controlled = _ControlledTransport(headers=headers, chunks=(b"x",))

    with pytest.raises(SteamStoreTransportResponseError) as error:
        _run_transport(controlled)
    assert error.value.category == category
    assert controlled.stream_state.iterations == 0


@pytest.mark.parametrize(
    ("status", "category"),
    [
        (301, "source_redirect_rejected"),
        (308, "source_redirect_rejected"),
        (404, "source_unavailable"),
        (410, "source_unavailable"),
        (429, "source_rate_limited"),
        (500, "source_http_status"),
    ],
)
def test_source_service_maps_non_200_without_read_retry_or_projection(
    status: int, category: str
) -> None:
    controlled = _ControlledTransport(status=status, chunks=(b"private",))
    service = SteamStoreProductPageService(
        HttpxSteamStoreTransport(transport=controlled)
    )

    with pytest.raises(SteamStoreProductPageError) as error:
        asyncio.run(service.acquire(1_145_360, "Hades"))

    assert error.value.category == category
    assert controlled.state.request_count == 1
    assert controlled.stream_state.iterations == 0
    assert "private" not in repr(error.value)


def test_source_service_strict_utf8_and_safe_transport_failures() -> None:
    invalid = _ControlledTransport(
        headers={"Content-Type": "text/html", "Content-Length": "2"},
        chunks=(b"\xff\xfe",),
    )
    with pytest.raises(SteamStoreProductPageError) as utf8_error:
        asyncio.run(
            SteamStoreProductPageService(
                HttpxSteamStoreTransport(transport=invalid)
            ).acquire(1_145_360, "Hades")
        )
    assert utf8_error.value.category == "source_utf8_invalid"
    assert "xff" not in repr(utf8_error.value)

    timeout = _ControlledTransport(
        request_error=httpx.ConnectTimeout("private timeout")
    )
    with pytest.raises(SteamStoreTransportTimeoutError) as timeout_error:
        _run_transport(timeout)
    assert "private timeout" not in str(timeout_error.value)

    upstream = _ControlledTransport(
        request_error=httpx.ConnectError("private upstream")
    )
    with pytest.raises(SteamStoreTransportUpstreamError) as upstream_error:
        _run_transport(upstream)
    assert "private upstream" not in str(upstream_error.value)


def test_overall_timeout_and_cancellation_close_the_exact_stream_and_client(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def exercise_timeout() -> tuple[_ControlledTransport, BaseException]:
        gate = asyncio.Event()
        controlled = _ControlledTransport(
            headers={"Content-Type": "text/html"},
            chunks=(b"partial",),
            gate=gate,
        )
        try:
            await HttpxSteamStoreTransport(transport=controlled).fetch_product_page(
                1_145_360
            )
        except BaseException as exc:
            return controlled, exc
        raise AssertionError("timeout was not raised")

    monkeypatch.setattr(transport_module, "STEAM_STORE_OVERALL_TIMEOUT_SECONDS", 0.001)
    controlled, error = asyncio.run(exercise_timeout())
    assert isinstance(error, SteamStoreTransportTimeoutError)
    assert controlled.state.request_count == 1
    assert controlled.stream_state.close_count == 1
    assert controlled.state.close_count == 1

    async def exercise_cancel() -> _ControlledTransport:
        gate = asyncio.Event()
        active = _ControlledTransport(
            headers={"Content-Type": "text/html"},
            chunks=(b"partial",),
            gate=gate,
        )
        task = asyncio.create_task(
            HttpxSteamStoreTransport(transport=active).fetch_product_page(1_145_360)
        )
        while active.stream_state.iterations == 0:
            await asyncio.sleep(0)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        return active

    cancelled = asyncio.run(exercise_cancel())
    assert cancelled.state.request_count == 1
    assert cancelled.stream_state.close_count == 1
    assert cancelled.state.close_count == 1


def test_transport_response_projection_and_errors_never_repr_raw_html() -> None:
    marker = b"RAW-HTML-PRIVATE-MARKER"
    response = SteamStoreHttpResponse(200, "text/html", None, str(len(marker)), marker)
    projection = _project(_page())

    assert marker.decode() not in repr(response)
    assert marker.decode() not in repr(projection)
    assert "body=" not in repr(response)
    assert "source_text" not in repr(projection)


def test_production_runtime_never_imports_diagnostic_tools() -> None:
    root = Path(__file__).resolve().parents[2] / "src" / "game_market_intel"
    production = "".join(
        path.read_text(encoding="utf-8") for path in root.rglob("*.py")
    )
    transport_source = (root / "sources" / "steam_store_transport.py").read_text(
        encoding="utf-8"
    )

    assert "from tools" not in production
    assert "import tools" not in production
    assert "follow_redirects=False" in transport_source
    assert "trust_env=False" in transport_source
    assert "AsyncHTTPTransport(retries=0)" in transport_source
    assert transport_source.count('client.stream("GET", exact_url)') == 1
