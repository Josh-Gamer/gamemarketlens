"""Synthetic R5 envelopes through the SDK resource, without a client or network."""

from __future__ import annotations

import asyncio
import json
import time
from collections.abc import Callable
from datetime import timedelta
from hmac import compare_digest
from typing import TYPE_CHECKING, Any
from unittest.mock import Mock, patch
from uuid import UUID, uuid4, uuid5

import httpx
import pytest

from game_market_intel.research_reports import blind_wire
from game_market_intel.research_reports.controlled_research import (
    calibrated_cost_policy,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair import (
    experiment_panel_choice as r6,
)
from game_market_intel.research_reports.quality_pair import (
    experiment_panel_citation as r5,
)
from game_market_intel.research_reports.quality_pair import (
    experiment_panel_ordered as r4,
)
from game_market_intel.research_reports.quality_pair.content import Row
from game_market_intel.research_reports.quality_pair.core import encoded
from game_market_intel.research_reports.quality_pair.editions import LOCALE
from game_market_intel.research_reports.quality_pair.experiment_batch import output_caps
from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    CHOICE,
)
from game_market_intel.research_reports.quality_pair.experiment_scoring import Stage
from game_market_intel.research_reports.report_language import ReportLanguage
from game_market_intel.services import experiment_panel_preflight as preflight
from game_market_intel.services import experiment_review
from game_market_intel.services.experiment_panel_wire import BlindResponses
from tools.verification import citation_panel_fixture as probe

if TYPE_CHECKING:
    import test_experiment_panel_citation_equivalence as samples
    from test_experiment_panel_wire import _local_responses
else:
    from tests.unit import test_experiment_panel_citation_equivalence as samples
    from tests.unit.test_experiment_panel_wire import _local_responses


game = samples.game
_COST = calibrated_cost_policy(synthetic=True).model_copy(
    update={"synthesis_output": output_caps()[-1]}
)


def _bind(payload: Row) -> Row:
    return {
        **payload,
        "metadata": {
            "gml_operation_id": str(uuid4()),
            "gml_stage": "synthesis",
            "gml_request_sha256": digest(payload),
        },
    }


def _sdk_body(envelope: Row) -> bytes:
    # Capture the SDK's final HTTP request, including its own defaults.
    captured: list[bytes] = []

    async def receive(request: httpx.Request) -> httpx.Response:
        assert request.method == "POST" and request.url.path == "/v1/responses"
        captured.append(request.content)
        return httpx.Response(200, content=b"{}")

    async def capture() -> None:
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(receive), trust_env=False
        ) as http:
            api = _local_responses(http).responses.with_streaming_response
            async with api.create(**envelope):
                pass

    asyncio.run(capture())
    (body,) = captured
    return body


def _compare(envelope: Row, actual: bytes) -> None:
    expected = blind_wire.request_body(envelope)
    assert compare_digest(actual, expected)
    assert digest(json.loads(actual)) == digest(envelope)
    blind_wire.require_body(expected, actual)
    _COST.check_blind_request(envelope)


@pytest.mark.parametrize("language", tuple(LOCALE))
@pytest.mark.parametrize("stage", ("first_visible", "raw"))
def test_complete_ballots_and_rulings(
    game: samples._Game, language: ReportLanguage, stage: Stage
) -> None:
    assert len(game.plan.inventory) in (28, 31)
    for reader in range(3):
        packet = samples._packet(game, language, stage, reader, empty=False)
        envelope = _bind(r5.payload(packet.body))
        assert envelope["text"]["format"]["name"] == "CitationResponse"
        _compare(envelope, _sdk_body(envelope))
        if len(game.plan.inventory) == 31 and stage == "raw":
            # Slots 19–27 cover the first game's raw round. Only 19/22/25
            # had individual measurements. Repeat each language's scale
            # for both reviewers and the possible ruling.
            delta = 0 if language == "en" else 3
            legacy, size = 273_620 + delta, 233_066 + delta
            scaled = _scaled(r5.payload(packet.body), size, legacy=legacy)
            actual = _sdk_body(scaled)
            assert _legacy_size(scaled) == legacy and len(actual) == size
            _compare(scaled, actual)


def _legacy_size(envelope: Row) -> int:
    return len(json.dumps(envelope, ensure_ascii=True, allow_nan=False).encode())


def _scaled(payload: Row, size: int, *, legacy: int | None = None) -> Row:
    """Vary only synthetic paragraph text, keeping nested JSON and schema."""
    data = json.loads(payload["input"])
    paragraph = data["left"][0]["sections"][0]["paragraphs"][0]
    paragraph["text"] += ' 简体 繁體 "quoted" \\ \n\t🧪'
    base = _bind({**payload, "input": encoded(data)})
    before = len(_sdk_body(base))
    extra = ""
    if legacy is not None:
        # ASCII escaping adds three bytes per 中 and four per é.
        gap = (legacy - size) - (_legacy_size(base) - before)
        accents = gap % 3
        assert gap >= 4 * accents
        extra = "é" * accents + "中" * ((gap - 4 * accents) // 3)
    padding = size - before - len(extra.encode())
    assert padding >= 0
    paragraph["text"] += extra + "x" * padding
    return _bind({**payload, "input": encoded(data)})


@pytest.mark.parametrize("size", (262_143, 262_144, 262_145, 524_287, 524_288, 524_289))
@pytest.mark.parametrize("payload", (r5.payload, r6.payload))
def test_complete_utf8_size_boundaries(
    game: samples._Game, size: int, payload: Callable[[str], Row]
) -> None:
    packet = samples._packet(game, "zh-CN", "first_visible", 1, empty=False)
    envelope = _scaled(payload(packet.body), size)
    actual = _sdk_body(envelope)
    assert len(actual) == size
    assert "简体 繁體" in actual.decode("utf-8") and "🧪".encode() in actual
    if size <= 524_288:
        _compare(envelope, actual)
        return
    with pytest.raises(blind_wire.BlindWireError) as failed:
        blind_wire.request_body(envelope)
    error = failed.value
    assert (error.code, error.size, error.limit) == ("request_size", size, 524_288)
    with pytest.raises(ResearchCostUnavailable) as denied:
        _COST.check_blind_request(envelope)
    cause = denied.value.__cause__
    assert isinstance(cause, blind_wire.BlindWireError)
    assert (cause.code, cause.size, cause.limit) == ("request_size", size, 524_288)
    with pytest.raises(blind_wire.BlindWireError, match="request_size"):
        blind_wire.require_body(actual, actual)


@pytest.mark.parametrize(
    ("fault", "code"),
    [
        ("intact", None),
        ("same_size", "sdk_body"),
        ("added_field", "sdk_body"),
        ("extra_byte", "request_size"),
    ],
)
@pytest.mark.parametrize("payload", (r5.payload, r6.payload))
def test_blind_post_checks_sdk_bytes_before_transport(
    game: samples._Game,
    monkeypatch: pytest.MonkeyPatch,
    fault: str,
    code: str | None,
    payload: Callable[[str], Row],
) -> None:
    packet = samples._packet(game, "zh-TW", "raw", 2, empty=False)
    size = 262_145 if fault == "added_field" else 524_288
    envelope = _scaled(payload(packet.body), size)
    operation = UUID(envelope["metadata"]["gml_operation_id"])
    expected = blind_wire.request_body(envelope)
    _COST.check_blind_request(envelope)
    sent: list[bytes] = []

    async def receive(request: httpx.Request) -> httpx.Response:
        assert request.headers["X-Client-Request-Id"] == f"gml-study-{operation}"
        assert request.headers["Accept-Encoding"] == "identity"
        sent.append(request.content)
        return httpx.Response(200, content=b"{}")

    http = httpx.AsyncClient(transport=httpx.MockTransport(receive), trust_env=False)
    build = http.build_request

    def final_request(**kwargs: Any) -> httpx.Request:
        # Inject drift after SDK serialization but before the application hook.
        raw: bytes = kwargs["content"]
        assert compare_digest(raw, expected)
        if fault == "same_size":
            kwargs["content"] = raw.replace(b'"synthesis"', b'"Synthesis"', 1)
            assert raw != kwargs["content"] and len(kwargs["content"]) == size
        elif fault == "added_field":
            kwargs["content"] = raw[:-1] + b',"sdk_extra":true}'
        elif fault == "extra_byte":
            kwargs["content"] = raw + b" "
        return build(**kwargs)

    monkeypatch.setattr(http, "build_request", final_request)
    sdk = _local_responses(http)
    guard = Mock()
    with asyncio.Runner() as runner:
        try:
            wire = BlindResponses(sdk, http, runner)
            wire.arm(guard, until=time.monotonic() + 180)
            if code is None:
                assert wire.create(operation, envelope, 120) == {}
                assert len(sent) == 1 and compare_digest(sent[0], expected)
            else:
                with pytest.raises(blind_wire.BlindWireError) as caught:
                    wire.create(operation, envelope, 120)
                assert caught.value.code == code
                assert not sent
            guard.assert_called_once_with()
            with pytest.raises(PermissionError):
                wire.create(operation, envelope, 120)
            sdk.request.assert_awaited_once()
        finally:
            runner.run(http.aclose())


def test_choice_preflight_checks_every_new_request_in_both_orders() -> None:
    source = probe._original(uuid4(), uuid4())
    panel = probe._projection(
        source, uuid4(), source.batch.closes + timedelta(hours=1), CHOICE
    ).build()
    assert panel.inherited is None
    policy = calibrated_cost_policy(synthetic=True)
    ticket = uuid4()
    build = experiment_review._blueprint
    with (
        patch.object(preflight, "_blueprint", wraps=build) as run,
        patch.object(preflight, "_schema", wraps=preflight._schema) as schemas,
    ):
        report = preflight.measure(panel, ticket, policy)
    assert run.call_count == schemas.call_count == 66
    assert all(entry.kwargs == {"choice": True} for entry in schemas.call_args_list)
    observed: set[tuple[UUID, str]] = set()
    sizes = []
    for args in run.call_args_list:
        call = build(*args.args)
        observed.add((call.binding.operation_id, call.ask.packet.assignment.candidate))
        envelope = call.envelope()
        assert envelope["text"]["format"]["name"] == "ChoiceResponse"
        body = _sdk_body(envelope)
        _compare(envelope, body)
        sizes.append(len(body))
    assert observed == {
        (uuid5(ticket, f"blind-v1/{pos}"), arm)
        for pos in range(4, 37)
        for arm in ("left", "right")
    }
    assert report.candidates == 33 and max(sizes) == report.largest <= 524_288


def test_closed_choices_require_the_new_protocol(game: samples._Game) -> None:
    packet = samples._packet(game, "zh-CN", "raw", 0, empty=True)
    root = r6.payload(packet.body)["text"]["format"]["schema"]
    preflight._schema(root, choice=True)
    with pytest.raises(preflight.PanelSchemaError):
        preflight._schema(root)
    with pytest.raises(preflight.PanelSchemaError):
        preflight._schema({**root, "anyOf": [root]}, choice=True)
    definitions = root["$defs"]
    variants = next(d["anyOf"] for d in definitions.values() if "anyOf" in d)
    first, second = variants[:2]
    for invalid in (
        first,
        {**second, "additionalProperties": True},
        {**second, "required": []},
        {**second, "required": second["required"][::-1]},
        {"$ref": "#/$defs/M1"},
    ):
        variants[1] = invalid
        with pytest.raises(preflight.PanelSchemaError):
            preflight._schema(root, choice=True)
    variants[1] = second
    # A supported menu can be unreferenced when another language lacks
    # matching paragraphs and no complete, stable branch can be formed.
    definitions["extra"] = {"type": "string", "pattern": "^X$", "minLength": 1}
    preflight._schema(root, choice=True)
    definitions["extra"] = {"anyOf": variants}
    with pytest.raises(preflight.PanelSchemaError):
        preflight._schema(root, choice=True)


def test_choice_reference_depth_and_capacity() -> None:
    definitions: Row = {f"M{i}": {"$ref": f"#/$defs/M{i + 1}"} for i in range(1, 8)}
    root: Row = {
        "type": "object",
        "properties": {"entry": {"$ref": "#/$defs/M1"}},
        "required": ["entry"],
        "additionalProperties": False,
        "$defs": definitions,
    }
    # Root, eight references, then a leaf exactly at depth ten.
    definitions["M8"] = {"type": "string"}
    preflight._schema(root, choice=True)
    for bad in (
        {"$ref": "#/$defs/M1"},
        {"$ref": "#/$defs/missing"},
        {"$ref": "foreign"},
        {"type": "string", "enum": [str(i) for i in range(1_001)]},
        {"type": "string", "enum": ["x" * 120_000]},
    ):
        definitions["M8"] = bad
        with pytest.raises(preflight.PanelSchemaError):
            preflight._schema(root, choice=True)
    definitions["M8"] = {"$ref": "#/$defs/M9"}
    definitions["M9"] = {"type": "string"}
    with pytest.raises(preflight.PanelSchemaError):
        preflight._schema(root, choice=True)
    root["properties"] = {f"f{i}": {"type": "string"} for i in range(5_001)}
    root["required"] = list(root["properties"])
    root["$defs"] = {}
    with pytest.raises(preflight.PanelSchemaError):
        preflight._schema(root, choice=True)


def test_unchanged_other_limits(game: samples._Game) -> None:
    packet = samples._packet(game, "zh-TW", "raw", 2, empty=False)
    envelope = _scaled(r5.payload(packet.body), 262_144)
    tighter = _COST.model_copy(update={"request_bytes": 262_143})
    with pytest.raises(ResearchCostUnavailable):
        tighter.check_blind_request(envelope)
    intermediate = _COST.model_copy(update={"request_bytes": 300_000})
    intermediate.check_blind_request(_scaled(r5.payload(packet.body), 300_000))
    with pytest.raises(ResearchCostUnavailable):
        intermediate.check_blind_request(_scaled(r5.payload(packet.body), 300_001))
    with pytest.raises(ResearchCostUnavailable):
        _COST.check_blind_request(_scaled(r4.payload(packet.body), 262_145))
    ordinary = {**envelope, "background": True, "store": True}
    del ordinary["metadata"]
    with pytest.raises(ResearchCostUnavailable):
        _COST.check_request("synthesis", _bind(ordinary))


def test_sdk_drift_and_stale_binding(
    game: samples._Game, monkeypatch: pytest.MonkeyPatch
) -> None:
    packet = samples._packet(game, "en", "raw", 0, empty=True)
    envelope = _bind(r5.payload(packet.body))
    actual = _sdk_body(envelope)
    _compare(envelope, actual)
    for changed in (actual[:-1], actual[:-1] + b"]", actual + b" "):
        with pytest.raises(blind_wire.BlindWireError, match="sdk_body"):
            blind_wire.require_body(actual, changed)
    with pytest.raises(ResearchCostUnavailable):
        _COST.check_blind_request({**envelope, "input": envelope["input"] + " "})
    monkeypatch.setattr(blind_wire, "SDK_VERSION", "unverified")
    with pytest.raises(blind_wire.BlindWireError, match="sdk_version"):
        blind_wire.request_body(envelope)
