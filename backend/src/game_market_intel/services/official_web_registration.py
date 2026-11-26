"""Commit fresh owned web registration before constructing collection authority."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import datetime
from typing import Protocol
from uuid import UUID

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
    authorization_scope,
    current_authorization,
)
from game_market_intel.authentication.password_revalidation_scope import (
    completion_scope,
)
from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.product_job_execution import current_product_job_execution
from game_market_intel.research_reports.cost_policy import ResearchCostUncertain
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
)
from game_market_intel.research_reports.official_web_binding import (
    OfficialWebCollectionBinding,
)
from game_market_intel.services.official_web_collection_accounting import (
    DurableOfficialWebCollection,
    OfficialWebCollectionUnitOfWork,
)
from game_market_intel.services.research_report_execution import (
    ResearchReportSyncExecutor,
)
from game_market_intel.storage.postgresql.official_web_admission import (
    PostgresqlOfficialWebRegistrationRepository,
)


class OfficialWebRegistrationUnitOfWork(OfficialWebCollectionUnitOfWork, Protocol):
    @property
    def official_web_registration(
        self,
    ) -> PostgresqlOfficialWebRegistrationRepository: ...
    def __enter__(self) -> OfficialWebRegistrationUnitOfWork: ...


async def register_official_web_collection(
    factory: Callable[[UUID], OfficialWebRegistrationUnitOfWork],
    executor: ResearchReportSyncExecutor,
    before: ProductAttempt,
    binding: OfficialWebCollectionBinding,
    *,
    check: Callable[[], None],
    clock: Callable[[], datetime],
) -> DurableOfficialWebCollection:
    """No retry or HTTP after an ambiguous commit, including cancellation."""
    worker = current_product_job_execution(binding.owner_user_id)
    if worker is None:
        raise SessionAuthorizationRequired()

    def active() -> None:
        if (
            current_product_job_execution(binding.owner_user_id) != worker
            or current_authorization() != worker.authorization
        ):
            raise SessionAuthorizationRequired()
        binding.require_current(
            worker,
            request=binding.request,
            parent_execution_sha256=binding.parent_execution_sha256,
            policy_sha256=binding.policy_sha256,
            supplier_quote=binding.supplier_quote,
            provider_permission=binding.provider_permission,
            page_permissions=binding.page_permissions,
            now=clock(),
        )
        check()

    active()
    initial = OfficialWebCollectionRecord(
        version="official-web-collection-record-v2"
        if binding.supplier_quote.budget_accounting is not None
        else "official-web-collection-record-v1",
        binding=binding,
        revision=1,
        state="reserved",
        updated_at=binding.created_at,
    )

    acknowledged: DurableOfficialWebCollection | None = None

    def register() -> DurableOfficialWebCollection:
        nonlocal acknowledged
        active()
        committing = False
        try:
            # The revision read takes shared account/session locks through RLS.
            # Release them before the writer takes the shared fee control lock.
            with (
                authorization_scope(worker.authorization),
                completion_scope(False),
                factory(binding.owner_user_id) as reader,
            ):
                revision = reader.official_web_registration.revision_for(before)
            active()
            with (
                authorization_scope(worker.authorization),
                completion_scope(False),
                factory(binding.owner_user_id) as uow,
            ):
                saved = uow.official_web_registration.write(
                    before,
                    revision,
                    initial,
                    action=None,
                    policy_sha256=binding.policy_sha256,
                    now=clock(),
                )
                result = DurableOfficialWebCollection(
                    factory, executor, saved, check=check, clock=clock
                )
                active()
                committing = True
                uow.commit()
            acknowledged = result
            return result
        except Exception:
            if committing:
                raise ResearchCostUncertain() from None
            raise

    try:
        return await executor.run(register)
    except asyncio.CancelledError as failure:
        # The executor drains registration before returning cancellation. Only a
        # confirmed commit gives us custody to release this unused reservation.
        if acknowledged is not None:
            closing = asyncio.create_task(
                acknowledged.release("cancelled_before_dispatch")
            )
            while True:
                try:
                    await asyncio.shield(closing)
                    break
                except asyncio.CancelledError:
                    if closing.cancelled():
                        raise
                except Exception as close_error:
                    raise asyncio.CancelledError(
                        "Unsent web registration closure requires recovery."
                    ) from close_error
        raise failure
