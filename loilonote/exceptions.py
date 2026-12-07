class LoiLoError(Exception):
    """Base exception for the wrapper."""


class AuthenticationError(LoiLoError):
    """A session is missing, expired or unusable."""


class SessionExpiredError(AuthenticationError):
    """LoiLo rejected the supplied Web session and requires a new login."""


class ProtocolError(LoiLoError):
    """The server response did not match the expected protocol."""


class NoteConflictError(ProtocolError):
    """A private note changed after its local snapshot was loaded."""


class TransportError(LoiLoError):
    """The network request could not be completed."""


class APIError(LoiLoError):
    """An API request failed. The error omits response data and the URL."""

    def __init__(self, status_code: int, operation: str) -> None:
        self.status_code = status_code
        self.operation = operation
        super().__init__(f"{operation}: HTTP {status_code}")


class UnauthorizedError(APIError, AuthenticationError):
    """The API returned 401."""


class ForbiddenError(APIError):
    """The API returned 403."""


class RateLimitError(APIError):
    """The API returned 429."""
