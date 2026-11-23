"""Review the frozen candidates of one authorized report, never its draft or sources."""

from __future__ import annotations

import hashlib
import time
from collections.abc import Callable
from datetime import datetime
from typing import Any
from uuid import UUID

from openai import OpenAI

from game_market_intel.authentication.business_session import current_authorization
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.event_model_input import (
    PreparedEventInput,
    _records,
)
from game_market_intel.research_reports.model_execution import bound_observation
from game_market_intel.research_reports.news_agents import review_news_draft
from game_market_intel.research_reports.news_capacity import news_input_limits
from game_market_intel.research_reports.news_collection_run import NewsCollectionRun
from game_market_intel.research_reports.news_projection_custody import (
    RetainedNewsProjection,
)
from game_market_intel.research_reports.official_web_daily import (
    apply_official_web_journal,
)
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.research_reports.saved_event_review_provider import (
    SavedEventReviewClient,
)
from game_market_intel.research_reports.saved_event_review_version import (
    SavedEventReviewVersion,
)
from game_market_intel.research_reports.saved_events import SavedEventWeb
from game_market_intel.storage.postgresql.research_cost import ResearchCostOperation
from game_market_intel.storage.postgresql.saved_event_review import SavedReviewState
from game_market_intel.storage.postgresql.saved_event_review_execution import (
    SavedReviewExecution,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)


def retained_input(
    state: SavedReviewState,
    journal: NewsCollectionRun,
    projections: tuple[RetainedNewsProjection, ...],
    now: datetime,
) -> PreparedEventInput:
    prior, attempt = state.prior, state.original_attempt
    if (
        prior.scope is None
        or attempt.closed_at is None
        or attempt.attempt_id != prior.attempt_id
        or attempt.owner_user_id != prior.owner_user_id
        or attempt.original != journal.binding.original
        or journal.state != "known"
        or {row.binding.operation_id for row in state.web}
        != {
            s.receipt.operation_id
            for s in attempt.source_charges
            if s.receipt is not None
        }
    ):
        raise ResearchCostUnavailable()
    for row in state.web:
        if (
            row.exceeded_quote
            or apply_official_web_journal(
                attempt, row, policy_sha256=row.binding.policy_sha256, now=now
            )
            != attempt
            or (
                row.money is None
                and row.budget_assessment is None
                and (
                    row.state != "finished"
                    or row.failure is not None
                    or row.snapshot is None
                    or row.held_usd_nano != row.binding.supplier_quote.reserve_usd_nano
                    or row.held_credits != row.binding.supplier_quote.maximum_credits
                )
            )
        ):
            raise ResearchCostUnavailable()
    prepared = PreparedEventInput(
        journal,
        projections,
        state.web,
        _records(journal, projections, state.web, now),
        prior.scope,
        state.policy,
        prior.authorization_reference,
        now,
        subjects=prior.subjects,
    )
    prepared.require_source_custody(now)
    return prepared


def _retrieve(client: OpenAIClient, response_id: str) -> dict[str, Any]:
    if not isinstance(client, OpenAI) or (
        client.max_retries != 0
        or client._client.follow_redirects
        or str(client.base_url) != "https://api.openai.com/v1/"
    ):
        raise ResearchCostUnavailable()
    wire = client.responses.with_raw_response.retrieve(response_id, timeout=30)
    value = wire.http_response.json()
    if not isinstance(value, dict) or value.get("id") != response_id:
        raise ResearchCostUnavailable()
    return value


class OwnedSavedEventReview:
    def __init__(
        self,
        factory: Callable[[UUID], PostgresqlAuthenticatedPersistenceUnitOfWork],
        client: Callable[[], OpenAIClient],
        clock: Callable[[], datetime],
        *,
        retrieve: Callable[[OpenAIClient, str], dict[str, Any]] = _retrieve,
    ) -> None:
        self.factory, self.client, self.clock, self.retrieve = (
            factory,
            client,
            clock,
            retrieve,
        )

    def status(self, owner: UUID, report: str) -> str | None:
        with self.factory(owner) as uow:
            return uow.saved_event_reviews.status(report)

    def version(self, owner: UUID, report: str) -> SavedEventReviewVersion | None:
        with self.factory(owner) as uow:
            return uow.saved_event_reviews.version(report)

    def execute(
        self, owner: UUID, report: str, *, authorize: Callable[[], None]
    ) -> str:
        authorize()
        proof = current_authorization()
        if proof is None or proof.owner != owner:
            raise ResearchCostUnavailable()
        with self.factory(owner) as uow:
            state = uow.saved_event_reviews.read(report)
            if state is None:
                raise ResearchCostUnavailable()
            if state.published_sha256:
                return "published"
            state.require_open(self.clock())
            snapshot = uow.automatic_reports.read_active_snapshot(
                report, shared_read=True
            )
            journal = uow.news_collection.read(report, state.run_id)
            if journal is None:
                raise ResearchCostUnavailable()
            projections = uow.news_projections.capture_known(journal)
        original = snapshot.validate().report_json_bytes
        if hashlib.sha256(original).hexdigest() != state.grant.original_sha256:
            raise ResearchCostUnavailable()
        prepared = retained_input(state, journal, projections, self.clock())
        grant = state.grant

        def check() -> None:
            authorize()
            # The grant cannot be replaced. Each poll still checks the session,
            # report lifecycle, grant revocation and evidence retention.
            now = self.clock()
            if self.status(owner, report) not in {"available", "registered", "settled"}:
                raise ResearchCostUnavailable()
            for record in prepared.records:
                record.require_retained(str(owner), now)

        if state.request and state.receipt is None:
            # A lost acknowledgement cannot authorize a second charge.
            return "registered"
        api = self.client()
        try:
            retrieved = None
            if state.request is not None:
                receipt = state.receipt
                if receipt is None or receipt.binding != state.request:
                    raise ResearchCostUnavailable()
                raw = self.retrieve(api, receipt.response_id)
                seen = bound_observation(
                    state.request, raw, response_id=receipt.response_id
                )
                if seen is None:
                    raise ResearchCostUnavailable()
                if not seen.terminal:
                    return "registered"
                retrieved = (state.request, raw)
            draft, researcher = grant.recover_draft(
                owner=owner,
                report_id=report,
                original=original,
                prior=state.prior,
                records=prepared.records,
                draft_response=self.retrieve(api, grant.draft_response_id),
                now=self.clock(),
            )
            ledger = SavedReviewExecution(self.factory, grant, state.policy)
            operation = ResearchCostOperation(
                grant.operation_id,
                owner,
                state.policy,
                authorization=proof,
                execution=ledger,
                product=ledger.context,
            )
            deadline = min(state.deadline, proof.deadline)
            client = SavedEventReviewClient(
                api,
                ledger,
                operation,
                state.prior,
                grant,
                check=check,
                deadline=time.monotonic() + (deadline - self.clock()).total_seconds(),
                retrieved=retrieved,
            )
            artifact = review_news_draft(
                prepared.records,
                draft,
                owner_user_id=str(owner),
                product_request_id=str(grant.source_request_id),
                synthetic=state.policy.synthetic,
                analysis_id=grant.operation_id,
                client=client,
                model=state.policy.model,
                clock=self.clock,
                check=check,
                review_limit=news_input_limits(state.policy)[1],
                subjects=state.prior.subjects,
                researcher=researcher,
                expected_manifest_sha256=grant.review_manifest_sha256,
            )
        finally:
            if isinstance(api, OpenAI):
                api.close()
        check()
        with self.factory(owner) as uow:
            final = uow.saved_event_reviews.read(report)
            if (
                final is None
                or final.receipt is None
                or final.actual_units is None
                or final.billing is None
            ):
                raise ResearchCostUnavailable()
            final.require_open(self.clock())
            current = retained_input(final, journal, projections, self.clock())
            if (
                final.grant != grant
                or final.prior != state.prior
                or final.policy != state.policy
                or current.records != prepared.records
                or state.policy.usage_cost("synthesis", final.billing)
                != final.actual_units
            ):
                raise ResearchCostUnavailable()
            version = SavedEventReviewVersion(
                grant=grant,
                collection=journal,
                web=tuple(
                    SavedEventWeb.capture(row, funding=True) for row in current.web
                ),
                prior=state.prior,
                policy=state.policy,
                receipt=final.receipt,
                spent_units=final.actual_units,
                artifact=artifact,
            )
            uow.saved_event_reviews.publish(version)
            uow.commit()
        return "published"
