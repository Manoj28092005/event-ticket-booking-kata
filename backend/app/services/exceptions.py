"""Domain-level exceptions mapped to HTTP responses at the API boundary."""


class DomainError(Exception):
    """Base domain exception."""


class ValidationError(DomainError):
    """Raised when input or domain state fails validation (400)."""


class UnauthorizedError(DomainError):
    """Raised on invalid authentication credentials or token (401)."""


class ForbiddenError(DomainError):
    """Raised when an authenticated/unverified actor lacks permission (403)."""


class NotFoundError(DomainError):
    """Raised when a requested domain entity does not exist (404)."""


class ConflictError(DomainError):
    """Raised when a uniqueness or state conflict occurs (409)."""
