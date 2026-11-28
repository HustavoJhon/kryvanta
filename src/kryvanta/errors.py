"""Application exceptions with a stable error code and HTTP status."""

from __future__ import annotations


class KryvantaError(Exception):
    code: str = "internal_error"
    status_code: int = 500

    def __init__(self, message: str, *, details: dict[str, object] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or {}


class NotFoundError(KryvantaError):
    code = "not_found"
    status_code = 404


class ValidationError(KryvantaError):
    code = "validation_error"
    status_code = 422


class DataUnavailableError(KryvantaError):
    code = "data_unavailable"
    status_code = 503


class ComputingError(KryvantaError):
    """A long derived artifact is being computed in the background; retry later."""

    code = "computing"
    status_code = 503
