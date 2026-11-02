"""Independent content purposes, exact saved URLs and unchanged risk bounds."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from pydantic import ValidationError

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.research_reports.automatic_official_web_extract import (
    PreparedOfficialWebExtract,
    prepare_official_web_extract,
)
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
)
from game_market_intel.research_reports.official_web_daily import (
    apply_official_web_journal,
)
from game_market_intel.research_reports.uniform_research_policy import (
    CollectionPermission,
    UniformResearchPolicy,
)
from game_market_intel.sources.official_web_projection import project_web_search
from game_market_intel.sources.official_web_request import (
    OfficialWebExtract,
    OfficialWebSearch,
)
from game_market_intel.sources.official_web_source import (
    OfficialWebExecutionExpired,
    WebObservation,
)

if TYPE_CHECKING:
    from test_automatic_official_web_planning import web_policy
    from test_automatic_official_web_search import Case, case, prepare
    from test_automatic_research_planning import compile
    from test_official_web_projection import wire
    from test_strategy_core import NOW
else:
    from tests.unit.test_automatic_official_web_planning import web_policy
    from tests.unit.test_automatic_official_web_search import Case, case, prepare
    from tests.unit.test_automatic_research_planning import compile
    from tests.unit.test_official_web_projection import wire
    from tests.unit.test_strategy_core import NOW


def permission(**changes: Any) -> CollectionPermission:
    original = web_policy().profile_permission
    assert original is not None
    return CollectionPermission.model_validate(
        {
            **original.model_dump(),
            "authorization_reference": "synthetic-independent-page-content",
            **changes,
        }
    )


def permitted_policy(*, ongoing: bool = False, **changes: Any) -> UniformResearchPolicy:
    data = web_policy(ongoing=ongoing).model_dump()
    data["official_web"]["page_permission"] = permission(
        expires_at=None if ongoing else data["expires_at"],
        retention_until=None,
        **changes,
    ).model_dump()
    return UniformResearchPolicy.model_validate(data)


def finished_search(
    *, pages: bool = True, grant: CollectionPermission | None = None
) -> tuple[Case, OfficialWebCollectionRecord]:
    value = case(page_permission=(grant or permission()) if pages else None)
    prepared = prepare(value)
    bound = prepared.binding
    assert bound is not None and isinstance(bound.request, OfficialWebSearch)
    now = bound.created_at + timedelta(seconds=2)
    snapshot = project_web_search(
        wire(
            {
                "query": bound.request.query,
                "results": [
                    {
                        "url": f"https://studio.example.com/news/{i}",
                        "title": f"Synthetic event {i}",
                    }
                    for i in range(5)
                ],
                "usage": {"credits": 1},
            }
        ),
        bound.request,
        now,
    )
    registered = OfficialWebCollectionRecord(
        binding=bound, revision=1, state="reserved", updated_at=bound.created_at
    )
    dispatched = registered.dispatch(now)
    returned = dispatched.observe(
        WebObservation(
            status_code=200,
            received_bytes=snapshot.response_bytes,
            body_complete=True,
            elapsed_ms=1,
        ),
        now,
    )
    completed = returned.project(snapshot, now)
    captured, quote, checkpoint, worker = value
    attempt = captured.attempt
    for journal in (registered, dispatched, returned, completed):
        attempt = apply_official_web_journal(
            attempt, journal, policy_sha256=captured.execution.policy.sha256, now=now
        )
    return (replace(captured, attempt=attempt), quote, checkpoint, worker), completed


def extraction(
    value: Case,
    saved: OfficialWebCollectionRecord,
    ordinals: tuple[int, ...] = (0, 2),
    *,
    elapsed: int = 3,
    **changes: Any,
) -> PreparedOfficialWebExtract:
    captured, quote, checkpoint, worker = value
    assert checkpoint.current is not None
    arguments: dict[str, Any] = dict(
        captured=captured,
        context=worker.product,
        current_policy=captured.execution.policy,
        quote=quote,
        checkpoint=checkpoint,
        worker=worker,
        search=saved,
        ordinals=ordinals,
        now=checkpoint.current.started_at + timedelta(seconds=elapsed),
    )
    arguments.update(changes)
    return prepare_official_web_extract(**arguments)


def test_old_policy_bytes_and_reservations_do_not_acquire_content_rights() -> None:
    old = web_policy()
    raw = old.model_dump_json()
    assert "page_permission" not in raw
    assert UniformResearchPolicy.model_validate_json(raw).model_dump_json() == raw
    new = permitted_policy()
    before, after = compile(old), compile(new)
    assert before.model_calls == after.model_calls
    assert before.reserved_usd_nano == after.reserved_usd_nano
    assert before.deadline_seconds == after.deadline_seconds
    assert before.budget.source_reservations == after.budget.source_reservations
    assert before.policy.maximum_source_calls == after.policy.maximum_source_calls
    assert before.sha256 != after.sha256
    value, saved = finished_search(pages=False)
    assert extraction(value, saved) == PreparedOfficialWebExtract(
        None, "page_permission_unavailable"
    )


@pytest.mark.parametrize(
    "purpose", ["model_text", "model_metrics", "display", "export"]
)
def test_page_purposes_are_independent_and_never_inferred(purpose: str) -> None:
    policy = permitted_policy(**{purpose: False})
    assert policy.official_web is not None
    grant = policy.official_web.page_permission
    assert grant is not None
    assert getattr(grant, purpose) is False
    assert grant.authorization_reference != (
        policy.official_web.provider_permission.authorization_reference
    )
    value, saved = finished_search(grant=grant)
    bound = extraction(value, saved).binding
    assert bound is not None
    assert all(
        getattr(page.permission, purpose) is False for page in bound.page_permissions
    )
    assert all(
        page.permission.retention_until == grant.retention_until
        for page in bound.page_permissions
    )


@pytest.mark.parametrize(
    "change",
    [
        {"synthetic": False},
        {"collection": False},
        {"storage": False},
        {"expires_at": NOW},
        {"retention_until": NOW},
    ],
)
def test_invalid_or_expired_page_grants_are_rejected(change: dict[str, Any]) -> None:
    data = web_policy().model_dump()
    data["official_web"]["page_permission"] = {
        **permission().model_dump(),
        **change,
    }
    with pytest.raises(ValidationError):
        UniformResearchPolicy.model_validate(data)


def test_external_page_expiry_is_not_extended_to_cover_a_new_request() -> None:
    policy = permitted_policy(ongoing=True)
    data = policy.model_dump()
    data["official_web"]["page_permission"]["expires_at"] = NOW + timedelta(seconds=1)
    finite_external = UniformResearchPolicy.model_validate(data)
    with pytest.raises(ValueError, match="External source expires"):
        compile(finite_external)


def test_exact_saved_pages_keep_original_binding_and_separate_unknown_fees() -> None:
    value, saved = finished_search()
    before = value[0].attempt
    prepared = extraction(value, saved)
    bound = prepared.binding
    assert bound is not None and isinstance(bound.request, OfficialWebExtract)
    assert [page.url for page in bound.page_permissions] == [
        "https://studio.example.com/news/0",
        "https://studio.example.com/news/2",
    ]
    assert bound.context == saved.binding.context
    assert bound.parent_execution_sha256 == saved.binding.parent_execution_sha256
    assert bound.policy_sha256 == saved.binding.policy_sha256
    assert bound.session_id == saved.binding.session_id
    assert bound.worker_id == saved.binding.worker_id
    assert bound.fence == saved.binding.fence
    assert bound.created_at == saved.binding.created_at
    assert bound.deadline_at == bound.created_at + timedelta(seconds=240)
    assert all(
        p.permission.expires_at == bound.deadline_at for p in bound.page_permissions
    )
    assert saved.snapshot is not None
    assert bound.request.search_response_sha256 == saved.snapshot.response_sha256
    assert saved.actual_usd_nano is None and saved.held_usd_nano == 100
    assert value[0].attempt == before
    assert all(p.evidence_eligible is False for p in bound.request.pages)
    assert extraction(value, saved, elapsed=150) == prepared


@pytest.mark.parametrize("ordinals", [(), (9,), (0, 0), (0, 1, 2, 3)])
def test_selection_cannot_add_pages_duplicates_or_a_fourth_page(
    ordinals: tuple[int, ...],
) -> None:
    value, saved = finished_search()
    with pytest.raises(ValueError):
        extraction(value, saved, ordinals)


@pytest.mark.parametrize("change", ["owner", "fence", "session", "policy", "receipt"])
def test_extraction_refuses_changed_execution_authority(change: str) -> None:
    value, saved = finished_search()
    captured, quote, checkpoint, worker = value
    arguments: dict[str, Any] = {}
    if change == "owner":
        arguments["context"] = replace(worker.product, owner_user_id=UUID(int=33))
    elif change == "fence":
        arguments["worker"] = replace(worker, fence=worker.fence + 1)
    elif change == "session":
        arguments["worker"] = replace(
            worker, authorization=replace(worker.authorization, session=UUID(int=34))
        )
    elif change == "policy":
        arguments["current_policy"] = captured.execution.policy.model_copy(
            update={"revision": captured.execution.policy.revision + 1}
        )
    else:
        value = (
            replace(captured, attempt=case(page_permission=permission())[0].attempt),
            quote,
            checkpoint,
            worker,
        )
    with pytest.raises((ValueError, SessionAuthorizationRequired)):
        extraction(value, saved, **arguments)


def test_registered_extraction_requires_recovery() -> None:
    value, saved = finished_search()
    prepared = extraction(value, saved)
    bound = prepared.binding
    assert bound is not None
    journal = OfficialWebCollectionRecord(
        binding=bound, revision=1, state="reserved", updated_at=bound.created_at
    )
    captured, quote, checkpoint, worker = value
    attempt = apply_official_web_journal(
        captured.attempt,
        journal,
        policy_sha256=captured.execution.policy.sha256,
        now=bound.created_at + timedelta(seconds=3),
    )
    with pytest.raises(ValueError, match="requires recovery"):
        extraction(
            (replace(captured, attempt=attempt), quote, checkpoint, worker), saved
        )


def test_changed_search_snapshot_cannot_reuse_a_committed_receipt() -> None:
    value, saved = finished_search()
    assert saved.snapshot is not None
    changed = saved.model_copy(
        update={
            "snapshot": saved.snapshot.model_copy(update={"response_sha256": "e" * 64})
        }
    )
    with pytest.raises(ValueError, match="retained journal"):
        extraction(value, changed)


def test_cancelled_extraction_does_not_gain_another_attempt() -> None:
    value, saved = finished_search()
    captured, quote, checkpoint, worker = value
    after = captured.attempt.model_copy(
        update={
            "source_charges": tuple(
                row.cancel_unused(saved.updated_at)
                if row.reservation.source == "official_web_extract"
                else row
                for row in captured.attempt.source_charges
            )
        }
    )
    with pytest.raises(ValueError, match="requires recovery"):
        extraction((replace(captured, attempt=after), quote, checkpoint, worker), saved)


def test_expired_extraction_window_cannot_be_restarted() -> None:
    value, saved = finished_search()
    with pytest.raises(OfficialWebExecutionExpired, match="original web extraction"):
        extraction(value, saved, elapsed=240)
