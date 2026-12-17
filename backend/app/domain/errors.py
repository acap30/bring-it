class DomainError(Exception):
    """Base for business-rule failures. The API layer maps each subclass to an HTTP status."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class ValidationError(DomainError):
    """Input breaks a business rule (e.g. password policy)."""


class ConflictError(DomainError):
    """The operation clashes with existing state (e.g. username already taken)."""


class AuthenticationError(DomainError):
    """The caller's identity could not be established."""


class PermissionDeniedError(DomainError):
    """The caller is known but not allowed to perform the operation."""


class NotFoundError(DomainError):
    """The requested resource does not exist (or is not visible to the caller)."""
