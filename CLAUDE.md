# CLAUDE.md - Natural Language GIS Query Assistant

## Project Overview

**GeoNL Assistant** enables users to query spatial databases using natural language. Ask "Show me all hospitals within 5km of flood zones in Miami" and receive instant maps, data tables, and insights.

**Key Value**: Transform complex GIS queries from hours of technical work into seconds of natural conversation.

**North Star Metric**: Successful Queries per Week - queries that return useful results and are exported or acted upon.

## Tech Stack

| Layer | Technologies |
|-------|--------------|
| **Backend** | Python 3.11+, FastAPI, SQLAlchemy 2.0 (async), PostgreSQL 15+ with PostGIS 3.3+ |
| **LLM** | OpenAI GPT-4 Turbo |
| **GIS** | GeoPandas, Shapely, pyproj, GeoAlchemy2 |
| **Auth** | JWT (python-jose), bcrypt, SAML 2.0, OIDC |
| **Frontend** | Next.js 14, TypeScript, Leaflet, Deck.gl, Zustand, TanStack Query |
| **UI** | shadcn/ui, Tailwind CSS |
| **Infrastructure** | Railway, Docker, PostGIS |

## Directory Structure

```
geonl-assistant/
├── backend/
│   ├── app/
│   │   ├── api/routes/          # auth, query, layers, operation, export, observatory, sso, audit, health
│   │   ├── core/                # config, database, security
│   │   ├── services/
│   │   │   ├── llm/             # openai_service, classifier, prompts
│   │   │   ├── gis/             # query_builder, validators, spatial_context_validator, export
│   │   │   ├── layers/          # layer_service, upload_service, quota_service, geo_parser
│   │   │   ├── observatory/     # catalog_service, data_service, ingestion
│   │   │   ├── sso/             # config_service, saml_service, oidc_service, providers/
│   │   │   ├── audit/           # audit_service, retention_service
│   │   │   └── ...              # auth, context, query_history, orchestrator
│   │   ├── models/              # user, layers, query_history, observatory, sso, audit, geo
│   │   └── schemas/             # Pydantic request/response schemas
│   ├── tests/                   # unit/, integration/, fixtures/
│   ├── alembic/                 # Database migrations
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── app/                 # Next.js pages
│   │   ├── components/          # map/, chat/, data/, operations/, observatory/, ui/
│   │   ├── stores/              # appStore, mapInteractionStore
│   │   └── hooks/               # Custom React hooks
│   └── package.json
└── docs/
    ├── FEATURE_ROADMAP.md       # Feature status and specifications
    └── BUSINESS_DOCUMENT.md     # PRD, market analysis, pricing
```

## Development Guidelines

### Code Style
- **Python**: PEP 8, Black, isort, type hints required, ruff for linting
- **TypeScript**: ESLint + Prettier, strict mode
- **Commits**: Conventional commits (feat:, fix:, docs:, refactor:, test:)

### Naming Conventions
| Type | Convention | Example |
|------|------------|---------|
| Python vars/functions | snake_case | `get_user_layers` |
| Python classes | PascalCase | `LayerService` |
| TypeScript vars/functions | camelCase | `getUserLayers` |
| TypeScript components | PascalCase | `MapView` |
| Database tables | snake_case | `geo_parks` |
| User layer tables | `geo_user_{prefix}_{name}` | `geo_user_abc12345_stores` |
| API endpoints | kebab-case | `/api/v1/query-history` |

### GIS Best Practices
- Use SRID 4326 (WGS84) for storage
- Index geometry columns with GiST indexes
- Validate geometries with `ST_IsValid`
- Use `::geography` for accurate distance calculations in meters

## Security Architecture

### SQL Injection Prevention (CRITICAL)
LLM-generated SQL is validated through 8 security layers:

1. **Input sanitization** - Character allowlist, length limits
2. **Regex blocking** - DROP, DELETE, UPDATE, INSERT, --, /*, UNION SELECT
3. **AST parsing** - Single SELECT statement only
4. **Dynamic table allowlist** - Default + user's uploaded + enabled observatory tables
5. **Function allowlist** - Only approved PostGIS/SQL functions
6. **Complexity scoring** - Prevent DoS via complex queries
7. **Parameterized execution** - NEVER string concatenation
8. **LIMIT required** - Max 1000 rows

### Allowed Tables & Functions
```python
DEFAULT_ALLOWED_TABLES = frozenset(['geo_parks', 'geo_restaurants', 'geo_hospitals', 'geo_districts', 'geo_flood_zones'])

ALLOWED_FUNCTIONS = frozenset([
    'ST_Within', 'ST_Contains', 'ST_Intersects', 'ST_DWithin', 'ST_Distance',
    'ST_Area', 'ST_Length', 'ST_Buffer', 'ST_Centroid', 'ST_AsGeoJSON',
    'ST_Transform', 'ST_SetSRID', 'ST_Union', 'ST_Intersection', 'ST_Difference',
    'COUNT', 'SUM', 'AVG', 'MIN', 'MAX', 'LOWER', 'UPPER', 'TRIM'
])
```

### Authentication & Rate Limiting
- JWT tokens with configurable expiry
- bcrypt password hashing
- API keys with scoped permissions (read/write/admin)
- Rate limiting: 3/min register, 5/min login, configurable for queries
- Query timeout: 30 seconds max

## API Endpoints Reference

### Core APIs
| Category | Endpoints |
|----------|-----------|
| **Auth** | `POST /auth/register`, `/login`, `GET /auth/me` |
| **Query** | `POST /query`, `GET /query/history`, `DELETE /query/history/{id}` |
| **Layers** | `GET /layers`, `POST /layers/upload`, `/layers/confirm`, `GET /layers/user`, `DELETE /layers/user/{id}`, `GET /layers/quota` |
| **Operations** | `POST /operations`, `/operations/confirm`, `GET /operations/session`, `/operations/layers` |
| **Export** | `POST /export`, `GET /export/formats` |

### Feature APIs
| Category | Endpoints |
|----------|-----------|
| **Observatory** | `GET /observatory/datasets`, `POST /observatory/datasets/{slug}/enable`, `GET /observatory/datasets/{slug}/preview` |
| **SSO** | `GET /sso/status/{workspace_id}`, `POST /sso/configs/{workspace_id}/saml`, `/oidc`, `POST /sso/saml/initiate`, `/sso/saml/acs/{workspace_id}` |
| **Audit** | `GET /audit/logs`, `POST /audit/logs/export`, `GET /audit/retention`, `POST /audit/integrity/verify`, `POST /audit/gdpr/export`, `/gdpr/delete` |
| **Health** | `GET /health`, `/health/ready` |

All endpoints prefixed with `/api/v1/`. Full OpenAPI docs at `/docs`.

## Key Patterns

### NL to SQL Pipeline
```python
# 1. User: "Find coffee shops within 500m of my stores"
# 2. LLM → QueryIntent JSON with spatial_relation
# 3. QueryBuilder → Parameterized PostGIS SQL
# 4. SQLValidator → Validate with dynamic allowlist
# 5. Execute → GeoJSON + explanation
```

### Spatial Predicates
```python
SPATIAL_PREDICATES = {
    'within': "ST_Within({a}.geom, {b}.geom)",
    'contains': "ST_Contains({a}.geom, {b}.geom)",
    'intersects': "ST_Intersects({a}.geom, {b}.geom)",
    'dwithin': "ST_DWithin({a}.geom::geography, {b}.geom::geography, :distance)",
}

DISTANCE_TO_METERS = {'meters': 1, 'kilometers': 1000, 'miles': 1609.34, 'feet': 0.3048}
# "walking distance" = 400m, "near" = 1000m
```

## Quick Commands

```bash
# Database
docker run -d --name geonl-db -e POSTGRES_PASSWORD=postgres -p 5432:5432 postgis/postgis:15-3.3

# Backend
cd backend && python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload

# Frontend
cd frontend && npm install && npm run dev

# Tests
cd backend && pytest tests/unit/ -v && pytest tests/integration/ -v
ruff check app/
```

## Environment Variables

```bash
# Backend
DATABASE_URL=postgresql+asyncpg://user:pass@localhost:5432/geonl
OPENAI_API_KEY=sk-...
SECRET_KEY=your-secret-key-for-jwt
CORS_ORIGINS=http://localhost:3000
LOG_LEVEL=INFO
RATE_LIMIT_PER_MINUTE=60

# Frontend
NEXT_PUBLIC_API_URL=http://localhost:8000
NEXTAUTH_SECRET=your-nextauth-secret
NEXTAUTH_URL=http://localhost:3000
```

## Sample Queries

| Type | Example |
|------|---------|
| Basic | "Show all restaurants in downtown Seattle" |
| Spatial | "Find hospitals within 10 miles of Central Park" |
| User Layers | "Find parks within 500m of my store locations" |
| Operations | "Create 500m buffers around hospitals" |
| Visual | [Draw polygon] + "Find restaurants in this area" |

## Testing Strategy

- **Unit Tests (60%)**: Services, validators, query builder
- **Integration Tests (30%)**: API endpoints with test DB
- **E2E Tests (10%)**: Playwright for critical flows

```bash
pytest tests/unit/services/ -v      # Unit tests
pytest tests/integration/ -v        # Integration tests
ruff check app/                     # Linting
```

## Architecture Decision Records

| ADR | Decision | Rationale |
|-----|----------|-----------|
| 001 | OpenAI GPT-4 for query parsing | Handles diverse phrasings, no ML infrastructure needed |
| 002 | PostgreSQL + PostGIS | Industry standard, full SQL expressiveness |
| 003 | Multi-layer SQL validation | LLM output cannot be trusted for security |
| 004 | Dynamic table allowlist | Users need same security for their uploaded data |
| 005 | Leaflet over Mapbox | Open source, no API costs |
| 006 | Direct OpenAI SDK | LangChain adds unnecessary complexity |
| 007 | Session-based temp layers | Simplifies cleanup, faster access |
| 008 | Leaflet-draw + Zustand | Native integration, lightweight |
| 009 | Deck.gl for 3D | High-performance WebGL, works with Leaflet |
| 010 | Parameterized geometry | Critical for SQL injection prevention |

## Roadmap

See `docs/FEATURE_ROADMAP.md` for detailed feature status and specifications.

**Current Status**: 13/24 features complete (54%)
- ✅ Phase 1-3: MVP, Beta, Enterprise features complete
- 📈 Phase 4: Growth & Distribution (Community Gallery, Embeds, Integrations)
- 🔮 Phase 5: Future Innovation (Foundation Models, Mobile, Digital Twin)
