---
name: running-dev-commands
description: Quick development commands for starting services, running tests, database operations, linting, builds, and code generation in the GeoNL Assistant project.
---

# Running Dev Commands

## Quick Reference

| Command | Description |
|---------|-------------|
| `/dev` | Start full development environment |
| `/test [scope]` | Run test suite |
| `/db <action>` | Database operations |
| `/lint [scope]` | Run linters and formatters |
| `/build` | Build Docker images |
| `/deploy <env>` | Deploy to environment |
| `/gen <type> <name>` | Generate boilerplate code |

## When to Use

- **Starting work**: Use `/dev` to spin up full dev environment
- **Before committing**: Use `/test` and `/lint` to verify quality
- **Database changes**: Use `/db migrate` after adding migrations
- **Deployments**: Use `/build` then `/deploy` for releases

## When NOT to Use

- For one-off bash commands (use Bash tool directly)
- When you need custom command parameters
- For production deployments without human oversight

## Implementation Guide

### /dev - Start Development

```bash
# 1. Check Docker is running
docker info > /dev/null 2>&1 || echo "Docker not running"

# 2. Start infrastructure services
cd /home/sergio/geonl-assistant
docker-compose -f docker/docker-compose.dev.yml up -d postgres redis

# 3. Wait for database
until docker exec geonl-postgres pg_isready; do sleep 1; done

# 4. Run migrations
cd backend && alembic upgrade head

# 5. Start backend (background)
cd /home/sergio/geonl-assistant/backend
uvicorn app.main:app --reload --port 8000

# 6. Start frontend (background)
cd /home/sergio/geonl-assistant/frontend
npm run dev
```

**Endpoints:**
- Backend: http://localhost:8000
- Frontend: http://localhost:3000
- API Docs: http://localhost:8000/docs

### /test [scope] - Run Tests

```bash
# All tests
cd /home/sergio/geonl-assistant/backend && pytest -v --cov=app --cov-report=term-missing
cd /home/sergio/geonl-assistant/frontend && npm test

# Backend only
cd /home/sergio/geonl-assistant/backend && pytest -v --cov=app

# Frontend only
cd /home/sergio/geonl-assistant/frontend && npm test

# Specific file
cd /home/sergio/geonl-assistant/backend && pytest tests/test_query.py -v
```

### /db <action> - Database Operations

| Action | Command |
|--------|---------|
| `migrate` | `alembic upgrade head` |
| `rollback` | `alembic downgrade -1` |
| `seed` | `python scripts/load_sample_data.py` |
| `reset` | Drop, recreate, migrate, seed |
| `shell` | `docker exec -it geonl-postgres psql -U postgres -d geonl` |

```bash
# Reset database completely
docker exec geonl-postgres psql -U postgres -c "DROP DATABASE IF EXISTS geonl;"
docker exec geonl-postgres psql -U postgres -c "CREATE DATABASE geonl;"
docker exec geonl-postgres psql -U postgres -d geonl -c "CREATE EXTENSION postgis;"
cd /home/sergio/geonl-assistant/backend && alembic upgrade head
python scripts/load_sample_data.py
```

### /lint [scope] - Lint & Format

```bash
# Full lint & format
cd /home/sergio/geonl-assistant/backend
black app/ tests/
isort app/ tests/
ruff check app/ tests/ --fix

cd /home/sergio/geonl-assistant/frontend
npm run lint -- --fix
npm run format

# Check only (no fixes)
cd /home/sergio/geonl-assistant/backend
black --check app/ tests/
isort --check-only app/ tests/
ruff check app/ tests/
```

### /build - Build for Production

```bash
cd /home/sergio/geonl-assistant

# Build backend
docker build -t geonl-backend:latest -f backend/Dockerfile backend/

# Build frontend
docker build -t geonl-frontend:latest -f frontend/Dockerfile frontend/

# Verify builds
docker run --rm geonl-backend:latest python -c "from app.main import app; print('Backend OK')"
docker run --rm geonl-frontend:latest node -e "console.log('Frontend OK')"
```

### /deploy <env> - Deploy

**Pre-deployment checklist:**
1. All tests pass (`/test`)
2. No linting errors (`/lint check`)
3. Environment variables set
4. Database migrations ready

```bash
# Staging
docker tag geonl-backend:latest registry.example.com/geonl-backend:staging
docker push registry.example.com/geonl-backend:staging
kubectl apply -f k8s/staging/ --namespace=geonl-staging

# Production (REQUIRES USER CONFIRMATION)
# Ask: "Type 'DEPLOY PROD' to confirm"
docker tag geonl-backend:latest registry.example.com/geonl-backend:prod
docker push registry.example.com/geonl-backend:prod
kubectl apply -f k8s/prod/ --namespace=geonl-prod

# Status check
kubectl get pods -n geonl-staging
kubectl get pods -n geonl-prod
```

### /gen <type> <name> - Generate Code

| Type | Generated Files |
|------|-----------------|
| `endpoint <name>` | Route, schema, test |
| `component <name>` | React component + index |
| `model <name>` | SQLAlchemy model + migration |
| `service <name>` | Service class |

```
/gen endpoint export
  → backend/app/api/routes/export.py
  → backend/app/schemas/export.py
  → backend/tests/test_export.py

/gen component FeaturePopup
  → frontend/src/components/FeaturePopup/FeaturePopup.tsx
  → frontend/src/components/FeaturePopup/index.ts
```

## Examples

**Example 1: Starting Development**

```
User: /dev
Agent:
1. Checking Docker... ✓ Running
2. Starting postgres, redis... ✓ Started
3. Waiting for database... ✓ Ready
4. Running migrations... ✓ Complete
5. Starting backend on port 8000... ✓ Running
6. Starting frontend on port 3000... ✓ Running

Development environment ready:
- Backend: http://localhost:8000
- Frontend: http://localhost:3000
```

**Example 2: Running Tests Before Commit**

```
User: /test backend
Agent:
Running backend tests...

======================== test session starts ========================
collected 45 items
tests/test_query.py ............                              [ 27%]
tests/test_gis.py ..........                                  [ 49%]
tests/test_llm.py .........                                   [ 69%]
tests/api/test_query_endpoint.py ............                 [100%]
======================== 45 passed in 12.3s =========================

Coverage: 91%
```

**Example 3: Build Verification**

```
User: /build
Agent:
Building Docker images...

1. Backend build... ✓ geonl-backend:latest (423MB)
2. Frontend build... ✓ geonl-frontend:latest (187MB)

Verifying builds...
- Backend: ✓ Imports successfully
- Frontend: ✓ Node starts correctly

Ready for deployment.
```

## Quality Checklist

- [ ] Commands use correct project paths
- [ ] Database commands wait for service readiness
- [ ] Test commands report coverage
- [ ] Build commands verify success
- [ ] Deploy commands verify prerequisites

## Common Mistakes

- **Running /deploy without /test**: Broken code deployed -> Always run tests first
- **Forgetting migrations after model changes**: Schema mismatch -> Use `/db migrate`
- **Starting dev without Docker**: Services fail -> Ensure Docker is running
- **Force-pushing production**: Dangerous -> Always require confirmation

## Validation

- [ ] `/dev` successfully starts all services
- [ ] `/test` runs complete test suite
- [ ] `/db migrate` applies migrations
- [ ] `/lint` fixes common issues
- [ ] `/build` creates valid images
- [ ] `/deploy staging` completes without errors

## Related Skills

- [writing-tests](../testing/writing-tests.md) - Test patterns
- [designing-api-endpoints](../backend/designing-api-endpoints.md) - Endpoint design
