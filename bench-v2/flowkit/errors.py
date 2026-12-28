"""Exception hierarchy for flowkit."""


class FlowError(Exception):
    """Base exception for all flowkit errors."""


class ConfigError(FlowError):
    """Raised when a pipeline configuration cannot be loaded or parsed."""


class ValidationError(FlowError):
    """Raised when a pipeline specification or expression is invalid."""


class CycleError(ValidationError):
    """Raised when a pipeline dependency graph contains a cycle."""

    def __init__(self, message: str, cycle: list[str] | None = None):
        super().__init__(message)
        self.cycle = cycle or []


class CacheError(FlowError):
    """Raised when cache storage or serialization fails."""


class ExecutionError(FlowError):
    """Raised when a node fails during pipeline execution."""

    def __init__(self, node_id: str, message: str, cause: Exception | None = None):
        super().__init__(f"Node '{node_id}' failed: {message}")
        self.node_id = node_id
        self.cause = cause
