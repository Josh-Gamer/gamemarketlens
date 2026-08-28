"""Bounded, secret-safe failures for relational persistence adapters."""


class PersistenceError(RuntimeError):
    """Base class for safe persistence failures."""

    message = "Persistence operation failed."

    def __init__(self) -> None:
        super().__init__(self.message)


class PersistenceNotFoundError(PersistenceError):
    """Raised when the requested persistence record is unavailable."""

    message = "Persistence record was not found."


class PersistenceConflictError(PersistenceError):
    """Raised when durable state conflicts with the requested mutation."""

    message = "Persistence operation conflicts with existing state."


class PersistenceValidationError(PersistenceError):
    """Raised when persistence input violates a bounded storage invariant."""

    message = "Persistence operation was rejected."


class PersistenceUnavailableError(PersistenceError):
    """Raised when the persistence service cannot be reached or used."""

    message = "Persistence service is unavailable."


class PersistenceOperationError(PersistenceError):
    """Raised for an otherwise unclassified persistence operation failure."""


class PersistenceUnitOfWorkStateError(PersistenceError):
    """Raised when a unit of work is used outside its active state."""

    message = "Persistence unit of work is not active."
