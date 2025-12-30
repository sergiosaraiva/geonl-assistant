# Implement Natural Language Geometric Operations

## Objective

Implement the geometric operations feature for GeoNL Assistant that allows users to perform GIS transformations (buffer, union, intersection, etc.) using natural language.

## Required Reading (In Order)

Read and understand these documents before writing any code:

1. `CLAUDE.md` - Project overview, tech stack, conventions, security requirements
2. `docs/TECHNICAL_DESIGN.md` - Existing system architecture and patterns
3. `docs/GEOMETRIC_OPERATIONS_DESIGN.md` - Complete technical specification for this feature

## Implementation Phases

Execute these phases sequentially. Each phase must have passing tests before proceeding.

### Phase 1: Backend Schemas & Security
- Create `backend/app/schemas/operation.py` with all operation schemas
- Extend `backend/app/services/gis/security.py` with OperationSecurityGuard
- Write unit tests for schemas and security validation

### Phase 2: SQL Generation
- Create `backend/app/services/gis/operation_builder.py`
- Implement SQL builders for: buffer, union, intersection, centroid, area, length, dissolve, clip
- Write unit tests for SQL generation and injection prevention

### Phase 3: LLM Integration
- Extend `backend/app/services/llm/prompts.py` with operation prompts
- Create `backend/app/services/llm/classifier.py` for intent classification
- Create `backend/app/services/llm/operation_parser.py`
- Write tests with mocked LLM responses

### Phase 4: Result Management
- Create `backend/app/schemas/session.py` for temporary layer models
- Create `backend/app/services/gis/result_manager.py` for Redis storage
- Create `backend/app/services/gis/reference_resolver.py` for $layer references
- Write tests for storage, retrieval, and reference resolution

### Phase 5: API Endpoints
- Create `backend/app/services/operations/` package (executor, preview, confirmation)
- Create `backend/app/api/routes/operation.py` with all endpoints
- Extend query endpoint for $reference support
- Write integration tests for complete API flow

### Phase 6: Frontend
- Create `frontend/src/types/operation.ts`
- Create `frontend/src/hooks/useOperation.ts`
- Create `frontend/src/components/operations/OperationConfirmDialog.tsx`
- Create `frontend/src/components/operations/LayerPanel.tsx`
- Extend chat and map components
- Write E2E tests

### Phase 7: Chained Operations (Optional)
- Create `backend/app/services/gis/chain_builder.py`
- Extend parser for multi-step operations
- Add chain UI components

## Quality Requirements

### Security (Non-Negotiable)
- All SQL must use parameterized queries
- Layer names validated against allowlist
- Resource limits enforced (100km max buffer, 50K max features)
- Preview/confirmation required before execution

### Testing
- Unit tests for all new functions
- Integration tests for API endpoints
- Security tests for SQL injection attempts
- E2E tests for critical user flows

### Code Quality
- Type hints on all functions
- Follow existing project conventions from CLAUDE.md
- No TODO comments left unresolved

## Verification Commands

```bash
# Backend
cd backend && pytest -v --cov=app
cd backend && mypy app/

# Frontend
cd frontend && npm test
cd frontend && npm run type-check
cd frontend && npm run e2e
```

## Constraints

1. DO NOT skip preview/confirmation flow - security requirement
2. DO NOT use SQL string concatenation - always parameterize
3. DO NOT store permanent data - session-scoped with TTL only
4. DO NOT trust LLM output - always validate parsed intents
5. DO NOT exceed resource limits - enforce strictly

## Start

Begin with Phase 1. Create the operation schemas first, following the specifications in `docs/GEOMETRIC_OPERATIONS_DESIGN.md` Section 5 (Data Models).
