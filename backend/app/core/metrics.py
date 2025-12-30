"""
Prometheus metrics for GeoNL Assistant.

Provides metrics for workflow execution, task monitoring, and system health.
"""
from prometheus_client import Counter, Gauge, Histogram

# =============================================================================
# Workflow Metrics
# =============================================================================

workflow_created_total = Counter(
    "workflow_created_total",
    "Total workflows created",
    ["status"],  # planning, completed, failed
)

workflow_execution_duration_seconds = Histogram(
    "workflow_execution_duration_seconds",
    "Workflow execution duration in seconds",
    ["status"],  # completed, failed, timeout
    buckets=[1, 5, 10, 30, 60, 120, 300, 600],  # 1s to 10min
)

workflow_steps_total = Counter(
    "workflow_steps_total",
    "Total workflow steps executed",
    ["operation", "status"],  # operation type (spatial_query, buffer, etc.), status (completed/failed)
)

active_workflows = Gauge(
    "active_workflows",
    "Number of currently executing workflows",
)

workflow_steps_per_workflow = Histogram(
    "workflow_steps_per_workflow",
    "Number of steps in each workflow",
    buckets=[1, 2, 3, 5, 7, 10, 15, 20],
)

# =============================================================================
# Background Task Metrics
# =============================================================================

background_tasks_total = Counter(
    "background_tasks_total",
    "Total background tasks executed",
    ["task_type", "status"],  # task_type (workflow, export, etc.), status (completed/failed/timeout)
)

background_task_duration_seconds = Histogram(
    "background_task_duration_seconds",
    "Background task execution duration in seconds",
    ["task_type"],
    buckets=[1, 5, 10, 30, 60, 120, 300, 600],
)

active_background_tasks = Gauge(
    "active_background_tasks",
    "Number of currently executing background tasks",
    ["task_type"],
)

# =============================================================================
# Step Operation Metrics
# =============================================================================

step_execution_duration_seconds = Histogram(
    "step_execution_duration_seconds",
    "Individual step execution duration in seconds",
    ["operation_type", "status"],
    buckets=[0.1, 0.5, 1, 2, 5, 10, 30, 60],
)

step_results_count = Histogram(
    "step_results_count",
    "Number of features returned by step operations",
    ["operation_type"],
    buckets=[0, 1, 10, 50, 100, 500, 1000, 5000, 10000],
)

# =============================================================================
# Error Metrics
# =============================================================================

workflow_errors_total = Counter(
    "workflow_errors_total",
    "Total workflow errors by type",
    ["error_type"],  # validation_error, execution_error, timeout_error, dependency_error
)

step_errors_total = Counter(
    "step_errors_total",
    "Total step errors by operation type",
    ["operation_type", "error_type"],
)

# =============================================================================
# OpenAI / LLM Metrics
# =============================================================================

llm_requests_total = Counter(
    "llm_requests_total",
    "Total LLM API requests",
    ["model", "operation", "status"],  # model name, operation type, success/failure
)

llm_tokens_total = Counter(
    "llm_tokens_total",
    "Total tokens used in LLM requests",
    ["model", "token_type"],  # model name, token type (prompt/completion)
)

llm_request_duration_seconds = Histogram(
    "llm_request_duration_seconds",
    "LLM request duration in seconds",
    ["model", "operation"],
    buckets=[0.5, 1, 2, 3, 5, 10, 15, 30],
)

llm_estimated_cost_dollars = Counter(
    "llm_estimated_cost_dollars",
    "Estimated LLM API cost in dollars (approximate)",
    ["model"],
)

# OpenAI pricing (approximate as of Jan 2025)
# GPT-4 Turbo: $0.01/1K input, $0.03/1K output
# GPT-4o: $0.005/1K input, $0.015/1K output
OPENAI_PRICING = {
    "gpt-4-turbo": {"input": 0.01, "output": 0.03},
    "gpt-4-turbo-preview": {"input": 0.01, "output": 0.03},
    "gpt-4o": {"input": 0.005, "output": 0.015},
    "gpt-4o-mini": {"input": 0.00015, "output": 0.0006},
    "gpt-4": {"input": 0.03, "output": 0.06},
    "gpt-3.5-turbo": {"input": 0.0005, "output": 0.0015},
}


def record_llm_usage(
    model: str,
    operation: str,
    prompt_tokens: int,
    completion_tokens: int,
    duration_seconds: float,
    success: bool = True,
) -> dict:
    """
    Record LLM usage metrics and calculate estimated cost.

    Args:
        model: Model name (e.g., "gpt-4-turbo")
        operation: Operation type (e.g., "parse_query", "generate_plan")
        prompt_tokens: Number of input tokens
        completion_tokens: Number of output tokens
        duration_seconds: Request duration
        success: Whether the request succeeded

    Returns:
        Dict with usage summary including estimated cost
    """
    status = "success" if success else "failure"

    # Record request count
    llm_requests_total.labels(model=model, operation=operation, status=status).inc()

    # Record tokens
    llm_tokens_total.labels(model=model, token_type="prompt").inc(prompt_tokens)
    llm_tokens_total.labels(model=model, token_type="completion").inc(completion_tokens)

    # Record duration
    llm_request_duration_seconds.labels(model=model, operation=operation).observe(duration_seconds)

    # Calculate and record estimated cost
    pricing = OPENAI_PRICING.get(model, {"input": 0.01, "output": 0.03})
    input_cost = (prompt_tokens / 1000) * pricing["input"]
    output_cost = (completion_tokens / 1000) * pricing["output"]
    total_cost = input_cost + output_cost

    llm_estimated_cost_dollars.labels(model=model).inc(total_cost)

    return {
        "model": model,
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "total_tokens": prompt_tokens + completion_tokens,
        "estimated_cost_dollars": round(total_cost, 6),
        "duration_seconds": round(duration_seconds, 3),
    }


# =============================================================================
# WebSocket Metrics
# =============================================================================

websocket_connections_total = Counter(
    "websocket_connections_total",
    "Total WebSocket connections",
    ["status"],  # connected, disconnected, rejected
)

websocket_active_connections = Gauge(
    "websocket_active_connections",
    "Number of active WebSocket connections",
)

websocket_messages_total = Counter(
    "websocket_messages_total",
    "Total WebSocket messages",
    ["direction", "message_type"],  # inbound/outbound, progress/heartbeat/error
)

# =============================================================================
# Circuit Breaker Metrics
# =============================================================================

circuit_breaker_state = Gauge(
    "circuit_breaker_state",
    "Circuit breaker state (0=closed, 1=half_open, 2=open)",
    ["name"],
)

circuit_breaker_trips_total = Counter(
    "circuit_breaker_trips_total",
    "Total circuit breaker trips to open state",
    ["name"],
)
