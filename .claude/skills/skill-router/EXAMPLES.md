# Skill Router Examples

Usage examples for the skill router. See [SKILL.md](SKILL.md) for overview.

## Example 1: Frontend Component Task

**Input:**
```json
{
  "task": "Add a new SavedQueriesList component to display saved queries",
  "files": ["frontend/src/components/chat/SavedQueriesList.tsx"],
  "context": "Part of saved queries feature"
}
```

**Routing Process:**
```
Step 1: Analyzing context...
  Layer detected: frontend
  Task type: feature
  Keywords: ['component', 'ui']
  Context confidence: 0.75

Step 2: Building skill registry...
  Found 20 skills

Step 3: Scoring skills...
  1. implementing-react-components (confidence: 0.90)
  2. using-tanstack-query (confidence: 0.50)
  3. managing-zustand-state (confidence: 0.40)

Step 4: Selecting skill...
  Selected: implementing-react-components
```

**Output:**
```json
{
  "success": true,
  "routing": {
    "analyzed_context": {
      "layer": "frontend",
      "task_type": "feature",
      "keywords": ["component", "ui"],
      "confidence": 0.75
    },
    "recommendations": [
      {
        "rank": 1,
        "skill": "implementing-react-components",
        "confidence": 0.90,
        "reason": "Layer match: frontend; Task type match: feature; Keywords: component",
        "next_steps": [
          "Read component patterns from skill",
          "Check existing similar components",
          "Implement following shadcn/ui patterns"
        ]
      }
    ],
    "selected_skill": "implementing-react-components"
  }
}
```

## Example 2: SQL Security Task

**Input:**
```json
{
  "task": "Review SQL generation for injection vulnerabilities",
  "files": ["backend/app/services/gis/query_builder.py"],
  "context": "Security audit before release"
}
```

**Routing Process:**
```
Step 1: Analyzing context...
  Layer detected: backend
  Task type: security
  Keywords: ['sql', 'injection', 'security', 'query']
  Context confidence: 0.85

Step 2: Building skill registry...
  Found 20 skills

Step 3: Scoring skills...
  1. validating-llm-sql (confidence: 0.95)
  2. scanning-security-vulnerabilities (confidence: 0.70)
  3. building-llm-prompts (confidence: 0.55)

Step 4: Selecting skill...
  Selected: validating-llm-sql
```

## Example 3: Database Schema Task

**Input:**
```json
{
  "task": "Add saved_queries table with user relationship",
  "files": ["database/migrations/002_add_saved_queries.py"],
  "context": "New feature requires persistent storage"
}
```

**Output:**
```json
{
  "success": true,
  "routing": {
    "analyzed_context": {
      "layer": "database",
      "task_type": "migration",
      "keywords": ["schema", "table", "migration"]
    },
    "recommendations": [
      {
        "rank": 1,
        "skill": "designing-postgis-schemas",
        "confidence": 0.85,
        "reason": "Layer match: database; Task type match: migration; Keywords: schema, table, migration"
      }
    ],
    "selected_skill": "designing-postgis-schemas"
  }
}
```

## Example 4: Ambiguous Task (Multiple Skills)

**Input:**
```json
{
  "task": "Add user authentication to the saved queries endpoint",
  "files": [
    "backend/app/api/routes/saved_queries.py",
    "backend/app/services/saved_queries.py"
  ],
  "context": "Ensure only authenticated users can access"
}
```

**Output:**
```json
{
  "success": true,
  "routing": {
    "analyzed_context": {
      "layer": "backend",
      "task_type": "feature",
      "keywords": ["auth", "endpoint", "service"]
    },
    "recommendations": [
      {
        "rank": 1,
        "skill": "designing-api-endpoints",
        "confidence": 0.80,
        "reason": "Layer match: backend; Keywords: auth, endpoint"
      },
      {
        "rank": 2,
        "skill": "scanning-security-vulnerabilities",
        "confidence": 0.60,
        "reason": "Keywords: auth; Task involves security"
      },
      {
        "rank": 3,
        "skill": "implementing-service-layer",
        "confidence": 0.55,
        "reason": "Layer match: backend; Keywords: service"
      }
    ],
    "selected_skill": "designing-api-endpoints"
  }
}
```

## Example 5: TanStack Query Hook Task

**Input:**
```json
{
  "task": "Create a mutation hook for submitting natural language queries",
  "files": ["frontend/src/hooks/useNLQuery.ts"],
  "context": "Hook should update Zustand store on success"
}
```

**Routing Process:**
```
Step 1: Analyzing context...
  Layer detected: frontend
  Task type: feature
  Keywords: ['hook', 'query', 'mutation', 'store']
  Context confidence: 0.80

Step 2: Building skill registry...
  Found 20 skills

Step 3: Scoring skills...
  1. using-tanstack-query (confidence: 0.90)
  2. managing-zustand-state (confidence: 0.60)
  3. building-api-client (confidence: 0.50)

Step 4: Selecting skill...
  Selected: using-tanstack-query
```

**Output:**
```json
{
  "success": true,
  "routing": {
    "analyzed_context": {
      "layer": "frontend",
      "task_type": "feature",
      "keywords": ["hook", "query", "mutation", "store"],
      "confidence": 0.80
    },
    "recommendations": [
      {
        "rank": 1,
        "skill": "using-tanstack-query",
        "confidence": 0.90,
        "reason": "Layer match: frontend; Keywords: hook, query, mutation",
        "next_steps": [
          "Define query key structure",
          "Create mutation with onSuccess handlers",
          "Connect to Zustand store for state updates"
        ]
      }
    ],
    "selected_skill": "using-tanstack-query"
  }
}
```

## Example 6: API Client Task

**Input:**
```json
{
  "task": "Add typed fetch functions for the export API",
  "files": ["frontend/src/lib/api.ts"],
  "context": "Need error handling with ApiError class"
}
```

**Output:**
```json
{
  "success": true,
  "routing": {
    "analyzed_context": {
      "layer": "frontend",
      "task_type": "feature",
      "keywords": ["api", "fetch", "error", "request"]
    },
    "recommendations": [
      {
        "rank": 1,
        "skill": "building-api-client",
        "confidence": 0.85,
        "reason": "Layer match: frontend; Keywords: api, fetch, error, request",
        "next_steps": [
          "Define typed request/response interfaces",
          "Create fetch function with error handling",
          "Export ApiError class for error typing"
        ]
      }
    ],
    "selected_skill": "building-api-client"
  }
}
```

## Example 7: Pydantic Schema Task

**Input:**
```json
{
  "task": "Create request and response schemas for the saved queries endpoint",
  "files": ["backend/app/schemas/saved_queries.py"],
  "context": "Need validation for query names and descriptions"
}
```

**Output:**
```json
{
  "success": true,
  "routing": {
    "analyzed_context": {
      "layer": "backend",
      "task_type": "feature",
      "keywords": ["schema", "request", "response", "validation"]
    },
    "recommendations": [
      {
        "rank": 1,
        "skill": "writing-pydantic-schemas",
        "confidence": 0.88,
        "reason": "Layer match: backend; Keywords: schema, request, response, validation",
        "next_steps": [
          "Define base model with model_config",
          "Add Field validators with constraints",
          "Use Enums for constrained choices"
        ]
      },
      {
        "rank": 2,
        "skill": "designing-api-endpoints",
        "confidence": 0.60,
        "reason": "Layer match: backend; Keywords: request, response"
      }
    ],
    "selected_skill": "writing-pydantic-schemas"
  }
}
```

## Example 8: LLM Prompt Engineering Task

**Input:**
```json
{
  "task": "Create prompt templates for parsing natural language queries",
  "files": ["backend/app/services/llm/prompts.py"],
  "context": "Need structured JSON output with query intent"
}
```

**Output:**
```json
{
  "success": true,
  "routing": {
    "analyzed_context": {
      "layer": "backend",
      "task_type": "feature",
      "keywords": ["prompt", "llm", "template", "parser"]
    },
    "recommendations": [
      {
        "rank": 1,
        "skill": "building-llm-prompts",
        "confidence": 0.92,
        "reason": "Layer match: backend; Keywords: prompt, llm, template, parser",
        "next_steps": [
          "Design system prompt with clear instructions",
          "Create JSON schema for structured output",
          "Implement response parser with validation"
        ]
      },
      {
        "rank": 2,
        "skill": "validating-llm-sql",
        "confidence": 0.55,
        "reason": "Keywords: llm"
      }
    ],
    "selected_skill": "building-llm-prompts"
  }
}
```

## Agent Integration

### code-engineer Agent Usage

When receiving a task, the code-engineer agent should:

1. Call skill router with task details
2. Review routing recommendations
3. Load the selected skill
4. Apply skill patterns to implementation

```python
# In code-engineer agent
routing_result = routeTask({
    "task": user_task,
    "files": affected_files,
    "context": technical_design_context
})

if routing_result["success"]:
    selected_skill = routing_result["routing"]["selected_skill"]
    skill_path = routing_result["routing"]["recommendations"][0]["skill_path"]

    # Load skill file
    skill_content = read_file(skill_path)

    # Apply skill patterns
    apply_skill(skill_content, task_context)
```

### solution-architect Agent Usage

The solution-architect should route to test planning after design:

```python
# After completing technical design
routing_result = routeTask({
    "task": "Generate test plan from acceptance criteria",
    "files": [],
    "context": f"Technical design complete. AC: {acceptance_criteria}"
})

# Should route to writing-unit-tests or writing-api-tests
# based on the component types in the design
```
