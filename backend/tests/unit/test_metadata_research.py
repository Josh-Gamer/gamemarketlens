"""Finite metadata profiles, exact ingress and server-owned execution boundaries."""

from __future__ import annotations

import asyncio
import json
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING, Any, cast
from uuid import UUID

import pytest
from starlette.types import Message, Receive, Scope, Send

from game_market_intel.api.bff_application_config import (
    BFF_CONFIGURATION_KEYS,
    load_controlled_research,
)
from game_market_intel.api.bff_direct_research_http import validate_json_body
from game_market_intel.api.render_entry import RenderFreeIngress
from game_market_intel.research_reports.controlled_research import (
    CURRENT_POLICY_VERSION,
    ControlledResearchAdmission,
    ControlledResearchConfiguration,
    current_cost_policy,
)
from game_market_intel.research_reports.cost_policy import (
    LUNA_MODEL,
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.storage.postgresql.research_cost import ResearchCostAdmission

if TYPE_CHECKING:
    from test_bff_direct_research_runtime import selected_request
    from test_controlled_research import END, OWNER, SESSION, START, CommandProbe
else:
    from tests.unit.test_bff_direct_research_runtime import selected_request
    from tests.unit.test_controlled_research import (
        END,
        OWNER,
        SESSION,
        START,
        CommandProbe,
    )

KEY = "GMI_BFF_RESEARCH_METADATA"
FAMILIES = ("igdb", "wikidata", "combined")


def metadata_inputs(
    families: tuple[str, ...] = FAMILIES, *, search: bool = False
) -> dict[str, str]:
    data: dict[str, Any] = {
        "owner": str(OWNER),
        "start": "2030-01-01T00:00:00Z",
        "end": "2030-01-01T01:00:00Z",
        "policy": CURRENT_POLICY_VERSION,
        "query": "Synthetic Quest",
        "language": "en",
    }
    if not search:
        data["families"] = list(families)
        if set(families) & {"igdb", "combined"}:
            data["igdb"] = {"id": "1942", "title": "Synthetic Quest"}
        if set(families) & {"wikidata", "combined"}:
            data["wikidata"] = {"qid": "Q42", "title": "Synthetic Quest"}
    return {
        "GMI_BFF_RESEARCH_MODE": "metadata_search" if search else "metadata_selected",
        "GMI_BFF_REPORT_MODEL": LUNA_MODEL,
        KEY: json.dumps(data),
    }


def configuration() -> ControlledResearchConfiguration:
    config = load_controlled_research(metadata_inputs())
    assert config is not None
    return config


@pytest.mark.parametrize(
    "families", [("igdb",), ("wikidata",), ("combined",), FAMILIES]
)
def test_exact_members_and_independent_profiles(families: tuple[str, ...]) -> None:
    config = load_controlled_research(metadata_inputs(families))
    assert config is not None and config.families == families
    assert (config.igdb_id is not None) == bool(set(families) & {"igdb", "combined"})
    assert (config.wikidata_qid is not None) == bool(
        set(families) & {"wikidata", "combined"}
    )
    assert KEY in BFF_CONFIGURATION_KEYS
    for family in FAMILIES:
        gate = ControlledResearchAdmission(config, lambda: START)
        request = validate_json_body(
            json.dumps(selected_request(cast(Any, family))).encode(), cast(Any, family)
        )
        if family in families:
            execution = gate.select(OWNER, family, request)
            gate.check_selection(execution, family, request)
            gate.check(execution, OWNER, current_cost_policy(synthetic=True))
            assert execution.language == "en" and execution.revision == 1
        else:
            with pytest.raises(ResearchCostUnavailable):
                gate.select(OWNER, family, request)


@pytest.mark.parametrize(
    "field,bad",
    [
        ("owner", "*"),
        ("owner", ""),
        ("owner", str(UUID(int=0))),
        ("query", ""),
        ("query", "x" * 121),
        ("query", "unsafe\ntext"),
        ("language", "zh"),
        ("end", "2030-01-01T01:00:01Z"),
        ("start", "2030-01-01T01:00:00Z"),
        ("policy", "other"),
        ("families", []),
        ("families", ["igdb", "igdb"]),
        ("families", ["steam"]),
        ("families", True),
        ("igdb", {"id": True, "title": "Synthetic Quest"}),
        ("igdb", {"id": 1942, "title": "Synthetic Quest"}),
        ("igdb", {"id": "01942", "title": "Synthetic Quest"}),
        ("igdb", {"id": "0", "title": "Synthetic Quest"}),
        ("igdb", {"id": "1" * 17, "title": "Synthetic Quest"}),
        ("igdb", {"id": "1942", "title": "x" * 181}),
        ("wikidata", {"qid": "Q0", "title": "Synthetic Quest"}),
        ("wikidata", {"qid": "q42", "title": "Synthetic Quest"}),
        ("unknown", "forbidden"),
    ],
)
def test_invalid_metadata_is_closed(field: str, bad: Any) -> None:
    inputs = metadata_inputs()
    data = json.loads(inputs[KEY])
    data[field] = bad
    inputs[KEY] = json.dumps(data)
    with pytest.raises(ValueError):
        load_controlled_research(inputs)


def test_json_limits_duplicates_missing_mixed_and_default_closed() -> None:
    inputs = metadata_inputs()
    for raw in (
        inputs[KEY][:-1] + ',"language":"en"}',
        '{"x":' + "[" * 5 + '"x"' + "]" * 5 + "}",
        json.dumps({"x": ["x"] * 129}),
        " " * 4097,
        json.dumps({"x": "界" * 1500}),
        '{"x":NaN}',
    ):
        with pytest.raises(ValueError):
            load_controlled_research({**inputs, KEY: raw})
    for field in json.loads(inputs[KEY]):
        data = json.loads(inputs[KEY])
        del data[field]
        with pytest.raises(ValueError):
            load_controlled_research({**inputs, KEY: json.dumps(data)})
    for field in ("OWNER", "START", "END", "POLICY", "QUERY", "LANGUAGE", "IGDB_ID"):
        with pytest.raises(ValueError):
            load_controlled_research({**inputs, "GMI_BFF_RESEARCH_" + field: "legacy"})
    for mode in ("search_only", "igdb_only"):
        with pytest.raises(ValueError):
            load_controlled_research({**inputs, "GMI_BFF_RESEARCH_MODE": mode})
    assert (
        load_controlled_research({**inputs, "GMI_BFF_RESEARCH_MODE": "closed"})
        == ControlledResearchConfiguration()
    )
    with pytest.raises(ValueError):
        load_controlled_research({KEY: inputs[KEY]})


def test_search_window_owner_filters_and_no_paid_admission() -> None:
    config = load_controlled_research(metadata_inputs(search=True))
    assert config is not None
    now = [START]
    gate = ControlledResearchAdmission(config, lambda: now[0])
    gate.search(OWNER, "Synthetic Quest", "en", (None, None, None))
    with pytest.raises(ResearchCostUnavailable):
        gate.igdb(OWNER, 1942, "Synthetic Quest", 1)
    for owner, query, language, filters in (
        (UUID(int=2), config.query, "en", (None, None, None)),
        (OWNER, "Hades", "en", (None, None, None)),
        (OWNER, config.query, "zh", (None, None, None)),
        (OWNER, config.query, "en", ("PC", None, None)),
    ):
        with pytest.raises(ResearchCostUnavailable):
            gate.search(owner, cast(str, query), language, filters)
    for when in (START - timedelta(microseconds=1), END):
        now[0] = when
        with pytest.raises(ResearchCostUnavailable):
            gate.search(OWNER, "Synthetic Quest", "en", (None, None, None))


def test_execution_selection_policy_and_operation_cannot_cross_scope() -> None:
    config = configuration()
    gate = ControlledResearchAdmission(config, lambda: START)
    first = gate.igdb(OWNER, 1942, "Synthetic Quest", 1)
    request = validate_json_body(
        json.dumps(selected_request("wikidata")).encode(), "wikidata"
    )
    second = gate.select(OWNER, "wikidata", request)
    for instance, owner, policy in (
        (
            ControlledResearchAdmission(config, lambda: START),
            OWNER,
            current_cost_policy(),
        ),
        (gate, UUID(int=2), current_cost_policy()),
        (gate, OWNER, current_cost_policy().model_copy(update={"version": "other"})),
        (
            gate,
            OWNER,
            current_cost_policy().model_copy(update={"synthesis_output": 8192}),
        ),
    ):
        with pytest.raises(ResearchCostUnavailable):
            instance.check(first, owner, policy)
    with pytest.raises(ResearchCostUnavailable):
        gate.check_selection(first, "wikidata", request)
    for changes in (
        {"wikidata_qid": "Q43"},
        {"selection_revision": 2},
        {"requested_language": "zh"},
    ):
        with pytest.raises(ResearchCostUnavailable):
            gate.check_selection(second, "wikidata", request.model_copy(update=changes))
    probe = CommandProbe()
    base = ResearchCostAdmission(cast(Any, lambda owner: probe), controlled=gate)
    a, b = base.for_execution(first), base.for_execution(second)
    operation = a.reserve(OWNER, LUNA_MODEL)
    before = list(probe.calls)
    with pytest.raises(ResearchCostUnavailable):
        b.dispatch(operation, "extraction")
    with pytest.raises(ResearchCostUncertain):
        b.close(operation)
    assert probe.calls == before
    a.close(operation)
    gate.config = replace(config)
    with pytest.raises(ResearchCostUnavailable):
        gate.check(first, OWNER)


def test_five_parent_receipts_capacity_session_restart_and_expiry() -> None:
    now = [START]
    gate = ControlledResearchAdmission(configuration(), lambda: now[0])
    for n in range(6):
        gate.remember_parent(OWNER, SESSION, f"report-{n:012x}", str(n) * 64)
    for n in range(5):
        gate.check_parent(OWNER, SESSION, f"report-{n:012x}", str(n) * 64)
    for owner, session, report, scope in (
        (OWNER, SESSION, "report-000000000005", "5" * 64),
        (UUID(int=2), SESSION, "report-000000000000", "0" * 64),
        (OWNER, UUID(int=2), "report-000000000000", "0" * 64),
        (OWNER, SESSION, "report-000000000000", "1" * 64),
    ):
        with pytest.raises(ResearchCostUnavailable):
            gate.check_parent(owner, session, report, scope)
    restarted = ControlledResearchAdmission(gate.config, lambda: now[0])
    with pytest.raises(ResearchCostUnavailable):
        restarted.check_parent(OWNER, SESSION, "report-000000000000", "0" * 64)
    now[0] = END
    gate.remember_parent(OWNER, SESSION, "report-000000000006", "6" * 64)
    with pytest.raises(ResearchCostUnavailable):
        gate.check_parent(OWNER, SESSION, "report-000000000000", "0" * 64)


@pytest.mark.parametrize(
    "mode,families",
    [
        ("metadata_search", ()),
        ("metadata_selected", ("wikidata",)),
        ("metadata_selected", FAMILIES),
    ],
)
def test_metadata_ingress_exact_routes_before_body(
    mode: str, families: tuple[str, ...]
) -> None:
    async def run() -> None:
        routes = {
            "/api/v1/game-identities/matches/resolve": True,
            "/api/v1/research-reports/igdb-game-profile": "igdb" in families,
            "/api/v1/research-reports/wikidata-game-profile": "wikidata" in families,
            "/api/v1/research-reports/igdb-wikidata-game-profile": "combined"
            in families,
            "/api/v1/reports/report-0123456789ab/regeneration-intents": bool(families),
            "/api/v1/research-reports/regeneration-intents/run": bool(families),
            "/api/v1/research-reports/igdb-steam-store-profile": False,
            "/api/v1/research-reports/igdb-steam-store-player-feedback": False,
            "/api/v1/research-reports/igdb-steam-store-profile/user-page": False,
            (
                "/api/v1/research-reports/igdb-steam-store-player-feedback/user-page"
            ): False,
            "/api/v1/research-reports/unknown": False,
        }
        for path, allowed in routes.items():
            for change in (
                {},
                {"method": "GET"},
                {"query_string": b"x=1"},
                {"root_path": "/other"},
                {"raw_path": path.replace("api", "%61pi").encode()},
            ):
                entered: list[Scope] = []
                sent: list[Message] = []

                async def child(scope: Scope, receive: Receive, send: Send) -> None:
                    entered.append(scope)

                async def receive() -> Message:
                    raise AssertionError("Ingress must reject without body consumption")

                async def send(message: Message) -> None:
                    sent.append(message)

                scope: Scope = {
                    "type": "http",
                    "scheme": "http",
                    "method": "POST",
                    "path": path,
                    "raw_path": path.encode(),
                    "headers": [(b"host", b"synthetic.onrender.com")],
                    **change,
                }
                ingress = RenderFreeIngress(
                    child,
                    host="synthetic.onrender.com",
                    research_mode=mode,
                    research_families=families,
                )
                await ingress(scope, receive, send)
                assert bool(entered) == (allowed and not change)
                if not entered:
                    assert sent[0]["status"] == 503

    asyncio.run(run())
