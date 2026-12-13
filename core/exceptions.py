class ApplicationError(Exception):
    """Base error raised by the business logic, turned into a clean API response."""

    status_code = 400

    def __init__(self, message: str, extra: dict | None = None):
        super().__init__(message)
        self.message = message
        self.extra = extra or {}


class ExternalServiceError(ApplicationError):
    """A third-party service (routing, geocoding) failed or is unavailable."""

    status_code = 502
