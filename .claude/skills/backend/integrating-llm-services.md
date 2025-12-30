---
name: integrating-llm-services
description: Integrates OpenAI GPT-4 for natural language query parsing and explanation generation. Covers API client setup, prompt engineering, structured output, and error handling. Use when implementing LLM features.
---

# Integrating LLM Services

## Quick Reference

- Service: `backend/app/services/llm/openai_service.py`
- Prompts: `backend/app/services/llm/prompts.py`
- Config: `backend/app/core/config.py` (openai_api_key, openai_model)
- Use `AsyncOpenAI` client with `response_format={"type": "json_object"}`
- Build prompts via composition, not string formatting

## When to Use

- Implementing natural language to SQL conversion
- Creating prompt templates for query parsing
- Generating explanations for query results
- Adding new query patterns or layer support

## When NOT to Use

- For simple text templates (use string formatting)
- For validation (use Pydantic validators)
- For configuration (use settings)

## Implementation Guide

```
What LLM task?
├─ Query parsing → JSON mode, temperature=0, build_context_aware_prompt()
├─ Explanation → Text mode, temperature=0.3, EXPLANATION_SYSTEM_PROMPT
├─ Suggestions → JSON mode, temperature=0.5
└─ New patterns → Add to QUERY_PARSING_SCHEMA_AND_RULES
```

## Examples

**Example 1: Service Initialization (Singleton)**

```python
# From: backend/app/services/llm/openai_service.py
from functools import lru_cache
from openai import AsyncOpenAI, OpenAIError
from app.core.config import settings


class OpenAIService:
    def __init__(self):
        self.client = AsyncOpenAI(api_key=settings.openai_api_key)
        self.model = settings.openai_model  # "gpt-4-turbo"


@lru_cache(maxsize=1)
def get_openai_service() -> OpenAIService:
    return OpenAIService()
```

**Example 2: JSON Mode for Structured Output**

```python
# From: backend/app/services/llm/openai_service.py
async def parse_query(
    self,
    natural_query: str,
    conversation_context: str | None = None,
    user_layers: list[LayerInfo] | None = None,
) -> QueryIntent:
    system_prompt = build_context_aware_prompt(conversation_context, user_layers)

    response = await self.client.chat.completions.create(
        model=self.model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": natural_query},
        ],
        response_format={"type": "json_object"},  # Forces valid JSON
        temperature=0,  # Deterministic
        max_tokens=1000,
    )

    content = response.choices[0].message.content
    parsed = json.loads(content)
    return QueryIntent(**parsed)
```

**Example 3: Dataclass for Prompt Data**

```python
# From: backend/app/services/llm/prompts.py
from dataclasses import dataclass


@dataclass
class LayerInfo:
    """Layer metadata for prompt building."""
    table_name: str
    display_name: str
    description: str | None
    geometry_type: str
    columns: list[dict]  # [{"name": str, "type": str}]
```

**Example 4: Dynamic Prompt Builder**

```python
# From: backend/app/services/llm/prompts.py
def build_context_aware_prompt(
    conversation_context: str | None = None,
    user_layers: list[LayerInfo] | None = None,
) -> str:
    """Build the full system prompt with dynamic layers."""
    parts = [QUERY_PARSING_SYSTEM_PROMPT_HEADER]

    # Add layer descriptions
    layer_descriptions = build_layer_descriptions(user_layers)
    parts.append("\n\n## Available Layers\n")
    parts.append(layer_descriptions)

    # Add schema and rules
    schema_section = QUERY_PARSING_SCHEMA_AND_RULES
    if user_layers:
        target_enum = build_target_layer_enum(user_layers)
        schema_section = schema_section.replace(
            '"target_layer": "geo_parks|geo_restaurants|..."',
            f'"target_layer": "{target_enum}"',
        )
    parts.append(schema_section)

    # Add context rules if conversation exists
    if conversation_context:
        parts.append(CONTEXT_AWARE_RULES)
        parts.append(conversation_context)

    return "".join(parts)
```

**Example 5: JSON Schema with Few-Shot Examples**

```python
# From: backend/app/services/llm/prompts.py
QUERY_PARSING_SCHEMA_AND_RULES = """
## Output JSON Schema (QueryIntent)

```json
{
  "action": "select",
  "target_layer": "geo_parks|geo_restaurants|...",
  "columns": ["*"],
  "filters": [{"column": "cuisine", "operator": "ILIKE", "value": "%pizza%"}],
  "spatial_relation": {
    "predicate": "dwithin",
    "reference_layer": "geo_parks",
    "reference_filter": {"column": "name", "operator": "ILIKE", "value": "%Central Park%"},
    "distance_meters": 1000
  },
  "limit": 100
}
```

## Distance Interpretation
- "near", "nearby" = 1000 meters
- "walking distance" = 400 meters
- 1 mile = 1609.34 meters

## Examples

Query: "Show all parks"
```json
{"action": "select", "target_layer": "geo_parks", "columns": ["*"], "limit": 100}
```

Query: "Find restaurants within 500 meters of Central Park"
```json
{
  "action": "select",
  "target_layer": "geo_restaurants",
  "spatial_relation": {
    "predicate": "dwithin",
    "reference_layer": "geo_parks",
    "reference_filter": {"column": "name", "operator": "ILIKE", "value": "%Central Park%"},
    "distance_meters": 500
  },
  "limit": 100
}
```
"""
```

**Example 6: Text Mode for Explanations**

```python
# From: backend/app/services/llm/openai_service.py
async def generate_explanation(
    self,
    original_query: str,
    result_count: int,
    target_layer: str,
    spatial_description: str | None = None,
) -> str:
    user_prompt = get_explanation_user_prompt(
        original_query, result_count, target_layer, spatial_description
    )

    response = await self.client.chat.completions.create(
        model=self.model,
        messages=[
            {"role": "system", "content": EXPLANATION_SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.3,  # Slight creativity
        max_tokens=200,
    )

    return response.choices[0].message.content or "Query completed."
```

**Example 7: Error Handling with Fallback**

```python
# From: backend/app/services/llm/openai_service.py
try:
    response = await self.client.chat.completions.create(...)
    content = response.choices[0].message.content
    parsed = json.loads(content)

    if "error" in parsed:
        raise ValueError(f"LLM could not parse: {parsed['error']}")

    return QueryIntent(**parsed)

except json.JSONDecodeError as e:
    logger.error(f"Invalid JSON from LLM: {e}")
    raise ValueError(f"Invalid JSON: {e}")
except OpenAIError as e:
    logger.error(f"OpenAI API error: {e}")
    raise
```

**Example 8: Layer Description Formatter**

```python
# From: backend/app/services/llm/prompts.py
def format_layer_description(layer: LayerInfo, index: int) -> str:
    desc = layer.description or f"User-uploaded {layer.geometry_type.lower()} data"
    lines = [f"{index}. **{layer.table_name}** - {layer.display_name} ({desc})"]

    for col in layer.columns:
        lines.append(f"   - {col['name']} ({col['type']})")

    lines.append(f"   - geom (geometry): {layer.geometry_type}")
    return "\n".join(lines)
```

## Quality Checklist

- [ ] Uses `AsyncOpenAI` client, not sync version
- [ ] JSON mode for structured output (`response_format`)
- [ ] Validates response with Pydantic model
- [ ] Handles `OpenAIError` exceptions
- [ ] Provides fallback for non-critical features
- [ ] Static prompts are CAPS_CASE constants
- [ ] Dynamic prompts use builder functions
- [ ] 3-5 few-shot examples in schema prompt

## Common Mistakes

- **Sync client in async code**: Blocks event loop -> Use `AsyncOpenAI`
- **Missing JSON mode**: LLM outputs non-JSON -> Use `response_format={"type": "json_object"}`
- **F-strings for complex prompts**: Hard to maintain -> Use parts list + join
- **Missing examples**: LLM guesses format -> Include 3-5 concrete examples
- **Hardcoded API key**: Security risk -> Use settings from environment
- **Schema mismatch**: LLM outputs wrong format -> Sync with Pydantic schema

## Validation

- [ ] API calls succeed with valid key
- [ ] JSON mode produces valid JSON
- [ ] Pydantic validates LLM output
- [ ] All example queries parse correctly
- [ ] User layer prompts include user's tables

## Related Skills

- [implementing-service-layer](../backend/implementing-service-layer.md) - Service patterns
- [writing-pydantic-schemas](../backend/writing-pydantic-schemas.md) - Output schemas
- [validating-llm-sql](../backend/validating-llm-sql.md) - SQL security
