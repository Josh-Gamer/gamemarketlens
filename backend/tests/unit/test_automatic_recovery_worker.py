"""Recovery GET and scheduler failures never create or replay model work."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, cast
from unittest.mock import Mock
from uuid import UUID

import httpx
import pytest
from openai import APIStatusError, OpenAI

from game_market_intel.research_reports.automatic_model_lookup import (
    OpenAIResponseLookup,
)
from game_market_intel.research_reports.automatic_model_recovery import (
    RECOVERY_RESPONSE_BYTES,
    RecoveryCheck,
    ResponseLookupInvalid,
    ResponseLookupMissing,
    ResponseLookupUnavailable,
)
from game_market_intel.storage.postgresql.automatic_recovery import (
    AutomaticModelRecovery,
)

if TYPE_CHECKING:
    from test_automatic_model_recovery import NOW, Lookup, lease, response
else:
    from tests.unit.test_automatic_model_recovery import NOW, Lookup, lease, response

WorkerFactory = Callable[..., tuple[AutomaticModelRecovery, Mock, Lookup, Mock]]

REQUEST = "gml-recovery-" + str(UUID(int=91))


class Body:
    def __init__(self, chunks: list[bytes]) -> None:
        self.chunks = chunks
        self.closed = False

    def __enter__(self) -> Body:
        return self

    def __exit__(self, *_: Any) -> None:
        self.closed = True

    def iter_bytes(self, *, chunk_size: int) -> Iterator[bytes]:
        assert chunk_size == 16384
        yield from self.chunks


def client_with(body: Body | None) -> tuple[OpenAI, Mock]:
    retrieve = Mock(return_value=body)
    client = SimpleNamespace(
        base_url="https://api.openai.com/v1/",
        max_retries=0,
        responses=SimpleNamespace(
            with_streaming_response=SimpleNamespace(retrieve=retrieve)
        ),
    )
    return cast(OpenAI, client), retrieve


def test_lookup_uses_one_get_and_closes_body() -> None:
    body = Body([b'{"usage":', b'{"input_tokens":100}}'])
    client, retrieve = client_with(body)
    result = OpenAIResponseLookup(client).retrieve("resp_synthetic", REQUEST, 20)
    assert result == {"usage": {"input_tokens": 100}}
    retrieve.assert_called_once_with(
        "resp_synthetic",
        stream=False,
        timeout=5.0,
        extra_headers={"X-Client-Request-Id": REQUEST},
    )
    assert body.closed


@pytest.mark.parametrize(
    "chunks",
    [
        [b'{"usage":1,"usage":2}'],
        [b'{"usage":NaN}'],
        [b'{"usage":Infinity}'],
        [b"not json"],
        [b"\xff"],
        [b" " * (RECOVERY_RESPONSE_BYTES + 1)],
    ],
)
def test_lookup_rejects_invalid_or_oversize_body(chunks: list[bytes]) -> None:
    body = Body(chunks)
    client, retrieve = client_with(body)
    with pytest.raises(ResponseLookupInvalid):
        OpenAIResponseLookup(client).retrieve("resp_synthetic", REQUEST, 20)
    retrieve.assert_called_once()
    assert body.closed


@pytest.mark.parametrize(
    "status,expected",
    [
        (404, ResponseLookupMissing),
        (429, ResponseLookupUnavailable),
        (500, ResponseLookupUnavailable),
    ],
)
def test_http_errors_are_sanitized_without_retry(
    status: int, expected: type[Exception]
) -> None:
    client, retrieve = client_with(None)
    retrieve.side_effect = APIStatusError(
        "PRIVATE ERROR",
        response=httpx.Response(
            status,
            request=httpx.Request("GET", "https://api.openai.com/v1/responses/x"),
        ),
        body={"private": "must not escape"},
    )
    with pytest.raises(expected) as caught:
        OpenAIResponseLookup(client).retrieve("resp_synthetic", REQUEST, 20)
    assert str(caught.value) == ""
    retrieve.assert_called_once()


@pytest.mark.parametrize(
    "field,value",
    [
        ("base_url", "https://example.invalid/v1/"),
        ("max_retries", 1),
    ],
)
def test_lookup_rejects_ambient_origin_and_sdk_retry(field: str, value: object) -> None:
    client, retrieve = client_with(None)
    setattr(client, field, value)
    with pytest.raises(ValueError):
        OpenAIResponseLookup(client)
    retrieve.assert_not_called()


def test_chunk_deadline_is_enforced_and_body_closed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    body = Body([b"{}", b" "])
    client, retrieve = client_with(body)
    ticks = iter([0, 1, 21])
    monkeypatch.setattr(
        "game_market_intel.research_reports.automatic_model_lookup.time.monotonic",
        lambda: next(ticks),
    )
    with pytest.raises(ResponseLookupInvalid):
        OpenAIResponseLookup(client).retrieve("resp_synthetic", REQUEST, 20)
    assert body.closed
    retrieve.assert_called_once()


@pytest.fixture
def worker(monkeypatch: pytest.MonkeyPatch) -> WorkerFactory:
    # Exercise one deterministic scheduler iteration; no test-only runtime flag.
    monkeypatch.setattr(
        "game_market_intel.storage.postgresql.automatic_recovery.threading.Thread.start",
        lambda _: None,
    )
    monkeypatch.setattr(
        "game_market_intel.storage.postgresql.automatic_recovery.threading.Thread.join",
        lambda *_, **__: None,
    )

    def make(
        store: Mock, lookup: Lookup | None = None, *, followups: Mock | None = None
    ) -> tuple[AutomaticModelRecovery, Mock, Lookup, Mock]:
        lookup = lookup or Lookup(response())
        close = Mock()
        factory = Mock(return_value=(lookup, close))
        instance = AutomaticModelRecovery(
            store, factory, clock=lambda: NOW, followups=followups
        )
        return instance, factory, lookup, close

    return make


def test_both_recovery_classes_make_progress_under_continuous_demand(
    worker: WorkerFactory,
) -> None:
    ordinary, followups = Mock(), Mock()
    ordinary.claim.return_value = lease()
    followups.claim.return_value = Mock()
    sequence: list[str] = []

    def finish(*_: object) -> bool:
        sequence.append("ordinary")
        return True

    ordinary.finish.side_effect = finish
    followups.process.side_effect = lambda *_: sequence.append("followup")
    instance, _, lookup, _ = worker(ordinary, followups=followups)
    try:
        for _ in range(6):
            instance.step()
        assert sequence == ["ordinary", "followup"] * 3
        assert ordinary.claim.call_count == followups.claim.call_count == 3
        assert len(lookup.calls) == 3
    finally:
        instance.close()


def test_unknown_ordinary_claim_allows_a_separately_committed_followup_next_tick(
    worker: WorkerFactory,
) -> None:
    ordinary, followups = Mock(), Mock()
    ordinary.claim.side_effect = RuntimeError("Unknown commit")
    followups.claim.return_value = Mock()
    instance, factory, _, _ = worker(ordinary, followups=followups)
    try:
        with pytest.raises(RuntimeError, match="Unknown commit"):
            instance.step()
        followups.claim.assert_not_called()
        instance.step()
        ordinary.claim.assert_called_once()
        followups.process.assert_called_once()
        factory.assert_not_called()
    finally:
        instance.close()


def test_idle_worker_never_constructs_provider_client(worker: WorkerFactory) -> None:
    store = Mock()
    store.claim.return_value = None
    store.next_delay.return_value = 21600
    instance, factory, lookup, _ = worker(store)
    assert instance.step() == 21600
    factory.assert_not_called()
    assert lookup.calls == []
    instance.close()


def test_unconfirmed_claim_commit_never_queries_provider(worker: WorkerFactory) -> None:
    store = Mock()
    store.claim.side_effect = RuntimeError("Unknown transaction outcome")
    instance, factory, lookup, _ = worker(store)
    with pytest.raises(RuntimeError):
        instance.step()
    factory.assert_not_called()
    assert lookup.calls == []
    store.finish.assert_not_called()
    instance.close()


def test_finish_failure_does_not_replay_consumed_lease(worker: WorkerFactory) -> None:
    store = Mock()
    store.claim.side_effect = [lease(), None]
    store.finish.side_effect = RuntimeError("Unknown commit")
    store.next_delay.return_value = 21600
    instance, factory, lookup, close = worker(store)
    with pytest.raises(RuntimeError):
        instance.step()
    assert instance.step() == 21600
    assert len(lookup.calls) == 1
    factory.assert_called_once()
    instance.close()
    close.assert_called_once()


def test_close_before_dispatch_consumes_claim_without_get(
    worker: WorkerFactory,
) -> None:
    store = Mock()
    store.claim.return_value = lease()
    instance, factory, lookup, _ = worker(store)
    instance.close()
    assert instance.step() == 21600
    assert lookup.calls == []
    factory.assert_not_called()
    store.finish.assert_not_called()


def test_lookup_failure_retains_unknown_result(worker: WorkerFactory) -> None:
    store = Mock()
    store.claim.return_value = lease()
    store.finish.return_value = True
    store.next_delay.return_value = 300
    instance, _, lookup, close = worker(store, Lookup(ConnectionError("PRIVATE")))
    assert instance.step() == 300
    store.finish.assert_called_once_with(
        lease(), RecoveryCheck(result="transport_unavailable")
    )
    assert len(lookup.calls) == 1
    instance.close()
    close.assert_called_once()
