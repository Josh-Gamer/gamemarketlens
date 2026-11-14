"""Exercise the raw SDK transport branch without constructing an SDK client."""

from __future__ import annotations

from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, cast

import pytest

from game_market_intel.research_reports import cost_provider
from game_market_intel.research_reports.cost_policy import ResearchCostUncertain
from game_market_intel.research_reports.cost_provider import CostBoundOpenAIClient

if TYPE_CHECKING:
    from test_research_cost_luna import invoke_luna, luna_model
    from test_research_cost_provider import OWNER
else:
    from tests.unit.test_research_cost_luna import invoke_luna, luna_model
    from tests.unit.test_research_cost_provider import OWNER


@pytest.mark.parametrize("bad_counter", [False, True])
def test_raw_background_transport_headers_and_uncoerced_usage(
    monkeypatch: pytest.MonkeyPatch, bad_counter: bool
) -> None:
    model = luna_model()
    posts: list[dict[str, Any]] = []
    gets: list[tuple[str, dict[str, Any]]] = []
    finished: dict[str, Any] = {}

    def wire(raw: dict[str, Any]) -> SimpleNamespace:
        return SimpleNamespace(
            http_response=SimpleNamespace(
                headers={"x-request-id": "req_synthetic"},
                status_code=200,
                json=lambda: raw,
            )
        )

    def create(**request: Any) -> SimpleNamespace:
        posts.append(dict(request))
        request.pop("extra_headers")
        finished.update(model.create(**request))
        if bad_counter:
            finished["usage"]["input_tokens"] = "100"
        return wire({**finished, "status": "queued", "usage": None, "output": []})

    def retrieve(response_id: str, **options: Any) -> SimpleNamespace:
        gets.append((response_id, options))
        return wire(finished)

    class RawClient:
        max_retries = 0
        base_url = "https://api.openai.com/v1/"
        _client = SimpleNamespace(follow_redirects=False)
        responses = SimpleNamespace(
            create=create,
            with_raw_response=SimpleNamespace(create=create, retrieve=retrieve),
        )

    monkeypatch.setattr(cost_provider, "SyncAPIClient", RawClient)
    monkeypatch.setattr(
        "game_market_intel.research_reports.cost_provider.time.sleep", lambda _: None
    )
    operation = model.costs.reserve(OWNER, model.costs.policy.model)
    client = CostBoundOpenAIClient(cast(Any, RawClient()), model.costs, operation)
    if bad_counter:
        with pytest.raises(ResearchCostUncertain):
            invoke_luna(client)
    else:
        assert invoke_luna(client) is not None
    model.costs.close(operation)
    assert len(posts) == len(gets) == 1
    assert posts[0]["background"] is True
    correlation = f"gml.{operation.operation_id}.extraction"
    assert posts[0]["extra_headers"] == {"X-Client-Request-Id": correlation}
    assert gets[0][0] == "resp_synthetic"
    assert gets[0][1]["extra_headers"] == {
        "X-Client-Request-Id": correlation + ".get.1"
    }
    assert 0 < gets[0][1]["timeout"] <= 30
    assert model.costs.spent == (0 if bad_counter else 19850)
    assert model.costs.held == (
        operation.policy.reserve("extraction") if bad_counter else 0
    )
