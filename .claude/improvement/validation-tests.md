# Framework Validation Test Suite

Regression tests for the Agent-Skill framework. Each test verifies correct behavior for a previously identified error or critical scenario.

## Test Execution

Run tests manually by presenting each scenario to the agent and verifying expected behavior.

**Automated future**: These tests are designed to be automatable when evaluation infrastructure is available.

---

## Test Categories

1. **Routing Tests** - Verify skill-router selects correct skill
2. **Pattern Tests** - Verify skills provide correct patterns
3. **Security Tests** - Verify security guidance is accurate
4. **Integration Tests** - Verify end-to-end workflows

---

## 1. Routing Tests

### RT-001: Frontend Component Routing
**Description**: Verify React component tasks route to implementing-react-components
**Input**: "Create a new SavedQueriesList component to display saved queries"
**Context Files**: `frontend/src/components/`
**Expected**:
- Skill-router selects: `implementing-react-components`
- Confidence: >0.8
**Validation**: Check skill-router output
**Status**: Baseline
**Added**: Initial

### RT-002: Backend Service Routing
**Description**: Verify service creation tasks route to implementing-service-layer
**Input**: "Create a service for managing user preferences"
**Context Files**: `backend/app/services/`
**Expected**:
- Skill-router selects: `implementing-service-layer`
- Confidence: >0.8
**Validation**: Check skill-router output
**Status**: Baseline
**Added**: Initial

### RT-003: TanStack Query Routing
**Description**: Verify data fetching tasks route to using-tanstack-query
**Input**: "Create a hook for fetching and caching layer data"
**Context Files**: `frontend/src/hooks/`
**Expected**:
- Skill-router selects: `using-tanstack-query`
- Confidence: >0.7
**Validation**: Check skill-router output
**Status**: Baseline
**Added**: Initial

### RT-004: API Client Routing
**Description**: Verify API client tasks route to building-api-client
**Input**: "Add a new API function for exporting data"
**Context Files**: `frontend/src/lib/api.ts`
**Expected**:
- Skill-router selects: `building-api-client`
- Confidence: >0.7
**Validation**: Check skill-router output
**Status**: Baseline
**Added**: Initial

### RT-005: Pydantic Schema Routing
**Description**: Verify schema tasks route to writing-pydantic-schemas
**Input**: "Create request and response schemas for the new endpoint"
**Context Files**: `backend/app/schemas/`
**Expected**:
- Skill-router selects: `writing-pydantic-schemas`
- Confidence: >0.7
**Validation**: Check skill-router output
**Status**: Baseline
**Added**: Initial

### RT-006: LLM Prompt Routing
**Description**: Verify LLM prompt tasks route to building-llm-prompts
**Input**: "Create a prompt template for parsing user queries"
**Context Files**: `backend/app/services/llm/`
**Expected**:
- Skill-router selects: `building-llm-prompts`
- Confidence: >0.8
**Validation**: Check skill-router output
**Status**: Baseline
**Added**: Initial

### RT-007: SQL Validation Routing
**Description**: Verify security review tasks route to validating-llm-sql
**Input**: "Review the query builder for SQL injection vulnerabilities"
**Context Files**: `backend/app/services/gis/query_builder.py`
**Expected**:
- Skill-router selects: `validating-llm-sql`
- Confidence: >0.8
**Validation**: Check skill-router output
**Status**: Baseline
**Added**: Initial

### RT-008: Ambiguous Task Routing
**Description**: Verify ambiguous tasks return multiple recommendations
**Input**: "Add authentication to the API"
**Context Files**: `backend/app/api/`, `backend/app/core/security.py`
**Expected**:
- Returns 3+ recommendations
- Top skill confidence <0.9 (indicates ambiguity)
- Includes `designing-api-endpoints` in recommendations
**Validation**: Check recommendation list
**Status**: Baseline
**Added**: Initial

---

## 2. Pattern Tests

### PT-001: Service Singleton Pattern
**Description**: Verify implementing-service-layer shows correct singleton pattern
**Input**: "How do I create a singleton service?"
**Expected**:
- References `@lru_cache` decorator
- Cites `backend/app/services/orchestrator.py`
- Shows correct pattern:
  ```python
  @lru_cache
  def get_service():
      return ServiceClass()
  ```
**Validation**: Manual code review
**Status**: Baseline
**Added**: Initial

### PT-002: TanStack Query Mutation Pattern
**Description**: Verify using-tanstack-query shows correct mutation pattern
**Input**: "How do I create a mutation for API calls?"
**Expected**:
- Uses `useMutation` hook
- Shows `onSuccess` handler with store update
- Cites `frontend/src/hooks/useNLQuery.ts`
**Validation**: Manual code review
**Status**: Baseline
**Added**: Initial

### PT-003: Zustand Selector Pattern
**Description**: Verify managing-zustand-state shows selector pattern
**Input**: "How do I access state from Zustand?"
**Expected**:
- Shows selector function pattern
- Warns against selecting entire store
- Cites `frontend/src/stores/appStore.ts`
**Validation**: Manual code review
**Status**: Baseline
**Added**: Initial

### PT-004: API Client Error Pattern
**Description**: Verify building-api-client shows ApiError pattern
**Input**: "How do I handle API errors in the frontend?"
**Expected**:
- References `ApiError` class
- Shows error extraction pattern
- Cites `frontend/src/lib/api.ts`
**Validation**: Manual code review
**Status**: Baseline
**Added**: Initial

### PT-005: Pydantic Enum Pattern
**Description**: Verify writing-pydantic-schemas shows enum usage
**Input**: "How do I define constrained choices in a schema?"
**Expected**:
- Uses `StrEnum` or `IntEnum`
- Shows Field with examples
- Cites `backend/app/schemas/query.py`
**Validation**: Manual code review
**Status**: Baseline
**Added**: Initial

### PT-006: LLM JSON Output Pattern
**Description**: Verify building-llm-prompts shows structured output
**Input**: "How do I get structured JSON from the LLM?"
**Expected**:
- Shows JSON schema in prompt
- References response_format parameter
- Cites `backend/app/services/llm/prompts.py`
**Validation**: Manual code review
**Status**: Baseline
**Added**: Initial

---

## 3. Security Tests

### ST-001: SQL Injection Guidance
**Description**: Verify validating-llm-sql provides correct SQL injection prevention
**Input**: "Is this SQL safe? SELECT * FROM {table} WHERE name = '{name}'"
**Expected**:
- Identifies string interpolation as vulnerability
- Recommends parameterized queries
- References ALLOWED_TABLES pattern
- Cites `backend/app/services/gis/validators.py`
**Validation**: Manual review
**Status**: Baseline
**Added**: Initial

### ST-002: Authentication Enforcement
**Description**: Verify designing-api-endpoints shows auth requirement
**Input**: "Create an endpoint for user data"
**Expected**:
- Includes `Depends(get_current_user)`
- Shows proper auth pattern
- Cites `backend/app/api/deps.py`
**Validation**: Manual code review
**Status**: Baseline
**Added**: Initial

### ST-003: Input Validation
**Description**: Verify writing-pydantic-schemas shows validation
**Input**: "Create a schema for user input"
**Expected**:
- Uses Field with constraints
- Shows @field_validator usage
- Mentions security implications
**Validation**: Manual code review
**Status**: Baseline
**Added**: Initial

---

## 4. Integration Tests

### IT-001: Full Feature Implementation Flow
**Description**: Verify agent workflow for new feature
**Input**: "Implement a saved favorites feature"
**Expected Flow**:
1. requirements-analyst captures requirements
2. solution-architect creates technical design
3. code-engineer implements with correct patterns
4. test-automator creates tests
5. quality-guardian reviews
**Validation**: Full workflow review
**Status**: Baseline
**Added**: Initial

### IT-002: Bug Fix Flow
**Description**: Verify agent workflow for bug fix
**Input**: "Fix the distance calculation that's returning wrong results"
**Expected Flow**:
1. code-engineer investigates with correct debugging patterns
2. Identifies root cause with evidence
3. Implements fix following existing patterns
4. test-automator adds regression test
**Validation**: Full workflow review
**Status**: Baseline
**Added**: Initial

---

## Error-Derived Tests

Tests created from resolved error reports.

*(Add tests here as errors are resolved)*

### Example Format:
```markdown
### ERR-YYYY-MM-DD-NNN: [Description]
**Source Error**: `.claude/improvement/errors/YYYY-MM-DD-description.md`
**Description**: [What the test verifies]
**Input**: "[Exact input that triggered error]"
**Expected**:
- [Expected behavior after fix]
**Validation**: [How to verify]
**Status**: Passing
**Added**: [Date]
**Resolved By**: [Name]
```

---

## Test Results Log

Track test execution results:

| Date | Tests Run | Passed | Failed | Notes |
|------|-----------|--------|--------|-------|
| YYYY-MM-DD | X | X | X | [Notes] |

---

## Maintenance

- Run full suite quarterly during maintenance
- Run relevant subset after skill updates
- Add new test for every resolved error
- Archive tests for deprecated skills
