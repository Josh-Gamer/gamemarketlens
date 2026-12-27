"""Purpose-bound administration calls over the dedicated operator session family.

Every method owns one finite transaction, binds the current server session and
lets the database recheck the current identity/grant. No ordinary repository or
caller-supplied role/email can select this capability.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from hashlib import sha256
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from game_market_intel.administration_access import (
    AdministrationAccessState,
    AdministrationChallengeReference,
)
from game_market_intel.administration_accounts import (
    AdministrationAccountPage,
    AdministrationAccountQuery,
)
from game_market_intel.administration_admission_state import IncidentAdmissionState
from game_market_intel.administration_allowance import (
    AllowanceChange,
    AllowancePreview,
    AllowanceState,
)
from game_market_intel.administration_attention import (
    AttentionAcknowledgement,
    AttentionAcknowledgementRequest,
    AttentionSummary,
    IncidentAttention,
)
from game_market_intel.administration_incidents import (
    IncidentAcknowledgement,
    IncidentAcknowledgementRequest,
    IncidentPage,
    IncidentQuery,
    IncidentTimeline,
    IncidentTimelineQuery,
)
from game_market_intel.administration_operation_state import (
    IncidentOperationState,
    IncidentStateQuery,
)
from game_market_intel.administration_provider_health import ProviderHealth
from game_market_intel.administration_recovery import (
    ManualRecoveryPreview,
    ManualRecoveryReceipt,
    ManualRecoveryRequest,
    ManualRecoveryTarget,
)
from game_market_intel.administration_recovery_execution import ManualRecoveryStatus
from game_market_intel.administration_risk import RiskInventory, RiskInventoryQuery
from game_market_intel.administration_risk_review import (
    RiskReviewPage,
    RiskReviewQuery,
    RiskReviewReceipt,
)
from game_market_intel.administration_web_accounting import (
    WebAccountingPage,
    WebAccountingQuery,
)
from game_market_intel.administration_web_money import (
    WebMoneyRecoveryReceipt,
    WebMoneyRecoveryRequest,
)
from game_market_intel.administration_web_quote import (
    WebQuoteReview,
    WebQuoteReviewRequest,
)
from game_market_intel.administration_web_quote_proposal import (
    WebQuoteDecision,
    WebQuoteProposal,
    WebQuoteTarget,
)
from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
    current_authorization,
)
from game_market_intel.authentication.oidc_callback import OidcCallbackHandoffMaterial
from game_market_intel.research_reports.automatic_model_recovery import (
    RecoveryCheck,
    RecoveryLease,
)
from game_market_intel.storage.persistence_errors import (
    PersistenceConflictError,
    PersistenceError,
    PersistenceOperationError,
    PersistenceValidationError,
)
from game_market_intel.storage.postgresql.administration_notifications import (
    PostgresqlAdministrationNotifications,
)
from game_market_intel.storage.postgresql.automatic_collection import canonical
from game_market_intel.storage.postgresql.error_translation import (
    _sqlstate,
    translate_postgresql_error,
)
from game_market_intel.storage.postgresql.password_authorization import (
    bind_transaction_authorization,
)
from game_market_intel.storage.postgresql.session_families import (
    OperatorPostgresqlSessionFactory,
)


class AdministrationAccessDenied(PersistenceError):
    """Local administration refusal; do not invalidate unrelated user content."""

    message = "Administrator access was denied."


def _identifier(value: UUID) -> UUID:
    if type(value) is not UUID or not value.int:
        raise PersistenceValidationError()
    return value


def _access(value: object) -> AdministrationAccessState:
    return AdministrationAccessState.model_validate_json(json.dumps(value))


def _challenge(value: object) -> AdministrationChallengeReference:
    return AdministrationChallengeReference.model_validate_json(json.dumps(value))


def _completed(value: object) -> bool:
    if value is not True:
        raise PersistenceOperationError()
    return True


class PostgresqlAdministration:
    __slots__ = (
        "_factory",
        "_notifications",
        "_web_accounting",
        "_risk_inventory",
        "_provider_health",
        "_provider_disposition",
    )

    def __init__(
        self,
        factory: OperatorPostgresqlSessionFactory,
        *,
        notifications: bool = False,
        web_accounting: bool = False,
        risk_inventory: bool = False,
        provider_health: bool = False,
        provider_disposition: bool = False,
    ) -> None:
        if (
            type(factory) is not OperatorPostgresqlSessionFactory
            or type(notifications) is not bool
            or type(web_accounting) is not bool
            or type(risk_inventory) is not bool
            or type(provider_health) is not bool
            or type(provider_disposition) is not bool
            or (provider_disposition and not provider_health)
        ):
            raise PersistenceValidationError()
        self._factory = factory
        self._web_accounting = web_accounting
        self._risk_inventory = risk_inventory
        self._provider_health = provider_health
        self._provider_disposition = provider_disposition
        self._notifications = (
            PostgresqlAdministrationNotifications(self._execute)
            if notifications
            else None
        )

    @property
    def notifications(self) -> PostgresqlAdministrationNotifications:
        if self._notifications is None:
            raise PersistenceOperationError()
        return self._notifications

    @property
    def notifications_enabled(self) -> bool:
        return self._notifications is not None

    @property
    def web_accounting_enabled(self) -> bool:
        return self._web_accounting

    @property
    def risk_inventory_enabled(self) -> bool:
        return self._risk_inventory

    def __repr__(self) -> str:
        return "PostgresqlAdministration()"

    def read_access(self, request_id: UUID) -> AdministrationAccessState:
        """Audited menu eligibility, never permission to read administration data."""
        return self._execute(
            "SELECT gmi.read_administration_access(:owner,:request)",
            dict(request=_identifier(request_id)),
            lambda value: _access(value).model_copy(
                update={
                    "notifications_enabled": self.notifications_enabled,
                    "web_accounting_enabled": self.web_accounting_enabled,
                    "risk_inventory_enabled": self.risk_inventory_enabled,
                }
            ),
        )

    def begin_challenge(
        self, authorization_attempt_id: UUID, request_id: UUID
    ) -> AdministrationChallengeReference:
        attempt = _identifier(authorization_attempt_id)

        def parse(value: object) -> AdministrationChallengeReference:
            result = _challenge(value)
            if result.authorization_attempt_id != attempt:
                raise PersistenceOperationError()
            return result

        return self._execute(
            "SELECT gmi.begin_administration_challenge(:owner,:attempt,:request)",
            dict(attempt=attempt, request=_identifier(request_id)),
            parse,
        )

    def read_allowance(self, target: UUID, request_id: UUID) -> AllowanceState:
        owner = _identifier(target)

        def parse(value: object) -> AllowanceState:
            result = AllowanceState.model_validate_json(json.dumps(value))
            if result.target_user_id != owner:
                raise PersistenceOperationError()
            return result

        return self._execute(
            "SELECT gmi.read_administration_allowance(:owner,:target,:request)",
            dict(target=owner, request=_identifier(request_id)),
            parse,
        )

    def read_accounts(
        self, query: AdministrationAccountQuery
    ) -> AdministrationAccountPage:
        if type(query) is not AdministrationAccountQuery:
            raise PersistenceValidationError()

        def parse(value: object) -> AdministrationAccountPage:
            result = AdministrationAccountPage.model_validate_json(json.dumps(value))
            if (
                result.search != query.search
                or result.after_user_id != query.after_user_id
            ):
                raise PersistenceOperationError()
            return result

        return self._execute(
            "SELECT gmi.read_administration_accounts(:owner,:search,:after)",
            dict(search=query.search, after=query.after_user_id),
            parse,
        )

    def change_allowance(
        self, change: AllowanceChange, state: AllowanceState
    ) -> AllowancePreview:
        if type(change) is not AllowanceChange or type(state) is not AllowanceState:
            raise PersistenceValidationError()
        try:
            expected = state.preview(change)
        except ValueError:
            raise PersistenceValidationError() from None

        def parse(value: object) -> AllowancePreview:
            result = AllowancePreview.model_validate_json(json.dumps(value))
            if result != expected:
                raise PersistenceOperationError()
            return result

        return self._execute(
            "SELECT gmi.change_administration_allowance"
            "(:owner,:request,:target,:snapshot,CAST(:values AS jsonb),:reason)",
            dict(
                request=change.request_id,
                target=change.target_user_id,
                snapshot=state.snapshot_sha256,
                values=change.values.model_dump_json(),
                reason=change.reason,
            ),
            parse,
        )

    def read_incidents(self, query: IncidentQuery) -> IncidentPage:
        if type(query) is not IncidentQuery:
            raise PersistenceValidationError()

        def parse(value: object) -> IncidentPage:
            result = IncidentPage.model_validate_json(json.dumps(value))
            if query.cursor is not None and any(
                (i.first_recorded_at, i.incident_id)
                >= (query.cursor.first_recorded_at, query.cursor.incident_id)
                for i in result.items
            ):
                raise PersistenceOperationError()
            return result

        return self._execute(
            "SELECT gmi.read_administration_incidents(:owner,:before_time,:before_id)",
            dict(
                before_time=None
                if query.cursor is None
                else query.cursor.first_recorded_at,
                before_id=None if query.cursor is None else query.cursor.incident_id,
            ),
            parse,
        )

    def read_incident(self, query: IncidentTimelineQuery) -> IncidentTimeline:
        if type(query) is not IncidentTimelineQuery:
            raise PersistenceValidationError()

        def parse(value: object) -> IncidentTimeline:
            result = IncidentTimeline.model_validate_json(json.dumps(value))
            if (
                result.incident.incident_id != query.incident_id
                or result.after_revision != query.after_revision
                or (
                    query.through_revision is not None
                    and result.through_revision != query.through_revision
                )
            ):
                raise PersistenceOperationError()
            return result

        return self._execute(
            "SELECT gmi.read_administration_incident(:owner,:incident,:after,:through)",
            dict(
                incident=query.incident_id,
                after=query.after_revision,
                through=query.through_revision,
            ),
            parse,
        )

    def read_incident_state(self, query: IncidentStateQuery) -> IncidentOperationState:
        if type(query) is not IncidentStateQuery:
            raise PersistenceValidationError()

        def parse(value: object) -> IncidentOperationState:
            result = IncidentOperationState.model_validate_json(json.dumps(value))
            if result.incident_id != query.incident_id:
                raise PersistenceOperationError()
            return result

        return self._execute(
            "SELECT gmi.read_administration_incident_state(:owner,:incident)",
            dict(incident=query.incident_id),
            parse,
        )

    def read_incident_admission(
        self, query: IncidentStateQuery
    ) -> IncidentAdmissionState:
        if type(query) is not IncidentStateQuery:
            raise PersistenceValidationError()

        def parse(value: object) -> IncidentAdmissionState:
            result = IncidentAdmissionState.model_validate_json(json.dumps(value))
            if result.incident_id != query.incident_id:
                raise PersistenceOperationError()
            return result

        return self._execute(
            "SELECT gmi.read_administration_incident_admission(:owner,:incident)",
            dict(incident=query.incident_id),
            parse,
        )

    def acknowledge_incident(
        self, request: IncidentAcknowledgementRequest
    ) -> IncidentAcknowledgement:
        if type(request) is not IncidentAcknowledgementRequest:
            raise PersistenceValidationError()
        expected = IncidentAcknowledgement(
            incident_id=request.incident_id,
            acknowledged_revision=request.acknowledged_revision,
        )

        def parse(value: object) -> IncidentAcknowledgement:
            result = IncidentAcknowledgement.model_validate_json(json.dumps(value))
            if result != expected:
                raise PersistenceOperationError()
            return result

        return self._execute(
            "SELECT gmi.acknowledge_administration_incident"
            "(:owner,:incident,:revision,:request)",
            dict(
                incident=request.incident_id,
                revision=request.acknowledged_revision,
                request=request.request_id,
            ),
            parse,
        )

    def read_provider_health(
        self, *, include_disposition: bool = False
    ) -> ProviderHealth:
        if not self._provider_health or type(include_disposition) is not bool:
            raise PersistenceOperationError()
        extended = self._provider_disposition and include_disposition
        query = "SELECT gmi.read_administration_provider_health(:owner)"
        if extended:
            query += (
                " || jsonb_build_object('disposition',"
                "gmi.read_provider_disposition(:owner))"
            )

        def parse(value: object) -> ProviderHealth:
            result = ProviderHealth.model_validate_json(json.dumps(value))
            if (result.disposition is not None) != extended:
                raise PersistenceOperationError()
            return result

        return self._execute(query, {}, parse)

    def read_attention_summary(self) -> AttentionSummary:
        if self._notifications is not None:
            return self._notifications.read_summary()
        return self._execute(
            "SELECT gmi.read_administration_attention_summary(:owner)",
            {},
            lambda value: AttentionSummary.model_validate_json(json.dumps(value)),
        )

    def read_incident_attention(self, query: IncidentStateQuery) -> IncidentAttention:
        if type(query) is not IncidentStateQuery:
            raise PersistenceValidationError()

        def parse(value: object) -> IncidentAttention:
            result = IncidentAttention.model_validate_json(json.dumps(value))
            if result.incident_id != query.incident_id:
                raise PersistenceOperationError()
            return result

        return self._execute(
            "SELECT gmi.read_administration_incident_attention(:owner,:incident)",
            dict(incident=query.incident_id),
            parse,
        )

    def acknowledge_attention(
        self, request: AttentionAcknowledgementRequest
    ) -> AttentionAcknowledgement:
        if type(request) is not AttentionAcknowledgementRequest:
            raise PersistenceValidationError()
        expected = AttentionAcknowledgement(
            incident_id=request.incident_id,
            acknowledged_revision=request.revision,
            acknowledged_mask=request.attention_mask,
        )

        def parse(value: object) -> AttentionAcknowledgement:
            result = AttentionAcknowledgement.model_validate_json(json.dumps(value))
            if result != expected:
                raise PersistenceOperationError()
            return result

        return self._execute(
            "SELECT gmi.acknowledge_administration_attention"
            "(:owner,:incident,:revision,:mask,:request)",
            dict(
                incident=request.incident_id,
                revision=request.revision,
                mask=request.attention_mask,
                request=request.request_id,
            ),
            parse,
        )

    def read_recovery(self, target: ManualRecoveryTarget) -> ManualRecoveryPreview:
        if type(target) is not ManualRecoveryTarget:
            raise PersistenceValidationError()

        def parse(value: object) -> ManualRecoveryPreview:
            result = ManualRecoveryPreview.model_validate_json(json.dumps(value))
            if result.target != target:
                raise PersistenceOperationError()
            return result

        return self._execute(
            "SELECT gmi.read_administration_recovery"
            "(:owner,:incident,:kind,:operation,:stage)",
            dict(
                incident=target.incident_id,
                kind=target.operation_kind,
                operation=target.operation_id,
                stage=target.stage,
            ),
            parse,
        )

    def request_recovery(self, request: ManualRecoveryRequest) -> ManualRecoveryReceipt:
        if type(request) is not ManualRecoveryRequest:
            raise PersistenceValidationError()

        def parse(value: object) -> ManualRecoveryReceipt:
            result = ManualRecoveryReceipt.model_validate_json(json.dumps(value))
            if (
                result.target != request.target
                or result.request_id != request.request_id
                or result.reason != request.reason
            ):
                raise PersistenceOperationError()
            return result

        return self._execute(
            "SELECT gmi.request_administration_recovery"
            "(:owner,:request,:incident,:kind,:operation,:stage,:snapshot,:reason)",
            dict(
                request=request.request_id,
                incident=request.target.incident_id,
                kind=request.target.operation_kind,
                operation=request.target.operation_id,
                stage=request.target.stage,
                snapshot=request.snapshot_sha256,
                reason=request.reason,
            ),
            parse,
        )

    def read_recovery_status(self, request_id: UUID) -> ManualRecoveryStatus:
        identifier = _identifier(request_id)

        def parse(value: object) -> ManualRecoveryStatus:
            result = ManualRecoveryStatus.model_validate_json(json.dumps(value))
            if result.receipt.request_id != identifier:
                raise PersistenceOperationError()
            return result

        return self._execute(
            "SELECT gmi.read_administration_recovery_request(:owner,:request)",
            dict(request=identifier),
            parse,
        )

    def claim_recovery(self, receipt: ManualRecoveryReceipt) -> RecoveryLease | None:
        if type(receipt) is not ManualRecoveryReceipt:
            raise PersistenceValidationError()
        identifier = uuid4()

        def parse(value: object) -> RecoveryLease | None:
            if value is None:
                return None
            lease = RecoveryLease.model_validate_json(json.dumps(value))
            if (
                lease.lease_id != identifier
                or lease.kind != receipt.target.operation_kind
                or lease.binding.operation_id != receipt.target.operation_id
                or lease.binding.stage != receipt.target.stage
                or lease.binding.stage not in lease.policy.stages
                or lease.attempt != receipt.attempt
                or lease.deadline != receipt.expires_at
                or lease.expires_at > receipt.expires_at
            ):
                raise PersistenceOperationError()
            return lease

        return self._execute(
            "SELECT gmi.claim_administration_recovery(:owner,:request,:lease)",
            dict(request=receipt.request_id, lease=identifier),
            parse,
        )

    def finish_recovery(
        self, receipt: ManualRecoveryReceipt, lease: RecoveryLease, check: RecoveryCheck
    ) -> bool:
        if (
            type(receipt) is not ManualRecoveryReceipt
            or type(lease) is not RecoveryLease
            or type(check) is not RecoveryCheck
            or lease.kind != receipt.target.operation_kind
            or lease.binding.operation_id != receipt.target.operation_id
            or lease.binding.stage != receipt.target.stage
        ):
            raise PersistenceValidationError()

        def parse(value: object) -> bool:
            if type(value) is not bool:
                raise PersistenceOperationError()
            return value

        return self._execute(
            "SELECT gmi.finish_administration_recovery"
            "(:owner,:request,:lease,CAST(:check AS jsonb))",
            dict(
                request=receipt.request_id,
                lease=lease.lease_id,
                check=check.model_dump_json(),
            ),
            parse,
        )

    def complete_challenge(
        self,
        handoff: OidcCallbackHandoffMaterial,
        request_id: UUID,
    ) -> bool:
        """Accept only the internal verified callback after ordinary sign-in."""
        if type(handoff) is not OidcCallbackHandoffMaterial:
            raise PersistenceValidationError()
        try:
            handoff.__post_init__()
            handoff.identity.__post_init__()
        except ValueError:
            raise PersistenceValidationError() from None
        if (
            handoff.intent != "sign_in"
            or handoff.return_destination
            not in ("administration", "administration_device")
            or handoff.identity.auth_time is None
        ):
            raise PersistenceValidationError()
        return self._execute(
            "SELECT gmi.complete_administration_challenge"
            "(:owner,:attempt,:request,:auth_time)",
            dict(
                attempt=_identifier(handoff.authorization_attempt_id),
                request=_identifier(request_id),
                auth_time=handoff.identity.auth_time,
            ),
            _completed,
        )

    def review_risk_page(self, query: RiskReviewPage) -> RiskReviewReceipt:
        if not self.risk_inventory_enabled or type(query) is not RiskReviewPage:
            raise PersistenceValidationError()

        def parse(value: object) -> RiskReviewReceipt:
            receipt = RiskReviewReceipt.model_validate_json(json.dumps(value))
            if receipt.request_id != query.request_id or receipt.page != query.page:
                raise PersistenceOperationError()
            return receipt

        return self._execute(
            "SELECT gmi.review_administration_risk(:owner,:request,:page)",
            {"request": query.request_id, "page": query.page},
            parse,
        )

    def risk_review_status(self, query: RiskReviewQuery) -> RiskReviewReceipt | None:
        if not self.risk_inventory_enabled or type(query) is not RiskReviewQuery:
            raise PersistenceValidationError()

        def parse(value: object) -> RiskReviewReceipt | None:
            if value is None:
                return None
            receipt = RiskReviewReceipt.model_validate_json(json.dumps(value))
            if query.request_id and receipt.request_id != query.request_id:
                raise PersistenceOperationError()
            return receipt

        return self._execute(
            "SELECT gmi.read_administration_risk_review(:owner,:request)",
            {"request": query.request_id},
            parse,
        )

    def read_risk_inventory(self, query: RiskInventoryQuery) -> RiskInventory:
        if not self._risk_inventory or type(query) is not RiskInventoryQuery:
            raise PersistenceValidationError()
        cursor = query.after

        def parse(value: object) -> RiskInventory:
            page = RiskInventory.model_validate_json(json.dumps(value))
            if cursor is None and not page.has_more:
                observed = [
                    item.observed_from
                    for item in page.items
                    if item.observed_from is not None
                ]
                if (
                    page.count != len(page.items)
                    or page.item_total != page.page_held
                    or (
                        page.balanced
                        and (page.evaluation_assessed or 0) != page.page_assessed
                    )
                    or page.undated != len(page.items) - len(observed)
                    or page.proxy_dates
                    != sum(item.date_basis == "product_binding" for item in page.items)
                    or page.oldest_observed != min(observed, default=None)
                ):
                    raise PersistenceOperationError()
            if cursor and any(
                item.sort_key() <= cursor.sort_key() for item in page.items
            ):
                raise PersistenceOperationError()
            return page

        return self._execute(
            "SELECT gmi.read_administration_risk_inventory(:owner,:kind,:op,:stage)",
            dict(
                kind=cursor.kind if cursor else None,
                op=cursor.operation_id if cursor else None,
                stage=cursor.stage if cursor else None,
            ),
            parse,
        )

    def read_web_accounting(self, query: WebAccountingQuery) -> WebAccountingPage:
        if type(query) is not WebAccountingQuery:
            raise PersistenceValidationError()
        try:
            checked = WebAccountingQuery.model_validate_json(canonical(query))
        except (TypeError, ValueError):
            raise PersistenceValidationError() from None

        def parse(value: object) -> WebAccountingPage:
            page = WebAccountingPage.model_validate_json(json.dumps(value))
            if (
                page.owner_user_id != checked.owner_user_id
                or page.after_operation_id != checked.after_operation_id
            ):
                raise PersistenceOperationError()
            return page

        return self._execute(
            "SELECT gmi.read_administration_web_accounting(:owner,:target,:after)",
            dict(
                target=checked.owner_user_id,
                after=checked.after_operation_id,
            ),
            parse,
        )

    def recover_web_money(
        self, request: WebMoneyRecoveryRequest
    ) -> WebMoneyRecoveryReceipt:
        """Post one stored receipt; do not retry an uncertain acknowledgement."""
        result = self._web_money_recovery(request, read_only=False)
        if result is None:
            raise PersistenceOperationError()
        return result

    def read_web_money_recovery(
        self, request: WebMoneyRecoveryRequest
    ) -> WebMoneyRecoveryReceipt | None:
        """Observe an exact request after a lost acknowledgement without writing."""
        return self._web_money_recovery(request, read_only=True)

    def _web_money_recovery(
        self, request: WebMoneyRecoveryRequest, *, read_only: bool
    ) -> WebMoneyRecoveryReceipt | None:
        if type(request) is not WebMoneyRecoveryRequest:
            raise PersistenceValidationError()
        try:
            checked = WebMoneyRecoveryRequest.model_validate_json(canonical(request))
        except (TypeError, ValueError):
            raise PersistenceValidationError() from None
        proof = current_authorization()
        if proof is None:
            raise SessionAuthorizationRequired()

        def parse(value: object) -> WebMoneyRecoveryReceipt | None:
            if value is None and read_only:
                return None
            receipt = WebMoneyRecoveryReceipt.model_validate_json(json.dumps(value))
            if not receipt.matches(checked, proof.owner):
                raise PersistenceOperationError()
            return receipt

        query = (
            "SELECT gmi.read_administration_web_money_recovery(:owner,:request)"
            if read_only
            else "SELECT gmi.recover_administration_web_money"
            "(:owner,:request,:target,:operation,:receipt)"
        )
        parameters: dict[str, object] = {"request": checked.request_id}
        if not read_only:
            parameters.update(
                target=checked.owner_user_id,
                operation=checked.operation_id,
                receipt=checked.receipt_sha256,
            )
        return self._execute(query, parameters, parse)

    def web_quote_proposal(
        self, target: WebQuoteTarget, *, apply: bool = False
    ) -> WebQuoteProposal | None:
        """Prepare/read one bound proposal, or apply its current policy once."""
        expected_type = WebQuoteDecision if apply else type(target)
        if expected_type not in (WebQuoteTarget, WebQuoteDecision) or (
            type(target) is not expected_type
        ):
            raise PersistenceValidationError()
        try:
            checked = expected_type.model_validate_json(canonical(target))
        except (TypeError, ValueError):
            raise PersistenceValidationError() from None

        def parse(value: object) -> WebQuoteProposal | None:
            if value is None and not apply:
                return None
            if not isinstance(value, dict):
                raise PersistenceOperationError()
            proposal = WebQuoteProposal.model_validate_json(json.dumps(value))
            if not proposal.matches(checked) or (
                apply and proposal.reviewed_by is None
            ):
                raise PersistenceOperationError()
            return proposal

        function = (
            "apply_administration_web_quote_proposal"
            if apply
            else "read_administration_web_quote_proposal"
        )
        return self._execute(
            f"SELECT gmi.{function}(:owner,:target,:operation,:receipt,:proposal)",
            dict(
                target=checked.owner_user_id,
                operation=checked.operation_id,
                receipt=checked.receipt_sha256,
                proposal=(
                    checked.proposal_sha256
                    if isinstance(checked, WebQuoteDecision)
                    else None
                ),
            ),
            parse,
        )

    def review_web_quote(self, request: WebQuoteReviewRequest) -> WebQuoteReview:
        """Post an internally prepared correction; unknown commits are read."""
        if type(request) is not WebQuoteReviewRequest:
            raise PersistenceValidationError()
        try:
            checked = WebQuoteReviewRequest.model_validate_json(canonical(request))
        except (TypeError, ValueError):
            raise PersistenceValidationError() from None
        proof = current_authorization()
        if proof is None:
            raise SessionAuthorizationRequired()
        expected = checked.for_actor(proof.owner)

        def parse(value: object) -> WebQuoteReview:
            result = self._web_quote_review(value)
            if result != expected:
                raise PersistenceOperationError()
            return result

        return self._execute(
            "SELECT gmi.review_administration_web_quote"
            "(:owner,:target,:operation,:content)",
            dict(
                target=checked.owner_user_id,
                operation=checked.operation_id,
                content=canonical(expected),
            ),
            parse,
        )

    def read_web_quote_review(
        self, target: UUID, operation: UUID, expected: WebQuoteReview
    ) -> WebQuoteReview | None:
        """Read one exact review after a lost acknowledgement, without a write."""
        if type(expected) is not WebQuoteReview:
            raise PersistenceValidationError()
        try:
            checked = WebQuoteReview.model_validate_json(canonical(expected))
        except (TypeError, ValueError):
            raise PersistenceValidationError() from None

        def parse(value: object) -> WebQuoteReview | None:
            if value is None:
                return None
            result = self._web_quote_review(value)
            if result != checked:
                raise PersistenceOperationError()
            return result

        return self._execute(
            "SELECT gmi.read_administration_web_quote_review"
            "(:owner,:target,:operation,:replacement)",
            dict(
                target=_identifier(target),
                operation=_identifier(operation),
                replacement=sha256(canonical(checked.replacement_quote)).hexdigest(),
            ),
            parse,
        )

    @staticmethod
    def _web_quote_review(value: object) -> WebQuoteReview:
        if not isinstance(value, (bytes, memoryview)) or not 0 < len(value) <= 4096:
            raise PersistenceOperationError()
        content = bytes(value)
        result = WebQuoteReview.model_validate_json(content)
        if canonical(result) != content:
            raise PersistenceOperationError()
        return result

    def _execute[T](
        self, query: str, parameters: dict[str, object], parse: Callable[[object], T]
    ) -> T:
        proof = current_authorization()
        if proof is None:
            raise SessionAuthorizationRequired()
        _identifier(proof.owner)
        _identifier(proof.session)
        try:
            with self._factory() as session:
                with session.begin():
                    session.execute(text("SET LOCAL lock_timeout='3s'"))
                    session.execute(text("SET LOCAL statement_timeout='5s'"))
                    bind_transaction_authorization(session, proof.owner)
                    raw = session.scalar(
                        text(query), {**parameters, "owner": proof.owner}
                    )
                    try:
                        result = parse(raw)
                    except (TypeError, ValueError):
                        raise PersistenceOperationError() from None
                return result
        except SQLAlchemyError as error:
            if _sqlstate(error) == "42501":
                raise AdministrationAccessDenied() from None
            if _sqlstate(error) == "P0001":
                raise PersistenceConflictError() from None
            raise translate_postgresql_error(error) from None
