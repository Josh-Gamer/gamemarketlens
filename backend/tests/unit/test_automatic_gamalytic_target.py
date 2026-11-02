"""Synthetic target-binding previews; no SQL, worker or supplier authority."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any, Literal
from uuid import UUID

import pytest
from pydantic import ValidationError

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    SessionAuthorizationRequired,
)
from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.product_job_checkpoint import ProductJobCheckpoint
from game_market_intel.product_job_commands import (
    ReportJobCommand,
    StoredProductCommand,
)
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.automatic_gamalytic_target import (
    AutomaticGamalyticTarget,
    bind_gamalytic_target,
)
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
    compile_research_plan,
)
from game_market_intel.research_reports.joint_contract import (
    JointIdentityManifest,
    JointScope,
    JointStop,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.purchase_selection import SteamPurchaseSelection
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)
from game_market_intel.sources.steam_purchase import SteamPurchaseProduct

if TYPE_CHECKING:
    from test_automatic_news_planning import attempt, root_finished
    from test_commercial_product_phases import checkpoint, commercial_policy
    from test_edition_inherited_report import admission as inherited_admission
    from test_joint_game_evidence import scope
    from test_joint_neutral_identity import neutral_scope
    from test_research_cost_policy import synthetic_policy
    from test_steam_edition import edition
    from test_strategy_core import NOW
else:
    from tests.unit.test_automatic_news_planning import attempt, root_finished
    from tests.unit.test_commercial_product_phases import checkpoint, commercial_policy
    from tests.unit.test_edition_inherited_report import (
        admission as inherited_admission,
    )
    from tests.unit.test_joint_game_evidence import scope
    from tests.unit.test_joint_neutral_identity import neutral_scope
    from tests.unit.test_research_cost_policy import synthetic_policy
    from tests.unit.test_steam_edition import edition
    from tests.unit.test_strategy_core import NOW


@dataclass(frozen=True)
class Inputs:
    execution: AutomaticResearchPlan
    context: ProductExecutionContext
    current_policy: UniformResearchPolicy
    attempt: ProductAttempt
    quote: ProductJobQuote
    checkpoint: ProductJobCheckpoint
    stored: StoredProductCommand
    authorization: BusinessSessionAuthorization | None

    def bind(self, *, at: datetime = NOW) -> AutomaticGamalyticTarget:
        return bind_gamalytic_target(
            self.execution,
            self.context,
            self.current_policy,
            self.attempt,
            self.quote,
            self.checkpoint,
            self.stored,
            authorization=self.authorization,
            now=at,
        )


def inputs(
    selected: JointScope | None = None,
    *,
    policy: UniformResearchPolicy | None = None,
    owner: int = 1,
    request: int = 100,
    translate: bool = False,
) -> Inputs:
    selected = scope(("igdb", "steam_store"), at=NOW) if selected is None else selected
    policy = commercial_policy() if policy is None else policy
    manifest = JointIdentityManifest(
        manifest_id=UUID(int=300),
        scope=selected,
        verified_at=NOW,
        expires_at=NOW + timedelta(hours=1),
    )
    stored = StoredProductCommand(
        command=ReportJobCommand(
            identity=manifest, report_language="zh-CN" if translate else None
        )
    )
    context = ProductExecutionContext(UUID(int=owner), UUID(int=request), "a" * 64)
    authorization = BusinessSessionAuthorization(
        context.owner_user_id, UUID(int=400), b"s" * 32, NOW + timedelta(hours=2)
    )
    execution = compile_research_plan(
        policy,
        context,
        selected.research_object,
        synthetic_policy(),
        translation_cost=(
            synthetic_policy(version="synthetic-language", translation_output=128)
            if translate
            else None
        ),
        authorization=authorization,
        now=NOW,
    )
    return Inputs(
        execution,
        context,
        policy,
        attempt(execution),
        ProductJobQuote.automatic(execution),
        checkpoint(execution),
        stored,
        authorization,
    )


def changed_scope(selected: JointScope, stream: str, **changes: Any) -> JointScope:
    return JointScope.model_validate(
        {
            **selected.model_dump(),
            "bindings": tuple(
                {**row.model_dump(), **changes}
                if row.stream == stream
                else row.model_dump()
                for row in selected.bindings
            ),
        }
    )


def changed_manifest(case: Inputs, **changes: Any) -> Inputs:
    assert isinstance(case.stored.command, ReportJobCommand)
    manifest = JointIdentityManifest.model_validate(
        {**case.stored.command.identity.model_dump(), **changes}
    )
    stored = StoredProductCommand(
        command=ReportJobCommand.model_validate(
            {**case.stored.command.model_dump(), "identity": manifest}
        )
    )
    return replace(case, stored=stored)


@pytest.mark.parametrize("translate", [False, True])
def test_target_uses_owned_steam_game_without_supplement(translate: bool) -> None:
    case = inputs(translate=translate)
    result = case.bind()
    call = result.collection
    assert call is not None and result.omission is None
    assert result.execution_sha256 == case.execution.sha256
    assert result.command_sha256 == case.stored.sha256
    assert call.context == case.context
    assert call.policy_sha256 == case.current_policy.sha256
    assert call.identity_sha256 == result.identity_sha256
    assert call.operation_id == result.operation_id and result.operation_id.int
    assert call.request.subject_id == "subject-0"
    assert call.request.steam_app_id == 123456
    assert result.metric_scope == "steam_game"
    assert result.purchase_option_not_measured is False
    assert case.stored.steam_projection is None
    assert case.attempt.original is None
    assert case.attempt.closed_at is None
    assert all(stage.state == "planned" for stage in case.attempt.stages)
    assert result.phase.started_at == call.created_at == NOW
    assert result.phase.deadline_at == NOW + timedelta(seconds=150)
    assert call.deadline_at == NOW + timedelta(seconds=120)
    assert (
        AutomaticGamalyticTarget.model_validate_json(result.model_dump_json()) == result
    )


@pytest.mark.parametrize("kind", ["base_game", "remake", "remaster", "port"])
def test_standalone_canonical_types_keep_the_bound_steam_app(kind: str) -> None:
    selected = changed_scope(scope(at=NOW), "igdb", game_type=kind)
    result = inputs(selected).bind()
    assert result.collection is not None
    assert result.collection.request.steam_app_id == 123456


@pytest.mark.parametrize("source", ["Steam", "Wikidata"])
def test_neutral_entry_does_not_require_igdb(
    source: Literal["Steam", "Wikidata"],
) -> None:
    selected = neutral_scope(source)
    if source == "Wikidata":
        steam = next(
            row for row in scope(at=NOW).bindings if row.stream == "steam_store"
        )
        selected = JointScope.model_validate(
            {**selected.model_dump(), "bindings": (*selected.bindings, steam)}
        )
    assert not any(row.stream == "igdb" for row in selected.bindings)
    result = inputs(selected).bind()
    assert result.collection is not None
    assert result.collection.request.steam_app_id == 123456


def test_target_permission_is_independent_of_igdb_collection() -> None:
    policy = commercial_policy(0, without_collection=True)
    assert policy.profile_permission is None and policy.history_permission is None
    case = inputs(policy=policy)
    result = case.bind()
    assert result.collection is not None and policy.gamalytic is not None
    assert result.collection.permission == case.execution.collection_permission(
        "gamalytic"
    )
    assert (
        result.collection.supplier_allowance_sha256
        == policy.gamalytic.supplier_allowance_sha256
    )


def test_purchase_selection_never_substitutes_package_for_game() -> None:
    selected = scope(("steam_store",), at=NOW)
    selection = SteamPurchaseSelection(
        base_app_id=123456,
        product=SteamPurchaseProduct(kind="bundle", product_id=700),
        title="Synthetic Complete Set",
        included_app_ids=(101, 123456),
        own_addon_app_ids=(101,),
        verified_at=NOW,
    )
    selected = JointScope.model_validate(
        {**selected.model_dump(), "purchase_selection": selection}
    )
    result = inputs(selected).bind()
    assert result.purchase_option_not_measured is True
    assert result.metric_scope == "steam_game"
    assert result.collection is not None
    assert result.collection.request.steam_app_id == 123456
    assert result.collection.request.steam_app_id != selection.product.product_id


@pytest.mark.parametrize(
    "reason",
    [
        "missing_steam_identity",
        "inherited_base_identity",
        "selected_edition_identity",
        "non_game_identity",
        "unqualified_steam_identity",
    ],
)
def test_identity_omission_is_explicit_and_has_a_stable_operation(reason: str) -> None:
    selected = scope(at=NOW)
    if reason == "missing_steam_identity":
        selected = JointScope.model_validate(
            {
                **selected.model_dump(),
                "bindings": tuple(
                    row for row in selected.bindings if row.stream != "steam_store"
                ),
            }
        )
    elif reason == "inherited_base_identity":
        selected = inherited_admission().scope
    elif reason == "selected_edition_identity":
        selected = changed_scope(
            selected, "igdb", game_type="version", edition="selected_edition"
        )
    elif reason == "non_game_identity":
        selected = changed_scope(selected, "igdb", game_type="dlc")
    else:
        selected = changed_scope(selected, "steam_store", game_type="unknown")
    case = inputs(selected)
    result = case.bind()
    assert result.collection is None and result.omission == reason
    assert result.operation_id.int and result.phase.phase == "commercial_target"
    assert result == case.bind(at=NOW + timedelta(seconds=20))
    assert all(stage.state == "planned" for stage in case.attempt.stages)


def test_later_steam_edition_cannot_replace_selected_main_game() -> None:
    selected = scope(at=NOW)
    proof = edition()
    for stream in ("steam_store", "steam_reviews"):
        selected = changed_scope(
            selected, stream, evidence_references=proof.evidence_references
        )
    selected = JointScope.model_validate(
        {**selected.model_dump(), "steam_edition": proof}
    )
    result = inputs(selected).bind()
    assert result.collection is None
    assert result.omission == "selected_edition_identity"


@pytest.mark.parametrize("kind", ["unknown", "expanded_game", "standalone_expansion"])
def test_other_canonical_types_do_not_borrow_base_game_metrics(kind: str) -> None:
    result = inputs(changed_scope(scope(at=NOW), "igdb", game_type=kind)).bind()
    assert result.omission == "non_game_identity" and result.collection is None


def test_rehydrate_and_reauthenticate_do_not_restart_the_call_clock() -> None:
    case = inputs()
    first = case.bind()
    assert case.authorization is not None
    reopened = replace(
        case,
        execution=AutomaticResearchPlan.model_validate_json(
            case.execution.model_dump_json()
        ),
        checkpoint=ProductJobCheckpoint.model_validate_json(
            case.checkpoint.model_dump_json()
        ),
        stored=StoredProductCommand.decode(case.stored.encoded(), case.stored.sha256),
        authorization=replace(case.authorization, session=UUID(int=401)),
    )
    assert reopened.bind(at=NOW + timedelta(seconds=80)) == first
    assert reopened.bind(at=NOW + timedelta(seconds=80)).sha256 == first.sha256
    assert inputs(request=101).bind().operation_id != first.operation_id
    assert inputs(owner=2).bind().operation_id != first.operation_id


def test_save_reserve_can_read_preview_but_cannot_dispatch() -> None:
    case = inputs()
    result = case.bind(at=NOW + timedelta(seconds=120))
    assert result == case.bind(at=NOW + timedelta(seconds=149))
    call = result.collection
    assert call is not None
    with pytest.raises(ValueError, match="current authority"):
        call.require_current(
            case.context,
            parent_execution_sha256=case.execution.sha256,
            policy_sha256=case.current_policy.sha256,
            identity_sha256=result.identity_sha256,
            supplier_allowance_sha256=call.supplier_allowance_sha256,
            permission=call.permission,
            authorization=case.authorization,
            now=NOW + timedelta(seconds=120),
        )


@pytest.mark.parametrize("seconds", [-1, 150, 151])
def test_target_rejects_time_outside_first_entry(seconds: int) -> None:
    with pytest.raises(ValueError):
        inputs().bind(at=NOW + timedelta(seconds=seconds))


@pytest.mark.parametrize("reason", ["missing", "owner", "absolute", "idle"])
def test_session_must_cover_the_whole_phase(reason: str) -> None:
    case = inputs()
    proof = case.authorization
    assert proof is not None
    if reason == "missing":
        proof = None
    elif reason == "owner":
        proof = replace(proof, owner=UUID(int=2))
    elif reason == "absolute":
        proof = replace(proof, deadline=NOW + timedelta(seconds=149))
    else:
        proof = replace(proof, idle_deadline=NOW + timedelta(seconds=149))
    with pytest.raises(SessionAuthorizationRequired):
        replace(case, authorization=proof).bind()


@pytest.mark.parametrize("reason", ["revoked", "expired", "short", "late"])
def test_manifest_failures_are_not_silent_source_omissions(reason: str) -> None:
    case = inputs()
    at = NOW
    if reason == "revoked":
        case = changed_manifest(case, revoked=True)
    elif reason == "expired":
        case = changed_manifest(
            case,
            verified_at=NOW - timedelta(hours=1),
            expires_at=NOW,
        )
    elif reason == "short":
        case = changed_manifest(case, expires_at=NOW + timedelta(seconds=149))
    else:
        case = changed_manifest(case, verified_at=NOW + timedelta(seconds=1))
        at += timedelta(seconds=2)
    with pytest.raises((JointStop, ValueError)):
        case.bind(at=at)


@pytest.mark.parametrize(
    "part",
    [
        "owner",
        "request",
        "request_hash",
        "policy",
        "attempt",
        "quote",
        "checkpoint",
        "selected_object",
        "language",
    ],
)
def test_cross_binding_tampering_is_rejected(part: str) -> None:
    case = inputs()
    if part in {"owner", "request", "request_hash"}:
        case = replace(
            case,
            context=ProductExecutionContext(
                UUID(int=2) if part == "owner" else case.context.owner_user_id,
                UUID(int=101) if part == "request" else case.context.attempt_id,
                "b" * 64 if part == "request_hash" else case.context.request_sha256,
            ),
        )
    elif part == "policy":
        case = replace(
            case,
            current_policy=case.current_policy.model_copy(update={"revision": 2}),
        )
    elif part == "attempt":
        case = replace(
            case, attempt=case.attempt.model_copy(update={"attempt_id": UUID(int=101)})
        )
    elif part == "quote":
        case = replace(
            case,
            quote=case.quote.model_copy(update={"selected_object_sha256": "b" * 64}),
        )
    elif part == "checkpoint":
        case = replace(
            case,
            checkpoint=case.checkpoint.model_copy(update={"plan_sha256": "b" * 64}),
        )
    elif part == "selected_object":
        case = changed_manifest(case, scope=neutral_scope("Steam"))
    else:
        assert isinstance(case.stored.command, ReportJobCommand)
        case = replace(
            case,
            stored=StoredProductCommand(
                command=case.stored.command.model_copy(
                    update={"report_language": "zh-CN"}
                )
            ),
        )
    with pytest.raises(ValueError):
        case.bind()


@pytest.mark.parametrize(
    "state", ["dispatched", "saved", "closed", "unentered", "next"]
)
def test_only_untouched_first_phase_can_create_target_preview(state: str) -> None:
    case = inputs()
    if state == "dispatched":
        case = replace(case, attempt=case.attempt.dispatch("extraction", NOW))
    elif state == "saved":
        case = replace(case, attempt=root_finished(case.attempt))
    elif state == "closed":
        case = replace(case, attempt=case.attempt.model_copy(update={"closed_at": NOW}))
    elif state == "unentered":
        case = replace(case, checkpoint=checkpoint(case.execution, entered=False))
    else:
        case = replace(case, checkpoint=checkpoint(case.execution, prefix=1))
    with pytest.raises(ValueError):
        case.bind(at=NOW + timedelta(seconds=20))


@pytest.mark.parametrize(
    "field", ["operation_id", "identity_sha256", "subject_id", "deadline_at"]
)
def test_serialized_disposition_cannot_rebind_its_collection(field: str) -> None:
    original = inputs().bind()
    value = original.model_dump()
    assert AutomaticGamalyticTarget.model_validate(value) == original
    assert value["collection"] is not None
    if field == "subject_id":
        value["collection"]["request"]["subject_id"] = "subject-1"
    elif field == "deadline_at":
        value["collection"]["deadline_at"] = NOW + timedelta(seconds=121)
    else:
        value["collection"][field] = (
            UUID(int=999) if field == "operation_id" else "b" * 64
        )
    with pytest.raises(ValidationError):
        AutomaticGamalyticTarget.model_validate(value)


def test_zero_call_disposition_cannot_also_claim_a_collection() -> None:
    value = inputs().bind().model_dump()
    value["omission"] = "missing_steam_identity"
    with pytest.raises(ValidationError):
        AutomaticGamalyticTarget.model_validate(value)
