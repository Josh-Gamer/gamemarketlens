"""Verified critic discovery and private source-failure diagnostics."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, cast

import httpx
import pytest
from pydantic import SecretStr

from game_market_intel.api import bff_trial_runtime as runtime_module
from game_market_intel.api.bff_research_observation import BffResearchObservation
from game_market_intel.api.bff_trial_bindings import discover_bindings
from game_market_intel.api.bff_trial_runtime import BffTrialResearch
from game_market_intel.research_reports.joint_contract import (
    BindingExclusion,
    JointBinding,
    JointMissing,
    JointScope,
    Stream,
)
from game_market_intel.research_reports.trial_policy import (
    ResearchTrialConfiguration,
    TrialSelection,
)
from game_market_intel.services.joint_game_evidence import JointCollectorResources
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.sources.failure_diagnostics import (
    source_failure_location,
    source_failure_trace,
)
from game_market_intel.sources.igdb_game_profile import (
    IgdbGameProfileProjectionError,
    project_igdb_game_profile,
)
from game_market_intel.storage.postgresql.research_trial import (
    ResearchTrialAdmission,
    TrialPermissions,
)
from game_market_intel.storage.postgresql.research_trial_configuration import (
    TrialSourceUse,
)
from tools.verification.itad_fixtures import KEY as ITAD_KEY
from tools.verification.joint_fixtures import JointFixtures
from tools.verification.opencritic_fixtures import KEY as CRITIC_KEY

if TYPE_CHECKING:
    import test_private_research_identity as identity
    import test_research_trial_policy as policy
    import test_wikidata_critic_binding as critic
    from test_research_trial_transport import Admission
else:
    from tests.unit import test_private_research_identity as identity
    from tests.unit import test_research_trial_policy as policy
    from tests.unit import test_wikidata_critic_binding as critic
    from tests.unit.test_research_trial_transport import Admission


class DiscoveryFixtures(JointFixtures):
    def transport(self, stream: Stream) -> httpx.MockTransport:
        base = super().transport(stream)

        async def reply(request: httpx.Request) -> httpx.Response:
            if stream == "opencritic" and request.url.path == "/game/search":
                self.requests.append((stream, request.method, request.url.path))
                return httpx.Response(
                    200, json=[{"id": 42, "name": "Clockwork Orchard"}]
                )
            return await base.handle_async_request(request)

        return httpx.MockTransport(reply)


@pytest.mark.parametrize(
    "verified,base", [(False, False), (True, False), (False, True)]
)
def test_exact_chain_prevents_second_search_but_keeps_price_discovery(
    verified: bool,
    base: bool,
) -> None:
    fixture, admission = DiscoveryFixtures(), Admission()
    fixture.critic.detail["type"] = None
    current = identity.scope((("Steam", "123456"),))
    if base:
        current = current.model_copy(
            update={
                "bindings": tuple(
                    row.model_copy(update={"game_type": "base_game"})
                    if row.stream == "igdb"
                    else row
                    for row in current.bindings
                )
            }
        )
    resources = JointCollectorResources(
        ("opencritic", "itad"),
        critic_key=lambda: SecretStr(CRITIC_KEY),
        itad_key=lambda: SecretStr(ITAD_KEY),
        synthetic=True,
        transport_factory=fixture.transport,
    )
    permissions = TrialPermissions(
        outcome="available",
        retention_until=None,
        providers=("opencritic", "itad"),
        use_versions=tuple(
            TrialSourceUse(
                stream=cast(Stream, stream),
                version="synthetic-v1",
                storage=True,
                display=True,
                export=True,
                model_text=True,
                model_metrics=True,
            )
            for stream in ("opencritic", "itad")
        ),
    )
    bindings, count, exclusions, _ = asyncio.run(
        discover_bindings(
            cast(ResearchTrialAdmission, admission),
            policy.OWNER,
            current,
            permissions,
            resources,
            auxiliary_conflicts=True,
            verified_bindings=critic.bind(steam=True) if verified else (),
        )
    )
    assert [b.stream for b in bindings] == (
        ["opencritic", "itad"] if base else ["itad"]
    )
    if base:
        assert bindings[0].evidence_references == ("steam:123456/opencritic:42",)
    assert any(stream == "opencritic" for stream, _, _ in fixture.requests) != verified
    assert count == len(fixture.requests)
    assert count >= 3
    assert [e.reason for e in exclusions] == (
        [] if verified or base else ["binding_unverified"]
    )
    assert sum(action == "begin" for action, _ in admission.calls) == (
        1 if verified else 2
    )


def test_projection_receipt_follows_owned_cause_without_payload_or_paths() -> None:
    rows: list[str] = []
    try:
        try:
            project_igdb_game_profile(
                [{"id": "PRIVATE_RESPONSE_CANARY", "name": "secret"}],
                1950,
                retrieved_at=datetime.now(UTC),
            )
        except IgdbGameProfileProjectionError as cause:
            raise RuntimeError("PRIVATE_RESPONSE_CANARY") from cause
    except RuntimeError as error:
        BffResearchObservation(rows.append).joint_source_failure(
            "igdb", "collection", "invalid_upstream_response", error
        )
    record = json.loads(rows[0])
    assert record["component"] == "igdb_game_profile"
    assert type(record["line"]) is int and record["line"] > 0
    assert record["event"] == "joint_source_failure"
    assert 1 <= len(record["locations"]) <= 12
    assert all(
        c == "igdb_game_profile" and type(n) is int for c, n in record["locations"]
    )
    assert record["locations"][-1] == [record["component"], record["line"]]
    assert "PRIVATE_RESPONSE_CANARY" not in rows[0]
    assert (
        "filename" not in record and "message" not in record and "locals" not in record
    )
    assert set(record) == {
        "receipt",
        "boot",
        "sequence",
        "utc",
        "event",
        "stream",
        "phase",
        "reason",
        "component",
        "line",
        "locations",
    }


def test_many_owned_causes_keep_only_twelve_code_locations() -> None:
    chain: BaseException | None = None
    for _ in range(15):
        try:
            project_igdb_game_profile(
                [{"id": "PRIVATE_RESPONSE_CANARY", "name": "secret"}],
                1950,
                retrieved_at=datetime.now(UTC),
            )
        except IgdbGameProfileProjectionError as error:
            error.__cause__ = chain
            chain = error
    assert chain is not None
    locations = source_failure_trace(chain)
    assert len(locations) == 12
    assert all(c == "igdb_game_profile" and type(n) is int for c, n in locations)
    assert "PRIVATE_RESPONSE_CANARY" not in repr(locations)


def test_unknown_exception_and_cause_cycle_remain_bounded() -> None:
    error = ValueError("PRIVATE_KEY_CANARY")
    error.__cause__ = error
    assert source_failure_location(error) == ("unknown", None)  # No owned frame.
    assert source_failure_trace(error) == ()


@pytest.mark.parametrize("case", ["wiki", "fallback", "both_fail"])
def test_preparation_attempts_own_critic_even_with_steam(
    monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    verified = critic.bind(existing=True, steam=True)
    saved: list[JointScope] = []
    window = policy.window().model_copy(
        update={"version": "private-research-v2", "retention_until": None}
    )

    async def resolve(*args: Any) -> object:
        return SimpleNamespace(
            data=SimpleNamespace(
                candidates=[
                    policy.candidate(
                        external=(("Steam", "123456"), ("Wikidata", "Q42"))
                    )
                ]
            )
        )

    @asynccontextmanager
    async def context(
        *args: Any, **kwargs: Any
    ) -> AsyncIterator[tuple[object, object]]:
        yield SimpleNamespace(resolve=resolve), SimpleNamespace(requests=4)

    async def wiki(*args: Any, **kwargs: Any) -> tuple[JointBinding, ...]:
        assert kwargs["discover_critic"] is True
        assert any(b.stream == "steam_store" for b in args[2].bindings)
        if case != "wiki":
            raise JointMissing("timeout")
        return verified

    fallback = verified[0].model_copy(
        update={"evidence_references": ("steam:123456/opencritic:42",)}
    )

    async def discover(
        *args: Any, **kwargs: Any
    ) -> tuple[tuple[JointBinding, ...], int, tuple[BindingExclusion, ...], None]:
        assert kwargs["verified_bindings"] == (verified if case == "wiki" else ())
        if case == "fallback":
            return (fallback,), 0, (), None
        if case == "both_fail":
            return (
                (),
                0,
                (BindingExclusion(stream="opencritic", reason="timeout"),),
                None,
            )
        return (), 0, (), None

    monkeypatch.setattr(runtime_module, "selected_wikidata_binding", wiki)
    monkeypatch.setattr(runtime_module, "discover_bindings", discover)
    runtime = cast(
        BffTrialResearch,
        SimpleNamespace(
            require_owner=lambda owner: None,
            reviewed_search=None,
            serial_search=None,
            configuration=ResearchTrialConfiguration(
                version="private-research-v2",
                trial_id=policy.TRIAL,
                owner_user_id=policy.OWNER,
            ),
            admission=SimpleNamespace(
                window=lambda owner: window,
                permissions=lambda owner: SimpleNamespace(
                    use_versions=(), providers=("opencritic",)
                ),
                revision=lambda owner: 1,
                prepare=lambda owner, scope: saved.append(scope),
                manifest=lambda *args, **kwargs: SimpleNamespace(
                    verified_at=policy.NOW, expires_at=policy.NOW + timedelta(hours=1)
                ),
            ),
            identity=context,
            source_gate=SourceAcquisitionGate(),
            wikidata_identity=object(),
            clock=lambda: policy.NOW,
            resources=SimpleNamespace(configured_streams=("opencritic",)),
            observation=None,
        ),
    )
    result = asyncio.run(
        BffTrialResearch.prepare(
            runtime,
            policy.OWNER,
            TrialSelection(
                igdb_id=1950, selected_title="Clockwork Orchard", language="en"
            ),
        )
    )
    assert result.bound_streams is not None
    assert ("opencritic" in result.bound_streams) == (case != "both_fail")
    if case == "both_fail":
        assert result.binding_exclusions == (
            BindingExclusion(stream="opencritic", reason="timeout"),
        )
    else:
        assert result.binding_exclusions == ()
        expected = verified[0] if case == "wiki" else fallback
        binding = next(b for b in saved[0].bindings if b.stream == "opencritic")
        assert binding == expected


def test_binding_exclusion_logs_finite_identity_check_without_provider_values() -> None:
    locations: set[tuple[str, int]] = set()
    for field, invalid_value in (
        ("id", "00000000-0000-4000-8000-000000000000"),
        ("appid", 999999),
        ("type", "package"),
        ("title", "PRIVATE_RESPONSE_CANARY"),
    ):
        fixture, admission = DiscoveryFixtures(), Admission()
        fixture.itad.info[field] = invalid_value
        rows: list[str] = []
        bindings, _, exclusions, _ = asyncio.run(
            discover_bindings(
                cast(ResearchTrialAdmission, admission),
                policy.OWNER,
                identity.scope((("Steam", "123456"),)),
                TrialPermissions(
                    outcome="available",
                    retention_until=None,
                    providers=("itad",),
                    use_versions=(
                        TrialSourceUse(
                            stream="itad",
                            version="synthetic-v1",
                            storage=True,
                            display=True,
                            export=True,
                            model_text=False,
                            model_metrics=True,
                        ),
                    ),
                ),
                JointCollectorResources(
                    ("itad",),
                    itad_key=lambda: SecretStr(ITAD_KEY),
                    synthetic=True,
                    transport_factory=fixture.transport,
                ),
                observation=BffResearchObservation(rows.append),
                auxiliary_conflicts=True,
            )
        )
        assert bindings == ()
        assert exclusions == (
            BindingExclusion(stream="itad", reason="identity_conflict"),
        )
        record = json.loads(rows[0])
        assert len(rows) == 1
        assert record["event"] == "joint_source_failure"
        assert record["stream"] == "itad" and record["phase"] == "admission"
        assert record["reason"] == "identity_conflict"
        assert record["component"] == "itad_prices"
        locations.add((record["component"], record["line"]))
        assert "PRIVATE_RESPONSE_CANARY" not in rows[0] and ITAD_KEY not in rows[0]
    assert len(locations) == 4
