"""Reconstruct the normal joint parser from the original queued Steam projection."""

import hashlib
import json
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any
from unittest.mock import Mock
from uuid import UUID

import pytest

from game_market_intel.llm.base import ProviderExecutionError
from game_market_intel.product_job_commands import (
    QueuedReportParent,
    QueuedSteamProjection,
    ReportJobCommand,
    StoredProductCommand,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.cost_provider import ModelResponseWaitExpired
from game_market_intel.research_reports.joint_contract import (
    STREAMS,
    JointDescriptor,
    JointIdentityManifest,
    JointStop,
    Stream,
    digest,
)
from game_market_intel.research_reports.joint_projection import (
    JointCollected,
    project_joint_source,
)
from game_market_intel.research_reports.joint_publication import joint_run_metadata
from game_market_intel.research_reports.joint_report import (
    JointOperationMetadata,
    JointReportExport,
)
from game_market_intel.research_reports.joint_synthesis import synthesize_joint
from game_market_intel.research_reports.model_execution import bound_observation
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.published_results import (
    AutomaticReportHistorySaveRequest,
)
from game_market_intel.research_reports.report_history_validation import (
    prepare_automatic_report_publication,
    validate_prepared_publication,
)
from game_market_intel.research_reports.root_extraction_material import (
    RootExtractionMaterial,
    StoredRootExtraction,
    extraction_registration,
    pending_extraction,
    queued_root_command,
)
from game_market_intel.research_reports.root_immutable_sources import immutable_sources
from game_market_intel.research_reports.steam_supplement import (
    PreparedSteamSupplement,
    SteamSupplement,
)
from game_market_intel.services.joint_game_evidence import _outcome
from game_market_intel.sources.steam_store_html import project_steam_store_html
from game_market_intel.storage.report_history_records import OwnedAutomaticReportDetail
from tools.verification.publication_fixtures import canonical

if TYPE_CHECKING:
    from test_joint_game_evidence import GRANT, MANIFEST, scope
    from test_joint_steam_supplement import PAGE
    from test_root_response_replay import resume_parser
    from test_root_role_wait import NOW, prepare
else:
    from tests.unit.test_joint_game_evidence import GRANT, MANIFEST, scope
    from tests.unit.test_joint_steam_supplement import PAGE
    from tests.unit.test_root_response_replay import resume_parser
    from tests.unit.test_root_role_wait import NOW, prepare


def queued_source() -> StoredProductCommand:
    selected = scope(("steam_store",), at=NOW)
    projection = project_steam_store_html(
        PAGE, steam_app_id=123456, expected_title="Clockwork Orchard", retrieved_at=NOW
    )
    provenance = SteamSupplement(
        steam_app_id=projection.steam_app_id,
        page_url=projection.canonical_source_url,
        received_at=NOW,
        content_sha256=digest(projection.canonical_dict()),
    )
    queued = QueuedSteamProjection.from_prepared(
        PreparedSteamSupplement(provenance, projection)
    )
    return StoredProductCommand(
        command=ReportJobCommand(
            identity=JointIdentityManifest(
                manifest_id=MANIFEST,
                scope=selected,
                verified_at=NOW,
                expires_at=NOW + timedelta(hours=1),
            ),
            report_language="en",
            steam_projection_sha256=digest(queued.model_dump(mode="json")),
        ),
        steam_projection=queued,
    )


@pytest.mark.parametrize("field", ["content_sha256", "received_at", "steam_app_id"])
def test_mismatching_supplement_provenance_cannot_resolve(field: str) -> None:
    queued = queued_source()
    assert isinstance(queued.command, ReportJobCommand)
    assert queued.steam_projection is not None
    selected = queued.command.identity.scope
    prepared = queued.steam_projection.prepared()
    changed = {
        "content_sha256": "7" * 64,
        "received_at": NOW + timedelta(seconds=1),
        "steam_app_id": 123457,
    }
    with pytest.raises(JointStop, match="identity_conflict"):
        project_joint_source(
            selected,
            "steam_store",
            prepared.projection,
            selected.use_versions[0],
            synthetic=True,
            supplement=prepared.provenance.model_copy(update={field: changed[field]}),
        )


@pytest.mark.parametrize("publish", [True, False])
def test_same_response_reconstructs_report_from_queued_source(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    publish: bool,
) -> None:
    original = queued_source()
    assert isinstance(original.command, ReportJobCommand)
    assert original.steam_projection is not None
    prepared = original.steam_projection.prepared()
    selected = original.command.identity.scope
    source = project_joint_source(
        selected,
        "steam_store",
        prepared.projection,
        selected.use_versions[0],
        synthetic=True,
        supplement=prepared.provenance,
    )
    outcomes = tuple(
        _outcome(
            stream,
            "substantive_evidence",
            requested=True,
            collected=source,
            started=NOW,
            ended=NOW,
            grant=GRANT,
            manifest=MANIFEST,
        )
        if stream == "steam_store"
        else _outcome(
            stream,
            "not_requested",
            requested=False,
            manifest=MANIFEST,
        )
        for stream in STREAMS
    )
    descriptor = JointDescriptor(scope=selected, steam_supplement=prepared.provenance)
    first, wire, ledger, clock = prepare(monkeypatch, (604, 2))
    original_create = wire.create

    def create(**request: Any) -> dict[str, Any]:
        if request["metadata"]["gml_stage"] == "extraction":
            capture = pending_extraction()
            assert capture is not None
            material = capture(first.window)
            assert all(isinstance(ref, str) for ref in material.facts)
            (tmp_path / "inputs.json").write_text(material.model_dump_json())
        pending = original_create(**request)
        payload = json.loads(request["input"])
        rows = payload.get("facts", payload.get("candidates"))
        choices = {row["fact_id"]: True for row in rows}
        decision = (
            {
                "selected_fact_ids": choices,
                "critic_selection": {"high": {}, "low": {}, "opinion": None},
            }
            if "facts" in payload
            else {"primary_fact_ids": choices}
        )
        wire.completed["output"][0]["content"][0]["text"] = json.dumps(decision)
        return pending

    monkeypatch.setattr(wire, "create", create)
    command_file = tmp_path / "command.json"
    command_file.write_bytes(original.encoded())
    product = ProductExecutionContext(
        first.window.owner_user_id, first.window.request_id, first.window.request_sha256
    )
    with (
        queued_root_command(original, product, first.window.deadline_at),
        pytest.raises(ProviderExecutionError),
    ):
        synthesize_joint(
            descriptor,
            (source,),
            outcomes,
            run_id=first.window.operation_id,
            generated_at=NOW,
            client=first,
            model="synthetic-model",
            provider="mock",
            before_stage=lambda: None,
        )
    assert isinstance(first.failure, ModelResponseWaitExpired)
    assert len(wire.requests) == 1 and ledger.spent == 0

    # Only the outcome rows from the exact model input are needed alongside the
    # already stored queue command. No copied source page or completed report.
    material = RootExtractionMaterial.model_validate_json(
        (tmp_path / "inputs.json").read_bytes()
    )
    reopened = StoredProductCommand.decode(command_file.read_bytes(), original.sha256)
    reopened.require_identity_current(NOW + timedelta(seconds=760))
    assert isinstance(reopened.command, ReportJobCommand)
    assert reopened.steam_projection is not None
    current_scope = reopened.command.identity.scope
    supplement = reopened.steam_projection.prepared()
    restored = project_joint_source(
        current_scope,
        "steam_store",
        supplement.projection,
        current_scope.use_versions[0],
        synthetic=True,
        supplement=supplement.provenance,
    )
    recovered_outcomes = material.outcomes
    client, replay, lookup = resume_parser(first, wire, ledger, clock, remaining=350)
    if not publish:
        observed = bound_observation(replay.leases[0].binding, lookup.value)
        assert observed is not None and observed.terminal
        saved = StoredRootExtraction(
            window=first.window, observation=observed, material=material
        )
        guard = Mock()
        with pytest.raises(ResearchCostUnavailable):
            client.recover_extraction(
                reopened,
                saved.model_copy(
                    update={
                        "observation": observed.model_copy(
                            update={"response_id": "resp_unrelated"}
                        )
                    }
                ),
                require_source_authority=guard,
            )
        with pytest.raises(ResearchCostUnavailable):
            first.recover_extraction(reopened, saved, require_source_authority=guard)
        guard.assert_not_called()
        with pytest.raises(JointStop):
            client.recover_extraction(
                reopened,
                saved.model_copy(
                    update={
                        "material": material.model_copy(
                            update={"command_sha256": "0" * 64}
                        )
                    }
                ),
                require_source_authority=guard,
            )
        guard.assert_not_called()
        extraction = client.recover_extraction(
            reopened, saved, require_source_authority=guard
        )
        assert extraction.selected_fact_ids == tuple(
            f.fact_id for f in restored.facts if f.model_eligible
        )
        assert guard.call_count == 2
        assert (
            len(lookup.calls) == 1 and len(wire.requests) == 1 and ledger.spent == 420
        )
        return
    result = synthesize_joint(
        JointDescriptor(scope=current_scope, steam_supplement=supplement.provenance),
        (restored,),
        recovered_outcomes,
        run_id=client.window.operation_id,
        generated_at=NOW + timedelta(seconds=760),
        client=client,
        model="synthetic-model",
        provider="mock",
        before_stage=lambda: None,
    )
    assert [row["metadata"]["gml_stage"] for row in wire.requests] == [
        "extraction",
        "synthesis",
    ]
    assert len(lookup.calls) == 1
    assert replay.read_attempt().stages[0].actual_units == 420 and ledger.spent == 840
    assert result.outcomes[2].authorized_dispatch_count == 0
    assert result.report.source_records == (source.source,)
    assert result.report.structured_facts == source.facts
    publication = prepare_automatic_report_publication(
        AutomaticReportHistorySaveRequest(
            operation=result.descriptor.operation,
            rendered_markdown=result.markdown,
            json_export=result,
            run_metadata=joint_run_metadata(result),
            operation_metadata=JointOperationMetadata(
                run_id=client.window.operation_id,
                manifest_id=MANIFEST,
                scope_sha256=current_scope.sha256,
            ),
            regeneration_descriptor=result.descriptor,
        )
    )
    validate_prepared_publication(publication)
    artifact = tmp_path / "recovered-report.json"
    artifact.write_bytes(publication.report_json_bytes)
    assert JointReportExport.model_validate_json(artifact.read_bytes()) == result

    # The supplement cannot stand in for another stream previously acquired.
    missing = tuple(
        recovered_outcomes[2].model_copy(update={"stream": "opencritic"})
        if row.stream == "opencritic"
        else row
        for row in recovered_outcomes
    )
    guard = Mock()
    with pytest.raises(JointStop, match="internal_contract"):
        synthesize_joint(
            descriptor,
            (restored,),
            missing,
            run_id=client.window.operation_id,
            generated_at=NOW,
            client=client,
            model="synthetic-model",
            provider="mock",
            before_stage=guard,
        )
    guard.assert_not_called()
    assert len(wire.requests) == 2 and len(lookup.calls) == 1


@pytest.mark.parametrize("retain", [True, False])
def test_recovery_respects_source_lifetime_and_original_worker_context(
    monkeypatch: pytest.MonkeyPatch,
    retain: bool,
) -> None:
    original = JointReportExport.model_validate_json(canonical("reader-boundaries"))
    client, _, _, _ = prepare(monkeypatch, (2, 2))
    window = client.window
    deadline = window.deadline_at + timedelta(minutes=15)
    selected = original.descriptor.scope
    uses = tuple(
        use.model_copy(
            update={"retention_until": deadline - timedelta(seconds=not retain)}
        )
        for use in selected.use_versions
    )
    selected = selected.model_copy(update={"use_versions": uses})
    command = StoredProductCommand(
        command=ReportJobCommand(
            identity=JointIdentityManifest(
                manifest_id=MANIFEST,
                scope=selected,
                verified_at=NOW,
                expires_at=NOW + timedelta(hours=1),
            ),
            report_language="en",
        )
    )
    descriptor = JointDescriptor(scope=selected)
    facts = tuple(f for f in original.report.structured_facts if f.model_eligible)
    context = ProductExecutionContext(
        window.owner_user_id, window.request_id, window.request_sha256
    )
    with (
        queued_root_command(command, context, deadline),
        extraction_registration(
            descriptor, facts, {"high": (), "low": ()}, original.outcomes
        ),
    ):
        capture = pending_extraction()
        if retain:
            assert capture is not None
            with pytest.raises(JointStop):
                capture(window.model_copy(update={"request_sha256": "0" * 64}))
            with pytest.raises(JointStop):
                capture(window.model_copy(update={"owner_user_id": MANIFEST}))
            retained = capture(window)
            assert retained.facts == facts
            assert retained.resolve(command, deadline=deadline)[1] == facts
            encoded = json.loads(retained.model_dump_json())
            assert set(encoded) == {
                "command_sha256",
                "facts",
                "outcomes",
                "critic_high",
                "critic_low",
            }
        else:
            assert capture is None
    assert pending_extraction() is None


def test_publication_requires_the_original_bound_source_artifact() -> None:
    raw = canonical("reader-boundaries")
    original = JointReportExport.model_validate_json(raw)
    descriptor = JointDescriptor(scope=original.descriptor.scope)
    owner = MANIFEST
    sha = hashlib.sha256(raw).hexdigest()
    now = original.report.generated_at
    deadline = now + timedelta(minutes=1)
    command = StoredProductCommand(
        command=ReportJobCommand(
            identity=JointIdentityManifest(
                manifest_id=MANIFEST,
                scope=descriptor.scope,
                verified_at=now,
                expires_at=now + timedelta(hours=1),
            ),
            parent=QueuedReportParent(
                report_id=original.report.report_id, original_sha256=sha
            ),
            report_language="en",
        )
    )
    parent = Mock(spec=OwnedAutomaticReportDetail)
    parent.report.owner_user_id = owner
    parent.report.report_id = original.report.report_id
    parent.report.report_family = "joint_game_evidence"
    parent.json_sha256, parent.report_json_bytes = sha, raw
    sources = immutable_sources(
        command,
        descriptor,
        original.outcomes,
        parent=parent,
        owner=owner,
        synthetic=None,
    )
    facts = tuple(f for s in sources for f in s.facts if f.model_eligible)

    def capture(rows: tuple[JointCollected, ...]) -> RootExtractionMaterial:
        return RootExtractionMaterial.capture(
            command,
            facts,
            {"high": (), "low": ()},
            original.outcomes,
            collected=rows,
            deadline=deadline,
            owner=owner,
            parent=parent,
        )

    material = capture(sources)
    assert material.publication_reference and all(
        isinstance(f, str) for f in material.facts
    )

    def restore(
        existing: OwnedAutomaticReportDetail | None,
    ) -> tuple[JointCollected, ...]:
        return material.resolve_publication(
            command,
            owner=owner,
            parent=existing,
            synthetic=sources[0].source.synthetic,
            deadline=deadline,
        )[1]

    assert restore(parent) == sources
    no_prices = tuple(
        replace(s, prices=None) if s.prices is not None else s for s in sources
    )
    assert no_prices != sources
    assert capture(no_prices).publication_reference is None
    with pytest.raises(JointStop, match="identity_conflict"):
        restore(None)
    parent.report_json_bytes = raw + b" "
    with pytest.raises(JointStop, match="identity_conflict"):
        restore(parent)
    parent.report_json_bytes = raw
    parent.report.owner_user_id = GRANT
    with pytest.raises(JointStop, match="identity_conflict"):
        restore(parent)


@pytest.mark.parametrize("missing", [None, "opencritic", "itad", "igdb", "wikidata"])
def test_all_fact_ids_cannot_substitute_for_a_missing_typed_original(
    missing: Stream | None,
) -> None:
    original = JointReportExport.model_validate_json(canonical("reader-boundaries"))
    assert original.critic_evidence is not None
    sources = tuple(
        JointCollected(
            source=row,
            facts=tuple(
                f
                for f in original.report.structured_facts
                if f.source_id == row.source_id
            ),
            partial=outcome.coverage == "partial",
            limitations=outcome.limitations,
            critic=original.critic_evidence.projection
            if row.stream == "opencritic" and missing != row.stream
            else None,
            prices=original.pricing
            if row.stream == "itad" and missing != row.stream
            else None,
            igdb=original.igdb_projection
            if row.stream == "igdb" and missing != row.stream
            else None,
            wikidata=original.wikidata_projection
            if row.stream == "wikidata" and missing != row.stream
            else None,
        )
        for row, outcome in zip(
            original.report.source_records, original.outcomes, strict=True
        )
    )

    class BeforeDispatch(Exception):
        pass

    boundary = Mock(side_effect=BeforeDispatch)
    with pytest.raises(JointStop if missing else BeforeDispatch):
        synthesize_joint(
            original.descriptor,
            sources,
            original.outcomes,
            run_id=MANIFEST,
            generated_at=original.report.generated_at,
            client=Mock(),
            model="synthetic-model",
            provider="mock",
            before_stage=boundary,
        )
    assert boundary.call_count == int(missing is None)


def test_fresh_collection_restores_exact_publication_fields() -> None:
    raw = canonical("reader-boundaries")
    original = JointReportExport.model_validate_json(raw)
    scope = original.descriptor.scope
    descriptor = JointDescriptor(scope=scope)
    now = original.report.generated_at
    deadline = now + timedelta(minutes=10)
    stored = StoredProductCommand(
        command=ReportJobCommand(
            identity=JointIdentityManifest(
                manifest_id=MANIFEST,
                scope=scope,
                verified_at=now,
                expires_at=now + timedelta(hours=1),
            ),
            report_language="en",
        )
    )
    # Use normalized inputs from the report fixture as if they were freshly collected.
    parent = Mock(spec=OwnedAutomaticReportDetail)
    parent.report.owner_user_id = MANIFEST
    parent.report.report_id = original.report.report_id
    parent.report.report_family = "joint_game_evidence"
    parent.json_sha256, parent.report_json_bytes = hashlib.sha256(raw).hexdigest(), raw
    with_parent = StoredProductCommand(
        command=stored.command.model_copy(
            update={
                "parent": QueuedReportParent(
                    report_id=parent.report.report_id,
                    original_sha256=parent.json_sha256,
                )
            }
        )
    )
    sources = immutable_sources(
        with_parent,
        descriptor,
        original.outcomes,
        synthetic=None,
        owner=MANIFEST,
        parent=parent,
    )
    facts = tuple(f for s in sources for f in s.facts if f.model_eligible)
    captured = RootExtractionMaterial.capture(
        stored,
        facts,
        {"high": (), "low": ()},
        original.outcomes,
        deadline=deadline,
        owner=MANIFEST,
        collected=sources,
    )
    assert captured.publication_reference and len(captured.publication_sources) == len(
        sources
    )
    saved = RootExtractionMaterial.model_validate_json(captured.model_dump_json())

    def restore(
        material: RootExtractionMaterial, owner: UUID = MANIFEST
    ) -> tuple[JointCollected, ...]:
        return material.resolve_publication(
            stored,
            owner=owner,
            parent=None,
            synthetic=sources[0].source.synthetic,
            deadline=deadline,
        )[1]

    assert sources == restore(saved)
    assert set(f.fact_id for f in facts).isdisjoint(
        f.fact_id for row in saved.publication_sources for f in row.display_facts
    )
    missing_parent = RootExtractionMaterial.capture(
        with_parent,
        facts,
        {"high": (), "low": ()},
        original.outcomes,
        deadline=deadline,
        owner=MANIFEST,
        collected=sources,
    )
    assert missing_parent.publication_reference is None
    assert not missing_parent.publication_sources
    first = saved.publication_sources[0]
    for denied in ({"display": False}, {"export": False}, {"retention_until": now}):
        updated_scope = scope.model_copy(
            update={
                "use_versions": tuple(
                    u.model_copy(update=denied)
                    if u.stream == first.source.stream
                    else u
                    for u in scope.use_versions
                )
            }
        )
        with pytest.raises(JointStop, match="use_policy"):
            first.resolve(updated_scope, original.outcomes[0], {}, deadline, True)
    with pytest.raises(JointStop, match="identity_conflict"):
        restore(saved, GRANT)
    with pytest.raises(JointStop, match="identity_conflict"):
        restore(
            saved.model_copy(
                update={"publication_sources": saved.publication_sources[:-1]}
            )
        )
