from enum import Enum


class DiagnosticScope(Enum):

    PLATFORM = "Platform"
    DOMAIN = "Domain"
    APPLICATION = "Application"
    INFRASTRUCTURE = "Infrastructure"


class _DiagnosticError(Exception):

    def __init__(self, message: str, *, scope: DiagnosticScope, name: str | None = None, hint: str | None = None) -> None:

        error_message = f"\n{scope.value}"

        if name:
            error_message += f" '{name}'"

        error_message += f": {message}"

        if hint:
            error_message += f"\nHint: {hint}"

        super().__init__(error_message)


class ConfigurationError(_DiagnosticError, ValueError):

    def __init__(self, message: str, *, scope: DiagnosticScope = DiagnosticScope.PLATFORM, name: str | None = None, hint: str | None = None) -> None:

        super().__init__(message, scope=scope, name=name, hint=hint)


class InfrastructureError(_DiagnosticError, RuntimeError):

    def __init__(self, message: str, *, scope: DiagnosticScope = DiagnosticScope.INFRASTRUCTURE, name: str | None = None, hint: str | None = None) -> None:

        super().__init__(message, scope=scope, name=name, hint=hint)
