"""Purpose-bound administration calls over the dedicated operator session family.

Every method owns one finite transaction, binds the current server session and
lets the database recheck the current identity/grant. No ordinary repository or
caller-supplied role/email can select this capability.
"""

from __future__ import annotations

import json
from collections.abc import Callable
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
from game_market_intel.administration_recovery import (
    ManualRecoveryPreview,
    ManualRecoveryReceipt,
    ManualRecoveryRequest,
    ManualRecoveryTarget,
)
from game_market_intel.administration_recovery_execution import ManualRecoveryStatus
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
    __slots__ = ("_factory", "_notifications")

    def __init__(
        self, factory: OperatorPostgresqlSessionFactory, *, notifications: bool = False
    ) -> None:
        if (
            type(factory) is not OperatorPostgresqlSessionFactory
            or type(notifications) is not bool
        ):
            raise PersistenceValidationError()
        self._factory = factory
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

    def __repr__(self) -> str:
        return "PostgresqlAdministration()"

    def read_access(self, request_id: UUID) -> AdministrationAccessState:
        """Audited menu eligibility, never permission to read administration data."""
        return self._execute(
            "SELECT gmi.read_administration_access(:owner,:request)",
            dict(request=_identifier(request_id)),
            lambda value: _access(value).model_copy(
                update={"notifications_enabled": self.notifications_enabled}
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
            or handoff.return_destination != "administration"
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
