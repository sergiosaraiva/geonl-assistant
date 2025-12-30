"""
Workflow Exception Taxonomy - Structured error codes for GeoNL workflows.

Provides consistent error classification for debugging, monitoring, and client handling.
"""
from enum import Enum
from typing import Any


class ErrorCode(str, Enum):
    """Structured error codes for workflow operations."""

    # =============================================================================
    # Validation Errors (1xxx)
    # =============================================================================
    VALIDATION_ERROR = "GeoNL-1000"
    INVALID_GOAL = "GeoNL-1001"
    INVALID_OPERATION = "GeoNL-1002"
    INVALID_PARAMETERS = "GeoNL-1003"
    INVALID_LAYER_REFERENCE = "GeoNL-1004"
    INVALID_STEP_DEPENDENCY = "GeoNL-1005"
    GOAL_TOO_SHORT = "GeoNL-1006"
    GOAL_TOO_LONG = "GeoNL-1007"

    # =============================================================================
    # Authentication/Authorization Errors (2xxx)
    # =============================================================================
    AUTH_ERROR = "GeoNL-2000"
    UNAUTHORIZED = "GeoNL-2001"
    FORBIDDEN = "GeoNL-2002"
    TOKEN_EXPIRED = "GeoNL-2003"
    TOKEN_INVALID = "GeoNL-2004"
    WORKFLOW_ACCESS_DENIED = "GeoNL-2005"

    # =============================================================================
    # Resource Errors (3xxx)
    # =============================================================================
    RESOURCE_ERROR = "GeoNL-3000"
    WORKFLOW_NOT_FOUND = "GeoNL-3001"
    STEP_NOT_FOUND = "GeoNL-3002"
    LAYER_NOT_FOUND = "GeoNL-3003"
    USER_NOT_FOUND = "GeoNL-3004"
    RESULT_NOT_FOUND = "GeoNL-3005"

    # =============================================================================
    # State Errors (4xxx)
    # =============================================================================
    STATE_ERROR = "GeoNL-4000"
    WORKFLOW_ALREADY_EXECUTING = "GeoNL-4001"
    WORKFLOW_ALREADY_COMPLETED = "GeoNL-4002"
    WORKFLOW_CANCELLED = "GeoNL-4003"
    WORKFLOW_NOT_READY = "GeoNL-4004"
    STEP_ALREADY_COMPLETED = "GeoNL-4005"
    MISSING_DEPENDENCIES = "GeoNL-4006"

    # =============================================================================
    # Execution Errors (5xxx)
    # =============================================================================
    EXECUTION_ERROR = "GeoNL-5000"
    STEP_EXECUTION_FAILED = "GeoNL-5001"
    SPATIAL_QUERY_FAILED = "GeoNL-5002"
    BUFFER_OPERATION_FAILED = "GeoNL-5003"
    INTERSECTION_FAILED = "GeoNL-5004"
    AGGREGATION_FAILED = "GeoNL-5005"
    SCORING_FAILED = "GeoNL-5006"
    FILTER_FAILED = "GeoNL-5007"

    # =============================================================================
    # External Service Errors (6xxx)
    # =============================================================================
    EXTERNAL_SERVICE_ERROR = "GeoNL-6000"
    LLM_API_ERROR = "GeoNL-6001"
    LLM_RATE_LIMITED = "GeoNL-6002"
    LLM_TIMEOUT = "GeoNL-6003"
    LLM_INVALID_RESPONSE = "GeoNL-6004"
    DATABASE_ERROR = "GeoNL-6005"
    DATABASE_TIMEOUT = "GeoNL-6006"

    # =============================================================================
    # Resource Limit Errors (7xxx)
    # =============================================================================
    LIMIT_ERROR = "GeoNL-7000"
    QUOTA_EXCEEDED = "GeoNL-7001"
    RATE_LIMIT_EXCEEDED = "GeoNL-7002"
    MAX_STEPS_EXCEEDED = "GeoNL-7003"
    MAX_RESULTS_EXCEEDED = "GeoNL-7004"
    CONNECTION_LIMIT_EXCEEDED = "GeoNL-7005"

    # =============================================================================
    # Security Errors (8xxx)
    # =============================================================================
    SECURITY_ERROR = "GeoNL-8000"
    PROMPT_INJECTION_DETECTED = "GeoNL-8001"
    SQL_INJECTION_DETECTED = "GeoNL-8002"
    INVALID_INPUT_DETECTED = "GeoNL-8003"


# Error code descriptions for documentation and monitoring
ERROR_DESCRIPTIONS: dict[ErrorCode, str] = {
    ErrorCode.VALIDATION_ERROR: "General validation error",
    ErrorCode.INVALID_GOAL: "Workflow goal is invalid or malformed",
    ErrorCode.INVALID_OPERATION: "Unsupported operation type in workflow step",
    ErrorCode.INVALID_PARAMETERS: "Invalid parameters for operation",
    ErrorCode.INVALID_LAYER_REFERENCE: "Referenced layer does not exist",
    ErrorCode.INVALID_STEP_DEPENDENCY: "Step dependency is invalid or circular",
    ErrorCode.GOAL_TOO_SHORT: "Goal must be at least 10 characters",
    ErrorCode.GOAL_TOO_LONG: "Goal exceeds maximum length of 1000 characters",

    ErrorCode.AUTH_ERROR: "General authentication error",
    ErrorCode.UNAUTHORIZED: "User is not authenticated",
    ErrorCode.FORBIDDEN: "User lacks permission for this action",
    ErrorCode.TOKEN_EXPIRED: "Authentication token has expired",
    ErrorCode.TOKEN_INVALID: "Authentication token is invalid",
    ErrorCode.WORKFLOW_ACCESS_DENIED: "User cannot access this workflow",

    ErrorCode.RESOURCE_ERROR: "General resource error",
    ErrorCode.WORKFLOW_NOT_FOUND: "Workflow does not exist",
    ErrorCode.STEP_NOT_FOUND: "Workflow step does not exist",
    ErrorCode.LAYER_NOT_FOUND: "GIS layer does not exist",
    ErrorCode.USER_NOT_FOUND: "User does not exist",
    ErrorCode.RESULT_NOT_FOUND: "Step result not found",

    ErrorCode.STATE_ERROR: "General workflow state error",
    ErrorCode.WORKFLOW_ALREADY_EXECUTING: "Workflow is already running",
    ErrorCode.WORKFLOW_ALREADY_COMPLETED: "Workflow has already completed",
    ErrorCode.WORKFLOW_CANCELLED: "Workflow was cancelled",
    ErrorCode.WORKFLOW_NOT_READY: "Workflow is not ready for execution",
    ErrorCode.STEP_ALREADY_COMPLETED: "Step has already been executed",
    ErrorCode.MISSING_DEPENDENCIES: "Required dependent steps not completed",

    ErrorCode.EXECUTION_ERROR: "General execution error",
    ErrorCode.STEP_EXECUTION_FAILED: "Step execution failed",
    ErrorCode.SPATIAL_QUERY_FAILED: "Spatial query operation failed",
    ErrorCode.BUFFER_OPERATION_FAILED: "Buffer operation failed",
    ErrorCode.INTERSECTION_FAILED: "Intersection operation failed",
    ErrorCode.AGGREGATION_FAILED: "Aggregation operation failed",
    ErrorCode.SCORING_FAILED: "Scoring operation failed",
    ErrorCode.FILTER_FAILED: "Filter operation failed",

    ErrorCode.EXTERNAL_SERVICE_ERROR: "External service error",
    ErrorCode.LLM_API_ERROR: "LLM API call failed",
    ErrorCode.LLM_RATE_LIMITED: "LLM API rate limit exceeded",
    ErrorCode.LLM_TIMEOUT: "LLM API request timed out",
    ErrorCode.LLM_INVALID_RESPONSE: "LLM returned invalid response",
    ErrorCode.DATABASE_ERROR: "Database operation failed",
    ErrorCode.DATABASE_TIMEOUT: "Database operation timed out",

    ErrorCode.LIMIT_ERROR: "Resource limit error",
    ErrorCode.QUOTA_EXCEEDED: "Storage or usage quota exceeded",
    ErrorCode.RATE_LIMIT_EXCEEDED: "API rate limit exceeded",
    ErrorCode.MAX_STEPS_EXCEEDED: "Maximum workflow steps exceeded",
    ErrorCode.MAX_RESULTS_EXCEEDED: "Maximum result count exceeded",
    ErrorCode.CONNECTION_LIMIT_EXCEEDED: "Connection limit exceeded",

    ErrorCode.SECURITY_ERROR: "Security error",
    ErrorCode.PROMPT_INJECTION_DETECTED: "Potential prompt injection detected",
    ErrorCode.SQL_INJECTION_DETECTED: "Potential SQL injection detected",
    ErrorCode.INVALID_INPUT_DETECTED: "Invalid or suspicious input detected",
}


class WorkflowError(Exception):
    """Base exception for workflow-related errors."""

    def __init__(
        self,
        message: str,
        code: ErrorCode = ErrorCode.EXECUTION_ERROR,
        details: dict[str, Any] | None = None,
        recoverable: bool = False,
    ):
        """
        Initialize workflow error.

        Args:
            message: Human-readable error message
            code: Structured error code
            details: Additional error context
            recoverable: Whether the error is potentially recoverable
        """
        super().__init__(message)
        self.message = message
        self.code = code
        self.details = details or {}
        self.recoverable = recoverable

    def to_dict(self) -> dict[str, Any]:
        """Convert error to dictionary for API response."""
        return {
            "code": self.code.value,
            "message": self.message,
            "description": ERROR_DESCRIPTIONS.get(self.code, "Unknown error"),
            "details": self.details,
            "recoverable": self.recoverable,
        }


class ValidationError(WorkflowError):
    """Validation-related errors."""

    def __init__(
        self,
        message: str,
        code: ErrorCode = ErrorCode.VALIDATION_ERROR,
        details: dict[str, Any] | None = None,
    ):
        super().__init__(message, code, details, recoverable=True)


class AuthorizationError(WorkflowError):
    """Authorization-related errors."""

    def __init__(
        self,
        message: str,
        code: ErrorCode = ErrorCode.AUTH_ERROR,
        details: dict[str, Any] | None = None,
    ):
        super().__init__(message, code, details, recoverable=False)


class ResourceNotFoundError(WorkflowError):
    """Resource not found errors."""

    def __init__(
        self,
        message: str,
        code: ErrorCode = ErrorCode.RESOURCE_ERROR,
        details: dict[str, Any] | None = None,
    ):
        super().__init__(message, code, details, recoverable=False)


class StateError(WorkflowError):
    """Workflow state errors."""

    def __init__(
        self,
        message: str,
        code: ErrorCode = ErrorCode.STATE_ERROR,
        details: dict[str, Any] | None = None,
    ):
        super().__init__(message, code, details, recoverable=True)


class ExecutionError(WorkflowError):
    """Execution-related errors."""

    def __init__(
        self,
        message: str,
        code: ErrorCode = ErrorCode.EXECUTION_ERROR,
        details: dict[str, Any] | None = None,
        recoverable: bool = False,
    ):
        super().__init__(message, code, details, recoverable)


class ExternalServiceError(WorkflowError):
    """External service errors."""

    def __init__(
        self,
        message: str,
        code: ErrorCode = ErrorCode.EXTERNAL_SERVICE_ERROR,
        details: dict[str, Any] | None = None,
    ):
        super().__init__(message, code, details, recoverable=True)


class LimitExceededError(WorkflowError):
    """Resource limit exceeded errors."""

    def __init__(
        self,
        message: str,
        code: ErrorCode = ErrorCode.LIMIT_ERROR,
        details: dict[str, Any] | None = None,
    ):
        super().__init__(message, code, details, recoverable=True)


class SecurityError(WorkflowError):
    """Security-related errors."""

    def __init__(
        self,
        message: str,
        code: ErrorCode = ErrorCode.SECURITY_ERROR,
        details: dict[str, Any] | None = None,
    ):
        super().__init__(message, code, details, recoverable=False)
