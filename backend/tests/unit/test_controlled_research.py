"""Current joint authority, ingress and absolute-time UoW boundaries."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any, Literal, cast
from urllib.parse import unquote
from uuid import UUID

import pytest
from starlette.types import Message, Receive, Scope, Send

from game_market_intel.api.bff_application_config import load_controlled_research
from game_market_intel.api.render_entry import RenderFreeIngress
from game_market_intel.research_reports.controlled_research import (
    CURRENT_POLICY_VERSION,
    R3_LIMIT,
    ControlledResearchAdmission,
    ControlledResearchConfiguration,
    ControlledResearchExecution,
    current_cost_policy,
)
from game_market_intel.research_reports.cost_policy import (
    LUNA_MODEL,
    ResearchCostPolicy,
    ResearchCostUnavailable,
)
from game_market_intel.research_reports.ids import create_research_object_id
from game_market_intel.research_reports.joint_configuration import JointConfiguration
from game_market_intel.research_reports.models import (
    ResearchObject,
    ResearchObjectInput,
)
from game_market_intel.services.selected_igdb_research_report import (
    SelectedIgdbResearchReportRequest,
)
from game_market_intel.storage.postgresql.research_cost import ResearchCostAdmission

if TYPE_CHECKING:
    from test_joint_game_evidence import scope as joint_scope
else:
    from tests.unit.test_joint_game_evidence import scope as joint_scope

START = datetime(2030, 1, 1, tzinfo=UTC)
END = START + timedelta(minutes=60)
OWNER, SESSION = UUID(int=9876), UUID(int=8765)
IGDB_ID = 1942  # Fictional Hades association in this offline fixture only.
SEARCH = "/api/v1/game-identities/matches/resolve"
GENERATE = "/api/v1/research-reports/available-sources"
CREATE = "/api/v1/reports/report-0123456789ab/regeneration-intents"
RUN = "/api/v1/research-reports/regeneration-intents/run"


def configuration() -> ControlledResearchConfiguration:
    source = joint_scope(at=START)
    original = ResearchObjectInput(
        title="Hades",
        canonical_source="IGDB",
        canonical_source_id=str(IGDB_ID),
        canonical_url=source.research_object.canonical_url,
        revision=1,
    )
    research_object = ResearchObject(
        **original.model_dump(),
        research_object_id=create_research_object_id(original),
    )
    scope = source.model_copy(
        update={
            "research_object": research_object,
            "bindings": tuple(
                binding.model_copy(update={"provider_id": str(IGDB_ID)})
                if binding.stream == "igdb"
                else binding
                for binding in source.bindings
            ),
        }
    )
    return ControlledResearchConfiguration(
        mode="joint_selected",
        owner=OWNER,
        starts_at=START,
        ends_at=END,
        policy_version=CURRENT_POLICY_VERSION,
        query="Hades",
        language="en",
        igdb_id=IGDB_ID,
        igdb_title="Hades",
        families=("joint_game_evidence",),
        joint=JointConfiguration(
            manifest_id=UUID(int=171),
            scope=scope,
            configured_streams=("igdb",),
        ),
    )


def selected() -> SelectedIgdbResearchReportRequest:
    return SelectedIgdbResearchReportRequest(
        igdb_id=IGDB_ID,
        selected_title="Hades",
        research_object_revision=1,
    )


def inputs() -> dict[str, str]:
    config = configuration()
    assert config.joint is not None
    return {
        "GMI_BFF_RESEARCH_MODE": "joint_selected",
        "GMI_BFF_REPORT_MODEL": LUNA_MODEL,
        "GMI_BFF_RESEARCH_JOINT": json.dumps(
            {
                "owner": str(OWNER),
                "start": "2030-01-01T00:00:00Z",
                "end": "2030-01-01T01:00:00Z",
                "policy": CURRENT_POLICY_VERSION,
                "joint": config.joint.model_dump(mode="json"),
            }
        ),
    }


def test_explicit_configuration_and_closed_defaults() -> None:
    assert load_controlled_research({}) is None  # Retained standalone BFF.
    assert load_controlled_research(inputs()) == configuration()
    closed = load_controlled_research({"GMI_BFF_RESEARCH_MODE": "closed"})
    assert closed == ControlledResearchConfiguration()
    gate = ControlledResearchAdmission(closed, lambda: START)
    with pytest.raises(ResearchCostUnavailable):
        gate.search(OWNER, "Hades", "en", (None, None, None))


@pytest.mark.parametrize(
    ("key", "bad"),
    [
        ("GMI_BFF_RESEARCH_MODE", None),
        ("GMI_BFF_RESEARCH_MODE", "open"),
        ("GMI_BFF_RESEARCH_MODE", True),
        ("GMI_BFF_RESEARCH_OWNER", str(UUID(int=0))),
        ("GMI_BFF_RESEARCH_START", "2030-01-01"),
        ("GMI_BFF_RESEARCH_END", "2030-01-01T01:00:01Z"),
        ("GMI_BFF_RESEARCH_END", "2030-01-01T00:00:00Z"),
        ("GMI_BFF_RESEARCH_END", "2030-01-01T01:00:00+01:00"),
        ("GMI_BFF_RESEARCH_POLICY", "unknown"),
        ("GMI_BFF_RESEARCH_QUERY", "Hades II"),
        ("GMI_BFF_RESEARCH_LANGUAGE", "zh"),
        ("GMI_BFF_RESEARCH_IGDB_ID", "01942"),
        ("GMI_BFF_RESEARCH_IGDB_ID", True),
        ("GMI_BFF_REPORT_MODEL", "synthetic-model"),
    ],
)
def test_invalid_configuration_never_opens(key: str, bad: object) -> None:
    values: dict[str, Any] = inputs()
    values[key] = bad
    with pytest.raises((ValueError, ResearchCostUnavailable)):
        load_controlled_research(values)


def test_every_required_live_field_is_required() -> None:
    for key in inputs():
        values = inputs()
        del values[key]
        with pytest.raises((ValueError, ResearchCostUnavailable)):
            load_controlled_research(values)


@pytest.mark.parametrize("mode", ["closed", "joint_selected", "joint_trial"])
def test_ingress_exact_paths_methods_aliases_and_body_boundary(mode: str) -> None:
    paths = (
        SEARCH,
        GENERATE,
        CREATE,
        RUN,
        "/api/v1/research-reports/wikidata-game-profile",
        "/api/v1/research-reports/igdb-wikidata-game-profile",
        "/api/v1/research-reports/igdb-steam-store",
        "/api/v1/research-reports/steam-browser-handoffs",
    )

    async def run() -> None:
        for path in paths:
            for method, suffix, encoded in (
                ("POST", "", False),
                ("GET", "", False),
                ("POST", "/", False),
                ("POST", "/extra", False),
                ("POST", "", True),
            ):
                raw = (path + suffix).encode()
                if encoded:
                    raw = raw.replace(b"api", b"%61pi", 1)
                scope: Scope = {
                    "type": "http",
                    "scheme": "http",
                    "method": method,
                    "path": unquote(raw.decode()),
                    "raw_path": raw,
                    "headers": [(b"host", b"synthetic.onrender.com")],
                }
                entered: list[Scope] = []
                sent: list[Message] = []

                async def child(s: Scope, receive: Receive, send: Send) -> None:
                    entered.append(s)

                async def receive() -> Message:
                    raise AssertionError("Ingress must not read the body.")

                async def send(message: Message) -> None:
                    sent.append(message)

                await RenderFreeIngress(
                    child,
                    host="synthetic.onrender.com",
                    research_mode=mode,
                    research_families=()
                    if mode == "closed"
                    else ("joint_game_evidence",),
                )(scope, receive, send)
                expected = (
                    method == "POST"
                    and not suffix
                    and not encoded
                    and (
                        (mode != "closed" and path == SEARCH)
                        or (mode != "closed" and path in (GENERATE, CREATE, RUN))
                    )
                )
                assert bool(entered) is expected
                if expected:
                    assert entered == [{**scope, "scheme": "https"}]
                else:
                    assert sent[0]["status"] == 503

    asyncio.run(run())


def test_author_game_and_search_are_server_bound() -> None:
    gate = ControlledResearchAdmission(configuration(), lambda: START)
    gate.search(OWNER, "Hades", "en", (None, None, None))
    gate.search(OWNER, "Hades", "en", (None, None, None))
    for owner, query, language, filters in (
        (UUID(int=2), "Hades", "en", (None, None, None)),
        (OWNER, "Hades II", "en", (None, None, None)),
        (OWNER, "Hades", "zh", (None, None, None)),
        (OWNER, "Hades", "en", ("PC", None, None)),
    ):
        with pytest.raises(ResearchCostUnavailable):
            gate.search(owner, query, language, filters)


def test_fixed_deadline_context_policy_and_parent_cannot_be_recreated() -> None:
    now = [START]
    gate = ControlledResearchAdmission(configuration(), lambda: now[0])
    other = ControlledResearchAdmission(configuration(), lambda: now[0])
    context = gate.select(OWNER, "joint_game_evidence", selected())
    gate.check(context, OWNER, current_cost_policy())
    with pytest.raises(ResearchCostUnavailable):
        ControlledResearchExecution()
    with pytest.raises(ResearchCostUnavailable):
        other.check(context, OWNER)
    # Joint offline execution already admits the frozen synthetic policy.
    gate.check(context, OWNER, current_cost_policy(synthetic=True))
    for policy in (
        current_cost_policy().model_copy(update={"model": "unsupported-model"}),
        current_cost_policy().model_copy(update={"synthesis_output": 8192}),
    ):
        with pytest.raises(ResearchCostUnavailable):
            gate.check(context, OWNER, policy)
    gate.remember_parent(OWNER, SESSION, "report-0123456789ab", "a" * 64)
    gate.check_parent(OWNER, SESSION, "report-0123456789ab", "a" * 64)
    for owner, session, parent, scope in (
        (UUID(int=2), SESSION, "report-0123456789ab", "a" * 64),
        (OWNER, UUID(int=2), "report-0123456789ab", "a" * 64),
        (OWNER, SESSION, "report-1123456789ab", "a" * 64),
        (OWNER, SESSION, "report-0123456789ab", "b" * 64),
    ):
        with pytest.raises(ResearchCostUnavailable):
            gate.check_parent(owner, session, parent, scope)
    with pytest.raises(ResearchCostUnavailable):
        other.check_parent(OWNER, SESSION, "report-0123456789ab", "a" * 64)
    now[0] = END
    for instance in (
        gate,
        other,
        ControlledResearchAdmission(configuration(), lambda: now[0]),
    ):
        with pytest.raises(ResearchCostUnavailable):
            instance.search(OWNER, "Hades", "en", (None, None, None))
    with pytest.raises(ResearchCostUnavailable):
        gate.check(context, OWNER)


class CommandProbe:
    """Command/commit observation only; task-PG owns actual SQL/ledger behavior."""

    def __init__(self) -> None:
        self.research_cost: Any = self
        self.daily_products = self
        self.calls: list[str] = []
        self.commit_unknown = False
        self.on_policy: Callable[[], None] = lambda: None

    def __enter__(self) -> CommandProbe:
        return self

    def __exit__(self, *args: Any) -> Literal[False]:
        return False

    def lock_execution(self, *, required: bool = True) -> None:
        # This legacy command probe has no product journal. Native SC20/SC21
        # fixtures own lock behavior; never admit a product-aware call here.
        assert required is False

    def authorize_source(self) -> None:
        # Only the synthetic command seam; task PG verifies session authorization.
        assert self.research_cost is self

    def policy(self) -> ResearchCostPolicy:
        self.on_policy()
        policy = current_cost_policy()
        return policy

    def command(self, operation: UUID, action: str, **kwargs: Any) -> dict[str, Any]:
        self.calls.append(action)
        if action == "reserve":
            return {
                "outcome": "reserved",
                "policy": current_cost_policy().model_dump(mode="json"),
            }
        return {
            "outcome": {
                "dispatch": "authorized",
                "settle": "settled",
                "close": "closed",
            }[action]
        }

    def commit(self) -> None:
        self.calls.append("commit")
        if self.commit_unknown:
            raise OSError("Synthetic COMMIT uncertainty")


def test_reserve_dispatch_expiry_and_settlement_have_distinct_time_boundaries() -> None:
    now = [START]
    gate = ControlledResearchAdmission(configuration(), lambda: now[0])
    probe = CommandProbe()
    base = ResearchCostAdmission(cast(Any, lambda owner: probe), controlled=gate)
    context = gate.select(OWNER, "joint_game_evidence", selected())
    admission = base.for_execution(context)
    with pytest.raises(ResearchCostUnavailable):
        base.reserve(OWNER, LUNA_MODEL)
    assert probe.calls == []
    probe.on_policy = lambda: now.__setitem__(0, END)
    with pytest.raises(ResearchCostUnavailable):
        admission.reserve(OWNER, LUNA_MODEL)
    assert probe.calls == []
    probe.on_policy = lambda: None
    now[0] = START
    operation = admission.reserve(OWNER, LUNA_MODEL)
    admission.dispatch(operation, "extraction")
    now[0] = END
    before = list(probe.calls)
    with pytest.raises(ResearchCostUnavailable):
        admission.dispatch(operation, "synthesis")
    # The window closed before any command or COMMIT attempt: cost is definite.
    assert probe.calls == before
    admission.settle(operation, "extraction", 43_700)
    admission.close(operation)
    assert probe.calls[-4:] == ["settle", "commit", "close", "commit"]
    assert operation.policy.reserve("extraction") == 265_572_000
    assert operation.policy.reserve("synthesis") == 267_108_000
    assert R3_LIMIT == 5_000_000_000


def test_unknown_commit_never_returns_or_replays_a_permit() -> None:
    gate = ControlledResearchAdmission(configuration(), lambda: START)
    probe = CommandProbe()
    admission = ResearchCostAdmission(
        cast(Any, lambda owner: probe), controlled=gate
    ).for_execution(gate.select(OWNER, "joint_game_evidence", selected()))
    probe.commit_unknown = True
    with pytest.raises(ResearchCostUnavailable):
        admission.reserve(OWNER, LUNA_MODEL)
    assert probe.calls == ["reserve", "commit"]
