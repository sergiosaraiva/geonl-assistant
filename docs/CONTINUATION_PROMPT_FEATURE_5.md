# Continuation Prompt: Feature #5 - Predictive Location Analytics

**Use this prompt to start a new Claude Code session for implementing Feature #5.**

---

## Prompt for New Claude Code Session

```
## Context

I'm building GeoNL Assistant - a natural language GIS query platform. Read the following files for full context:

1. **Project Overview**: Read `CLAUDE.md` for architecture, tech stack, and coding standards
2. **Feature Roadmap**: Read `docs/FEATURE_ROADMAP.md` for Feature #5 specification (lines 1010-1095)

## Current Implementation Status

**Tier 1 Critical Differentiators - ALL COMPLETE:**
- [x] Feature #1: Agentic GIS (multi-step spatial reasoning workflows)
- [x] Feature #2: Geospatial Data Observatory (dataset catalog with tier access)
- [x] Feature #3: Visual Query Builder (draw shapes, select features)
- [x] Feature #4: Collaborative Workspaces (team collaboration, real-time WebSocket)

**Tech Stack:**
- Backend: FastAPI, SQLAlchemy 2.0 async, PostgreSQL/PostGIS, OpenAI GPT-4
- Frontend: Next.js 14, TypeScript, TanStack Query, Zustand, Leaflet/deck.gl
- Testing: pytest (backend), vitest (frontend)

## Task: Implement Feature #5 - Predictive Location Analytics

Build pre-built ML models for common location-based predictions:
1. **Site Selection Score** - Score locations 0-100 based on multiple factors
2. **Catchment Analysis** - Drive-time/walk-time polygons with demographics
3. **Demand Prediction** - Predicted visitors/revenue for business types
4. **Risk Assessment** - Flood, crime, competition risk scores

### Implementation Requirements

**Use Three-Agent Workflow for Production-Ready Code:**

1. **CODER Agent**: Implement the feature following existing patterns
   - Follow patterns in `backend/app/services/` for services
   - Follow patterns in `backend/app/api/routes/` for API endpoints
   - Follow patterns in `frontend/src/components/` for React components
   - Use Pydantic for all schemas with validation
   - Use SQLAlchemy 2.0 async patterns
   - Use TanStack Query for frontend data fetching

2. **TESTER Agent**: Write comprehensive tests
   - Unit tests for all services (pytest, async)
   - Integration tests for API endpoints
   - Security tests for input validation
   - Target 90%+ coverage on new code

3. **GUARDIAN Agent**: Security audit
   - Input validation on all user inputs
   - Rate limiting on expensive ML operations
   - No sensitive data in error messages
   - Parameterized queries for any database access

### Required Deliverables

**Backend (in order):**
1. Database models: `backend/app/models/analytics.py`
2. Pydantic schemas: `backend/app/schemas/analytics.py`
3. ML Services:
   - `backend/app/services/ml/__init__.py`
   - `backend/app/services/ml/site_selection.py`
   - `backend/app/services/ml/catchment.py`
   - `backend/app/services/ml/demand_prediction.py`
   - `backend/app/services/ml/risk_assessment.py`
4. API routes: `backend/app/api/routes/analytics.py`
5. Register routes in `backend/app/main.py`
6. Alembic migration if needed

**Frontend:**
1. TypeScript types: `frontend/src/types/analytics.ts`
2. API client: `frontend/src/lib/analyticsApi.ts`
3. React hooks: `frontend/src/hooks/useAnalytics.ts`
4. Components:
   - `frontend/src/components/analytics/SiteScorePanel.tsx`
   - `frontend/src/components/analytics/CatchmentAnalysis.tsx`
   - `frontend/src/components/analytics/DemandPredictor.tsx`
   - `frontend/src/components/analytics/RiskAssessment.tsx`
   - `frontend/src/components/analytics/AnalyticsDashboard.tsx`

**Tests:**
1. Unit tests: `backend/tests/unit/services/ml/test_*.py`
2. Integration tests: `backend/tests/integration/test_analytics_api.py`
3. Security tests: `backend/tests/unit/services/ml/test_security.py`

### API Endpoints to Implement

```
POST /api/v1/analytics/site-score
  Body: { "lat": 47.6, "lng": -122.3, "business_type": "coffee_shop" }
  Response: { "score": 87, "factors": {...}, "recommendations": [...] }

POST /api/v1/analytics/catchment
  Body: { "lat": 47.6, "lng": -122.3, "mode": "drive", "minutes": 10 }
  Response: { "polygon": {...}, "population": 45000, "demographics": {...} }

POST /api/v1/analytics/demand
  Body: { "lat": 47.6, "lng": -122.3, "business_type": "restaurant" }
  Response: { "daily_visitors": 250, "confidence": 0.85, "seasonality": {...} }

POST /api/v1/analytics/risk
  Body: { "lat": 47.6, "lng": -122.3 }
  Response: { "overall": 32, "flood": 15, "crime": 45, "competition": 67 }
```

### ML Model Approach

For initial implementation, use heuristic-based scoring models:

1. **Site Selection**: Score based on:
   - Foot traffic proxy (nearby POIs, road density)
   - Competition density (similar businesses within radius)
   - Demographics (income, population density from Observatory)
   - Accessibility (transit stops, parking lots nearby)

2. **Catchment**: Use PostGIS for isochrone approximation:
   - Buffer-based approach initially
   - Use road network data if available
   - Overlay with census data for demographics

3. **Demand**: Historical patterns + factors:
   - Population density × business type coefficient
   - Day-of-week multipliers
   - Competition adjustment

4. **Risk**: Aggregate from multiple sources:
   - Flood zones from Observatory data
   - Crime density if available
   - Competition proximity

### Quality Standards

- All API responses < 3 seconds
- Input validation with Pydantic
- Rate limiting: 10 requests/minute per user for ML endpoints
- Comprehensive error handling
- Logging with correlation IDs
- Type hints on all Python functions
- TypeScript strict mode

### Acceptance Criteria

- [ ] Site selection returns score 0-100 with factor breakdown
- [ ] Catchment generates accurate drive-time approximations
- [ ] Demand prediction works for major business categories
- [ ] Risk assessment covers flood, crime, competition
- [ ] Results display on map with clear visualization
- [ ] API response time < 3 seconds
- [ ] 90%+ test coverage on new code
- [ ] Security audit passes with no critical issues

## Start Implementation

Begin by:
1. Reading CLAUDE.md and docs/FEATURE_ROADMAP.md
2. Exploring existing service patterns in backend/app/services/
3. Creating the database models and schemas
4. Implementing site_selection.py as the first service
5. Writing tests as you go

Use the TodoWrite tool to track progress through implementation.
```

---

## Quick Reference

**Key Files to Read First:**
- `/home/sergio/geonl-assistant/CLAUDE.md`
- `/home/sergio/geonl-assistant/docs/FEATURE_ROADMAP.md` (lines 1010-1095)
- `/home/sergio/geonl-assistant/backend/app/services/` (for service patterns)
- `/home/sergio/geonl-assistant/backend/app/api/routes/` (for API patterns)

**Existing Patterns to Follow:**
- Observatory service: `backend/app/services/observatory/`
- Collaboration service: `backend/app/services/collaboration/`
- Workflow service: `backend/app/services/workflow/`

**Dependencies:**
- Feature #2 (Observatory) provides demographic/geographic datasets
- Feature #3 (Visual Query Builder) provides spatial context integration

---

## Agent Usage Guide

| Agent | When to Use | Purpose |
|-------|-------------|---------|
| **CODER** | Implementation | Write production code following existing patterns |
| **TESTER** | After each component | Write unit tests, integration tests, ensure coverage |
| **GUARDIAN** | After implementation | Security audit, input validation, rate limiting review |
| **Explore** | Codebase exploration | Find files, understand patterns, search code |
| **Plan** | Complex decisions | Design architecture, evaluate trade-offs |

**Recommended Workflow:**
1. Use **Explore** to understand existing ML/analytics patterns
2. Use **Plan** to design the ML model architecture
3. Use **CODER** to implement services and API
4. Use **TESTER** to write comprehensive tests
5. Use **GUARDIAN** to audit security
6. Iterate until all acceptance criteria met

---

*This prompt is designed to be copy-pasted into a new Claude Code session to continue development of the GeoNL Assistant platform.*
