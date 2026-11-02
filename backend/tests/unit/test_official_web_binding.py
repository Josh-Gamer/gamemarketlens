"""Exact request, worker and independently authorized page scopes; offline only."""

from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING
from uuid import UUID

import pytest

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    SessionAuthorizationRequired,
)
from game_market_intel.product_job_execution import ProductJobExecution
from game_market_intel.research_reports.official_web_binding import (
    OfficialWebCollectionBinding,
    WebPagePermission,
    WebRequest,
    WebSupplierQuote,
)
from game_market_intel.research_reports.uniform_research_policy import (
    CollectionPermission,
)

if TYPE_CHECKING:
    from test_official_web_projection import NOW, discovery, search
else:
    from tests.unit.test_official_web_projection import NOW, discovery, search

DEADLINE = NOW + timedelta(seconds=60)


def binding(request: WebRequest | None = None) -> OfficialWebCollectionBinding:
    selected = request or search()
    permission = CollectionPermission(
        authorization_reference="synthetic-page-and-provider-authority",
        expires_at=DEADLINE,
        retention_until=None,
        model_text=True,
        model_metrics=False,
        display=True,
        export=True,
        synthetic=True,
    )
    return OfficialWebCollectionBinding(
        owner_user_id=UUID(int=1),
        attempt_id=UUID(int=2),
        request_sha256="1" * 64,
        parent_execution_sha256="2" * 64,
        policy_sha256="3" * 64,
        operation_id=UUID(int=3),
        session_id=UUID(int=4),
        worker_id=UUID(int=5),
        fence=1,
        request=selected,
        supplier_quote=WebSupplierQuote(
            account_sha256="4" * 64,
            allowance_sha256="5" * 64,
            pricing_evidence_sha256="6" * 64,
            reserve_usd_nano=100,
            charge_basis="bounded-incremental-charge",
            synthetic=True,
        ),
        provider_permission=permission,
        page_permissions=tuple(
            WebPagePermission(url=page.url, permission=permission)
            for page in (selected.pages if hasattr(selected, "pages") else ())
        ),
        created_at=NOW,
        deadline_at=DEADLINE,
    )


def worker(value: OfficialWebCollectionBinding) -> ProductJobExecution:
    return ProductJobExecution(
        value.context,
        value.worker_id,
        value.fence,
        BusinessSessionAuthorization(
            value.owner_user_id, value.session_id, b"x" * 32, DEADLINE
        ),
    )


def require_current(
    value: OfficialWebCollectionBinding,
    execution: ProductJobExecution | None = None,
    /,
    **changes: object,
) -> None:
    # Deliberately parse candidate bindings to preserve strict model validation.
    candidate = value.model_validate({**value.model_dump(), **changes})
    value.require_current(
        execution or worker(value),
        request=candidate.request,
        parent_execution_sha256=candidate.parent_execution_sha256,
        policy_sha256=candidate.policy_sha256,
        supplier_quote=candidate.supplier_quote,
        provider_permission=candidate.provider_permission,
        page_permissions=candidate.page_permissions,
        now=candidate.created_at,
    )


def test_exact_binding_roundtrip_does_not_persist_session_secret() -> None:
    value = binding(discovery().extraction((0, 1)))
    require_current(value)
    encoded = value.model_dump_json()
    assert value.model_validate_json(encoded) == value
    assert "credential_digest" not in encoded
    assert "sha256" not in value.model_dump()


@pytest.mark.parametrize("field", ("fence", "worker_id", "session_id", "attempt_id"))
def test_changed_worker_or_request_is_not_authorized(field: str) -> None:
    value = binding()
    changed = value.model_validate(
        {**value.model_dump(), field: 2 if field == "fence" else UUID(int=9)}
    )
    with pytest.raises(SessionAuthorizationRequired):
        require_current(value, worker(changed))


def test_short_session_cannot_authorize_full_call_window() -> None:
    value = binding()
    current = worker(value)
    expired = replace(
        current,
        authorization=replace(
            current.authorization, deadline=NOW + timedelta(seconds=10)
        ),
    )
    with pytest.raises(SessionAuthorizationRequired):
        require_current(value, expired)


@pytest.mark.parametrize("field", ("parent_execution_sha256", "policy_sha256"))
def test_binding_cannot_switch_plan_or_policy(field: str) -> None:
    with pytest.raises(ValueError, match="current execution authority"):
        require_current(binding(), **{field: "9" * 64})


@pytest.mark.parametrize("case", ("missing", "reordered", "extra", "wrong"))
def test_extract_requires_exact_per_page_rights(case: str) -> None:
    value = binding(discovery().extraction((0, 1)))
    pages = value.page_permissions
    if case == "missing":
        pages = pages[:1]
    elif case == "reordered":
        pages = tuple(reversed(pages))
    elif case == "extra":
        pages += (pages[0],)
    else:
        pages = (
            WebPagePermission(
                url="https://different.example.com/page",
                permission=value.provider_permission,
            ),
            pages[1],
        )
    with pytest.raises(ValueError, match="exactly the selected URLs"):
        value.model_validate({**value.model_dump(), "page_permissions": pages})


@pytest.mark.parametrize("change", ({"expires_at": None}, {"synthetic": False}))
def test_call_needs_finite_matching_permission(change: dict[str, object]) -> None:
    value = binding()
    permission = value.provider_permission.model_validate(
        {**value.provider_permission.model_dump(), **change}
    )
    with pytest.raises(ValueError, match="finite execution grant"):
        value.model_validate({**value.model_dump(), "provider_permission": permission})


def test_ongoing_permission_is_clipped_only_for_execution() -> None:
    value = binding()
    ongoing = value.provider_permission.model_validate(
        {**value.provider_permission.model_dump(), "expires_at": None}
    )
    assert ongoing.for_execution(DEADLINE) == value.provider_permission
    assert ongoing.expires_at is None and ongoing.retention_until is None


def test_zero_risk_needs_verified_included_charge_not_usage_zero() -> None:
    quote = binding().supplier_quote
    with pytest.raises(ValueError, match="explicit charge basis"):
        quote.model_validate({**quote.model_dump(), "reserve_usd_nano": 0})
    verified = quote.model_validate(
        {
            **quote.model_dump(),
            "reserve_usd_nano": 0,
            "charge_basis": "verified-included-charge",
        }
    )
    assert verified.maximum_requests == verified.maximum_credits == 1
