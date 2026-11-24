"""Saved-root web discovery preparation; synthetic reports and no provider I/O."""

from __future__ import annotations

import hashlib
import json
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    SessionAuthorizationRequired,
)
from game_market_intel.product_job_checkpoint import (
    ProductJobCheckpoint,
    ProductPhaseReference,
)
from game_market_intel.product_job_execution import ProductJobExecution
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.automatic_collection_plan import (
    bind_target_collection,
)
from game_market_intel.research_reports.automatic_news_inputs import AutomaticNewsInput
from game_market_intel.research_reports.automatic_official_web_search import (
    WEB_SEARCH_WINDOW_SECONDS,
    PreparedOfficialWebSearch,
    prepare_official_web_search,
)
from game_market_intel.research_reports.automatic_research_plan import (
    compile_research_plan,
)
from game_market_intel.research_reports.joint_contract import JointDescriptor
from game_market_intel.research_reports.joint_projection import project_joint_source
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.joint_synthesis import synthesize_joint
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
)
from game_market_intel.research_reports.official_web_daily import (
    apply_official_web_journal,
)
from game_market_intel.research_reports.official_web_search_custody import (
    derive_official_web_search,
)
from game_market_intel.research_reports.uniform_research_policy import (
    CollectionPermission,
    UniformResearchPolicy,
)
from game_market_intel.services.official_web_source_turns import WEB_SERVICE_SECONDS
from game_market_intel.services.source_budgets import SOURCE_WAIT_SECONDS
from game_market_intel.sources.official_web_request import OfficialWebSearch
from game_market_intel.sources.official_web_source import OfficialWebExecutionExpired
from game_market_intel.sources.wikidata_game_profile import ProjectedWikidataGameProfile
from tools.verification.strategy_fixtures import OriginalModel, originals

if TYPE_CHECKING:
    from test_automatic_official_web_planning import product, web_policy
    from test_automatic_research_planning import context
    from test_commercial_product_phases import checkpoint
    from test_official_web_identity import material
    from test_research_cost_policy import synthetic_policy
    from test_strategy_core import NOW
else:
    from tests.unit.test_automatic_official_web_planning import product, web_policy
    from tests.unit.test_automatic_research_planning import context
    from tests.unit.test_commercial_product_phases import checkpoint
    from tests.unit.test_official_web_identity import material
    from tests.unit.test_research_cost_policy import synthetic_policy
    from tests.unit.test_strategy_core import NOW

type Case = tuple[
    AutomaticNewsInput, ProductJobQuote, ProductJobCheckpoint, ProductJobExecution
]


def original(urls: tuple[str, ...] | None) -> bytes:
    if urls is None:
        return originals(NOW)[0]
    scope, _, projection = material(urls)
    scope = scope.model_copy(
        update={
            "use_versions": tuple(
                row.model_copy(update={"retention_until": None})
                for row in scope.use_versions
            )
        }
    )
    source = ProjectedWikidataGameProfile(
        qid=projection.qid,
        title=projection.canonical_title,
        title_language=projection.canonical_title_language,
        canonical_url=projection.canonical_url,
        retrieved_at=NOW,
        content_text=json.dumps(projection.canonical_dict(), ensure_ascii=False),
        structured_projection=projection,
        limitation_events=(),
        title_candidates=(projection.canonical_title,),
    )
    collected = project_joint_source(
        scope, "wikidata", source, scope.use_versions[0], synthetic=True
    )
    template = JointReportExport.model_validate_json(originals(NOW)[0])
    acquired = template.outcomes[0]
    excluded = next(row for row in template.outcomes if not row.requested)
    outcomes = tuple(
        (acquired if row.stream == "wikidata" else excluded).model_copy(
            update={"stream": row.stream}
        )
        for row in template.outcomes
    )
    report = synthesize_joint(
        JointDescriptor(scope=scope),
        (collected,),
        outcomes,
        run_id=UUID(int=4300),
        generated_at=NOW,
        client=OriginalModel(),
        model="synthetic-model",
        provider="mock",
        before_stage=lambda: None,
    )
    return report.model_dump_json().encode()


def case(
    urls: tuple[str, ...] | None = ("https://studio.example.com/game",),
    *,
    owner: int = 1,
    page_permission: CollectionPermission | None = None,
    assessed_budget: bool = False,
    accounting_wait: bool = False,
    selected_sites: bool = False,
    origin_verifications: tuple[dict[str, Any], ...] | None = None,
    origin_refresh: tuple[dict[str, Any], ...] = (),
    fund_events: bool = False,
    saved_original: bytes | None = None,
) -> Case:
    raw = original(urls) if saved_original is None else saved_original
    root = JointReportExport.model_validate_json(raw)
    data = web_policy(comparisons=0).model_dump()
    if selected_sites:
        data["official_web"]["host_sources"] = "selected-game-official-sites-v2"
    if origin_verifications is not None:
        data["official_web"]["host_sources"] = "verified-official-sites-v3"
        data["official_web"]["origin_verifications"] = origin_verifications
    if origin_refresh:
        data["official_web"]["origin_refresh"] = origin_refresh
    if fund_events:
        data["official_web"]["event_model_funding"] = "full-source-reservation-v1"
    if accounting_wait:
        data["official_web"]["accounting_wait"] = "official-web-accounting-wait-v1"
    if assessed_budget:
        for field in ("search_quote", "extract_quote"):
            data["official_web"][field]["budget_accounting"] = (
                "matched-log-full-reservation-v1"
            )
    if page_permission is not None:
        data["official_web"]["page_permission"] = page_permission.model_dump()
    data.update(
        profile_permission=None,
        history_permission=None,
        source_charge=None,
        maximum_comparisons=0,
    )
    data["news"]["maximum_subjects"] = 1
    policy = UniformResearchPolicy.model_validate(data)
    ctx = context(owner)
    authorization = BusinessSessionAuthorization(
        ctx.owner_user_id,
        UUID(int=700 + owner),
        b"s" * 32,
        NOW + timedelta(hours=2),
    )
    execution = compile_research_plan(
        policy,
        ctx,
        root.descriptor.scope.research_object,
        synthetic_policy(),
        translation_cost=None,
        authorization=authorization,
        now=NOW,
    )
    attempt = product(execution)
    for stage in ("extraction", "synthesis"):
        assert stage in {"extraction", "synthesis"}
        attempt = attempt.dispatch(stage, NOW).settle(stage, 1, NOW)
    attempt = attempt.bind_original(
        root.report.report_id, hashlib.sha256(raw).hexdigest(), NOW
    )
    quote = ProductJobQuote.automatic(execution)
    cp = checkpoint(execution, prefix=2)
    assert attempt.original is not None
    cp = cp.model_copy(
        update={
            "completed": (
                cp.completed[0],
                cp.completed[1].model_copy(
                    update={
                        "reference": ProductPhaseReference(
                            kind="original",
                            report_id=root.report.report_id,
                            content_sha256=attempt.original.content_sha256,
                        )
                    }
                ),
            )
        }
    )
    target = bind_target_collection(
        execution,
        ctx,
        policy,
        report_id=root.report.report_id,
        original_sha256=attempt.original.content_sha256,
        original_bytes=raw,
        now=NOW + timedelta(seconds=20),
    )
    assert target.plan is None
    captured = AutomaticNewsInput(
        execution,
        attempt,
        raw,
        target,
        UUID(int=900),
        None,
        None,
        None,
        None,
        None,
    )
    return (
        captured,
        quote,
        cp,
        ProductJobExecution(ctx, UUID(int=901), 7, authorization),
    )


def prepare(
    value: Case, *, elapsed: int = 1, **changes: Any
) -> PreparedOfficialWebSearch:
    captured, quote, cp, worker = value
    assert cp.current is not None
    args: dict[str, Any] = dict(
        captured=captured,
        context=worker.product,
        current_policy=captured.execution.policy,
        quote=quote,
        checkpoint=cp,
        worker=worker,
        now=cp.current.started_at + timedelta(seconds=elapsed),
    )
    return prepare_official_web_search(**(args | changes))


@pytest.mark.parametrize("owner", [1, 2, 99999])
def test_saved_identity_and_original_clock_bind_each_eligible_account(
    owner: int,
) -> None:
    value = case(owner=owner)
    captured, _, cp, worker = value
    before = (
        captured.original_bytes,
        captured.attempt.model_dump_json(),
        cp.model_dump_json(),
    )
    first, delayed = prepare(value), prepare(value, elapsed=90)
    assert first == delayed and first.omission is None and first.binding is not None
    binding = first.binding
    assert cp.current is not None
    assert binding.created_at == cp.current.started_at
    assert binding.deadline_at == cp.current.started_at + timedelta(seconds=120)
    assert binding.context == worker.product
    assert binding.worker_id == worker.worker_id and binding.fence == 7
    assert binding.session_id == worker.authorization.session
    assert isinstance(binding.request, OfficialWebSearch)
    assert binding.request.scope.official_hosts == ("studio.example.com",)
    assert binding.page_permissions == ()
    assert not binding.provider_permission.model_text
    assert (
        not binding.provider_permission.display
        and not binding.provider_permission.export
    )
    web = captured.execution.policy.official_web
    assert web is not None and binding.supplier_quote == web.search_quote
    assert before == (
        captured.original_bytes,
        captured.attempt.model_dump_json(),
        cp.model_dump_json(),
    )
    assert "credential_digest" not in binding.model_dump_json()
    assert WEB_SEARCH_WINDOW_SECONDS == SOURCE_WAIT_SECONDS + WEB_SERVICE_SECONDS


@pytest.mark.parametrize(
    "urls,reason",
    [
        (None, "metadata_unavailable"),
        ((), "no_eligible_official_host"),
        (("https://127.0.0.1/",), "no_eligible_official_host"),
    ],
)
def test_absent_official_hosts_are_a_local_omission_not_a_new_search(
    urls: tuple[str, ...] | None,
    reason: str,
) -> None:
    value = case(urls)
    before = value[0].attempt.model_dump_json()
    result = prepare(value)
    assert result.binding is None and result.omission == reason
    assert value[0].attempt.model_dump_json() == before


@pytest.mark.parametrize("elapsed", [120, 121])
def test_delayed_entry_cannot_restart_search_window(elapsed: int) -> None:
    with pytest.raises(OfficialWebExecutionExpired):
        prepare(case(), elapsed=elapsed)


@pytest.mark.parametrize(
    "fault",
    [
        "original_bytes",
        "policy",
        "quote",
        "context",
        "phase",
        "future",
        "missing_risk",
        "cancelled",
        "short_session",
    ],
)
def test_frozen_custody_and_protection_failures_never_become_source_omissions(
    fault: str,
) -> None:
    value = case()
    captured, quote, cp, worker = value
    changes: dict[str, Any] = {}
    if fault == "original_bytes":
        changes["captured"] = replace(
            captured, original_bytes=captured.original_bytes + b" "
        )
    elif fault == "policy":
        changes["current_policy"] = captured.execution.policy.model_copy(
            update={"revision": 999}
        )
    elif fault == "quote":
        changes["quote"] = quote.model_copy(update={"request_sha256": "f" * 64})
    elif fault == "context":
        changes["context"] = context(2)
    elif fault == "phase":
        changes["checkpoint"] = cp.model_copy(update={"current": None})
    elif fault == "future":
        assert cp.current is not None
        changes["now"] = cp.current.started_at - timedelta(microseconds=1)
    elif fault == "missing_risk":
        changes["captured"] = replace(
            captured, attempt=captured.attempt.model_copy(update={"source_charges": ()})
        )
    elif fault == "cancelled":
        charges = captured.attempt.source_charges
        changes["captured"] = replace(
            captured,
            attempt=captured.attempt.model_copy(
                update={
                    "source_charges": (charges[0].cancel_unused(NOW), charges[1]),
                }
            ),
        )
    else:
        assert cp.current is not None
        changes["worker"] = replace(
            worker,
            authorization=replace(
                worker.authorization,
                deadline=cp.current.started_at + timedelta(seconds=119),
            ),
        )
    with pytest.raises((ValueError, SessionAuthorizationRequired)):
        prepare(value, **changes)


def test_selected_site_only_enters_new_frozen_search_and_replays_identically() -> None:
    root = json.loads(original(None))
    source = next(
        row for row in root["report"]["source_records"] if row["stream"] == "igdb"
    )
    root["official_site_records"] = [
        {
            "stream": "igdb",
            "provider_source_id": source["provider_source_id"],
            "source_id": source["source_id"],
            "values": [
                {"url": "https://studio.example.org/game", "locator": "/websites/1/url"}
            ],
        }
    ]
    raw = json.dumps(root).encode()
    legacy = case(saved_original=raw)
    assert prepare(legacy).binding is None
    value = case(saved_original=raw, selected_sites=True)
    captured, quote, cp, worker = value
    binding = prepare(value).binding
    assert binding is not None and isinstance(binding.request, OfficialWebSearch)
    assert binding.request.scope.official_hosts == ("studio.example.org",)
    assert binding.page_permissions == ()
    assert cp.current is not None
    replay = derive_official_web_search(
        captured,
        worker.product,
        captured.execution.policy,
        quote,
        cp,
        session_id=binding.session_id,
        worker_id=binding.worker_id,
        fence=binding.fence,
        now=cp.current.started_at,
    )
    assert replay.binding == binding
    assert captured.original_bytes == raw
    assert len(captured.attempt.source_charges) == len(legacy[0].attempt.source_charges)
    with pytest.raises(ValueError):
        prepare(value, captured=replace(captured, original_bytes=original(None)))


def test_already_registered_search_requires_journal_recovery() -> None:
    value = case()
    result = prepare(value)
    assert result.binding is not None
    journal = OfficialWebCollectionRecord(
        binding=result.binding,
        revision=1,
        state="reserved",
        updated_at=result.binding.created_at,
    )
    captured = value[0]
    attempt = apply_official_web_journal(
        captured.attempt,
        journal,
        policy_sha256=captured.execution.policy.sha256,
        now=journal.updated_at,
    )
    with pytest.raises(ValueError, match="requires recovery"):
        prepare(value, captured=replace(captured, attempt=attempt))
