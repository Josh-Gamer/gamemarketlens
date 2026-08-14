"""Offline integrity contract for the non-production Steam diagnostic harness."""

from __future__ import annotations

import asyncio
import hashlib
import importlib
import json
import os
import socket
import tomllib
from collections.abc import AsyncIterator, Callable, Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import NoReturn

import httpx
import pytest

from tools.diagnostics import steam_store_html_structure_harness as harness

BACKEND_ROOT = Path(__file__).resolve().parents[2]
REPOSITORY_ROOT = BACKEND_ROOT.parent
ROOT = BACKEND_ROOT
FIXED_URL = "https://store.steampowered.com/app/1145360/"
FIXED_TIME = datetime(2026, 8, 6, 12, 0, tzinfo=UTC)
PROTOCOL_HASH = "1" * 64


def _complete_html() -> str:
    return (
        f'<html lang="en"><head><link rel="canonical" href="{FIXED_URL}">'
        f'<meta property="og:url" content="{FIXED_URL}"></head><body>'
        '<div class="apphub_AppName">Hades</div>'
        '<div class="game_description_snippet">Synthetic description.</div>'
        '<div id="game_area_description"><h2>About This Game</h2>'
        "<p>Synthetic about text.</p></div></body></html>"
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
        error: Exception | None = None,
        delay_seconds: float = 0.0,
        state: _StreamState | None = None,
    ) -> None:
        self._chunks = tuple(chunks)
        self._error = error
        self._delay_seconds = delay_seconds
        self.state = state or _StreamState()

    async def __aiter__(self) -> AsyncIterator[bytes]:
        self.state.iterations += 1
        if self.state.iterations != 1:
            raise AssertionError("Synthetic stream cannot be iterated twice.")
        for chunk in self._chunks:
            if self._delay_seconds:
                await asyncio.sleep(self._delay_seconds)
            yield chunk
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
        stream_error: Exception | None = None,
        response_delay_seconds: float = 0.0,
        stream_delay_seconds: float = 0.0,
        request_error: Exception | None = None,
        state: _TransportState | None = None,
        stream_state: _StreamState | None = None,
    ) -> None:
        self.status = status
        self.headers = headers or {"Content-Type": "text/html"}
        self.chunks = tuple(chunks)
        self.stream_error = stream_error
        self.response_delay_seconds = response_delay_seconds
        self.stream_delay_seconds = stream_delay_seconds
        self.request_error = request_error
        self.state = state or _TransportState()
        self.stream_state = stream_state or _StreamState()

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        self.state.request_count += 1
        self.state.requests.append(request)
        if self.response_delay_seconds:
            await asyncio.sleep(self.response_delay_seconds)
        if self.request_error is not None:
            raise self.request_error
        return httpx.Response(
            self.status,
            headers=self.headers,
            stream=_ControlledStream(
                self.chunks,
                error=self.stream_error,
                delay_seconds=self.stream_delay_seconds,
                state=self.stream_state,
            ),
            request=request,
        )

    async def aclose(self) -> None:
        self.state.close_count += 1


def _transport_for_body(
    body: bytes,
    *,
    headers: dict[str, str] | None = None,
    chunks: Sequence[bytes] | None = None,
    status: int = 200,
) -> _ControlledTransport:
    active_headers = {"Content-Type": "text/html"}
    if headers is not None:
        active_headers.update(headers)
    if "Content-Length" not in active_headers:
        active_headers["Content-Length"] = str(len(body))
    return _ControlledTransport(
        status=status,
        headers=active_headers,
        chunks=chunks if chunks is not None else (body,),
    )


def _run(
    tmp_path: Path,
    transport: httpx.AsyncBaseTransport,
    *,
    name: str = "diagnostic.json",
    overall_timeout_seconds: float | None = None,
    publisher: harness.SidecarPublisher | None = None,
    state_boundary_hook: harness.StateBoundaryHook | None = None,
) -> tuple[harness.DiagnosticResult, int]:
    constructions = 0

    def factory() -> httpx.AsyncBaseTransport:
        nonlocal constructions
        constructions += 1
        return transport

    result = asyncio.run(
        harness.run_diagnostic(
            sidecar_path=tmp_path / name,
            execution_id="g9a2-test-run",
            protocol_sha256=PROTOCOL_HASH,
            transport_factory=factory,
            clock=lambda: FIXED_TIME,
            publisher=publisher,
            state_boundary_hook=state_boundary_hook,
            _overall_timeout_seconds=overall_timeout_seconds,
        )
    )
    return result, constructions


def _payload(result: harness.DiagnosticResult) -> str:
    return json.dumps(result.sidecar.as_dict(), sort_keys=True)


def _raise_if_called(*_args: object, **_kwargs: object) -> NoReturn:
    raise AssertionError("Forbidden constructor or side effect was reached.")


def test_import_is_inert_and_tools_are_not_product_owned(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with monkeypatch.context() as scoped:
        scoped.setattr(httpx, "AsyncHTTPTransport", _raise_if_called)
        scoped.setattr(Path, "open", _raise_if_called)
        scoped.setattr(os, "replace", _raise_if_called)
        scoped.setattr(os, "getenv", _raise_if_called)

        imported = importlib.reload(harness)

    assert imported.FIXED_PLAN.app_id == "1145360"
    source_files = tuple((ROOT / "src" / "game_market_intel").rglob("*.py"))
    assert source_files
    for path in source_files:
        source = path.read_text(encoding="utf-8")
        assert "from tools" not in source
        assert "import tools" not in source


def test_hatch_wheel_target_excludes_tools() -> None:
    with (ROOT / "pyproject.toml").open("rb") as handle:
        pyproject = tomllib.load(handle)

    assert pyproject["tool"]["hatch"]["build"]["targets"]["wheel"]["packages"] == [
        "src/game_market_intel"
    ]


def test_harness_uses_only_public_transport_surface_and_one_send_site() -> None:
    source = (
        ROOT / "tools" / "diagnostics" / "steam_store_html_structure_harness.py"
    ).read_text(encoding="utf-8")
    forbidden = (
        "http.client",
        "HTTPSConnection",
        "HTTPResponse",
        "connection.sock",
        "response.sock",
        "._sock",
        "._fp",
        "network_stream",
        "httpcore",
        "urllib.request",
        "aiohttp",
        "selenium",
        "playwright",
        "subprocess",
        "os.system",
        "Invoke-WebRequest",
        "curl",
    )

    assert all(token not in source for token in forbidden)
    assert source.count("client.send(") == 1
    assert "response.aiter_raw()" in source
    assert "asyncio.timeout(" in source
    assert "AsyncHTTPTransport(retries=0)" in source
    assert "trust_env=False" in source
    assert "follow_redirects=False" in source


def test_real_transport_factory_declares_zero_retries_without_real_construction(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[dict[str, object]] = []
    fake = _ControlledTransport()

    def constructor(**kwargs: object) -> httpx.AsyncBaseTransport:
        calls.append(kwargs)
        return fake

    monkeypatch.setattr(httpx, "AsyncHTTPTransport", constructor)

    assert harness.real_transport_factory() is fake
    assert calls == [{"retries": 0}]


def test_fixed_request_and_timeout_contract(tmp_path: Path) -> None:
    body = _complete_html().encode()
    transport = _transport_for_body(body)

    result, constructions = _run(tmp_path, transport)

    assert result.sidecar.request_count == 1
    assert result.sidecar.request.attempted_count == 1
    assert constructions == 1
    assert transport.state.request_count == 1
    assert transport.state.close_count == 1
    assert transport.stream_state.iterations == 1
    assert transport.stream_state.close_count == 1
    request = transport.state.requests[0]
    assert request.method == "GET"
    assert request.url.scheme == "https"
    assert request.url.host == "store.steampowered.com"
    assert request.url.path == "/app/1145360/"
    assert request.url.query == b""
    assert request.content == b""
    assert request.headers["User-Agent"] == harness.FIXED_USER_AGENT
    assert request.headers["Accept"] == "text/html"
    assert request.headers["Accept-Encoding"] == "identity"
    assert request.headers["Accept-Language"] == "en-US,en;q=0.9"
    assert request.headers["Connection"] == "close"
    assert all(
        header not in request.headers
        for header in ("Cookie", "Authorization", "Proxy-Authorization", "Referer")
    )
    assert request.extensions["timeout"] == {
        "connect": 3.0,
        "read": 8.0,
        "write": 8.0,
        "pool": 3.0,
    }


def test_default_cli_cannot_execute_and_constructs_no_transport(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(harness, "real_transport_factory", _raise_if_called)

    assert harness.main([]) == 2

    output = capsys.readouterr()
    assert output.out == ""
    assert "command" in output.err.lower()


@pytest.mark.parametrize("status", (301, 302, 307, 308))
def test_redirects_are_rejected_without_follow(tmp_path: Path, status: int) -> None:
    transport = _ControlledTransport(
        status=status,
        headers={"Location": FIXED_URL + "redirected"},
    )

    result, _ = _run(tmp_path, transport)

    assert result.sidecar.request.failure_category == "source_redirect_rejected"
    assert result.sidecar.request.redirect_observed is True
    assert result.sidecar.request.response_received is True
    assert result.sidecar.request.byte_count is None
    assert result.sidecar.request.body_sha256 is None
    assert result.sidecar.decision_outcome == "Outcome B"
    assert transport.state.request_count == 1
    assert transport.stream_state.iterations == 0


@pytest.mark.parametrize("status", (400, 404, 500, 503))
def test_non_200_status_fails_before_body(
    tmp_path: Path,
    status: int,
) -> None:
    transport = _ControlledTransport(
        status=status,
        headers={"Content-Type": "text/html"},
        chunks=(b"not-read",),
    )

    result, _ = _run(tmp_path, transport)

    assert result.sidecar.request.failure_category == "source_http_status"
    assert result.sidecar.request.http_status == status
    assert result.sidecar.request.byte_count is None
    assert transport.stream_state.iterations == 0
    assert transport.state.request_count == 1


@pytest.mark.parametrize(
    ("content_type", "expected_failure", "expected_mime"),
    (
        ("text/html", None, "text/html"),
        ("TEXT/HTML", None, "text/html"),
        ("text/html; charset=UTF-8", None, "text/html"),
        ("application/json", "source_content_type_invalid", None),
        ("text/plain", "source_content_type_invalid", None),
        ("text/html; charset=iso-8859-1", "source_content_type_invalid", None),
        (
            "text/html; charset=utf-8; charset=utf-8",
            "source_content_type_invalid",
            None,
        ),
        ("text/html; boundary", "source_content_type_invalid", None),
        ("", "source_content_type_invalid", None),
    ),
)
def test_content_type_and_charset_contract(
    tmp_path: Path,
    content_type: str,
    expected_failure: str | None,
    expected_mime: str | None,
) -> None:
    body = _complete_html().encode()
    transport = _transport_for_body(
        body,
        headers={"Content-Type": content_type},
    )

    result, _ = _run(tmp_path, transport)

    assert result.sidecar.request.failure_category == expected_failure
    assert result.sidecar.request.normalized_mime == expected_mime
    assert transport.state.request_count == 1
    assert transport.stream_state.iterations == int(expected_failure is None)


@pytest.mark.parametrize(
    ("encoding", "expected_failure"),
    (
        (None, None),
        ("identity", None),
        ("IDENTITY", None),
        ("gzip", "source_content_encoding_invalid"),
        ("br", "source_content_encoding_invalid"),
        ("identity, gzip", "source_content_encoding_invalid"),
    ),
)
def test_content_encoding_contract(
    tmp_path: Path,
    encoding: str | None,
    expected_failure: str | None,
) -> None:
    body = _complete_html().encode()
    headers = {"Content-Type": "text/html", "Content-Length": str(len(body))}
    if encoding is not None:
        headers["Content-Encoding"] = encoding
    transport = _ControlledTransport(headers=headers, chunks=(body,))

    result, _ = _run(tmp_path, transport)

    assert result.sidecar.request.failure_category == expected_failure
    assert transport.state.request_count == 1
    assert transport.stream_state.iterations == int(expected_failure is None)


def test_missing_content_length_fragmented_connection_close_succeeds(
    tmp_path: Path,
) -> None:
    body = _complete_html().encode()
    chunks = (body[:7], body[7:41], body[41:])
    transport = _ControlledTransport(
        headers={"Content-Type": "text/html", "Connection": "close"},
        chunks=chunks,
    )

    result, _ = _run(tmp_path, transport)

    assert result.sidecar.request.failure_category is None
    assert result.sidecar.request.byte_count == len(body)
    assert result.sidecar.request.body_sha256 == hashlib.sha256(body).hexdigest()
    assert result.sidecar.first_failed_stage == "none"
    assert result.sidecar.failed_stage_count == 0
    assert transport.state.request_count == 1
    assert transport.stream_state.iterations == 1


def test_exact_content_length_and_clean_eof_publish_complete_hash(
    tmp_path: Path,
) -> None:
    body = _complete_html().encode()
    transport = _transport_for_body(body, chunks=(body[:1], body[1:]))

    result, _ = _run(tmp_path, transport)

    assert result.sidecar.request.byte_count == len(body)
    assert result.sidecar.request.body_sha256 == hashlib.sha256(body).hexdigest()
    assert result.sidecar.request.failure_category is None


@pytest.mark.parametrize(
    ("declared_delta", "expected_failure"),
    (
        (-1, "source_transport_failure"),
        (1, "source_transport_failure"),
    ),
)
def test_incomplete_or_overlong_content_length_never_publishes_complete_hash(
    tmp_path: Path,
    declared_delta: int,
    expected_failure: str,
) -> None:
    body = b"bounded"
    transport = _ControlledTransport(
        headers={
            "Content-Type": "text/html",
            "Content-Length": str(len(body) + declared_delta),
        },
        chunks=(body,),
    )

    result, _ = _run(tmp_path, transport)

    assert result.sidecar.request.failure_category == expected_failure
    assert result.sidecar.request.response_received is True
    assert result.sidecar.request.byte_count is None
    assert result.sidecar.request.body_sha256 is None
    assert result.sidecar.request_count == 1


@pytest.mark.parametrize(
    "size", (0, 1, harness.BODY_CAP_BYTES - 1, harness.BODY_CAP_BYTES)
)
def test_zero_one_and_body_cap_boundaries_publish_only_complete_hash(
    tmp_path: Path,
    size: int,
) -> None:
    body = b"x" * size
    transport = _transport_for_body(body)

    result, _ = _run(tmp_path, transport, name=f"body-{size}.json")

    assert result.sidecar.request.byte_count == size
    assert result.sidecar.request.body_sha256 == hashlib.sha256(body).hexdigest()
    assert (
        result.sidecar.request.failure_category == "html_element_missing_or_duplicate"
    )
    assert transport.state.request_count == 1


def test_declared_content_length_over_cap_fails_before_body_read(
    tmp_path: Path,
) -> None:
    transport = _ControlledTransport(
        headers={
            "Content-Type": "text/html",
            "Content-Length": str(harness.BODY_CAP_BYTES + 1),
        },
        chunks=(b"x",),
    )

    result, _ = _run(tmp_path, transport)

    assert result.sidecar.request.failure_category == "source_response_too_large"
    assert result.sidecar.request.byte_count is None
    assert result.sidecar.request.body_sha256 is None
    assert transport.stream_state.iterations == 0
    assert transport.state.request_count == 1


@pytest.mark.parametrize(
    "chunks",
    (
        (b"x" * (harness.BODY_CAP_BYTES + 1),),
        (b"x" * harness.BODY_CAP_BYTES, b"x"),
        (b"x" * (harness.BODY_CAP_BYTES - 2), b"xxx"),
    ),
)
def test_stream_crossing_cap_fails_immediately_without_complete_hash(
    tmp_path: Path,
    chunks: Sequence[bytes],
) -> None:
    transport = _ControlledTransport(
        headers={"Content-Type": "text/html"},
        chunks=chunks,
    )

    result, _ = _run(tmp_path, transport)

    assert result.sidecar.request.failure_category == "source_response_too_large"
    assert result.sidecar.request.byte_count is None
    assert result.sidecar.request.body_sha256 is None
    assert transport.state.request_count == 1
    assert transport.stream_state.iterations == 1


def test_invalid_utf8_records_complete_bytes_but_no_source_text(
    tmp_path: Path,
) -> None:
    body = b"\xff\xfe"
    transport = _transport_for_body(body)

    result, _ = _run(tmp_path, transport)

    assert result.sidecar.request.failure_category == "source_utf8_invalid"
    assert result.sidecar.request.byte_count == 2
    assert result.sidecar.request.body_sha256 == hashlib.sha256(body).hexdigest()
    assert "xff" not in _payload(result)


def test_connect_timeout_before_response_is_bounded_and_counted_once(
    tmp_path: Path,
) -> None:
    transport = _ControlledTransport(
        request_error=httpx.ConnectTimeout("synthetic private timeout"),
    )

    result, constructions = _run(tmp_path, transport)

    assert constructions == 1
    assert transport.state.request_count == 1
    assert result.sidecar.request_count == 1
    assert result.sidecar.request.response_received is False
    assert result.sidecar.request.failure_category == "source_timeout"
    assert result.sidecar.request.byte_count is None
    assert result.sidecar.request.body_sha256 is None
    assert result.sidecar.decision_outcome == "Outcome C"
    assert "synthetic private timeout" not in _payload(result)


def test_read_timeout_after_response_is_bounded_and_has_no_complete_hash(
    tmp_path: Path,
) -> None:
    request = httpx.Request("GET", FIXED_URL)
    transport = _ControlledTransport(
        headers={"Content-Type": "text/html"},
        chunks=(b"partial",),
        stream_error=httpx.ReadTimeout("synthetic read detail", request=request),
    )

    result, _ = _run(tmp_path, transport)

    assert result.sidecar.request_count == 1
    assert result.sidecar.request.response_received is True
    assert result.sidecar.request.failure_category == "source_timeout"
    assert result.sidecar.request.byte_count is None
    assert result.sidecar.request.body_sha256 is None
    assert result.sidecar.decision_outcome == "Outcome B"
    assert transport.stream_state.close_count == 1


def test_stream_transport_error_is_bounded_and_has_no_complete_hash(
    tmp_path: Path,
) -> None:
    request = httpx.Request("GET", FIXED_URL)
    transport = _ControlledTransport(
        headers={"Content-Type": "text/html"},
        chunks=(b"partial",),
        stream_error=httpx.ReadError("synthetic transport detail", request=request),
    )

    result, _ = _run(tmp_path, transport)

    assert result.sidecar.request_count == 1
    assert result.sidecar.request.response_received is True
    assert result.sidecar.request.failure_category == "source_transport_failure"
    assert result.sidecar.request.byte_count is None
    assert result.sidecar.request.body_sha256 is None
    assert transport.state.request_count == 1


def test_overall_timeout_before_response_closes_client_and_preserves_count(
    tmp_path: Path,
) -> None:
    transport = _ControlledTransport(response_delay_seconds=0.05)

    result, _ = _run(tmp_path, transport, overall_timeout_seconds=0.005)

    assert result.sidecar.request_count == 1
    assert result.sidecar.request.response_received is False
    assert result.sidecar.request.failure_category == "source_timeout"
    assert result.sidecar.request.byte_count is None
    assert transport.state.request_count == 1
    assert transport.state.close_count == 1


def test_overall_timeout_after_response_closes_stream_and_publishes_no_hash(
    tmp_path: Path,
) -> None:
    transport = _ControlledTransport(
        headers={"Content-Type": "text/html"},
        chunks=(b"partial", b"late"),
        stream_delay_seconds=0.02,
    )

    result, _ = _run(tmp_path, transport, overall_timeout_seconds=0.005)

    assert result.sidecar.request_count == 1
    assert result.sidecar.request.response_received is True
    assert result.sidecar.request.failure_category == "source_timeout"
    assert result.sidecar.request.byte_count is None
    assert result.sidecar.request.body_sha256 is None
    assert transport.state.request_count == 1
    assert transport.stream_state.close_count == 1


def _replace_once(source: str, old: str, new: str) -> str:
    assert source.count(old) == 1
    return source.replace(old, new)


@pytest.mark.parametrize(
    ("mutate", "expected_first", "expected_count", "expected_outcome", "eligible"),
    (
        (
            lambda value: value,
            None,
            0,
            "Outcome B",
            False,
        ),
        (
            lambda value: _replace_once(
                _replace_once(value, '<html lang="en">', ""),
                "</html>",
                "",
            ),
            "html_element_missing_or_duplicate",
            1,
            "Outcome B",
            False,
        ),
        (
            lambda value: _replace_once(
                _replace_once(
                    value,
                    '<html lang="en">',
                    '<html lang="en"><html lang="en">',
                ),
                "</html>",
                "</html></html>",
            ),
            "html_element_missing_or_duplicate",
            1,
            "Outcome B",
            False,
        ),
        (
            lambda value: _replace_once(value, '<html lang="en">', "<html>"),
            "html_language_missing_or_ambiguous",
            1,
            "Outcome B",
            False,
        ),
        (
            lambda value: _replace_once(
                value,
                '<html lang="en">',
                '<html lang="en" lang="en">',
            ),
            "html_language_missing_or_ambiguous",
            1,
            "Outcome B",
            False,
        ),
        (
            lambda value: _replace_once(value, 'lang="en"', 'lang="fr"'),
            "html_language_not_english",
            1,
            "Outcome B",
            False,
        ),
        (
            lambda value: _replace_once(
                _replace_once(
                    value,
                    f'<link rel="canonical" href="{FIXED_URL}">',
                    "",
                ),
                f'<meta property="og:url" content="{FIXED_URL}">',
                "",
            ),
            "identity_url_missing",
            1,
            "Outcome B",
            False,
        ),
        (
            lambda value: value.replace(
                FIXED_URL,
                "http://store.steampowered.com/app/1145360/",
            ),
            "identity_url_invalid",
            1,
            "Outcome B",
            False,
        ),
        (
            lambda value: value.replace("1145360", "999999"),
            "identity_appid_mismatch",
            1,
            "Outcome B",
            False,
        ),
        (
            lambda value: _replace_once(
                value,
                '<div class="apphub_AppName">Hades</div>',
                "",
            ),
            "visible_title_missing_or_empty",
            1,
            "Outcome A",
            True,
        ),
        (
            lambda value: _replace_once(
                value,
                '<div class="apphub_AppName">Hades</div>',
                '<div class="apphub_AppName">Hades</div>'
                '<div class="apphub_AppName">Hades</div>',
            ),
            None,
            0,
            "Outcome B",
            False,
        ),
        (
            lambda value: _replace_once(
                value,
                '<div class="apphub_AppName">Hades</div>',
                '<div class="apphub_AppName"></div>',
            ),
            "visible_title_missing_or_empty",
            1,
            "Outcome A",
            True,
        ),
        (
            lambda value: _replace_once(
                value,
                '<div class="apphub_AppName">Hades</div>',
                '<div class="apphub_AppName">Hades</div>'
                '<div class="apphub_AppName"></div>',
            ),
            "visible_title_missing_or_empty",
            1,
            "Outcome A",
            True,
        ),
        (
            lambda value: _replace_once(
                value,
                '<div class="apphub_AppName">Hades</div>',
                '<div class="apphub_AppName">Hades</div>'
                '<div class="apphub_AppName">Another Game</div>',
            ),
            "visible_title_mismatch_or_ambiguous",
            1,
            "Outcome B",
            False,
        ),
        (
            lambda value: _replace_once(
                value,
                '<div class="apphub_AppName">Hades</div>',
                '<div class="apphub_AppName">Another Game</div>'
                '<div class="apphub_AppName">Third Game</div>',
            ),
            "visible_title_mismatch_or_ambiguous",
            1,
            "Outcome B",
            False,
        ),
        (
            lambda value: _replace_once(
                value,
                '<div class="apphub_AppName">Hades</div>',
                '<div class="apphub_AppName">Hades</div>'
                '<div class="apphub_AppName">Hades</div>'
                '<div class="apphub_AppName">Hades</div>',
            ),
            "visible_title_duplicate",
            1,
            "Outcome A",
            True,
        ),
        (
            lambda value: _replace_once(
                value,
                '<div class="apphub_AppName">Hades</div>',
                '<div class="apphub_AppName">Hades</div>'
                '<div class="apphub_AppName">Another Game</div>'
                '<div class="apphub_AppName"></div>',
            ),
            "visible_title_duplicate",
            1,
            "Outcome A",
            True,
        ),
        (
            lambda value: _replace_once(
                value,
                '<div class="apphub_AppName">Hades</div>',
                '<div class="apphub_AppName">Another Game</div>',
            ),
            "visible_title_mismatch_or_ambiguous",
            1,
            "Outcome B",
            False,
        ),
        (
            lambda value: _replace_once(
                value,
                '<div class="game_description_snippet">Synthetic description.</div>',
                "",
            ),
            "short_description_missing",
            1,
            "Outcome A",
            True,
        ),
        (
            lambda value: _replace_once(
                value,
                '<div class="game_description_snippet">Synthetic description.</div>',
                '<div class="game_description_snippet">One</div>'
                '<div class="game_description_snippet">Two</div>',
            ),
            "short_description_duplicate",
            1,
            "Outcome A",
            True,
        ),
        (
            lambda value: _replace_once(
                value,
                '<div class="game_description_snippet">Synthetic description.</div>',
                '<div class="game_description_snippet"><script>hidden</script></div>',
            ),
            "short_description_empty",
            1,
            "Outcome A",
            True,
        ),
        (
            lambda value: _replace_once(
                value,
                '<div id="game_area_description"><h2>About This Game</h2>'
                "<p>Synthetic about text.</p></div>",
                "",
            ),
            "about_container_missing",
            2,
            "Outcome B",
            False,
        ),
        (
            lambda value: _replace_once(
                value,
                '<div id="game_area_description"><h2>About This Game</h2>'
                "<p>Synthetic about text.</p></div>",
                '<div id="game_area_description"><h2>About This Game</h2>'
                "<p>One</p></div>"
                '<div id="game_area_description"><h2>About This Game</h2>'
                "<p>Two</p></div>",
            ),
            "about_container_duplicate",
            2,
            "Outcome B",
            False,
        ),
        (
            lambda value: _replace_once(
                value,
                '<div id="game_area_description"><h2>About This Game</h2>'
                "<p>Synthetic about text.</p></div>",
                '<div id="game_area_description"></div>',
            ),
            "about_container_empty",
            2,
            "Outcome B",
            False,
        ),
        (
            lambda value: _replace_once(
                value,
                "<h2>About This Game</h2>",
                "",
            ),
            "about_heading_missing",
            1,
            "Outcome A",
            True,
        ),
        (
            lambda value: _replace_once(
                value,
                "<h2>About This Game</h2>",
                "<h2>About This Game</h2><h3>About This Game</h3>",
            ),
            "about_heading_duplicate",
            1,
            "Outcome A",
            True,
        ),
        (
            lambda value: _replace_once(
                value,
                "<h2>About This Game</h2>",
                "<h2>Overview</h2>",
            ),
            "about_heading_mismatch",
            1,
            "Outcome A",
            True,
        ),
        (
            lambda value: _replace_once(
                _replace_once(
                    value,
                    '<div class="apphub_AppName">Hades</div>',
                    "",
                ),
                '<div class="game_description_snippet">Synthetic description.</div>',
                "",
            ),
            "visible_title_missing_or_empty",
            2,
            "Outcome B",
            False,
        ),
    ),
)
def test_parser_parity_and_exact_failure_order(
    mutate: Callable[[str], str],
    expected_first: str | None,
    expected_count: int,
    expected_outcome: str,
    eligible: bool,
) -> None:
    source = mutate(_complete_html())

    observations = harness.parse_structure(source)
    failed_count, first_failure, outcome, actual_eligible = harness.classify_structure(
        observations
    )

    assert failed_count == expected_count
    actual_first = first_failure.value if first_failure is not None else None
    assert actual_first == expected_first
    assert outcome == expected_outcome
    assert actual_eligible is eligible
    assert "Synthetic description." not in json.dumps(observations.as_dict())


def test_duplicate_equivalent_titles_match_g9a_2_2_1_shape() -> None:
    source = _replace_once(
        _complete_html(),
        '<div class="apphub_AppName">Hades</div>',
        '<div class="apphub_AppName">Hades</div>'
        '<div class="apphub_AppName">Hades</div>',
    )

    observations = harness.parse_structure(source)
    failed_count, first_failure, outcome, eligible = harness.classify_structure(
        observations
    )

    assert observations.apphub_app_name_container_count == 2
    assert observations.apphub_app_name_nonempty_count == 2
    assert observations.apphub_app_name_exact_hades_count == 2
    assert observations.visible_title_stage_passed is True
    assert failed_count == 0
    assert first_failure is None
    assert outcome == "Outcome B"
    assert eligible is False


@pytest.mark.parametrize("identity_mode", ("wrong_appid", "missing"))
def test_duplicate_equivalent_title_does_not_override_identity_failure(
    identity_mode: str,
) -> None:
    source = _replace_once(
        _complete_html(),
        '<div class="apphub_AppName">Hades</div>',
        '<div class="apphub_AppName">Hades</div>'
        '<div class="apphub_AppName">Hades</div>',
    )
    expected_failure = "identity_appid_mismatch"
    if identity_mode == "wrong_appid":
        source = source.replace("1145360", "999999")
    else:
        source = _replace_once(
            source,
            f'<link rel="canonical" href="{FIXED_URL}">',
            "",
        )
        source = _replace_once(
            source,
            f'<meta property="og:url" content="{FIXED_URL}">',
            "",
        )
        expected_failure = "identity_url_missing"

    observations = harness.parse_structure(source)
    failed_count, first_failure, outcome, eligible = harness.classify_structure(
        observations
    )

    assert observations.visible_title_stage_passed is True
    assert observations.identity_binding_stage_passed is False
    assert not (
        observations.identity_binding_stage_passed
        and observations.visible_title_stage_passed
    )
    assert failed_count == 1
    assert first_failure is not None
    assert first_failure.value == expected_failure
    assert outcome == "Outcome B"
    assert eligible is False


@pytest.mark.parametrize(
    "candidate",
    (
        "http://store.steampowered.com/app/1145360/",
        "https://STORE.steampowered.com/app/1145360/",
        "https://store.steampowered.com:443/app/1145360/",
        "https://user@store.steampowered.com/app/1145360/",
        "https://store.steampowered.com/app/1145360/?query=1",
        "https://store.steampowered.com/app/1145360/#fragment",
        "https://store.steampowered.com/app/%31%31%34%35%33%36%30/",
        "https://store.steampowered.com//app/1145360/",
        "https://store.steampowered.com/app/../1145360/",
        "https://example.invalid/app/1145360/",
    ),
)
def test_identity_url_safety_rules_reject_each_invalid_form(candidate: str) -> None:
    source = _complete_html().replace(FIXED_URL, candidate)

    observations = harness.parse_structure(source)

    assert observations.identity_url_total_count == 2
    assert observations.identity_url_all_safe is False
    assert observations.identity_binding_stage_passed is False
    assert candidate not in json.dumps(observations.as_dict())


@pytest.mark.parametrize(
    "candidate",
    (
        FIXED_URL,
        "https://store.steampowered.com/app/1145360/Hades/",
        "https://store.steampowered.com/app/1145360/Hades",
    ),
)
def test_identity_url_safety_rules_accept_exact_bound_forms(candidate: str) -> None:
    source = _complete_html().replace(FIXED_URL, candidate)

    observations = harness.parse_structure(source)

    assert observations.identity_url_total_count == 2
    assert observations.identity_url_all_safe is True
    assert observations.identity_url_all_bound is True
    assert observations.identity_binding_stage_passed is True


def test_parser_exact_tokens_visible_text_and_heading_scope() -> None:
    source = _complete_html()
    source = _replace_once(
        source,
        '<div class="apphub_AppName">Hades</div>',
        '<div class="prefix apphub_AppName suffix">'
        "<script>not visible</script> Ha&#100;es </div>"
        '<div class="apphub_appname">wrong-case-token</div>',
    )
    source = _replace_once(
        source,
        "<h2>About This Game</h2>",
        "<h2> About\n This\tGame </h2><h3>Another heading</h3>",
    )
    source = source.replace(
        "</body>",
        "<h2>About This Game</h2></body>",
    )

    observations = harness.parse_structure(source)

    assert observations.apphub_app_name_container_count == 1
    assert observations.apphub_app_name_nonempty_count == 1
    assert observations.apphub_app_name_exact_hades_count == 1
    assert observations.visible_title_stage_passed is True
    assert observations.about_heading_candidate_count == 2
    assert observations.about_heading_exact_count == 1
    assert observations.about_heading_stage_passed is True


def test_duplicate_empty_and_nonempty_container_counts_are_exact() -> None:
    source = _complete_html()
    source = _replace_once(
        source,
        '<div class="game_description_snippet">Synthetic description.</div>',
        '<div class="game_description_snippet"></div>'
        '<div class="game_description_snippet">Visible</div>',
    )

    observations = harness.parse_structure(source)

    assert observations.short_description_container_count == 2
    assert observations.short_description_nonempty_count == 1
    assert observations.short_description_stage_passed is False


def test_complete_parser_result_has_exact_observation_keys_and_no_source_text() -> None:
    observations = harness.parse_structure(_complete_html())

    assert set(observations.as_dict()) == harness.OBSERVATION_KEYS
    assert len(observations.as_dict()) == 28
    assert all(
        getattr(observations, field)
        for field in (
            "html_language_stage_passed",
            "identity_binding_stage_passed",
            "visible_title_stage_passed",
            "short_description_stage_passed",
            "about_container_stage_passed",
            "about_heading_stage_passed",
        )
    )
    serialized = json.dumps(observations.as_dict(), sort_keys=True)
    assert "Hades" not in serialized
    assert "About This Game" not in serialized
    assert FIXED_URL not in serialized


def _ready_sidecar() -> harness.DiagnosticSidecar:
    return harness.DiagnosticSidecar(
        schema_version=harness.SCHEMA_VERSION,
        execution_id="g9a2-test-ready",
        protocol_sha256=PROTOCOL_HASH,
        started_at_utc="2026-08-06T12:00:00.000Z",
        finished_at_utc=None,
        offline_self_check_passed=True,
        state="ready",
        request_count=0,
        request=harness.RequestObservation(),
        observations=harness.StructureObservations(),
        failed_stage_count=0,
        first_failed_stage="none",
        decision_outcome=None,
        g9a3_parser_contract_correction_eligible=False,
    )


def test_sidecar_state_machine_exact_keys_readback_and_hash(tmp_path: Path) -> None:
    states: list[harness.SidecarState] = []
    body = _complete_html().encode()

    result, _ = _run(
        tmp_path,
        _transport_for_body(body),
        state_boundary_hook=states.append,
    )

    assert states == ["ready", "request_started", "complete"]
    sidecar_bytes = (tmp_path / "diagnostic.json").read_bytes()
    assert not sidecar_bytes.startswith(b"\xef\xbb\xbf")
    assert sidecar_bytes.endswith(b"\n")
    assert result.sidecar_sha256 == hashlib.sha256(sidecar_bytes).hexdigest()
    assert harness.parse_sidecar_bytes(sidecar_bytes) == result.sidecar
    payload = json.loads(sidecar_bytes)
    assert set(payload) == harness.TOP_LEVEL_KEYS
    assert set(payload["request"]) == harness.REQUEST_KEYS
    assert set(payload["observations"]) == harness.OBSERVATION_KEYS
    assert result.sidecar.state == "complete"
    assert result.sidecar.request_count == 1


def test_complete_bounded_failure_is_still_atomically_published(
    tmp_path: Path,
) -> None:
    transport = _ControlledTransport(
        request_error=httpx.ConnectError("synthetic transport failure")
    )

    result, _ = _run(tmp_path, transport)

    assert result.sidecar.state == "complete"
    assert result.sidecar.request_count == 1
    assert result.sidecar.request.failure_category == "source_transport_failure"
    assert (
        harness.parse_sidecar_bytes((tmp_path / "diagnostic.json").read_bytes())
        == result.sidecar
    )


@pytest.mark.parametrize(
    ("boundary", "expected_state", "expected_request_count", "expected_calls"),
    (
        ("ready", None, None, 0),
        ("request_started", "ready", 0, 0),
        ("complete", "request_started", 1, 1),
    ),
)
def test_state_boundary_crash_injection_preserves_last_complete_publication(
    tmp_path: Path,
    boundary: harness.SidecarState,
    expected_state: str | None,
    expected_request_count: int | None,
    expected_calls: int,
) -> None:
    owner = tmp_path / boundary
    owner.mkdir()
    sidecar = owner / "diagnostic.json"
    transport = _transport_for_body(_complete_html().encode())

    def hook(state: harness.SidecarState) -> None:
        if state == boundary:
            raise RuntimeError("synthetic boundary crash")

    with pytest.raises(RuntimeError, match="synthetic boundary crash"):
        asyncio.run(
            harness.run_diagnostic(
                sidecar_path=sidecar,
                execution_id="g9a2-boundary-test",
                protocol_sha256=PROTOCOL_HASH,
                transport_factory=lambda: transport,
                clock=lambda: FIXED_TIME,
                state_boundary_hook=hook,
            )
        )

    assert transport.state.request_count == expected_calls
    if expected_state is None:
        assert not sidecar.exists()
    else:
        published = harness.parse_sidecar_bytes(sidecar.read_bytes())
        assert published.state == expected_state
        assert published.request_count == expected_request_count


def _failing_operation(*_args: object, **_kwargs: object) -> NoReturn:
    raise OSError("synthetic private file detail")


@pytest.mark.parametrize("operation_name", ("write_new", "replace", "read"))
def test_atomic_write_replace_and_readback_fail_closed_without_temp_leak(
    tmp_path: Path,
    operation_name: str,
) -> None:
    owner = tmp_path / operation_name
    owner.mkdir()
    sidecar_path = owner / "diagnostic.json"
    base = harness.default_atomic_operations()
    if operation_name == "write_new":
        operations = replace(base, write_new=_failing_operation)
    elif operation_name == "replace":
        operations = replace(base, replace=_failing_operation)
    else:
        operations = replace(base, read=lambda _path: b"{}\n")
    publisher = harness.SidecarPublisher(sidecar_path, operations=operations)

    with pytest.raises(harness.SidecarIntegrityError) as error:
        publisher.publish(_ready_sidecar())

    assert "synthetic private file detail" not in str(error.value)
    assert not publisher.temp_path.exists()
    if sidecar_path.exists():
        assert operation_name == "read"


def test_atomic_replace_failure_removes_owned_temporary_file(tmp_path: Path) -> None:
    owner = tmp_path / "replace-cleanup"
    owner.mkdir()
    sidecar_path = owner / "diagnostic.json"
    operations = replace(
        harness.default_atomic_operations(),
        replace=_failing_operation,
    )
    publisher = harness.SidecarPublisher(sidecar_path, operations=operations)

    with pytest.raises(harness.SidecarIntegrityError):
        publisher.publish(_ready_sidecar())

    assert not sidecar_path.exists()
    assert not publisher.temp_path.exists()
    assert list(owner.iterdir()) == []


@pytest.mark.parametrize(
    "payload",
    (
        b"{}\n",
        b'{"state":"ready","state":"complete"}\n',
        b"\xef\xbb\xbf{}\n",
        b"not-json\n",
    ),
)
def test_strict_sidecar_parser_rejects_invalid_duplicate_and_bom_payloads(
    payload: bytes,
) -> None:
    with pytest.raises(harness.SidecarIntegrityError):
        harness.parse_sidecar_bytes(payload)


def test_strict_sidecar_parser_rejects_extra_nested_and_top_level_keys(
    tmp_path: Path,
) -> None:
    result, _ = _run(tmp_path, _transport_for_body(_complete_html().encode()))
    payload = result.sidecar.as_dict()
    payload["unexpected"] = True

    with pytest.raises(harness.SidecarIntegrityError):
        harness.parse_sidecar_bytes(
            (json.dumps(payload, separators=(",", ":")) + "\n").encode()
        )

    payload = result.sidecar.as_dict()
    request = payload["request"]
    assert isinstance(request, dict)
    request["unexpected"] = True
    with pytest.raises(harness.SidecarIntegrityError):
        harness.parse_sidecar_bytes(
            (json.dumps(payload, separators=(",", ":")) + "\n").encode()
        )


def test_stale_sidecar_nonempty_owner_and_forbidden_root_fail_closed(
    tmp_path: Path,
) -> None:
    forbidden = (ROOT,)
    owner = tmp_path / "owner"
    owner.mkdir()
    sidecar = owner / "diagnostic.json"
    sidecar.write_text("stale", encoding="utf-8")

    with pytest.raises(harness.HarnessUsageError):
        harness.validate_sidecar_destination(sidecar, forbidden)

    sidecar.unlink()
    (owner / "unrelated.txt").write_text("unrelated", encoding="utf-8")
    with pytest.raises(harness.HarnessUsageError):
        harness.validate_sidecar_destination(sidecar, forbidden)

    with pytest.raises(harness.HarnessUsageError):
        harness.validate_sidecar_destination(
            ROOT / "diagnostic-sidecar.json",
            (ROOT,),
        )


@pytest.mark.parametrize("state", ("ready", "request_started", "complete"))
def test_cleanup_helpers_delete_exact_sidecar_temp_and_empty_owned_root(
    tmp_path: Path,
    state: str,
) -> None:
    owner = tmp_path / f"cleanup-{state}"
    owner.mkdir()
    sidecar = owner / "diagnostic.json"
    publisher = harness.SidecarPublisher(sidecar)
    ready = _ready_sidecar()
    if state == "ready":
        publisher.publish(ready)
    elif state == "request_started":
        publisher.publish(
            replace(
                ready,
                state="request_started",
                request_count=1,
                request=harness.RequestObservation(attempted_count=1),
            )
        )
    else:
        transport = _transport_for_body(_complete_html().encode())
        asyncio.run(
            harness.run_diagnostic(
                sidecar_path=sidecar,
                execution_id="g9a2-cleanup-test",
                protocol_sha256=PROTOCOL_HASH,
                transport_factory=lambda: transport,
                clock=lambda: FIXED_TIME,
            )
        )
    publisher.temp_path.write_bytes(b"owned-temp")
    harness.cleanup_owned_artifacts(sidecar_path=sidecar, owner_root=owner)

    assert not sidecar.exists()
    assert not publisher.temp_path.exists()
    assert not owner.exists()


def test_cleanup_refuses_outside_root_nonempty_root_and_reparse_ambiguity(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    owner = tmp_path / "owned"
    owner.mkdir()
    sidecar = owner / "diagnostic.json"
    sidecar.write_bytes(b"owned")
    sibling_owner = tmp_path / "sibling"
    sibling_owner.mkdir()

    with pytest.raises(harness.SidecarIntegrityError):
        harness.cleanup_owned_artifacts(
            sidecar_path=sidecar,
            owner_root=sibling_owner,
        )
    assert sidecar.exists()

    (owner / "unrelated.txt").write_text("unrelated", encoding="utf-8")
    with pytest.raises(harness.SidecarIntegrityError):
        harness.cleanup_owned_artifacts(sidecar_path=sidecar, owner_root=owner)
    assert owner.exists()

    (owner / "unrelated.txt").unlink()
    monkeypatch.setattr(harness, "_has_reparse_ambiguity", lambda _path: True)
    with pytest.raises(harness.SidecarIntegrityError):
        harness.cleanup_owned_artifacts(sidecar_path=sidecar, owner_root=owner)
    assert sidecar.exists()


def test_sidecar_contains_no_body_and_creates_no_payload_file(tmp_path: Path) -> None:
    source_marker = "synthetic-" + "source-" + "marker"
    body = (
        _complete_html()
        .replace(
            "Synthetic about text.",
            source_marker,
        )
        .encode()
    )
    transport = _transport_for_body(body)

    result, _ = _run(tmp_path, transport)

    assert source_marker not in _payload(result)
    assert source_marker not in (tmp_path / "diagnostic.json").read_text(
        encoding="utf-8"
    )
    assert [path.name for path in tmp_path.iterdir()] == ["diagnostic.json"]
    assert ROOT not in tmp_path.parents


def test_self_check_cli_is_offline_sanitized_and_cleans_every_artifact(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    external_root = tmp_path / "self-check-root"
    external_root.mkdir()
    monkeypatch.setattr(harness, "real_transport_factory", _raise_if_called)
    monkeypatch.setattr(httpx, "AsyncHTTPTransport", _raise_if_called)
    monkeypatch.setattr(socket, "getaddrinfo", _raise_if_called)

    exit_code = harness.main(
        [
            "self-check",
            "--temp-root",
            str(external_root),
            "--forbidden-root",
            str(ROOT),
        ]
    )

    assert exit_code == 0
    output = capsys.readouterr()
    summary = json.loads(output.out)
    assert output.err == ""
    assert summary == {
        "artifacts_remaining": 0,
        "mode": "self-check",
        "offline": True,
        "passed": True,
        "provider_request_count": 0,
        "real_transport_construction_count": 0,
        "synthetic_request_count": 1,
    }
    assert list(external_root.iterdir()) == []


@pytest.mark.parametrize(
    "arguments",
    (
        (),
        ("--allow-live-request",),
        (
            "--allow-live-request",
            "--execution-authority-id",
            "g9a2-authority",
            "--protocol-path",
            "missing",
        ),
        ("--url", FIXED_URL),
    ),
)
def test_execute_missing_or_unsupported_authority_fails_before_transport(
    arguments: Sequence[str],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(harness, "real_transport_factory", _raise_if_called)

    assert harness.main(["execute", *arguments]) == 2

    output = capsys.readouterr()
    assert output.out == ""
    assert output.err
    assert FIXED_URL not in output.err


def _execute_arguments(
    *,
    protocol_path: Path,
    protocol_sha256: str,
    sidecar_path: Path,
    forbidden_root: Path = ROOT,
) -> list[str]:
    return [
        "execute",
        "--allow-live-request",
        "--execution-authority-id",
        "g9a2-authority-test",
        "--protocol-path",
        str(protocol_path),
        "--protocol-sha256",
        protocol_sha256,
        "--sidecar-path",
        str(sidecar_path),
        "--forbidden-root",
        str(forbidden_root),
    ]


def test_execute_malformed_protocol_hash_fails_before_transport(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    protocol = tmp_path / "protocol.md"
    protocol.write_text("synthetic protocol", encoding="utf-8")
    owner = tmp_path / "owner"
    owner.mkdir()

    assert (
        harness.main(
            _execute_arguments(
                protocol_path=protocol,
                protocol_sha256="not-a-hash",
                sidecar_path=owner / "diagnostic.json",
            ),
            execute_transport_factory=_raise_if_called,
        )
        == 2
    )
    output = capsys.readouterr()
    assert output.out == ""
    assert "protocol" in output.err.lower()


def test_execute_hash_mismatch_and_repository_sidecar_fail_before_transport(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    protocol = tmp_path / "protocol.md"
    protocol.write_text("synthetic protocol", encoding="utf-8")
    protocol_hash = hashlib.sha256(protocol.read_bytes()).hexdigest()
    owner = tmp_path / "owner"
    owner.mkdir()

    assert (
        harness.main(
            _execute_arguments(
                protocol_path=protocol,
                protocol_sha256="2" * 64,
                sidecar_path=owner / "diagnostic.json",
            ),
            execute_transport_factory=_raise_if_called,
        )
        == 2
    )
    capsys.readouterr()

    assert (
        harness.main(
            _execute_arguments(
                protocol_path=protocol,
                protocol_sha256=protocol_hash,
                sidecar_path=ROOT / "diagnostic.json",
            ),
            execute_transport_factory=_raise_if_called,
        )
        == 2
    )
    output = capsys.readouterr()
    assert output.out == ""
    assert output.err


def test_execute_with_injected_transport_preserves_exact_one_request(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    protocol = tmp_path / "protocol.md"
    protocol.write_text("synthetic protocol", encoding="utf-8")
    protocol_hash = hashlib.sha256(protocol.read_bytes()).hexdigest()
    owner = tmp_path / "owner"
    owner.mkdir()
    sidecar = owner / "diagnostic.json"
    transport = _transport_for_body(_complete_html().encode())
    constructions = 0

    def factory() -> httpx.AsyncBaseTransport:
        nonlocal constructions
        constructions += 1
        return transport

    proxy_value = "synthetic-" + "proxy-" + "value"
    for name in harness.PROXY_ENV_NAMES:
        monkeypatch.setenv(name, proxy_value)

    exit_code = harness.main(
        _execute_arguments(
            protocol_path=protocol,
            protocol_sha256=protocol_hash,
            sidecar_path=sidecar,
        ),
        execute_transport_factory=factory,
    )

    assert exit_code == 0
    output = capsys.readouterr()
    summary = json.loads(output.out)
    assert output.err == ""
    assert summary["mode"] == "execute"
    assert summary["request_count"] == 1
    assert summary["completed"] is True
    assert constructions == 1
    assert transport.state.request_count == 1
    assert all(name not in os.environ for name in harness.PROXY_ENV_NAMES)
    assert proxy_value not in output.out
    assert proxy_value not in sidecar.read_text(encoding="utf-8")
    harness.cleanup_owned_artifacts(sidecar_path=sidecar, owner_root=owner)
    assert not owner.exists()


def test_sentinels_never_enter_sidecar_output_exception_or_changed_files(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source_sentinel = "raw-" + "source-" + "sentinel"
    url_sentinel = "https://" + "sentinel.invalid/" + "private"
    header_sentinel = "header-" + "sentinel-" + "value"
    cookie_sentinel = "cookie-" + "sentinel-" + "value"
    ip_sentinel = "192.0." + "2.77"
    tls_sentinel = "tls-" + "sentinel-" + "value"
    credential_sentinel = "credential-" + "sentinel-" + "value"
    environment_sentinel = "environment-" + "sentinel-" + "value"
    exception_sentinel = "exception-" + "sentinel-" + "value"
    private_path_sentinel = "C:" + "\\" + "synthetic-private" + "\\" + "sentinel"
    sentinels = (
        source_sentinel,
        url_sentinel,
        header_sentinel,
        cookie_sentinel,
        ip_sentinel,
        tls_sentinel,
        credential_sentinel,
        environment_sentinel,
        exception_sentinel,
        private_path_sentinel,
    )
    for name in harness.PROXY_ENV_NAMES:
        monkeypatch.setenv(name, environment_sentinel)
    monkeypatch.setenv("OPENAI_API_KEY", credential_sentinel)
    request = httpx.Request("GET", FIXED_URL)
    transport = _ControlledTransport(
        headers={
            "Content-Type": "text/html",
            "Set-Cookie": cookie_sentinel,
            "X-Synthetic-Header": header_sentinel,
            "X-Synthetic-TLS": tls_sentinel,
            "X-Synthetic-IP": ip_sentinel,
            "X-Synthetic-URL": url_sentinel,
            "X-Synthetic-Path": private_path_sentinel,
        },
        chunks=(source_sentinel.encode(),),
        stream_error=httpx.ReadError(exception_sentinel, request=request),
    )

    result, _ = _run(tmp_path, transport)

    output = capsys.readouterr()
    sidecar_text = (tmp_path / "diagnostic.json").read_text(encoding="utf-8")
    combined = output.out + output.err + sidecar_text + _payload(result)
    assert all(sentinel not in combined for sentinel in sentinels)
    assert result.sidecar.request.failure_category == "source_transport_failure"
    assert result.sidecar.request_count == 1
    request_headers = transport.state.requests[0].headers
    assert all(
        name not in request_headers
        for name in ("Authorization", "Proxy-Authorization", "Cookie", "Referer")
    )

    approved_paths = (
        ROOT / "tools" / "__init__.py",
        ROOT / "tools" / "diagnostics" / "__init__.py",
        ROOT / "tools" / "diagnostics" / "steam_store_html_structure_harness.py",
        ROOT / "tests" / "unit" / "test_steam_store_html_structure_harness.py",
        REPOSITORY_ROOT
        / "docs"
        / "phase_6g_g9a_2_1_steam_store_diagnostic_harness_integrity_correction.md",
        REPOSITORY_ROOT / "docs" / "source_intake_planning_index.md",
    )
    changed_text = "".join(
        path.read_text(encoding="utf-8") for path in approved_paths if path.exists()
    )
    assert all(sentinel not in changed_text for sentinel in sentinels)


def test_self_check_rejects_repository_root_before_any_transport(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(harness, "real_transport_factory", _raise_if_called)

    assert (
        harness.main(
            [
                "self-check",
                "--temp-root",
                str(ROOT),
                "--forbidden-root",
                str(ROOT),
            ]
        )
        == 2
    )

    output = capsys.readouterr()
    assert output.out == ""
    assert output.err
