"""Domain error types shared by the service and transport layers."""

from __future__ import annotations


class DomainError(Exception):
    """Base class for errors that map cleanly onto the public contract."""

    status = 500
    code = "domain_error"

    def __init__(self, message: str, *, code: str | None = None, status: int | None = None):
        super().__init__(message)
        self.message = message
        if code is not None:
            self.code = code
        if status is not None:
            self.status = status

    def payload(self) -> dict:
        return {"error": {"code": self.code, "message": self.message}}


class ValidationError(DomainError):
    status = 422
    code = "validation_error"

    def __init__(self, field_errors: list[dict], message: str = "validation failed"):
        super().__init__(message)
        self.field_errors = list(field_errors)

    def payload(self) -> dict:
        body = super().payload()
        body["field_errors"] = [dict(item) for item in self.field_errors]
        return body


class NotFoundError(DomainError):
    status = 404
    code = "not_found"


class ConflictError(DomainError):
    status = 409
    code = "conflict"


class PreconditionFailedError(DomainError):
    status = 412
    code = "precondition_failed"


class PreconditionRequiredError(DomainError):
    status = 428
    code = "precondition_required"


class InfrastructureError(DomainError):
    status = 503
    code = "infrastructure_unavailable"


def field_error(field: str, message: str) -> dict:
    return {"field": field, "message": message}


def error_payload(exc: BaseException) -> tuple[int, dict]:
    if isinstance(exc, DomainError):
        return exc.status, exc.payload()
    return 500, {"error": {"code": "internal_error", "message": "internal error"}}


def describe_errors() -> dict:
    return {
        "validation": ValidationError.status,
        "not_found": NotFoundError.status,
        "conflict": ConflictError.status,
        "precondition_failed": PreconditionFailedError.status,
        "precondition_required": PreconditionRequiredError.status,
        "infrastructure": InfrastructureError.status,
    }
