"""Synthetic joint contracts and real collector composition; never live requests."""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any
from uuid import UUID

import httpx
import pytest
from pydantic import AnyHttpUrl, BaseModel, SecretStr, ValidationError

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    SessionAuthorizationRequired,
    authorization_scope,
)
from game_market_intel.research_reports.ids import create_research_object_id
from game_market_intel.research_reports.joint_contract import (
    JOINT_SECTIONS,
    STREAMS,
    JointBinding,
    JointDescriptor,
    JointFact,
    JointIdentityManifest,
    JointScope,
    JointSourceRecord,
    JointStop,
    SourceOutcome,
    SourceUseVersion,
    Stream,
)
from game_market_intel.research_reports.joint_projection import JointCollected
from game_market_intel.research_reports.joint_publication import joint_run_metadata
from game_market_intel.research_reports.joint_report import (
    JointOperationMetadata,
    JointReportExport,
)
from game_market_intel.research_reports.joint_synthesis import (
    JointExtractionContent,
    JointSynthesisContent,
    synthesize_joint,
)
from game_market_intel.research_reports.models import (
    ResearchObject,
    ResearchObjectInput,
)
from game_market_intel.research_reports.published_results import (
    AutomaticReportHistorySaveRequest,
)
from game_market_intel.research_reports.report_history_validation import (
    prepare_automatic_report_publication,
    validate_prepared_publication,
)
from game_market_intel.services.joint_game_evidence import (
    JointCollectorResources,
    JointGameEvidenceService,
    JointInsufficientResult,
)
from game_market_intel.storage.postgresql.joint_sources import (
    JointRun,
    JointSourceAdmission,
)
from tools.verification.opencritic_fixtures import KEY, CriticFixture

NOW = datetime(2026, 9, 24, 6, tzinfo=UTC)
OWNER = UUID(int=170)
MANIFEST = UUID(int=171)
GRANT = UUID(int=172)
RUN = UUID(int=173)


def scope(
    requested: tuple[Stream, ...] = ("igdb",), *, at: datetime = NOW
) -> JointScope:
    original = ResearchObjectInput(
        title="Clockwork Orchard",
        canonical_source="IGDB",
        canonical_source_id="1950",
        canonical_url=AnyHttpUrl("https://www.igdb.com/games/synthetic"),
        revision=1,
    )
    selected = ResearchObject(
        **original.model_dump(),
        research_object_id=create_research_object_id(original),
    )
    ids = {
        "igdb": "1950",
        "wikidata": "Q42",
        "steam_store": "123456",
        "steam_reviews": "123456",
        "opencritic": "42",
        "itad": "00000000-0000-4000-8000-000000000061",
    }
    return JointScope(
        research_object=selected,
        requested_streams=requested,
        bindings=tuple(
            JointBinding(
                stream=stream,
                provider_id=ids[stream],
                method="canonical_igdb" if stream == "igdb" else "official_cross_id",
                evidence_references=("synthetic:binding",),
                game_type="base_game",
                platform="Windows",
                region="US",
            )
            for stream in STREAMS
        ),
        use_versions=tuple(
            SourceUseVersion(
                stream=stream,
                version="synthetic:use-v1",
                storage=True,
                model_text=True,
                model_metrics=True,
                display=True,
                export=True,
                retention_until=at + timedelta(days=5),
            )
            for stream in requested
        ),
        locale="en",
    )


class Model:
    def __init__(self, forged: bool = False) -> None:
        self.calls: list[str] = []
        self.forged = forged

    @property
    def responses(self) -> Model:
        return self

    def parse(
        self,
        *,
        model: str,
        instructions: str,
        input: str,
        text_format: type[BaseModel],
        store: bool,
    ) -> SimpleNamespace:
        assert model == "synthetic-model" and store is False and instructions
        payload = json.loads(input)
        self.calls.append(text_format.__name__)
        if issubclass(text_format, JointExtractionContent):
            parsed: BaseModel = text_format.model_validate(
                {
                    "selected_fact_ids": tuple(
                        row["fact_id"] for row in payload["facts"]
                    ),
                    "critic_selection": {
                        "high": (),
                        "low": (),
                        "opinion": None,
                        "opinion_fact_ids": (),
                    },
                }
            )
        else:
            assert issubclass(text_format, JointSynthesisContent)
            # Deliberately bypass SDK validation to exercise the semantic guard too.
            parsed = text_format.model_construct(
                primary_fact_ids=(
                    "fact-000000000099"
                    if self.forged
                    else payload["candidates"][0]["fact_id"],
                )
            )
        return SimpleNamespace(output_parsed=parsed)


class SyntheticAdmission(JointSourceAdmission):
    def __init__(self, admitted_scope: JointScope) -> None:
        self.scope = admitted_scope
        self.actions: list[str] = []
        self.occupations: list[str] = []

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
        self.actions.append(action)
        if action == "admit":
            return {
                "outcome": "admitted",
                "scope": self.scope.model_dump(mode="json"),
            }
        if action in ("source", "model"):
            return {"outcome": action + "_ready"}
        assert action in ("observe", "finish", "close")
        return {"outcome": "closed" if action == "close" else "observed"}

    def permit(
        self,
        run: JointRun,
        grant: UUID,
        stream: Stream,
        key: str,
        maximum_bytes: int,
    ) -> tuple[UUID, int]:
        assert run.owner == OWNER and grant == GRANT and maximum_bytes > 0
        assert key not in self.occupations
        self.occupations.append(key)
        return UUID(int=1000 + len(self.occupations)), 30 - len(self.occupations)


def proof(seconds: int = 300) -> BusinessSessionAuthorization:
    return BusinessSessionAuthorization(
        OWNER,
        UUID(int=174),
        b"a" * 32,
        NOW + timedelta(seconds=seconds),
    )


def manifest(value: JointScope) -> JointIdentityManifest:
    return JointIdentityManifest(
        manifest_id=MANIFEST,
        scope=value,
        verified_at=NOW - timedelta(minutes=1),
        expires_at=NOW + timedelta(hours=1),
    )


def test_real_critic_metrics_support_limited_joint_without_igdb() -> None:
    selected = scope(("opencritic",))
    fixture = CriticFixture()
    fixture.high = []
    fixture.low = []
    admission = SyntheticAdmission(selected)
    model = Model()
    resources = JointCollectorResources(
        configured_streams=("opencritic",),
        critic_key=lambda: SecretStr(KEY),
        synthetic=True,
        transport_factory=lambda _: httpx.MockTransport(fixture.handle),
    )
    service = JointGameEvidenceService(admission, resources, clock=lambda: NOW)
    with authorization_scope(proof()):
        result = asyncio.run(
            service.generate(
                JointRun(OWNER, RUN, MANIFEST, selected.sha256),
                manifest(selected),
                {"opencritic": GRANT},
                model,
                "synthetic-model",
            )
        )
    assert isinstance(result, JointReportExport)
    assert result.coverage == "limited"
    assert (
        tuple(section.section_id for section in result.report.sections)
        == JOINT_SECTIONS
    )
    assert result.outcomes[0].disposition == "excluded"
    assert result.outcomes[4].disposition == "acquired"
    assert result.outcomes[4].authorized_dispatch_count == 3
    assert admission.occupations == ["detail", "score_desc", "score_asc"]
    assert model.calls == ["JointExtractionContent", "JointSynthesisContent"]
    assert admission.actions[-1] == "close"
    original = result.model_dump_json()
    reopened = JointReportExport.model_validate_json(original, strict=True)
    assert reopened.markdown == result.markdown
    prepared = prepare_automatic_report_publication(
        AutomaticReportHistorySaveRequest(
            operation=result.descriptor.operation,
            rendered_markdown=result.markdown,
            json_export=result,
            run_metadata=joint_run_metadata(result),
            operation_metadata=JointOperationMetadata(
                run_id=RUN,
                manifest_id=MANIFEST,
                scope_sha256=selected.sha256,
            ),
            regeneration_descriptor=result.descriptor,
        )
    )
    validate_prepared_publication(prepared)
    assert prepared.report_markdown_bytes == result.markdown.encode("utf-8")
    assert JointReportExport.model_validate_json(prepared.report_json_bytes) == result
    assert KEY not in original and "EXCLUDED_CRITIC_RAW_SENTINEL" not in original


def test_excluded_stream_does_not_construct_transport_or_read_key() -> None:
    selected = scope(("opencritic",))
    admission = SyntheticAdmission(selected)
    model = Model()

    def forbidden() -> SecretStr:
        pytest.fail("Excluded source read a key.")

    def forbidden_transport(_: Stream) -> httpx.AsyncBaseTransport:
        pytest.fail("Excluded source constructed a client.")

    resources = JointCollectorResources(
        configured_streams=(),
        critic_key=forbidden,
        synthetic=True,
        transport_factory=forbidden_transport,
    )
    service = JointGameEvidenceService(admission, resources, clock=lambda: NOW)
    with authorization_scope(proof()):
        result = asyncio.run(
            service.generate(
                JointRun(OWNER, RUN, MANIFEST, selected.sha256),
                manifest(selected),
                {},
                model,
                "synthetic-model",
            )
        )
    assert isinstance(result, JointInsufficientResult)
    assert result.outcomes[4].reason == "not_configured"
    assert model.calls == [] and admission.occupations == []


@pytest.mark.parametrize("seconds", [0, 239])
def test_full_foreground_budget_required_before_admission(seconds: int) -> None:
    selected = scope()
    admission = SyntheticAdmission(selected)
    service = JointGameEvidenceService(
        admission,
        JointCollectorResources(()),
        clock=lambda: NOW,
    )
    with authorization_scope(proof(seconds)):
        with pytest.raises(SessionAuthorizationRequired):
            asyncio.run(
                service.generate(
                    JointRun(OWNER, RUN, MANIFEST, selected.sha256),
                    manifest(selected),
                    {},
                    Model(),
                    "synthetic-model",
                )
            )
    assert not admission.actions


def test_source_authentication_is_hard_stop_without_model() -> None:
    selected = scope(("opencritic",))
    admission = SyntheticAdmission(selected)
    model = Model()
    service = JointGameEvidenceService(
        admission,
        JointCollectorResources(
            ("opencritic",),
            critic_key=lambda: SecretStr(KEY),
            synthetic=True,
            transport_factory=lambda _: httpx.MockTransport(
                lambda request: httpx.Response(403)
            ),
        ),
        clock=lambda: NOW,
    )
    with authorization_scope(proof()), pytest.raises(JointStop):
        asyncio.run(
            service.generate(
                JointRun(OWNER, RUN, MANIFEST, selected.sha256),
                manifest(selected),
                {"opencritic": GRANT},
                model,
                "synthetic-model",
            )
        )
    assert len(admission.occupations) == 1 and not model.calls


def test_manifest_renewal_does_not_change_scope_hash() -> None:
    first = manifest(scope())
    second = first.model_copy(
        update={
            "verified_at": NOW,
            "expires_at": NOW + timedelta(hours=2),
        }
    )
    assert first.scope.sha256 == second.scope.sha256
    with pytest.raises(ValidationError):
        JointIdentityManifest(
            manifest_id=MANIFEST,
            scope=scope(),
            verified_at=NOW,
            expires_at=NOW + timedelta(hours=24, seconds=1),
        )


def test_wrong_model_fact_id_cannot_publish() -> None:
    selected = scope()
    record = JointSourceRecord(
        source_id="src-000000000001",
        stream="igdb",
        provider_source_id="1950",
        canonical_url="https://www.igdb.com/games/synthetic",
        attribution="Synthetic IGDB metadata",
        retrieved_at=NOW,
        language="en",
        platform="Windows",
        region="US",
        content_sha256="0" * 64,
        synthetic=True,
    )
    fact = JointFact(
        fact_id="fact-000000000001",
        source_id=record.source_id,
        stream="igdb",
        kind="metadata_text",
        section_id="product_positioning",
        locator="/summary",
        statement="Guide a clockwork gardener through moving platforms.",
        language=None,
        polarity=None,
        model_eligible=True,
    )
    outcomes = tuple(
        SourceOutcome(
            stream=stream,
            requested=stream == "igdb",
            disposition="acquired" if stream == "igdb" else "excluded",
            coverage="complete" if stream == "igdb" else None,
            reason="substantive_evidence" if stream == "igdb" else "not_requested",
            attempt_at=NOW if stream == "igdb" else None,
            started_at=NOW if stream == "igdb" else None,
            ended_at=NOW if stream == "igdb" else None,
            supplier_observed_at=None,
            supplier_updated_at=None,
            attempt_count=int(stream == "igdb"),
            authorized_dispatch_count=int(stream == "igdb"),
            observed_response_count=int(stream == "igdb"),
            received_count=None,
            excluded_count=None,
            retained_count=None,
            binding_reference=None,
            use_grant_reference=None,
            limitations=(),
        )
        for stream in STREAMS
    )
    model = Model(forged=True)
    with pytest.raises(JointStop) as caught:
        synthesize_joint(
            JointDescriptor(scope=selected),
            (JointCollected(record, (fact,), False, ()),),
            outcomes,
            run_id=RUN,
            generated_at=NOW,
            client=model,
            before_stage=lambda: None,
            model="synthetic-model",
            provider="mock",
        )
    assert model.calls == ["JointExtractionContent", "JointSynthesisContent"]
    assert str(caught.value.__cause__) == (
        "Joint selection contains unknown fact identifiers."
    )
