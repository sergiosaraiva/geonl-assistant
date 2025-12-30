---
name: reviewing-code-quality
description: Reviews code quality for GeoNL following project patterns, type safety, and best practices. Use when reviewing PRs, auditing existing code, or validating new implementations against project standards.
---

# Reviewing Code Quality

## Quick Reference

- Check type hints on all function signatures
- Verify consistent naming (snake_case Python, camelCase TS)
- Ensure error handling uses custom exceptions
- Validate dependency injection patterns
- Confirm logging includes correlation IDs

## When to Use

- Reviewing pull requests
- Auditing code before release
- Validating new feature implementations
- Identifying technical debt

## When NOT to Use

- For security-specific review (use `scanning-security-vulnerabilities`)
- For performance optimization (use profiling tools first)
- For style-only issues (rely on formatters)

## Implementation Guide

```
Code Review Checklist:
│
├─ 1. Type Safety
│   ├─ All functions have type hints?
│   ├─ Pydantic models used for validation?
│   └─ No `Any` types without justification?
│
├─ 2. Error Handling
│   ├─ Custom exceptions used?
│   ├─ Errors logged with context?
│   └─ Consistent error response format?
│
├─ 3. Architecture
│   ├─ Business logic in services, not routes?
│   ├─ Dependencies injected via constructor/Depends?
│   └─ Stateless services?
│
├─ 4. Testing
│   ├─ Unit tests for new logic?
│   ├─ Edge cases covered?
│   └─ Mocks for external dependencies?
│
└─ 5. Documentation
    ├─ Complex logic has comments?
    ├─ Public APIs have docstrings?
    └─ No outdated comments?
```

## Examples

**Example 1: Type Hints Review**

```python
# BAD - Missing type hints
def process_query(query, session_id):
    result = execute(query)
    return result

# GOOD - Full type hints
async def process_query(
    query: str,
    session_id: str | None,
) -> QueryResponse:
    """Process natural language query and return results."""
    result = await execute(query)
    return result

# Review Comment:
# "Add type hints to function signature. Use `str | None` for optional
# parameters, not `Optional[str]` (Python 3.10+ style)."
```

**Explanation**: Type hints enable IDE support, catch errors at development time, and serve as documentation.

**Example 2: Error Handling Review**

```python
# BAD - Generic exception, no logging
async def get_layer(layer_id: str):
    try:
        layer = await db.get(layer_id)
        return layer
    except Exception as e:
        raise HTTPException(500, str(e))

# GOOD - Specific exceptions, structured logging
async def get_layer(layer_id: str) -> LayerResponse:
    log = logger.bind(layer_id=layer_id)
    try:
        layer = await db.get(layer_id)
        if not layer:
            log.info("layer_not_found")
            raise LayerNotFoundError(layer_id)
        return layer
    except DatabaseError as e:
        log.error("database_error", error=str(e))
        raise QueryExecutionError(f"Failed to fetch layer: {e}")

# Review Comment:
# "Catch specific exceptions instead of bare `except Exception`.
# Use structured logging with context (layer_id).
# Raise domain exceptions, not HTTPException directly."
```

**Explanation**: Specific exceptions enable better error handling. Structured logging aids debugging.

**Example 3: Architecture Review**

```python
# BAD - Business logic in route handler
@router.post("/query")
async def query(request: QueryRequest, db: Session = Depends(get_db)):
    # Business logic should not be here
    intent = await claude.parse(request.query)
    sql = build_sql(intent)
    if "DROP" in sql:
        raise HTTPException(400, "Invalid query")
    result = await db.execute(sql)
    return {"data": result}

# GOOD - Route delegates to service
@router.post("/query", response_model=QueryResponse)
async def execute_query(
    request: QueryRequest,
    orchestrator: QueryOrchestrator = Depends(get_orchestrator),
) -> QueryResponse:
    """Execute natural language query."""
    return await orchestrator.execute(
        query=request.query,
        session_id=request.session_id,
    )

# Review Comment:
# "Move business logic to QueryOrchestrator service.
# Route handlers should only handle HTTP concerns.
# Inject service via Depends() for testability."
```

**Explanation**: Separating concerns improves testability and maintainability.

**Example 4: Frontend Component Review**

```typescript
// BAD - Missing types, inline styles, no error handling
function QueryInput({ onSubmit }) {
  const [value, setValue] = useState("");

  return (
    <div style={{ padding: "10px" }}>
      <input value={value} onChange={(e) => setValue(e.target.value)} />
      <button onClick={() => onSubmit(value)}>Submit</button>
    </div>
  );
}

// GOOD - Typed props, Tailwind classes, proper handling
interface QueryInputProps {
  onSubmit: (query: string) => void;
  disabled?: boolean;
}

export function QueryInput({ onSubmit, disabled }: QueryInputProps) {
  const [value, setValue] = useState("");

  const handleSubmit = () => {
    if (value.trim()) {
      onSubmit(value.trim());
      setValue("");
    }
  };

  return (
    <div className="flex gap-2 p-4">
      <Input
        value={value}
        onChange={(e) => setValue(e.target.value)}
        disabled={disabled}
        placeholder="Ask a question..."
      />
      <Button onClick={handleSubmit} disabled={disabled || !value.trim()}>
        Submit
      </Button>
    </div>
  );
}

// Review Comment:
// "Add TypeScript interface for props.
// Use Tailwind classes instead of inline styles.
// Use shadcn/ui components (Input, Button) for consistency.
// Handle empty input and disabled state."
```

**Explanation**: Typed props, consistent styling, and proper state handling improve component quality.

## Quality Checklist

- [ ] All functions have complete type hints
- [ ] Custom exceptions used for domain errors
- [ ] Business logic in services, not routes
- [ ] Dependencies injected, not imported directly
- [ ] Structured logging with context
- [ ] No TODO/FIXME without issue reference
- [ ] Tests accompany new functionality

## Common Mistakes

- **`Any` type usage**: Defeats type safety → Use proper types or generics
- **Catching `Exception`**: Hides bugs → Catch specific exceptions
- **Business logic in routes**: Hard to test → Move to services
- **Direct imports instead of DI**: Can't mock in tests → Use Depends()
- **Print statements**: Lost in production → Use structured logging

## Validation

- [ ] `mypy backend/` passes with no errors
- [ ] `ruff check backend/` passes
- [ ] `npm run lint` passes for frontend
- [ ] All new code has test coverage

## Related Skills

- [scanning-security-vulnerabilities](../quality-security/scanning-security-vulnerabilities.md) - For security review
- [implementing-service-layer](../backend/implementing-service-layer.md) - For service patterns
- [writing-unit-tests](../testing/writing-unit-tests.md) - For test coverage
