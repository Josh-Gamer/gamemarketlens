"""Offline C inventory/budget bindings; no current product or live adoption."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, Any, cast
from uuid import UUID

import pytest
from pydantic import ValidationError

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    SessionAuthorizationRequired,
)
from game_market_intel.research_reports.news_evidence import (
    RetainedNewsExcerpt,
    retain_news_excerpts,
)
from game_market_intel.research_reports.news_plan import (
    NewsExecutionPlan,
    PlannedNewsSource,
)
from game_market_intel.research_reports.news_provider import NewsCostClient
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.research_reports.uniform_research_policy import (
    CollectionPermission,
)
from game_market_intel.sources.steam_news import SteamNewsRequest
from game_market_intel.storage.postgresql.research_cost import ResearchCostOperation

if TYPE_CHECKING:
    from test_news_evidence import NOW, OTHER, OWNER, REQUEST, grant, retained, snapshot
    from test_news_provider import Ledger, Recorder, Transport, run
    from test_strategy_provider import plan as strategic
else:
    from tests.unit.test_news_evidence import (
        NOW,
        OTHER,
        OWNER,
        REQUEST,
        grant,
        retained,
        snapshot,
    )
    from tests.unit.test_news_provider import Ledger, Recorder, Transport, run
    from tests.unit.test_strategy_provider import plan as strategic


def source(index: int = 0, count: int = 5, **changes: Any) -> PlannedNewsSource:
    values = dict(
        request=SteamNewsRequest(
            subject_id="target" if index == 0 else f"subject-{index}",
            steam_app_id=123 + index,
            window_start=NOW - timedelta(days=90),
            window_end=NOW,
            count=count,
        ),
        identity_sha256="c" * 64,
        permission=CollectionPermission(
            authorization_reference="synthetic-excerpt-purpose-v1",
            expires_at=None,
            retention_until=None,
            model_text=True,
            model_metrics=False,
            display=False,
            export=True,
            synthetic=True,
        ),
        feed_names=("synthetic_news",),
        source_charge="explicitly-included-no-incremental-charge",
    )
    return PlannedNewsSource.model_validate({**values, **changes})


def plan(**changes: Any) -> NewsExecutionPlan:
    values = dict(
        owner_user_id=UUID(OWNER),
        attempt_id=UUID(REQUEST),
        request_sha256="a" * 64,
        parent_execution_sha256="b" * 64,
        policy_sha256="c" * 64,
        authorization_reference="synthetic-c-policy",
        created_at=NOW,
        product_deadline_at=NOW + timedelta(hours=1),
        sources=(source(),),
        cost=strategic().cost,
    )
    return NewsExecutionPlan.model_validate({**values, **changes})


def authorization(
    owner: str = OWNER, seconds: int = 3600
) -> BusinessSessionAuthorization:
    return BusinessSessionAuthorization(
        UUID(owner), UUID(int=901), b"s" * 32, NOW + timedelta(seconds=seconds)
    )


def records() -> tuple[RetainedNewsExcerpt, ...]:
    saved = snapshot()
    return retain_news_excerpts(
        saved,
        (grant(saved, 0), grant(saved, 1)),
        owner_user_id=OWNER,
        product_request_id=REQUEST,
        synthetic=True,
        now=NOW,
        check=lambda *_: None,
    )


def require(value: NewsExecutionPlan, **changes: Any) -> None:
    args: dict[str, Any] = dict(
        policy_sha256=value.policy_sha256,
        parent_execution_sha256=value.parent_execution_sha256,
        authorization=authorization(),
        now=NOW,
    )
    args.update(changes)
    value.require_current(value.context, **args)


def test_inventory_reuses_one_product_and_no_account_or_game_allowlist() -> None:
    value = plan()
    require(value)
    changed = plan(owner_user_id=UUID(OTHER), attempt_id=UUID(int=902))
    require(changed, authorization=authorization(OTHER))
    assert changed.context.attempt_id != value.context.attempt_id
    assert value.context == ProductExecutionContext(
        UUID(OWNER), UUID(REQUEST), "a" * 64
    )
    assert value.source_calls == 1
    assert value.model_calls == 2
    assert value.reservation_usd_nano == 34816
    assert value.collection_seconds == 98
    assert value.model_wait_seconds == 630
    assert value.deadline_at == NOW + timedelta(seconds=728)
    assert value.maximum_response_bytes == 262144
    assert NewsExecutionPlan.model_validate_json(value.model_dump_json()) == value
    assert "credential" not in value.model_dump_json()
    assert value.sources[0].permission.expires_at is None
    assert value.sources[0].permission.retention_until is None


@pytest.mark.parametrize("count,items,seconds", [(4, 5, 1022), (6, 3, 1218)])
def test_multiple_subjects_have_one_bounded_role_operation(
    count: int, items: int, seconds: int
) -> None:
    value = plan(sources=tuple(source(i, items) for i in range(count)))
    assert value.source_calls == count
    assert value.model_calls == 2
    assert value.reservation_usd_nano == 34816
    assert value.maximum_response_bytes == count * 262144
    assert value.deadline_at == NOW + timedelta(seconds=seconds)


@pytest.mark.parametrize(
    "case", ["subjects", "items", "duplicate_subject", "duplicate_app"]
)
def test_excess_or_duplicate_collection_inventory_is_refused(case: str) -> None:
    values: tuple[PlannedNewsSource, ...] = (source(), source(1))
    if case == "subjects":
        values = tuple(source(i, 2) for i in range(7))
    elif case == "items":
        values = tuple(source(i, 5) for i in range(5))
    else:
        req = values[1].request.model_dump()
        req["subject_id" if case == "duplicate_subject" else "steam_app_id"] = (
            "target" if case == "duplicate_subject" else 123
        )
        values = (values[0], source(1, request=SteamNewsRequest.model_validate(req)))
    with pytest.raises(ValidationError):
        plan(sources=values)


@pytest.mark.parametrize("case", ["blank", "duplicate", "long", "metric"])
def test_feed_or_metric_permission_cannot_be_guessed(case: str) -> None:
    feeds = {"blank": (" ",), "duplicate": ("same", "same"), "long": ("x" * 161,)}
    with pytest.raises(ValidationError):
        if case == "metric":
            permission = source().permission.model_dump()
            permission["model_metrics"] = True
            source(permission=CollectionPermission.model_validate(permission))
        else:
            source(feed_names=feeds[case])


@pytest.mark.parametrize(
    "case", ["product", "permission", "custody", "synthetic", "window"]
)
def test_plan_cannot_outlive_or_change_its_exact_scope(case: str) -> None:
    permission = source().permission.model_dump()
    arguments: dict[str, Any] = {}
    if case == "product":
        arguments["product_deadline_at"] = NOW + timedelta(seconds=727)
    elif case in {"permission", "custody"}:
        permission["expires_at" if case == "permission" else "retention_until"] = (
            NOW + timedelta(seconds=727)
        )
    elif case == "synthetic":
        permission["synthetic"] = False
    else:
        request = source().request.model_dump()
        request["window_end"] = NOW - timedelta(seconds=1)
        arguments["sources"] = (
            source(request=SteamNewsRequest.model_validate(request)),
        )
    if case in {"permission", "custody", "synthetic"}:
        arguments["sources"] = (
            source(permission=CollectionPermission.model_validate(permission)),
        )
    with pytest.raises(ValidationError):
        plan(**arguments)


@pytest.mark.parametrize("field", ["policy_sha256", "parent_execution_sha256"])
def test_changed_current_binding_is_refused(field: str) -> None:
    with pytest.raises(ValueError, match="authority"):
        require(plan(), **{field: "f" * 64})


def test_changed_owner_or_attempt_is_refused() -> None:
    value = plan()
    with pytest.raises(ValueError, match="authority"):
        value.require_current(
            ProductExecutionContext(
                UUID(OTHER), value.attempt_id, value.request_sha256
            ),
            policy_sha256=value.policy_sha256,
            parent_execution_sha256=value.parent_execution_sha256,
            authorization=authorization(OTHER),
            now=NOW,
        )


@pytest.mark.parametrize("case", ["missing", "owner", "short"])
def test_current_session_must_cover_the_whole_bound_execution(case: str) -> None:
    auth = (
        None
        if case == "missing"
        else authorization(
            OTHER if case == "owner" else OWNER, 727 if case == "short" else 3600
        )
    )
    with pytest.raises(SessionAuthorizationRequired):
        require(plan(), authorization=auth)


@pytest.mark.parametrize("seconds", [-1, 728])
def test_current_check_does_not_refresh_or_extend_a_plan(seconds: int) -> None:
    with pytest.raises(ValueError, match="authority"):
        require(plan(), now=NOW + timedelta(seconds=seconds))


def test_wait_and_model_claim_keep_separate_complete_lifecycle_budgets() -> None:
    value = plan()
    value.require_model_wait(NOW + timedelta(seconds=98))
    with pytest.raises(ValueError, match="budget"):
        value.require_model_wait(NOW + timedelta(seconds=99))
    binding = value.model_binding(
        UUID(int=903), records(), now=NOW + timedelta(seconds=428)
    )
    assert binding.deadline_at == NOW + timedelta(seconds=698)
    assert binding.deadline_at + timedelta(seconds=30) == value.deadline_at
    with pytest.raises(ValueError, match="budget"):
        value.model_binding(UUID(int=903), records(), now=NOW + timedelta(seconds=429))


def test_planned_records_run_through_both_metered_roles_under_one_request() -> None:
    value = plan()
    rows = records()
    bound = value.model_binding(UUID(int=903), rows, now=NOW)
    recorder = Recorder()
    ledger = Ledger(bound, recorder)
    transport = Transport(ledger, rows)
    operation = ResearchCostOperation(
        bound.operation_id,
        bound.owner_user_id,
        bound.cost,
        execution=recorder,
        product=bound.context,
    )
    client = NewsCostClient(
        cast(OpenAIClient, transport),
        ledger,
        operation,
        bound,
        rows,
        clock=lambda: NOW,
        check=lambda: require(value),
    )
    artifact = run(client, rows)
    assert set(row.sha256 for row in artifact.records) == set(
        row.sha256 for row in rows
    )
    assert artifact.owner_user_id == OWNER
    assert artifact.product_request_id == REQUEST
    assert len(artifact.roles) == len(transport.requests) == 2
    assert ledger.states == {"extraction": "settled", "synthesis": "settled"}
    assert ledger.spent == 880
    assert ledger.expected.execution_sha256 == value.sha256


def test_exact_record_manifest_reaches_the_metered_binding_without_renewal() -> None:
    value = plan()
    rows = records()
    one = value.model_binding(UUID(int=903), rows, now=NOW)
    two = value.model_binding(UUID(int=903), tuple(reversed(rows)), now=NOW)
    assert one == two
    assert one.execution_sha256 == value.sha256
    assert one.context == value.context
    assert one.cost == value.cost
    assert one.reservation_usd_nano == value.reservation_usd_nano
    assert one.records_sha256 == fingerprint(
        [row.model_dump(mode="json") for row in sorted(rows, key=lambda r: r.sha256)]
    )
    assert all(row.use.retention_until is None for row in rows)
    assert all(not row.item.publisher_verified for row in rows)


@pytest.mark.parametrize(
    "case", ["empty", "duplicate", "display_only", "mixed_response"]
)
def test_missing_model_evidence_and_mixed_single_call_results_are_refused(
    case: str,
) -> None:
    rows = records()
    if case == "empty":
        rows = ()
    elif case == "duplicate":
        rows = (rows[0], rows[0])
    elif case == "display_only":
        rows = (retained(model_text=False),)
    else:
        document = rows[1].model_dump()
        document["response_sha256"] = "f" * 64
        rows = (rows[0], RetainedNewsExcerpt.model_validate(document))
    with pytest.raises(ValueError):
        plan().model_binding(UUID(int=903), rows, now=NOW)


@pytest.mark.parametrize(
    "case",
    [
        "owner",
        "attempt",
        "purpose",
        "custody",
        "display",
        "export",
        "model",
        "feed",
        "future",
    ],
)
def test_retained_evidence_cannot_expand_the_frozen_source_permission(
    case: str,
) -> None:
    value = plan()
    row = retained()
    data = row.model_dump()
    if case in {"owner", "attempt", "purpose", "custody", "display"}:
        key, replacement = {
            "owner": ("owner_user_id", OTHER),
            "attempt": ("product_request_id", OTHER),
            "purpose": ("authorization_reference", "different-purpose"),
            "custody": ("retention_until", NOW + timedelta(days=1)),
            "display": ("display", True),
        }[case]
        data["use"][key] = replacement
        if case == "custody":
            data["use"]["custody"] = "external_deadline"
    elif case in {"export", "model"}:
        permission = source().permission.model_dump()
        permission["export" if case == "export" else "model_text"] = False
        value = plan(
            sources=(
                source(permission=CollectionPermission.model_validate(permission)),
            )
        )
    elif case == "feed":
        value = plan(sources=(source(feed_names=("another_feed",)),))
    else:
        data["retrieved_at"] = NOW + timedelta(seconds=1)
    changed = RetainedNewsExcerpt.model_validate(data)
    with pytest.raises(ValueError):
        value.model_binding(UUID(int=903), (changed,), now=NOW)
