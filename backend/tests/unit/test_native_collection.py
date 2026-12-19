"""Exercise the ordinary isolated collectors up to their model boundary."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
from hashlib import sha256
from typing import TYPE_CHECKING
from unittest.mock import Mock
from uuid import UUID

import httpx
import pytest
from pydantic import AnyHttpUrl, SecretStr

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.research_reports.ids import create_research_object_id
from game_market_intel.research_reports.joint_contract import (
    JointDescriptor,
    JointScope,
    SourceOutcome,
    Stream,
)
from game_market_intel.research_reports.joint_projection import JointCollected
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.models import (
    ResearchObject,
    ResearchObjectInput,
)
from game_market_intel.research_reports.quality_pair.experiment_fresh import Collection
from game_market_intel.research_reports.root_publication_sources import (
    PublicationSource,
)
from game_market_intel.research_reports.strategy_inputs import StrategySourceGrant
from game_market_intel.services import experiment_native as native
from game_market_intel.services import joint_game_evidence as joint
from game_market_intel.services.experiment_capabilities import Plan, Register
from game_market_intel.sources.itad_history import project_history
from game_market_intel.sources.itad_history_contract import (
    HistoryRequest,
    HistorySnapshot,
)
from game_market_intel.storage.postgresql.joint_sources import JointRun
from tools.verification.itad_fixtures import KEY
from tools.verification.steam_store_fixtures import StoreFixture

if TYPE_CHECKING:
    import test_itad_history as history
    import test_joint_game_evidence as base
    from test_experiment_capabilities import declare, snapshot
    from test_joint_native_sources import selected
    from test_joint_neutral_identity import JointFixtures, NeutralAdmission
else:
    from tests.unit import test_itad_history as history
    from tests.unit import test_joint_game_evidence as base
    from tests.unit.test_experiment_capabilities import declare, snapshot
    from tests.unit.test_joint_native_sources import selected
    from tests.unit.test_joint_neutral_identity import JointFixtures, NeutralAdmission

AT = base.NOW + timedelta(seconds=1)


def scenario() -> Plan:
    return declare("steam-originals-v1", owner=base.OWNER, run=base.RUN)


def subject(title: str, app: int, streams: tuple[Stream, ...]) -> JointScope:
    template = selected()
    obj = ResearchObjectInput(
        title=title,
        canonical_source="Steam",
        canonical_source_id=str(app),
        canonical_url=AnyHttpUrl(f"https://store.steampowered.com/app/{app}/"),
        revision=1,
    )
    identity = ResearchObject(
        **obj.model_dump(), research_object_id=create_research_object_id(obj)
    )
    bindings = []
    for binding in template.bindings:
        if binding.stream not in streams:
            continue
        if binding.stream == "itad":
            edge = f"steam:{app}/itad:{binding.provider_id}"
            changes = dict(selected_title=title, evidence_references=(edge,))
        else:
            changes = dict(provider_id=str(app), evidence_references=(f"steam:{app}",))
        bindings.append(binding.model_copy(update=changes))
    return JointScope.model_validate(
        {
            **template.model_dump(),
            "research_object": identity,
            "bindings": tuple(bindings),
            "requested_streams": streams,
            "use_versions": base.scope(streams).use_versions,
            "review_strata": (
                "english_schinese_positive_negative_first20_keep4_web_api_v1"
            ),
        }
    )


class Collected(Exception):
    """Return the real projections before the ordinary synthesis call."""

    def __init__(
        self,
        descriptor: JointDescriptor,
        rows: tuple[JointCollected, ...],
        outcomes: tuple[SourceOutcome, ...],
        **unused: object,
    ) -> None:
        self.scope = descriptor
        self.rows = rows
        self.outcomes = outcomes


def collect(
    plan: Plan,
    *,
    archive: int | None = None,
    source_only: bool = False,
    ref_title: str | None = None,
    faults: dict[Stream, int] | None = None,
) -> Collection | JointReportExport | joint.JointInsufficientResult:
    streams = native.STEAM if archive else native.REQUIRED
    title = (
        (ref_title or f"Synthetic coast {archive}") if archive else plan.target.title
    )
    app = archive or plan.target.steam
    scope = subject(title, app, streams)
    fx = JointFixtures()
    fx.itad.title, fx.itad.app_id = title, app
    fx.itad.lookup["game"]["title"] = title
    fx.itad.info.update(title=title, appid=app)
    fx.store = StoreFixture(title, app + 1, app)
    fx.failures = faults or {}

    def transport(stream: Stream) -> httpx.MockTransport:
        assert stream in streams
        return fx.transport(stream)

    resources = joint.JointCollectorResources(
        configured_streams=streams,
        synthetic=True,
        transport_factory=transport,
        itad_key=None if archive else lambda: SecretStr(KEY),
    )
    assert resources.igdb_credentials is None
    admission = NeutralAdmission(scope)
    service = joint.JointGameEvidenceService(
        admission, resources, clock=lambda: base.NOW, auxiliary_conflicts=True
    )
    model = base.Model()
    run = UUID(int=app) if archive else plan.run
    providers = ("steam",) if archive else ("steam", "itad")
    with pytest.MonkeyPatch.context() as patch:
        for name in ("steam_store_product_page", "steam_user_reviews", "itad_prices"):
            clock = Mock(wraps=datetime)
            clock.now.return_value = base.NOW
            patch.setattr(f"game_market_intel.sources.{name}.datetime", clock)
        if not archive or source_only:

            def capture(
                descriptor: JointDescriptor,
                rows: tuple[JointCollected, ...],
                outcomes: tuple[SourceOutcome, ...],
                **unused: object,
            ) -> None:
                raise Collected(descriptor, rows, outcomes)

            patch.setattr(joint, "synthesize_joint", capture)
        try:
            with authorization_scope(base.proof()):
                result = asyncio.run(
                    service.generate(
                        JointRun(plan.owner, run, base.MANIFEST, scope.sha256),
                        base.manifest(scope),
                        dict.fromkeys(providers, base.GRANT),
                        model,
                        "synthetic-model",
                    )
                )
        except Collected as captured:
            assert (not archive or source_only) and not model.calls
            if archive:
                assert len(fx.requests) == 5
            assert all(stream in streams for stream, _, _ in fx.requests)
            return Collection(
                version="paired-collection-v1",
                owner=plan.owner,
                study=plan.study,
                sample=plan.target.sample,
                run=run,
                generated=base.NOW,
                descriptor=captured.scope,
                outcomes=captured.outcomes,
                sources=tuple(PublicationSource.capture(r) for r in captured.rows),
                eligible=tuple(
                    f for r in captured.rows for f in r.facts if f.model_eligible
                ),
                evidence=digest([plan.key, scope.sha256, "fixture receipts"]),
            )
    if isinstance(result, joint.JointInsufficientResult):
        assert not model.calls
    else:
        assert isinstance(result, JointReportExport) and archive
        assert result.igdb_projection is None and len(model.calls) == 2
    return result


def price_and_grants(
    data: Collection,
) -> tuple[HistorySnapshot, tuple[StrategySourceGrant, ...]]:
    price = data.sources[-1].prices
    assert price
    request = HistoryRequest(
        binding=price.binding,
        window_start=base.NOW - timedelta(days=365),
        window_end=base.NOW,
    )
    use = history.USE.model_copy(
        update=dict(
            request_sha256=request.sha256,
            expires_at=AT + timedelta(days=1),
            retention_until=AT + timedelta(days=2),
            model_metrics=True,
        )
    )
    grants = tuple(
        StrategySourceGrant(
            stream=u.stream,
            original_use_version=u.version,
            authorization_reference="synthetic comparison",
            model_text=u.model_text,
            model_metrics=u.model_metrics,
            storage=True,
            display=True,
            export=True,
            synthetic=True,
            expires_at=AT + timedelta(hours=4),
        )
        for u in data.descriptor.scope.use_versions
    )
    return project_history(history.body(), request, use, AT), grants


def example(plan: Plan) -> tuple[Collection, Register, native.Originals]:
    data = collect(plan)
    assert isinstance(data, Collection)
    pins = native.projections(plan, data)
    prices, grants = price_and_grants(data)
    pool = []
    # Prepare synthetic archives independently. Only the selected reports enter
    # the study. Preparation is never a permission to generate live references.
    archive = {}
    for index in range(5):
        report = collect(plan, archive=701901 + index)
        assert isinstance(report, JointReportExport)
        anchor = next(
            f.fact_id
            for f in report.report.structured_facts
            if f.model_eligible and f.stream == "steam_store"
        )
        key = report.report.report_id
        archive[key] = report.model_dump_json().encode()
        pool.append(
            native.Reference(
                steam=701901 + index,
                report_id=key,
                original=sha256(archive[key]).hexdigest(),
                review=digest(["screen", index]),
                features=(digest("shared" if index < 4 else "different"),),
                anchors=(anchor,),
            )
        )
    originals = native.Originals(
        version="native-originals-v1",
        plan=plan.key,
        target_features=(digest("shared"),),
        target_anchors=(
            next(f.fact_id for f in data.eligible if f.stream == "steam_store"),
        ),
        reports=(),
        pool=tuple(pool),
        grants=grants,
        history=prices,
    )
    reports = tuple(
        JointReportExport.model_validate_json(archive[key])
        for key, _, keep in originals.rank(plan)
        if keep
    )
    originals = originals.model_copy(update={"reports": reports})
    pins["comparisons"] = originals.catalog
    pins["history"] = originals.history.sha256
    return data, snapshot(plan, pins, AT), originals


@pytest.mark.parametrize("status", [401, 403, 429, 503])
@pytest.mark.parametrize("failed", native.REQUIRED)
def test_preserve_siblings_without_partial_pair(failed: Stream, status: int) -> None:
    plan = scenario()
    data = collect(plan, faults={failed: status})
    assert isinstance(data, Collection)
    assert {r.source.stream for r in data.sources} == set(native.REQUIRED) - {failed}
    assert all(f.stream != failed for f in data.eligible)
    with pytest.raises(ValueError):
        native.projections(plan, data)


def test_no_substantive_source() -> None:
    assert isinstance(
        collect(scenario(), faults=dict.fromkeys(native.REQUIRED, 503)),
        joint.JointInsufficientResult,
    )


def test_eligible_material_before_model() -> None:
    plan = scenario()
    data, book, originals = example(plan)
    originals.require(plan, data, book, approved=plan.key, current=book.key, at=AT)
    selected = originals.select(plan, AT)
    assert len(originals.reports) == 3
    assert [item[1:] for item in selected] == [
        (1, True),
        (1, True),
        (1, True),
        (1, False),  # Below the three-report cutoff.
        (0, False),
    ]


def test_native_originals_reject_changed_scope_time_receipts_and_catalog() -> None:
    plan = scenario()
    data, book, originals = example(plan)

    def require(
        bundle: native.Originals = originals,
        saved: Collection = data,
        journal: Register = book,
        at: datetime = AT,
    ) -> None:
        bundle.require(
            plan, saved, journal, approved=plan.key, current=journal.key, at=at
        )

    require(native.Originals.model_validate_json(originals.model_dump_json()))
    with pytest.raises(ValueError):
        require(at=AT + timedelta(seconds=121))
    for field in ("study", "owner", "sample", "run"):
        with pytest.raises(ValueError):
            require(saved=data.model_copy(update={field: UUID(int=995)}))
    for index, outcome in enumerate(data.outcomes):
        if outcome.requested:
            rows = list(data.outcomes)
            rows[index] = outcome.model_copy(update={"observed_response_count": 0})
            with pytest.raises(ValueError):
                changed = data.model_copy(update={"outcomes": tuple(rows)})
                native.projections(plan, changed)
    with pytest.raises(ValueError):
        require(journal=book.model_copy(update={"active": book.active[:-1]}))
    with pytest.raises(ValueError):
        require(journal=book.model_copy(update={"entries": book.entries[:-1]}))
    with pytest.raises(ValueError):
        require(bundle=originals.model_copy(update={"target_anchors": ("other",)}))
    with pytest.raises(ValueError):
        originals.model_copy(update={"reports": originals.reports[:-1]}).select(
            plan, AT
        )
    with pytest.raises(ValueError):
        originals.model_copy(update={"target_features": (digest("absent"),)}).rank(plan)
    duplicate = (originals.pool[0], originals.pool[0])
    with pytest.raises(ValueError):
        originals.model_copy(update={"pool": duplicate}).rank(plan)
    for key in ("display", "export", "storage", "synthetic"):
        invalid = originals.grants[0].model_copy(update={key: False})
        altered = (invalid, *originals.grants[1:])
        with pytest.raises(ValueError):
            originals.model_copy(update={"grants": altered}).select(plan, AT)
    reversed_order = tuple(reversed(originals.reports))
    with pytest.raises(ValueError):
        originals.model_copy(update={"reports": reversed_order}).select(plan, AT)
