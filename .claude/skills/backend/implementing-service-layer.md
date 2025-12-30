---
name: implementing-service-layer
description: Creates service classes for GeoNL business logic using singleton patterns via lru_cache, async methods, and dependency injection. Use when implementing query orchestration, LLM integration, GIS operations, or layer management.
---

# Implementing Service Layer

## Quick Reference

- Place services in `backend/app/services/[domain]/`
- Use `@lru_cache(maxsize=1)` singleton pattern for stateless services
- Use async methods for all I/O operations
- Inject dependencies via `__init__`, not method parameters
- Raise domain-specific exceptions, not generic ones

## When to Use

- Orchestrating multi-step operations (parse -> validate -> execute)
- Integrating with external APIs (OpenAI, file storage)
- Implementing business rules (validation, quotas, rate limits)
- Managing cross-cutting concerns (caching, context)

## When NOT to Use

- For HTTP request/response handling (use API routes in `api/routes/`)
- For database model definitions (use `models/`)
- For data transformation only (use Pydantic schemas in `schemas/`)

## Implementation Guide

```
What domain does the logic belong to?
├─ Natural language parsing → services/llm/
│   ├─ openai_service.py - OpenAI API integration
│   ├─ prompts.py - Prompt templates
│   └─ classifier.py - Query classification
├─ GIS operations → services/gis/
│   ├─ query_builder.py - SQL generation
│   ├─ validators.py - SQL security validation
│   └─ export.py - Format conversion
├─ Layer management → services/layers/
│   ├─ layer_service.py - CRUD operations
│   ├─ upload_service.py - File upload handling
│   └─ quota_service.py - Storage quotas
└─ Cross-cutting → services/
    ├─ orchestrator.py - Query orchestration
    ├─ context.py - Session management
    └─ query_history.py - History tracking
```

## Examples

**Example 1: Query Orchestrator Service (Full Flow)**

```python
# From: backend/app/services/orchestrator.py:36-165
class QueryOrchestrator:
    """Orchestrates the complete query execution flow."""

    def __init__(self):
        self.openai_service = get_openai_service()
        self.query_builder = QueryBuilder()
        self.sql_validator = get_sql_validator()
        self.context_service = get_session_context_service()
        self.layer_service = get_layer_service()

    async def execute(
        self,
        natural_query: str,
        db: AsyncSession,
        session_id: str | None = None,
        user_id: UUID | None = None,
    ) -> QueryResponse:
        """Execute a natural language GIS query end-to-end."""
        start_time = time.time()

        try:
            # Step 1: Get conversation context
            conversation_context = None
            if session_id:
                session_context = self.context_service.get_context(session_id)
                if session_context.history:
                    conversation_context = session_context.get_conversation_summary()

            # Step 2: Fetch user's available layers
            allowed_tables = None
            if user_id:
                allowed_tables = await self.layer_service.get_allowed_tables(db, user_id)

            # Step 3: Parse natural language to QueryIntent (LLM)
            query_intent = await self.openai_service.parse_query(
                natural_query, conversation_context, user_layers
            )

            # Step 4: Build parameterized SQL
            sql, params = self.query_builder.build(query_intent, allowed_tables)

            # Step 5: Validate SQL for security
            validation = self.sql_validator.validate(sql, allowed_tables)
            if not validation.is_valid:
                return QueryResponse(
                    success=False,
                    query=natural_query,
                    explanation=f"Query blocked: {validation.error}",
                )

            # Step 6: Execute query
            geojson, result_count = await self._execute_query(db, sql, params)

            # Step 7: Generate explanation
            explanation = await self.openai_service.generate_explanation(...)

            # Step 8: Update session context
            if session_id:
                self.context_service.update_context(...)

            return QueryResponse(
                success=True,
                query=natural_query,
                generated_sql=sql,
                result_count=result_count,
                geojson=geojson,
                explanation=explanation,
                execution_time_ms=int((time.time() - start_time) * 1000),
            )

        except ValueError as e:
            return QueryResponse(success=False, query=natural_query, explanation="...")
        except Exception as e:
            logger.exception(f"Query execution error: {e}")
            return QueryResponse(success=False, query=natural_query, explanation="...")
```

**Explanation**: Orchestrates the full pipeline with numbered steps. Dependencies injected via `__init__`. Returns success/failure in same response type. Catches specific exceptions before generic.

**Example 2: Singleton Pattern via lru_cache**

```python
# From: backend/app/services/orchestrator.py:397-401
@lru_cache(maxsize=1)
def get_orchestrator() -> QueryOrchestrator:
    """Get or create the orchestrator singleton (thread-safe via lru_cache)."""
    return QueryOrchestrator()


# From: backend/app/services/gis/validators.py:406-409
@lru_cache(maxsize=1)
def get_sql_validator() -> SQLValidator:
    """Get or create the SQL validator singleton."""
    return SQLValidator()
```

**Explanation**: `@lru_cache(maxsize=1)` creates a thread-safe singleton. Call the getter function (e.g., `get_orchestrator()`) instead of instantiating the class directly.

**Example 3: SQL Validator with Multi-Layer Security**

```python
# From: backend/app/services/gis/validators.py:36-216
class SQLValidator:
    """
    Multi-layer SQL validation to prevent injection attacks.

    Validation Layers:
    1. Pattern blocking (dangerous keywords/sequences)
    2. Statement type validation (only SELECT allowed)
    3. Table allowlist enforcement
    4. Function allowlist enforcement
    5. Query complexity scoring
    6. LIMIT requirement
    """

    BLOCKED_PATTERNS = [
        r";\s*DROP", r";\s*DELETE", r";\s*UPDATE", r"--", r"/\*",
        r"UNION\s+SELECT", r"pg_sleep", r"information_schema",
    ]

    ALLOWED_FUNCTIONS = frozenset([
        "st_within", "st_contains", "st_intersects", "st_dwithin",
        "st_asgeojson", "st_buffer", "count", "sum", "avg",
    ])

    def __init__(self):
        # Compile blocked patterns for efficiency
        self._blocked_regexes = [
            re.compile(pattern, re.IGNORECASE)
            for pattern in self.BLOCKED_PATTERNS
        ]

    def validate(
        self,
        sql: str,
        allowed_tables: frozenset[str] | None = None,
    ) -> ValidationResult:
        """Validate SQL through all security layers."""
        tables_to_check = allowed_tables or self.ALLOWED_TABLES

        # Layer 1: Pattern blocking
        result = self._check_blocked_patterns(sql)
        if not result.is_valid:
            return result

        # Layer 2: Statement type (SELECT only)
        result = self._check_statement_type(sql)
        if not result.is_valid:
            return result

        # Layers 3-6...
        return ValidationResult(is_valid=True)
```

**Explanation**: Pre-compiles regex patterns in `__init__`. Accepts dynamic `allowed_tables` for user-uploaded layers. Returns structured `ValidationResult` with risk level.

**Example 4: Structured Dataclass for Service Input/Output**

```python
# From: backend/app/services/llm/prompts.py:9-18
@dataclass
class LayerInfo:
    """Layer metadata for prompt building."""

    table_name: str
    display_name: str
    description: str | None
    geometry_type: str
    columns: list[dict]  # List of {"name": str, "type": str}


# From: backend/app/services/gis/validators.py:18-24
@dataclass
class ValidationResult:
    """Result of SQL validation."""
    is_valid: bool
    error: str | None = None
    risk_level: str = "low"  # low, medium, high
```

**Explanation**: Use dataclasses for structured data passed between services. Include type hints and defaults.

## Quality Checklist

- [ ] Service is stateless (no instance variables storing request state)
- [ ] Dependencies injected via `__init__`, accessed as `self.service_name`
- [ ] All I/O methods are `async`
- [ ] Logging includes context (user_id, query_id)
- [ ] Raises domain-specific exceptions (`QueryParseError`, `ValidationError`)
- [ ] Type hints on all methods and return types
- [ ] Singleton getter uses `@lru_cache(maxsize=1)`

## Common Mistakes

- **Storing request state in service**: Services are shared singletons → Pass state as method parameters
- **Blocking I/O in async methods**: Blocks event loop → Use async libraries (`httpx`, `asyncpg`)
- **Missing error handling**: Leaks implementation details → Catch and wrap in domain exceptions
- **Creating service instances directly**: Not thread-safe → Use `get_*()` singleton getters
- **Business logic in API routes**: Makes testing hard → Move to service layer (`backend/app/services/orchestrator.py:46-165`)

## Validation

- [ ] Service can be instantiated with mock dependencies
- [ ] All methods have type hints
- [ ] Singleton pattern verified: `get_service() is get_service()` returns `True`
- [ ] No hardcoded configuration values (use `settings`)

## Related Skills

- [designing-api-endpoints](../backend/designing-api-endpoints.md) - For API integration
- [scanning-security-vulnerabilities](../quality-security/scanning-security-vulnerabilities.md) - For SQL validation
- [writing-unit-tests](../testing/writing-unit-tests.md) - For service testing
