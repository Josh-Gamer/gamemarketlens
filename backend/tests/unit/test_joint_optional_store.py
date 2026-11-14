"""Normal private generation survives a missing Store page without a new request."""

from __future__ import annotations

import asyncio
from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING, Literal, cast

import httpx
import pytest

from game_market_intel.api.bff_direct_research_models import JointInsufficientData
from game_market_intel.api.bff_direct_research_runtime import PreparedDirectReport
from game_market_intel.api.bff_joint_runtime import BffJointResearch
from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
    authorization_scope,
)
from game_market_intel.identity.service import IdentityCredentials
from game_market_intel.research_reports.joint_configuration import JointConfiguration
from game_market_intel.research_reports.joint_contract import STREAMS, JointStop, Stream
from game_market_intel.research_reports.joint_report import (
    JointOperationMetadata,
    JointReportExport,
)
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.services.joint_game_evidence import (
    JointCollectorResources,
    JointGameEvidenceService,
)
from game_market_intel.services.report_history import AutomaticReportHistoryService
from game_market_intel.storage.errors import AutomaticReportHistoryValidationError
from game_market_intel.storage.postgresql.joint_sources import JointSourceAdmission
from game_market_intel.storage.postgresql.research_cost import ResearchCostOperation

if TYPE_CHECKING:
    from test_joint_game_evidence import (
        GRANT,
        MANIFEST,
        NOW,
        OWNER,
        RUN,
        Model,
        manifest,
        proof,
    )
    from test_joint_neutral_identity import JointFixtures, NeutralAdmission
    from test_joint_steam_access import selected_scope
else:
    from tests.unit.test_joint_game_evidence import (
        GRANT,
        MANIFEST,
        NOW,
        OWNER,
        RUN,
        Model,
        manifest,
        proof,
    )
    from tests.unit.test_joint_neutral_identity import JointFixtures, NeutralAdmission
    from tests.unit.test_joint_steam_access import selected_scope


def prepare(
    fixtures: JointFixtures,
    *,
    source: Literal["IGDB", "Wikidata", "Steam"] = "IGDB",
    igdb: Literal["normal", "tags", "summary"] = "normal",
    authorized: bool = True,
) -> tuple[object, NeutralAdmission, Model]:
    selected = selected_scope(source)
    admission = NeutralAdmission(selected)
    model = Model()

    def transport(stream: Stream) -> httpx.MockTransport:
        base = fixtures.transport(stream)

        async def wire(request: httpx.Request) -> httpx.Response:
            response = await base.handle_async_request(request)
            if (
                stream == "igdb"
                and request.url.host == "api.igdb.com"
                and response.status_code == 200
                and igdb != "normal"
            ):
                row = response.json()[0]
                retained = {
                    key: value
                    for key, value in row.items()
                    if key
                    in {
                        "id",
                        "name",
                        "slug",
                        "url",
                        "game_type",
                        "category",
                        "external_games",
                    }
                }
                retained.update(
                    genres=[{"id": 8, "name": "Platform"}],
                    platforms=[{"id": 6, "name": "PC (Microsoft Windows)"}],
                    game_modes=[{"id": 1, "name": "Single player"}],
                    themes=[{"id": 1, "name": "Action"}],
                    player_perspectives=[{"id": 4, "name": "Side view"}],
                )
                if igdb == "summary":
                    retained["summary"] = (
                        "Guide a clockwork gardener through moving platforms."
                    )
                return httpx.Response(200, json=[retained])
            return response

        return httpx.MockTransport(wire)

    service = JointGameEvidenceService(
        admission,
        JointCollectorResources(
            configured_streams=STREAMS,
            igdb_credentials=lambda: IdentityCredentials(
                "synthetic-client", "synthetic-secret"
            ),
            synthetic=True,
            transport_factory=transport,
        ),
        clock=lambda: NOW,
        auxiliary_conflicts=True,
    )
    adapter = BffJointResearch(
        cast(
            JointConfiguration,
            SimpleNamespace(
                manifest_id=MANIFEST,
                scope=selected,
                one_root=None,
                trial_window=SimpleNamespace(private_access=True),
            ),
        ),
        cast(
            JointSourceAdmission,
            SimpleNamespace(
                registry=lambda *_: SimpleNamespace(
                    manifest=manifest(selected),
                    grants={
                        provider: GRANT for provider in ("igdb", "wikidata", "steam")
                    },
                )
            ),
        ),
        service,
    )
    operation = cast(
        ResearchCostOperation,
        SimpleNamespace(owner=OWNER, operation_id=RUN, root_window=None),
    )

    async def run() -> object:
        return await adapter.prepare(
            operation,
            cast(OpenAIClient, model),
            "synthetic-model",
            report_language="en",
        )

    if authorized:
        with authorization_scope(proof()):
            result = asyncio.run(run())
    else:
        result = asyncio.run(run())
    return result, admission, model


@pytest.mark.parametrize("source", ["IGDB", "Wikidata", "Steam"])
def test_normal_age_gate_keeps_independent_evidence_and_original_operation(
    source: Literal["IGDB", "Wikidata", "Steam"], tmp_path: Path
) -> None:
    fixtures = JointFixtures()
    fixtures.store.case = "age"
    result, admission, model = prepare(fixtures, source=source)
    assert isinstance(result, PreparedDirectReport)
    report = result.result.json_export
    assert isinstance(report, JointReportExport)
    assert report.outcomes[2].reason == "age_gate"
    assert report.outcomes[2].disposition == "missing"
    assert report.outcomes[3].disposition == "acquired"
    assert report.descriptor.steam_supplement is None
    metadata = result.save_request.operation_metadata
    assert isinstance(metadata, JointOperationMetadata)
    assert metadata.run_id == RUN
    assert len(model.calls) == 2 and admission.actions[-1] == "close"
    assert sum(stream == "steam_store" for stream, _, _ in fixtures.requests) == 1

    # Round-trip prepared reader bytes. PostgreSQL save/reopen is a separate
    # native gate; the old local writer must not bypass protected publication.
    before = (len(fixtures.requests), len(model.calls), tuple(admission.actions))
    reopened = JointReportExport.model_validate_json(
        report.model_dump_json(), strict=True
    )
    assert reopened == report
    assert reopened.outcomes[2].reason == "age_gate"
    history = AutomaticReportHistoryService(tmp_path / "history", clock=lambda: NOW)
    with pytest.raises(
        AutomaticReportHistoryValidationError, match="protected PostgreSQL"
    ):
        history.save(result.save_request)
    assert history.list().reports == ()
    assert (
        len(fixtures.requests),
        len(model.calls),
        tuple(admission.actions),
    ) == before


@pytest.mark.parametrize("evidence", ["summary", "reviews"])
def test_single_substantive_source_is_enough_despite_age_gate(evidence: str) -> None:
    fixtures = JointFixtures()
    fixtures.store.case = "age"
    if evidence == "summary":
        fixtures.failures["steam_reviews"] = 503
    result, admission, model = prepare(
        fixtures, igdb="summary" if evidence == "summary" else "tags"
    )
    assert isinstance(result, PreparedDirectReport)
    report = result.result.json_export
    assert isinstance(report, JointReportExport)
    substantive = [
        fact for fact in report.report.structured_facts if fact.kind != "metadata"
    ]
    assert {fact.stream for fact in substantive} == {
        "igdb" if evidence == "summary" else "steam_reviews"
    }
    # Valid taxonomy remains available alongside substantive evidence.
    assert any(fact.kind == "metadata" for fact in report.report.structured_facts)
    assert len(model.calls) == 2 and admission.actions[-1] == "close"


@pytest.mark.parametrize("igdb_failed", [False, True])
def test_tags_or_failed_fallback_without_substantive_evidence_never_dispatch(
    igdb_failed: bool, tmp_path: Path
) -> None:
    fixtures = JointFixtures()
    fixtures.store.case = "age"
    fixtures.failures["steam_reviews"] = 503
    if igdb_failed:
        fixtures.failures["igdb"] = 503
    result, admission, model = prepare(fixtures, igdb="tags")
    assert isinstance(result, JointInsufficientData)
    assert not model.calls and "model" not in admission.actions
    assert admission.actions[-1] == "close"
    assert all(outcome.disposition != "acquired" for outcome in result.outcomes)
    assert result.outcomes[2].reason == "age_gate"
    if not igdb_failed:
        assert result.outcomes[0].reason == "identity_only"
    history = AutomaticReportHistoryService(tmp_path / "empty", clock=lambda: NOW)
    assert history.list().reports == ()


def test_age_gate_does_not_override_identity_or_session_protection() -> None:
    fixtures = JointFixtures()
    fixtures.store.case = "age"
    fixtures.itad.title = "Different synthetic game"
    with pytest.raises(JointStop, match="identity_conflict"):
        prepare(fixtures)
    assert all(stream == "igdb" for stream, _, _ in fixtures.requests)

    untouched = JointFixtures()
    untouched.store.case = "age"
    with pytest.raises(SessionAuthorizationRequired):
        prepare(untouched, authorized=False)
    assert not untouched.requests
