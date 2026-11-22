"""Source combinations and failure classes through actual collectors, no live IO."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from typing import TYPE_CHECKING
from uuid import UUID

import httpx
import pytest
from pydantic import SecretStr

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.identity.service import IdentityCredentials
from game_market_intel.research_reports.joint_contract import (
    STREAMS,
    JointStop,
    Stream,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.services.joint_game_evidence import (
    JointCollectorResources,
    JointGameEvidenceService,
    JointInsufficientResult,
)
from game_market_intel.storage.postgresql.joint_sources import JointRun
from tools.verification.itad_fixtures import KEY as ITAD_KEY
from tools.verification.joint_fixtures import JointFixtures
from tools.verification.opencritic_fixtures import KEY as CRITIC_KEY

if TYPE_CHECKING:
    from test_joint_game_evidence import (
        GRANT,
        MANIFEST,
        NOW,
        OWNER,
        RUN,
        Model,
        SyntheticAdmission,
        manifest,
        proof,
        scope,
    )
else:
    from tests.unit.test_joint_game_evidence import (
        GRANT,
        MANIFEST,
        NOW,
        OWNER,
        RUN,
        Model,
        SyntheticAdmission,
        manifest,
        proof,
        scope,
    )


def run_fixture(
    fixtures: JointFixtures,
    requested: tuple[Stream, ...] = STREAMS,
    *,
    transport: Callable[[Stream], httpx.AsyncBaseTransport] | None = None,
    admitted: SyntheticAdmission | None = None,
) -> tuple[JointReportExport | JointInsufficientResult, SyntheticAdmission, Model]:
    selected = scope(requested)
    admission = admitted or SyntheticAdmission(selected)
    model = Model()
    resources = JointCollectorResources(
        requested,
        igdb_credentials=lambda: IdentityCredentials(
            "synthetic-client",
            "synthetic-secret",
        ),
        critic_key=lambda: SecretStr(CRITIC_KEY),
        itad_key=lambda: SecretStr(ITAD_KEY),
        synthetic=True,
        transport_factory=transport or fixtures.transport,
    )
    service = JointGameEvidenceService(admission, resources, clock=lambda: NOW)
    with authorization_scope(proof()):
        value = asyncio.run(
            service.generate(
                JointRun(OWNER, RUN, MANIFEST, selected.sha256),
                manifest(selected),
                {
                    provider: GRANT
                    for provider in (
                        "igdb",
                        "wikidata",
                        "steam",
                        "opencritic",
                        "itad",
                    )
                },
                model,
                "synthetic-model",
            )
        )
    assert isinstance(value, (JointReportExport, JointInsufficientResult))
    return value, admission, model


@pytest.mark.parametrize("stream", STREAMS)
def test_each_substantive_stream_alone_is_limited(stream: Stream) -> None:
    value, admission, model = run_fixture(JointFixtures(), (stream,))
    assert isinstance(value, JointReportExport)
    assert value.coverage == "limited"
    assert {s.stream for s in value.report.source_records} == {stream}
    assert len(value.report.sections) == 14
    assert any(s.status == "insufficient_evidence" for s in value.report.sections)
    assert len(model.calls) == 2
    assert admission.actions[-1] == "close"
    assert JointReportExport.model_validate_json(value.model_dump_json()) == value


@pytest.mark.parametrize("requested", [STREAMS, ("itad",)])
def test_out_of_scope_quote_currency_only_excludes_itad(
    requested: tuple[Stream, ...],
) -> None:
    fixtures = JointFixtures()
    for deal in fixtures.itad.prices[0]["deals"]:
        deal["price"]["currency"] = deal["regular"]["currency"] = "EUR"

    result, admission, model = run_fixture(fixtures, requested)
    outcome = next(row for row in result.outcomes if row.stream == "itad")
    assert outcome.reason == "invalid_upstream_response"
    assert outcome.disposition == "missing"
    assert admission.actions[-1] == "close"
    if requested == ("itad",):
        assert isinstance(result, JointInsufficientResult)
        assert not model.calls and "model" not in admission.actions
    else:
        assert isinstance(result, JointReportExport)
        assert result.coverage == "partial" and result.pricing is None
        assert {s.stream for s in result.report.source_records} == set(requested) - {
            "itad"
        }
        assert len(model.calls) == 2
        assert JointReportExport.model_validate_json(result.model_dump_json()) == result


@pytest.mark.parametrize("failed", STREAMS)
def test_each_ordinary_failure_retains_other_sources(failed: Stream) -> None:
    fixtures = JointFixtures()
    fixtures.failures[failed] = 503
    value, _, model = run_fixture(fixtures)
    assert isinstance(value, JointReportExport)
    assert value.coverage == "partial"
    assert {s.stream for s in value.report.source_records} == set(STREAMS) - {failed}
    assert (
        next(o for o in value.outcomes if o.stream == failed).disposition == "missing"
    )
    assert len(model.calls) == 2


@pytest.mark.parametrize(
    "requested",
    [
        ("igdb", "wikidata", "opencritic", "itad"),
        ("igdb", "steam_store", "steam_reviews", "opencritic", "itad"),
        ("wikidata", "opencritic", "itad"),
    ],
)
def test_requested_subset_remains_explicit(requested: tuple[Stream, ...]) -> None:
    value, _, _ = run_fixture(JointFixtures(), requested)
    assert isinstance(value, JointReportExport)
    assert value.descriptor.scope.requested_streams == requested
    assert {s.stream for s in value.report.source_records} == set(requested)
    assert all(o.reason == "not_requested" for o in value.outcomes if not o.requested)


@pytest.mark.parametrize("status", [404, 429, 500, 503])
def test_all_sources_missing_never_dispatches_model(status: int) -> None:
    fixtures = JointFixtures()
    fixtures.failures = dict.fromkeys(STREAMS, status)
    value, admission, model = run_fixture(fixtures)
    assert isinstance(value, JointInsufficientResult)
    assert all(o.disposition == "missing" for o in value.outcomes)
    assert not model.calls and "model" not in admission.actions
    assert admission.actions[-1] == "close"


@pytest.mark.parametrize("status", [401, 403])
@pytest.mark.parametrize("stream", STREAMS)
def test_permission_errors_hard_stop(status: int, stream: Stream) -> None:
    fixtures = JointFixtures()
    fixtures.failures[stream] = status
    admission = SyntheticAdmission(scope((stream,)))
    with pytest.raises(JointStop, match="source_permission"):
        run_fixture(fixtures, (stream,), admitted=admission)
    assert "model" not in admission.actions
    assert admission.actions[-1] == "close"


def test_unknown_commit_dispatches_nothing() -> None:
    class UnknownAdmission(SyntheticAdmission):
        def permit(
            self,
            run: JointRun,
            grant: UUID,
            stream: Stream,
            key: str,
            maximum_bytes: int,
        ) -> tuple[UUID, int]:
            self.occupations.append(key)
            raise JointStop("dispatch_unknown")

    fixtures = JointFixtures()
    admission = UnknownAdmission(scope())
    with pytest.raises(JointStop, match="dispatch_unknown"):
        run_fixture(fixtures, ("igdb",), admitted=admission)
    assert not fixtures.requests
    assert admission.occupations == ["token"]
    assert "model" not in admission.actions


def test_observable_two_stream_barrier_and_shared_steam_serialization() -> None:
    fixtures = JointFixtures()
    active = 0
    peak = 0
    provider_active: dict[str, int] = {}
    provider_peak: dict[str, int] = {}
    entrants: set[Stream] = set()
    barrier: asyncio.Event | None = None

    def transport(stream: Stream) -> httpx.AsyncBaseTransport:
        inner = fixtures.transport(stream)

        async def handle(request: httpx.Request) -> httpx.Response:
            nonlocal active, peak, barrier
            provider = "steam" if stream.startswith("steam_") else stream
            active += 1
            peak = max(peak, active)
            provider_active[provider] = provider_active.get(provider, 0) + 1
            provider_peak[provider] = max(
                provider_peak.get(provider, 0),
                provider_active[provider],
            )
            try:
                assert request.headers["Accept-Encoding"] == "identity"
                if stream in ("igdb", "wikidata") and stream not in entrants:
                    entrants.add(stream)
                    barrier = barrier or asyncio.Event()
                    if len(entrants) == 2:
                        barrier.set()
                    await asyncio.wait_for(barrier.wait(), timeout=5)
                return await inner.handle_async_request(request)
            finally:
                active -= 1
                provider_active[provider] -= 1

        return httpx.MockTransport(handle)

    value, _, _ = run_fixture(fixtures, transport=transport)
    assert isinstance(value, JointReportExport)
    assert peak == 2 and set(entrants) == {"igdb", "wikidata"}
    assert all(count == 1 for count in provider_peak.values())
    assert active == 0


def test_exhausted_429_is_a_hard_stop() -> None:
    class LastPermit(SyntheticAdmission):
        def permit(
            self,
            run: JointRun,
            grant: UUID,
            stream: Stream,
            key: str,
            maximum_bytes: int,
        ) -> tuple[UUID, int]:
            permit, _ = super().permit(run, grant, stream, key, maximum_bytes)
            return permit, 0

    fixtures = JointFixtures()
    fixtures.failures["opencritic"] = 429
    admission = LastPermit(scope(("opencritic",)))
    with pytest.raises(JointStop, match="quota_exhausted"):
        run_fixture(fixtures, ("opencritic",), admitted=admission)
    assert len(fixtures.requests) == 1
    assert "model" not in admission.actions
