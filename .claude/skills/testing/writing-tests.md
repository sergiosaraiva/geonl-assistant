---
name: writing-tests
description: Creates pytest unit and integration tests for GeoNL. Covers service testing, API endpoint testing, security validation, and database fixtures. Use when testing any backend functionality.
---

# Writing Tests

## Quick Reference

- Unit tests: `backend/tests/unit/` - Test services, validators, utilities in isolation
- Integration tests: `backend/tests/integration/` - Test API endpoints with test DB
- Use `@pytest.mark.asyncio` for async tests
- Use `@pytest.mark.parametrize` for multiple test cases
- Mock external dependencies (LLM, external APIs)

## When to Use

- Testing service methods in isolation (unit)
- Testing API endpoint request/response (integration)
- Testing SQL validator with injection payloads
- Testing authentication and authorization

## When NOT to Use

- For frontend component tests (use Jest/Vitest)
- For load/performance testing (use locust)
- For E2E tests (use Playwright)

## Implementation Guide

```
What are you testing?
├─ Service/validator → Unit test with mocked dependencies
├─ API endpoint → Integration test with test DB
├─ Security → Parametrized tests with attack vectors
├─ Database queries → Integration test with seeded data
└─ Pure functions → Simple unit test
```

## Examples

### Unit Tests

**Example 1: Test Class with Fixture**

```python
# From: backend/tests/unit/services/test_validators.py
import pytest


class TestSQLValidatorSecurity:
    """Test SQL validator security features."""

    @pytest.fixture
    def validator(self):
        """Get a fresh validator instance."""
        return SQLValidator()

    def test_blocks_drop_table(self, validator):
        result = validator.validate("SELECT * FROM geo_parks; DROP TABLE users;")
        assert not result.is_valid
        assert result.risk_level == "high"
```

**Example 2: Parametrized Security Tests**

```python
# From: backend/tests/unit/services/test_validators.py
DML_DDL_ATTACKS = [
    "SELECT * FROM geo_parks; DROP TABLE users; --",
    "SELECT * FROM geo_parks; DELETE FROM users WHERE 1=1",
    "SELECT * FROM geo_parks; UPDATE users SET admin=true",
]

@pytest.mark.parametrize("attack", DML_DDL_ATTACKS)
def test_blocks_dml_ddl_attacks(self, validator, attack):
    """DML/DDL statements must be blocked."""
    result = validator.validate(attack)
    assert not result.is_valid, f"Should block: {attack}"
    assert result.risk_level == "high"
```

**Example 3: Attack Vector Fixtures**

```python
# From: backend/tests/fixtures/attack_vectors.py
UNION_ATTACKS = [
    "SELECT * FROM geo_parks UNION SELECT * FROM users LIMIT 100",
    "SELECT * FROM geo_parks UNION ALL SELECT password FROM users LIMIT 100",
]

COMMENT_ATTACKS = [
    "SELECT * FROM geo_parks -- AND password = 'secret' LIMIT 100",
    "SELECT * FROM geo_parks /* injected */ LIMIT 100",
]

ALL_ATTACK_VECTORS = DML_DDL_ATTACKS + UNION_ATTACKS + COMMENT_ATTACKS
```

**Example 4: Comprehensive Attack Vector Test**

```python
@pytest.mark.parametrize("attack", ALL_ATTACK_VECTORS)
def test_blocks_all_attack_vectors(self, validator, attack):
    """ALL attack vectors must be blocked."""
    result = validator.validate(attack)
    assert not result.is_valid, f"SECURITY FAILURE - Should block: {attack}"
```

**Example 5: Singleton Pattern Test**

```python
def test_get_sql_validator_returns_same_instance(self):
    """Singleton returns same instance."""
    v1 = get_sql_validator()
    v2 = get_sql_validator()
    assert v1 is v2  # Use 'is' for identity
```

### Integration Tests

**Example 6: Test Database Fixtures**

```python
# From: backend/tests/conftest.py
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession

from app.main import app
from app.api.deps import get_db, get_current_user


@pytest_asyncio.fixture(scope="session")
async def test_db_engine():
    """Create test database engine."""
    engine = create_async_engine(
        "postgresql+asyncpg://test:test@localhost:5432/geonl_test",
        echo=False,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture
async def client(db_session):
    """Create test client with dependency overrides."""
    async def override_get_db():
        yield db_session

    async def override_get_current_user():
        return User(id="test-user", email="test@example.com")

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = override_get_current_user

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        yield client

    app.dependency_overrides.clear()
```

**Example 7: Query Endpoint Tests**

```python
# From: backend/tests/integration/test_query_endpoint.py
class TestQueryEndpoint:
    """Integration tests for /api/v1/query endpoint."""

    @pytest.mark.asyncio
    async def test_simple_query_returns_geojson(self, client, auth_headers):
        response = await client.post(
            "/api/v1/query",
            json={"query": "Show all parks"},
            headers=auth_headers,
        )

        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert "features" in data["geojson"]
        assert data["geojson"]["type"] == "FeatureCollection"

    @pytest.mark.asyncio
    async def test_query_too_short_returns_422(self, client, auth_headers):
        response = await client.post(
            "/api/v1/query",
            json={"query": "Hi"},
            headers=auth_headers,
        )
        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_missing_auth_returns_401(self, client):
        response = await client.post(
            "/api/v1/query",
            json={"query": "Show all parks"},
        )
        assert response.status_code == 401
```

**Example 8: Seeded Test Data**

```python
# From: backend/tests/integration/conftest.py
@pytest_asyncio.fixture
async def seeded_db(db_session):
    """Seed test database with known data."""
    await db_session.execute(text("""
        INSERT INTO geo_parks (name, park_type, geom)
        VALUES ('Central Park', 'Urban', ST_GeomFromText(
            'POLYGON((-73.97 40.76, -73.95 40.76, -73.95 40.80, -73.97 40.80, -73.97 40.76))',
            4326
        ))
        ON CONFLICT DO NOTHING
    """))
    await db_session.commit()
    yield db_session


@pytest.mark.asyncio
async def test_spatial_query_with_seeded_data(client, seeded_db, auth_headers):
    response = await client.post(
        "/api/v1/query",
        json={"query": "Find restaurants near Central Park"},
        headers=auth_headers,
    )
    assert response.status_code == 200
    assert response.json()["result_count"] >= 1
```

**Example 9: DELETE Endpoint Test**

```python
@pytest.mark.asyncio
async def test_delete_returns_204(self, client, auth_headers):
    response = await client.delete(
        f"/api/v1/query/history/{query_id}",
        headers=auth_headers,
    )
    assert response.status_code == 204

@pytest.mark.asyncio
async def test_delete_nonexistent_returns_404(self, client, auth_headers):
    response = await client.delete(
        "/api/v1/query/history/00000000-0000-0000-0000-000000000000",
        headers=auth_headers,
    )
    assert response.status_code == 404
```

## Quality Checklist

- [ ] Tests cover happy path and error cases
- [ ] External dependencies mocked (LLM, external APIs)
- [ ] Async tests use `@pytest.mark.asyncio`
- [ ] Fixtures used for common setup
- [ ] `@pytest.mark.parametrize` for multiple test cases
- [ ] Test names describe expected behavior
- [ ] Database state isolated per test (rollback)
- [ ] Auth tested (valid, invalid, missing)

## Common Mistakes

- **Testing implementation, not behavior**: Tests break on refactor -> Test public interface
- **Not mocking external calls**: Tests slow/flaky -> Mock LLM, DB, Redis
- **Missing async marker**: Tests hang or fail -> Add `@pytest.mark.asyncio`
- **Shared mutable state**: Tests interfere -> Use fixtures with fresh instances
- **Assertion without message**: Hard to debug -> Add `f"Should block: {attack}"` messages
- **Not rolling back transactions**: Tests pollute each other -> Use fixture with rollback

## Validation

- [ ] `pytest backend/tests/` passes
- [ ] Coverage > 80% for tested modules
- [ ] Unit tests run in < 10 seconds
- [ ] Integration tests isolated (can run in any order)
- [ ] No external API calls (LLM mocked)

## Related Skills

- [implementing-service-layer](../backend/implementing-service-layer.md) - Service patterns
- [designing-api-endpoints](../backend/designing-api-endpoints.md) - API patterns
- [scanning-security-vulnerabilities](../quality-security/scanning-security-vulnerabilities.md) - Security testing
