"""Strict notification dispatch within the existing protected incident boundary."""

from game_market_intel.administration_access import AdministrationRecord
from game_market_intel.administration_incidents import IncidentQuery
from game_market_intel.administration_notifications import (
    ApplyNotificationBatch,
    NotificationBatchQuery,
    PrepareNotificationBatch,
)
from game_market_intel.administration_operation_state import IncidentStateQuery
from game_market_intel.api.bff_administration_identity import BffAdministrationIdentity
from game_market_intel.authentication.mutation_guard import (
    SessionMutationRequestMetadata,
)
from game_market_intel.storage.persistence_errors import PersistenceValidationError


def execute_notification(
    identity: BffAdministrationIdentity,
    metadata: SessionMutationRequestMetadata,
    operation: str,
    raw: bytes,
) -> AdministrationRecord:
    if operation == "notifications":
        return identity.read_notifications(
            metadata, IncidentQuery.model_validate_json(raw)
        )
    if operation == "notification-state":
        return identity.read_notification_state(
            metadata, IncidentStateQuery.model_validate_json(raw)
        )
    if operation == "notification-prepare":
        return identity.prepare_notification_batch(
            metadata, PrepareNotificationBatch.model_validate_json(raw)
        )
    if operation == "notification-status":
        return identity.read_notification_batch(
            metadata, NotificationBatchQuery.model_validate_json(raw)
        )
    if operation == "notification-apply":
        return identity.apply_notification_batch(
            metadata, ApplyNotificationBatch.model_validate_json(raw)
        )
    raise PersistenceValidationError()
