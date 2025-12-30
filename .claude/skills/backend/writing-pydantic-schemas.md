---
name: writing-pydantic-schemas
description: Creates Pydantic models for request validation, response serialization, and domain entities in the GeoNL backend. Use when defining API contracts, query intent structures, or data transfer objects.
---

# Writing Pydantic Schemas

## Quick Reference

- Place schemas in `backend/app/schemas/`
- Use `str` Enum for serialization-friendly enums
- Use `Field()` with `default_factory` for mutable defaults
- Include `model_config` with examples for documentation
- Use `Literal` for constrained string options

## When to Use

- Defining API request body schemas
- Defining API response schemas
- Creating structured data for LLM parsing (QueryIntent)
- Data transfer between services

## When NOT to Use

- For database models (use SQLAlchemy in `models/`)
- For service internal state (use dataclasses)
- For simple dictionaries without validation needs

## Implementation Guide

```
What are you modeling?
├─ API request → Inherit from BaseModel, add Field validation
├─ API response → Inherit from BaseModel, add model_config
├─ Enum values → Use class(str, Enum) pattern
├─ LLM structured output → Add json_schema_extra with examples
└─ Paginated response → Create wrapper with items, total, page
```

## Examples

**Example 1: Enum with String Serialization**

```python
# From: backend/app/schemas/query.py:14-35
from enum import Enum

class SpatialPredicate(str, Enum):
    """Supported spatial relationship predicates."""
    WITHIN = "within"
    CONTAINS = "contains"
    INTERSECTS = "intersects"
    DWITHIN = "dwithin"  # Distance within


class FilterOperator(str, Enum):
    """Supported filter operators."""
    EQ = "="
    NE = "!="
    GT = ">"
    GE = ">="
    LT = "<"
    LE = "<="
    LIKE = "LIKE"
    ILIKE = "ILIKE"
    IN = "IN"
    IS_NULL = "IS NULL"
    IS_NOT_NULL = "IS NOT NULL"
```

**Explanation**: Inherit from both `str` and `Enum` to make JSON serialization work automatically. Values are what appears in JSON.

**Example 2: Field Validation with Defaults**

```python
# From: backend/app/schemas/query.py:75-110
from pydantic import BaseModel, ConfigDict, Field
from typing import Literal

class QueryIntent(BaseModel):
    """
    Structured representation of a natural language GIS query.
    This is what the LLM outputs after parsing.
    """
    action: Literal["select", "count", "aggregate"] = "select"
    target_layer: str
    columns: list[str] = Field(default_factory=lambda: ["*"])
    filters: list[Filter] = Field(default_factory=list)
    spatial_relation: SpatialRelation | None = None
    order_by: OrderBy | None = None
    limit: int = Field(default=100, ge=1, le=1000)

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "action": "select",
                "target_layer": "geo_restaurants",
                "columns": ["*"],
                "filters": [
                    {"column": "cuisine", "operator": "ILIKE", "value": "%pizza%"}
                ],
                "spatial_relation": {
                    "predicate": "dwithin",
                    "reference_layer": "geo_parks",
                    "distance_meters": 500
                },
                "limit": 100
            }
        }
    )
```

**Explanation**:
- `Literal["select", "count"]` constrains to exact string values
- `Field(default_factory=list)` for mutable defaults (not `= []`)
- `Field(ge=1, le=1000)` adds numeric validation
- `json_schema_extra` provides OpenAPI documentation example

**Example 3: Simple Request Schema**

```python
# From: backend/app/schemas/query.py:117-121
class QueryRequest(BaseModel):
    """Request body for natural language query."""
    query: str = Field(..., min_length=3, max_length=1000)
    session_id: UUID | None = Field(default=None, description="Optional session ID")
```

**Explanation**: `Field(...)` means required (no default). Use `min_length`/`max_length` for string validation. Add `description` for OpenAPI docs.

**Example 4: Response Schema with Optional Fields**

```python
# From: backend/app/schemas/query.py:123-134
class QueryResponse(BaseModel):
    """Response from query execution."""
    success: bool
    query: str
    generated_sql: str | None = None
    result_count: int = 0
    geojson: dict | None = None
    explanation: str | None = None
    suggestions: list[str] = Field(default_factory=list)
    execution_time_ms: int = 0
    query_intent: QueryIntent | None = None
```

**Explanation**: Use `| None = None` for optional fields. Provide sensible defaults for metrics (`= 0`). `default_factory=list` for mutable defaults.

**Example 5: Nested Models**

```python
# From: backend/app/schemas/query.py:47-67
class Filter(BaseModel):
    """A single filter condition."""
    column: str
    operator: FilterOperator | str = FilterOperator.EQ
    value: Any


class ReferenceFilter(BaseModel):
    """Filter to identify reference geometry."""
    column: str
    operator: FilterOperator | str = FilterOperator.ILIKE
    value: str


class SpatialRelation(BaseModel):
    """Spatial relationship with another layer."""
    predicate: SpatialPredicate | str
    reference_layer: str
    reference_filter: ReferenceFilter | None = None
    distance_meters: float | None = None
```

**Explanation**: Compose models by nesting. Use `| str` to accept either enum or raw string (flexible parsing). Optional nested objects use `| None = None`.

**Example 6: Paginated Response**

```python
# From: backend/app/schemas/query.py:167-174
class QueryHistoryResponse(BaseModel):
    """Response for query history endpoint."""
    items: list[QueryHistoryItem]
    total: int
    page: int
    page_size: int
    has_more: bool
```

**Explanation**: Standard pagination wrapper. `items` contains the actual data. Include `has_more` for UI to show "Load More" button.

**Example 7: Model from ORM (Database)**

```python
# From: backend/app/schemas/query.py:153-165
class QueryHistoryItem(BaseModel):
    """A single query history item."""
    id: UUID
    natural_query: str
    generated_sql: str | None = None
    result_count: int = 0
    execution_time_ms: int = 0
    success: bool = True
    error_message: str | None = None
    created_at: str  # ISO format datetime string

    model_config = ConfigDict(from_attributes=True)
```

**Explanation**: `from_attributes=True` enables `QueryHistoryItem.model_validate(orm_object)` to convert SQLAlchemy models to Pydantic.

## Quality Checklist

- [ ] Enums inherit from `(str, Enum)` for JSON serialization
- [ ] Mutable defaults use `Field(default_factory=...)` not `= []`
- [ ] Required fields use `Field(...)` or no default
- [ ] Optional fields use `| None = None` pattern
- [ ] `model_config` includes example for complex schemas
- [ ] Numeric fields have validation (`ge=`, `le=`, `gt=`, `lt=`)

## Common Mistakes

- **Mutable default**: `columns: list = []` → Use `Field(default_factory=list)`
- **Missing str in Enum**: Enum not JSON serializable → Use `class Foo(str, Enum)`
- **Wrong optional pattern**: `Optional[str]` without default → Use `str | None = None`
- **No from_attributes**: Can't convert ORM objects → Add `model_config = ConfigDict(from_attributes=True)`
- **Raw dict for nested data**: No validation → Create nested Pydantic models

## Validation

- [ ] Schema validates correctly with test data
- [ ] Schema appears in OpenAPI docs (`/docs`)
- [ ] Example in `json_schema_extra` is valid
- [ ] ORM models convert with `model_validate()`

## Related Skills

- [designing-api-endpoints](../backend/designing-api-endpoints.md) - For using schemas in routes
- [implementing-service-layer](../backend/implementing-service-layer.md) - For service responses
- [writing-unit-tests](../testing/writing-unit-tests.md) - For testing validation
