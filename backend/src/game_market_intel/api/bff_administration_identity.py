"""Bind protected administration to existing login and CSRF services.

The acting identity always comes from the server session, never browser claims.
The operator database rechecks the live grant and session in every transaction.
"""

from __future__ import annotations

from typing import Literal
from uuid import UUID

from game_market_intel.administration_access import AdministrationAccessState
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
from game_market_intel.administration_notification_views import (
    NotificationObservation,
    NotificationPage,
)
from game_market_intel.administration_notifications import (
    ApplyNotificationBatch,
    NotificationBatchQuery,
    NotificationBatchStatus,
    PrepareNotificationBatch,
)
from game_market_intel.administration_operation_state import (
    IncidentOperationState,
    IncidentStateQuery,
)
from game_market_intel.administration_provider_health import ProviderHealth
from game_market_intel.administration_recovery import (
    ManualRecoveryPreview,
    ManualRecoveryRequest,
    ManualRecoveryTarget,
)
from game_market_intel.administration_recovery_execution import (
    ManualRecoveryLookupFactory,
    ManualRecoveryQuery,
    ManualRecoveryStatus,
    execute_manual_review,
)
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
from game_market_intel.administration_web_quote_proposal import (
    WebQuoteProposal,
    WebQuoteTarget,
)
from game_market_intel.api.bff_session_runtime import BffSessionRuntime
from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    authorization_scope,
    bind_session,
    current_authorization,
)
from game_market_intel.authentication.current_session import (
    CurrentSessionResolution,
    SafeAuthenticatedSessionContext,
)
from game_market_intel.authentication.mutation_guard import (
    SessionMutationAuthorizationResult,
    SessionMutationRequestMetadata,
)
from game_market_intel.authentication.oidc_callback import OidcCallbackHandoffMaterial
from game_market_intel.storage.persistence_errors import PersistenceConflictError
from game_market_intel.storage.postgresql.administration import (
    PostgresqlAdministration,
)

type AdministrationRequestError = Literal[
    "authentication_required", "access_denied", "service_unavailable"
]


class AdministrationRequestDenied(RuntimeError):
    """Closed local error; privilege refusal does not clear a valid user login."""

    def __init__(
        self, code: AdministrationRequestError, *, clear_session: bool = False
    ) -> None:
        super().__init__("Administration request unavailable.")
        self.code = code
        self.clear_session = clear_session


def _context(
    value: CurrentSessionResolution | SessionMutationAuthorizationResult,
    *,
    mutation: bool,
) -> SafeAuthenticatedSessionContext:
    expected_type = (
        SessionMutationAuthorizationResult if mutation else CurrentSessionResolution
    )
    if type(value) is not expected_type:
        raise AdministrationRequestDenied("service_unavailable")
    value.__post_init__()
    if value.outcome == "service_unavailable":
        raise AdministrationRequestDenied("service_unavailable")
    if value.outcome in (
        "anonymous",
        "invalid_session",
        "account_unavailable",
        "deletion_pending",
    ):
        raise AdministrationRequestDenied(
            "authentication_required",
            clear_session=value.cookie_disposition == "clear_cookie",
        )
    expected = "authorized" if mutation else "authenticated"
    if value.outcome != expected:
        raise AdministrationRequestDenied("access_denied")
    context = value.context
    if type(context) is not SafeAuthenticatedSessionContext:
        raise AdministrationRequestDenied("service_unavailable")
    context.__post_init__()
    if context.user_role != "operator_admin":
        raise AdministrationRequestDenied("access_denied")
    if context.credential_digest is None:
        raise AdministrationRequestDenied("authentication_required")
    return context


class BffAdministrationIdentity:
    __slots__ = ("_session", "_store", "_recovery_lookup")

    def __init__(
        self,
        session: BffSessionRuntime,
        store: PostgresqlAdministration,
        *,
        recovery_lookup: ManualRecoveryLookupFactory | None = None,
    ) -> None:
        if (
            type(session) is not BffSessionRuntime
            or type(store) is not PostgresqlAdministration
            or (recovery_lookup is not None and not callable(recovery_lookup))
        ):
            raise ValueError("Administration dependencies are invalid.")
        self._session, self._store = session, store
        self._recovery_lookup = recovery_lookup

    def __repr__(self) -> str:
        return "BffAdministrationIdentity()"

    def read_access(
        self, cookie: str | None, request_id: UUID
    ) -> AdministrationAccessState:
        with authorization_scope():
            bind_session(self._resolve(cookie, request_id))
            return self._store.read_access(request_id)

    def read_allowance(
        self, metadata: SessionMutationRequestMetadata, target: UUID
    ) -> AllowanceState:
        with authorization_scope():
            self._bind_mutation(metadata)
            return self._store.read_allowance(target, metadata.correlation_id)

    def read_accounts(
        self,
        metadata: SessionMutationRequestMetadata,
        query: AdministrationAccountQuery,
    ) -> AdministrationAccountPage:
        with authorization_scope():
            self._bind_mutation(metadata)
            return self._store.read_accounts(query)

    def preview_allowance(
        self,
        metadata: SessionMutationRequestMetadata,
        state: AllowanceState,
        change: AllowanceChange,
    ) -> AllowancePreview:
        # The browser's snapshot is a CAS proposal, never permission or usage.
        current = self.read_allowance(metadata, change.target_user_id)
        if current.model_dump(exclude={"observed_at"}) != state.model_dump(
            exclude={"observed_at"}
        ):
            raise PersistenceConflictError()
        return current.preview(change)

    def change_allowance(
        self,
        metadata: SessionMutationRequestMetadata,
        state: AllowanceState,
        change: AllowanceChange,
    ) -> AllowancePreview:
        with authorization_scope():
            self._bind_mutation(metadata)
            # SQL checks current privilege, recent reauthentication and snapshot
            # atomically. A matching old receipt is replayed before current-day
            # checks; do not replace that binding with a fresh read here.
            return self._store.change_allowance(change, state)

    def read_incidents(
        self, metadata: SessionMutationRequestMetadata, query: IncidentQuery
    ) -> IncidentPage:
        with authorization_scope():
            self._bind_mutation(metadata)
            return self._store.read_incidents(query)

    @property
    def notifications_enabled(self) -> bool:
        return self._store.notifications_enabled

    @property
    def web_accounting_enabled(self) -> bool:
        return self._store.web_accounting_enabled

    @property
    def risk_inventory_enabled(self) -> bool:
        return self._store.risk_inventory_enabled

    def read_risk_inventory(
        self, metadata: SessionMutationRequestMetadata, query: RiskInventoryQuery
    ) -> RiskInventory:
        with authorization_scope():
            self._bind_mutation(metadata)
            return self._store.read_risk_inventory(query)

    def review_risk_page(
        self, metadata: SessionMutationRequestMetadata, query: RiskReviewPage
    ) -> RiskReviewReceipt:
        with authorization_scope():
            self._bind_mutation(metadata)
            return self._store.review_risk_page(query)

    def risk_review_status(
        self, metadata: SessionMutationRequestMetadata, query: RiskReviewQuery
    ) -> RiskReviewReceipt | None:
        with authorization_scope():
            self._bind_mutation(metadata)
            return self._store.risk_review_status(query)

    def read_web_accounting(
        self, metadata: SessionMutationRequestMetadata, query: WebAccountingQuery
    ) -> WebAccountingPage:
        with authorization_scope():
            self._bind_mutation(metadata)
            return self._store.read_web_accounting(query)

    def recover_web_money(
        self, metadata: SessionMutationRequestMetadata, query: WebMoneyRecoveryRequest
    ) -> WebMoneyRecoveryReceipt:
        with authorization_scope():
            self._bind_mutation(metadata)
            return self._store.recover_web_money(query)

    def read_web_money_recovery(
        self, metadata: SessionMutationRequestMetadata, query: WebMoneyRecoveryRequest
    ) -> WebMoneyRecoveryReceipt | None:
        with authorization_scope():
            self._bind_mutation(metadata)
            return self._store.read_web_money_recovery(query)

    def web_quote_proposal(
        self,
        metadata: SessionMutationRequestMetadata,
        query: WebQuoteTarget,
        *,
        apply: bool = False,
    ) -> WebQuoteProposal | None:
        with authorization_scope():
            self._bind_mutation(metadata)
            return self._store.web_quote_proposal(query, apply=apply)

    def read_notifications(
        self, metadata: SessionMutationRequestMetadata, query: IncidentQuery
    ) -> NotificationPage:
        with authorization_scope():
            self._bind_mutation(metadata)
            return self._store.notifications.read_page(query)

    def read_notification_state(
        self, metadata: SessionMutationRequestMetadata, query: IncidentStateQuery
    ) -> NotificationObservation:
        with authorization_scope():
            self._bind_mutation(metadata)
            return self._store.notifications.read_state(query)

    def prepare_notification_batch(
        self,
        metadata: SessionMutationRequestMetadata,
        request: PrepareNotificationBatch,
    ) -> NotificationBatchStatus:
        with authorization_scope():
            self._bind_mutation(metadata)
            return self._store.notifications.prepare(request)

    def read_notification_batch(
        self, metadata: SessionMutationRequestMetadata, query: NotificationBatchQuery
    ) -> NotificationBatchStatus:
        with authorization_scope():
            self._bind_mutation(metadata)
            return self._store.notifications.read_batch(query)

    def apply_notification_batch(
        self, metadata: SessionMutationRequestMetadata, request: ApplyNotificationBatch
    ) -> NotificationBatchStatus:
        with authorization_scope():
            self._bind_mutation(metadata)
            return self._store.notifications.apply(request)

    def read_incident(
        self, metadata: SessionMutationRequestMetadata, query: IncidentTimelineQuery
    ) -> IncidentTimeline:
        with authorization_scope():
            self._bind_mutation(metadata)
            return self._store.read_incident(query)

    def read_incident_state(
        self, metadata: SessionMutationRequestMetadata, query: IncidentStateQuery
    ) -> IncidentOperationState:
        with authorization_scope():
            self._bind_mutation(metadata)
            return self._store.read_incident_state(query)

    def read_incident_admission(
        self, metadata: SessionMutationRequestMetadata, query: IncidentStateQuery
    ) -> IncidentAdmissionState:
        with authorization_scope():
            self._bind_mutation(metadata)
            return self._store.read_incident_admission(query)

    def acknowledge_incident(
        self,
        metadata: SessionMutationRequestMetadata,
        request: IncidentAcknowledgementRequest,
    ) -> IncidentAcknowledgement:
        with authorization_scope():
            self._bind_mutation(metadata)
            return self._store.acknowledge_incident(request)

    def read_provider_health(
        self,
        metadata: SessionMutationRequestMetadata,
        *,
        include_disposition: bool = False,
    ) -> ProviderHealth:
        with authorization_scope():
            self._bind_mutation(metadata)
            return self._store.read_provider_health(
                include_disposition=include_disposition
            )

    def read_attention_summary(
        self, metadata: SessionMutationRequestMetadata
    ) -> AttentionSummary:
        with authorization_scope():
            self._bind_mutation(metadata)
            return self._store.read_attention_summary()

    def read_incident_attention(
        self, metadata: SessionMutationRequestMetadata, query: IncidentStateQuery
    ) -> IncidentAttention:
        """Read priority without acknowledging it or changing account status."""
        with authorization_scope():
            self._bind_mutation(metadata)
            return self._store.read_incident_attention(query)

    def acknowledge_attention(
        self,
        metadata: SessionMutationRequestMetadata,
        request: AttentionAcknowledgementRequest,
    ) -> AttentionAcknowledgement:
        with authorization_scope():
            self._bind_mutation(metadata)
            return self._store.acknowledge_attention(request)

    def preview_recovery(
        self, metadata: SessionMutationRequestMetadata, target: ManualRecoveryTarget
    ) -> ManualRecoveryPreview:
        with authorization_scope():
            self._bind_mutation(metadata)
            return self._store.read_recovery(target)

    def recovery_status(
        self, metadata: SessionMutationRequestMetadata, query: ManualRecoveryQuery
    ) -> ManualRecoveryStatus:
        with authorization_scope():
            self._bind_mutation(metadata)
            return self._store.read_recovery_status(query.request_id)

    def check_recovery(
        self, metadata: SessionMutationRequestMetadata, request: ManualRecoveryRequest
    ) -> ManualRecoveryStatus:
        with authorization_scope():
            self._bind_mutation(metadata)
            if self._recovery_lookup is None:
                raise AdministrationRequestDenied("service_unavailable")
            return execute_manual_review(
                self._store,
                request,
                self._recovery_lookup,
                clock=self._session.completed_at,
            )

    def _bind_mutation(self, metadata: SessionMutationRequestMetadata) -> None:
        # Passive management requests do not renew the login idle deadline.
        checked = self._session.mutation_guard.authorize(
            metadata, business_activity=False
        )
        bind_session(_context(checked, mutation=True))

    def prepare(
        self, metadata: SessionMutationRequestMetadata
    ) -> BusinessSessionAuthorization:
        """Validate login, origin, CSRF and current grant before provider work."""
        with authorization_scope():
            self._bind_mutation(metadata)
            self._store.read_access(metadata.correlation_id)
            proof = current_authorization()
            if proof is None:
                raise AdministrationRequestDenied("authentication_required")
            return proof

    def begin(
        self, proof: BusinessSessionAuthorization, attempt: UUID, request_id: UUID
    ) -> None:
        if type(proof) is not BusinessSessionAuthorization:
            raise AdministrationRequestDenied("authentication_required")
        with authorization_scope(proof):
            # Rechecks authority after provider preflight and attempt creation.
            self._store.begin_challenge(attempt, request_id)

    def complete(
        self,
        issued_cookie: str,
        handoff: OidcCallbackHandoffMaterial,
        request_id: UUID,
    ) -> None:
        with authorization_scope():
            # The new cookie comes only from the internal completed OIDC handoff.
            bind_session(self._resolve(issued_cookie, request_id))
            self._store.complete_challenge(handoff, request_id)

    def _resolve(
        self, cookie: str | None, request_id: UUID
    ) -> SafeAuthenticatedSessionContext:
        return _context(
            self._session.current_session.resolve(
                cookie, correlation_id=request_id, business_activity=False
            ),
            mutation=False,
        )
