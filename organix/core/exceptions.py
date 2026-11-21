"""Custom exceptions for Organix."""


class OrganixError(Exception):
    """Base exception for all Organix operations."""
    pass


class SafetyViolationError(OrganixError):
    """Raised when an operation violates a safety invariant (e.g. overwriting, path escaping)."""
    pass


class FileConflictError(SafetyViolationError):
    """Raised when a file conflict occurs and no collision strategy resolves it."""
    pass


class InvalidPathError(OrganixError):
    """Raised when a file or directory path is invalid or illegal under Windows file system rules."""
    pass


class OperationCancelledError(OrganixError):
    """Raised when an operation was cancelled by the user."""
    pass
