"""Separate path-safe exception families for local backend storage."""


class StorageError(RuntimeError):
    """Base class for user-facing storage failures."""


class StorageNotFoundError(StorageError):
    """Raised when a requested project or run record is missing."""


class DecisionContinuityNotFoundError(StorageNotFoundError):
    """Raised when a valid run has no saved decision continuity sidecars."""


class StorageValidationError(StorageError):
    """Raised when a storage record or identifier is malformed."""


class StorageVersionError(StorageError):
    """Raised when a storage record uses an unsupported version."""


class StorageWriteError(StorageError):
    """Raised when a storage write or delete operation fails."""


class AutomaticReportHistoryError(RuntimeError):
    """Base class for safe automatic-report history failures."""


class AutomaticReportHistoryNotFoundError(AutomaticReportHistoryError):
    """Raised when an active automatic report does not exist."""


class AutomaticReportHistoryValidationError(AutomaticReportHistoryError):
    """Raised when history state or a save candidate is invalid."""


class AutomaticReportHistoryVersionError(AutomaticReportHistoryValidationError):
    """Raised when a history artifact uses an unsupported version."""


class AutomaticReportHistoryConflictError(AutomaticReportHistoryValidationError):
    """Raised when an active report ID is replayed with different content."""


class AutomaticReportHistoryRegenerationUnavailableError(
    AutomaticReportHistoryValidationError
):
    """Raised when a valid history record has no persisted rerun descriptor."""


class AutomaticReportHistoryWriteError(AutomaticReportHistoryError):
    """Raised when a history mutation cannot be committed safely."""


class AutomaticReportHistoryCleanupError(AutomaticReportHistoryWriteError):
    """Raised when committed cleanup cannot be reconciled before mutation."""
