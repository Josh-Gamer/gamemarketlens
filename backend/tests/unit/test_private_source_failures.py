"""Private source failures do not discard independently verified evidence."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from typing import TYPE_CHECKING, Any
from uuid import UUID

import httpx
import pytest
from pydantic import SecretStr

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.identity.service import IdentityCredentials
from game_market_intel.research_reports.joint_contract import (
    STREAM_SECONDS,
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
    import test_joint_game_evidence as base
else:
    from tests.unit import test_joint_game_evidence as base


class Admission(base.SyntheticAdmission):
    def __init__(self) -> None:
        super().__init__(base.scope(STREAMS))
        self.excluded: dict[Stream, str] = {}

    def command(
        self,
        run: JointRun,
        action: str,
        *,
        grant: UUID | None = None,
        permit: UUID | None = None,
        stream: Stream | None = None,
        key: str | None = None,
        maximum_bytes: int | None = None,
    ) -> dict[str, Any]:
        if action == "exclude":
            assert stream is not None and key is not None
            assert stream not in self.excluded
            self.excluded[stream] = key
            self.actions.append(action)
            return {"outcome": "excluded"}
        return super().command(
            run,
            action,
            grant=grant,
            permit=permit,
            stream=stream,
            key=key,
            maximum_bytes=maximum_bytes,
        )


def run(
    fixtures: JointFixtures, admission: Admission | None = None
) -> tuple[JointReportExport | JointInsufficientResult, Admission, base.Model]:
    admission = admission or Admission()
    selected = admission.scope
    model = base.Model()
    resources = JointCollectorResources(
        STREAMS,
        igdb_credentials=lambda: IdentityCredentials(
            "synthetic-client", "synthetic-secret"
        ),
        critic_key=lambda: SecretStr(CRITIC_KEY),
        itad_key=lambda: SecretStr(ITAD_KEY),
        synthetic=True,
        transport_factory=fixtures.transport,
    )
    service = JointGameEvidenceService(
        admission, resources, clock=lambda: base.NOW, auxiliary_conflicts=True
    )
    with authorization_scope(base.proof()):
        result = asyncio.run(
            service.generate(
                JointRun(base.OWNER, base.RUN, base.MANIFEST, selected.sha256),
                base.manifest(selected),
                dict.fromkeys(
                    ("igdb", "wikidata", "steam", "itad", "opencritic"), base.GRANT
                ),
                model,
                "synthetic-model",
            )
        )
    assert isinstance(result, (JointReportExport, JointInsufficientResult))
    return result, admission, model


@pytest.mark.parametrize("stream", STREAMS)
@pytest.mark.parametrize("status", [401, 403, 429, 503])
def test_one_provider_failure_keeps_other_evidence(stream: Stream, status: int) -> None:
    fixtures = JointFixtures()
    fixtures.failures[stream] = status
    result, admission, model = run(fixtures)
    assert isinstance(result, JointReportExport)
    assert {s.stream for s in result.report.source_records} == set(STREAMS) - {stream}
    assert all(f.stream != stream for f in result.report.structured_facts)
    assert set(admission.excluded) == {stream}
    assert len(model.calls) == 2 and admission.actions[-1] == "close"
    assert JointReportExport.model_validate_json(result.model_dump_json()) == result


@pytest.mark.parametrize("survivor", STREAMS)
def test_one_remaining_substantive_source_still_generates_report(
    survivor: Stream,
) -> None:
    fixtures = JointFixtures()
    fixtures.failures = {stream: 503 for stream in STREAMS if stream != survivor}
    result, admission, model = run(fixtures)
    assert isinstance(result, JointReportExport)
    assert result.coverage == "limited"
    assert {row.stream for row in result.report.source_records} == {survivor}
    assert result.report.structured_facts
    assert set(admission.excluded) == set(STREAMS) - {survivor}
    assert all(
        row.disposition == "missing"
        and row.reason
        == ("no_data" if row.stream == "steam_reviews" else "upstream_unavailable")
        and row.authorized_dispatch_count > 0
        for row in result.outcomes
        if row.stream != survivor
    )
    assert len(model.calls) == 2 and admission.actions[-1] == "close"
    assert JointReportExport.model_validate_json(result.model_dump_json()) == result


@pytest.mark.parametrize("failed", STREAMS)
def test_blocked_source_deadline_releases_wait_and_preserves_other_sources(
    failed: Stream, monkeypatch: pytest.MonkeyPatch
) -> None:
    from game_market_intel.services import joint_game_evidence as service

    # Shorten only the blocked stream's fixture clock; retain the real timeout
    # owner, cancellation/permit cleanup and other sources' independent budgets.
    monkeypatch.setattr(service, "STREAM_SECONDS", {**STREAM_SECONDS, failed: 0.05})
    entered: list[Stream] = []
    unwound: list[Stream] = []

    class Fixtures(JointFixtures):
        def transport(self, stream: Stream) -> httpx.MockTransport:
            if stream != failed:
                return super().transport(stream)

            async def blocked(request: httpx.Request) -> httpx.Response:
                entered.append(stream)
                try:
                    await asyncio.Event().wait()
                finally:
                    unwound.append(stream)
                raise AssertionError("Synthetic blocked source unexpectedly returned.")

            return httpx.MockTransport(blocked)

    result, admission, model = run(Fixtures())
    assert entered == unwound == [failed]
    assert isinstance(result, JointReportExport)
    assert result.coverage == "partial"
    assert {row.stream for row in result.report.source_records} == set(STREAMS) - {
        failed
    }
    assert admission.excluded == {failed: "timeout"}
    outcome = next(row for row in result.outcomes if row.stream == failed)
    assert outcome.reason == "timeout" and outcome.disposition == "missing"
    assert outcome.authorized_dispatch_count == 1
    assert outcome.observed_response_count == 0
    assert len(model.calls) == 2 and admission.actions[-1] == "close"
    assert "finish" in admission.actions


@pytest.mark.parametrize("stream", ["opencritic", "itad"])
def test_auxiliary_conflict_keeps_main_and_never_saves_wrong_source(
    stream: str,
) -> None:
    fixtures = JointFixtures()
    if stream == "itad":
        fixtures.itad.info["appid"] = 999999
    else:
        fixtures.critic.detail["steamId"] = "999999"
    result, admission, _ = run(fixtures)
    assert isinstance(result, JointReportExport)
    rejected = next(o for o in result.outcomes if o.stream == stream)
    assert rejected.reason == "identity_conflict" and rejected.disposition == "excluded"
    assert rejected.authorized_dispatch_count > 0
    assert admission.excluded == {stream: "identity_conflict"}
    assert all(s.stream != stream for s in result.report.source_records)
    assert "identity_conflict" in result.markdown


def test_no_substantive_evidence_never_calls_model() -> None:
    fixtures = JointFixtures()
    fixtures.failures = dict.fromkeys(STREAMS, 503)
    result, admission, model = run(fixtures)
    assert isinstance(result, JointInsufficientResult)
    assert len(admission.excluded) == 6
    assert not model.calls and "model" not in admission.actions


def test_commit_unknown_still_stops_everything() -> None:
    class Unknown(Admission):
        def permit(
            self,
            run: JointRun,
            grant: UUID,
            stream: Stream,
            key: str,
            maximum_bytes: int,
        ) -> tuple[UUID, int]:
            raise JointStop("dispatch_unknown")

    fixtures = JointFixtures()
    with pytest.raises(JointStop, match="dispatch_unknown"):
        run(fixtures, Unknown())
    assert fixtures.requests == []


@pytest.mark.parametrize(
    ("kind", "expected"),
    [
        ("network", "upstream_unavailable"),
        ("invalid", "invalid_upstream_response"),
        ("body", "upstream_unavailable"),
        ("quota", "provider_quota"),
    ],
)
def test_partial_body_network_and_exhausted_quota_keep_other_sources(
    kind: str, expected: str
) -> None:
    class Broken(httpx.AsyncByteStream):
        async def __aiter__(self) -> AsyncIterator[bytes]:
            yield b"partial"
            raise httpx.ReadError("synthetic")

    class Fixtures(JointFixtures):
        def transport(self, stream: Stream) -> httpx.MockTransport:
            if stream != "itad":
                return super().transport(stream)

            async def reply(request: httpx.Request) -> httpx.Response:
                if kind == "network":
                    raise httpx.ConnectError("synthetic", request=request)
                if kind == "body":
                    return httpx.Response(200, stream=Broken())
                return httpx.Response(
                    429 if kind == "quota" else 200, content=b"invalid"
                )

            return httpx.MockTransport(reply)

    class Quota(Admission):
        def permit(
            self,
            run: JointRun,
            grant: UUID,
            stream: Stream,
            key: str,
            maximum_bytes: int,
        ) -> tuple[UUID, int]:
            permit, remaining = super().permit(run, grant, stream, key, maximum_bytes)
            return permit, 0 if stream == "itad" and kind == "quota" else remaining

    result, admission, model = run(Fixtures(), Quota())
    assert isinstance(result, JointReportExport)
    assert admission.excluded == {"itad": expected}
    assert all(f.stream != "itad" for f in result.report.structured_facts)
    assert len(model.calls) == 2


@pytest.mark.parametrize(
    "changed", ["steam", "steam_absent", "main_id", "main_title", "parent"]
)
def test_main_identity_remains_strict_while_auxiliary_steam_is_excluded(
    changed: str,
) -> None:
    class Fixtures(JointFixtures):
        def transport(self, stream: Stream) -> httpx.MockTransport:
            original = super().transport(stream)

            async def reply(request: httpx.Request) -> httpx.Response:
                if stream == "igdb" and request.url.host == "api.igdb.com":
                    value = self.itad.bound_payload()
                    if changed == "steam":
                        value[0]["external_games"][0]["uid"] = "999999"
                    elif changed == "steam_absent":
                        value[0]["external_games"] = []
                    elif changed == "main_id":
                        value[0]["id"] = 1951
                    elif changed == "main_title":
                        value[0]["name"] = "Different Game"
                    else:
                        value[0]["parent_game"] = {"id": 999}
                    return httpx.Response(200, json=value)
                return await original.handle_async_request(request)

            return httpx.MockTransport(reply)

    fixtures = Fixtures()
    if changed in {"main_id", "main_title", "parent"}:
        with pytest.raises(JointStop, match="identity_conflict"):
            run(fixtures)
        assert all(stream == "igdb" for stream, _, _ in fixtures.requests)
    else:
        result, admission, model = run(fixtures)
        assert isinstance(result, JointReportExport)
        assert {s.stream for s in result.report.source_records} == {"igdb", "wikidata"}
        assert set(admission.excluded) == {
            "steam_store",
            "steam_reviews",
            "opencritic",
            "itad",
        }
        assert set(admission.excluded.values()) == {
            "identity_conflict" if changed == "steam" else "binding_unverified"
        }
        assert len(model.calls) == 2
