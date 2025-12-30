"""
Integration tests for Analytics API endpoints.

These tests verify the API endpoints work correctly with authentication
and return properly formatted responses.

Uses shared fixtures from tests/integration/conftest.py for:
- client: AsyncClient for HTTP requests
- auth_headers: Authentication headers with valid JWT token
"""
import pytest
from httpx import AsyncClient


class TestSiteScoreEndpoint:
    """Tests for POST /api/v1/analytics/site-score endpoint."""

    @pytest.mark.asyncio
    async def test_site_score_requires_auth(self, client: AsyncClient):
        """Test that site score endpoint requires authentication."""
        response = await client.post(
            "/api/v1/analytics/site-score",
            json={
                "lat": 47.6062,
                "lng": -122.3321,
                "business_type": "coffee_shop",
            },
        )
        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_site_score_valid_request(
        self, client: AsyncClient, auth_headers: dict
    ):
        """Test site score with valid request."""
        response = await client.post(
            "/api/v1/analytics/site-score",
            json={
                "lat": 47.6062,
                "lng": -122.3321,
                "business_type": "coffee_shop",
                "radius_meters": 1000,
            },
            headers=auth_headers,
        )

        assert response.status_code == 200
        data = response.json()

        # Verify response structure
        assert "score" in data
        assert 0 <= data["score"] <= 100
        assert "grade" in data
        assert data["grade"] in ["A", "A-", "B+", "B", "B-", "C+", "C", "C-", "D+", "D", "D-", "F"]
        assert "factors" in data
        assert isinstance(data["factors"], list)
        assert "recommendations" in data
        assert "location" in data
        assert "business_type" in data

    @pytest.mark.asyncio
    async def test_site_score_invalid_latitude(
        self, client: AsyncClient, auth_headers: dict
    ):
        """Test site score with invalid latitude."""
        response = await client.post(
            "/api/v1/analytics/site-score",
            json={
                "lat": 91,  # Invalid: must be between -90 and 90
                "lng": -122.3321,
                "business_type": "coffee_shop",
            },
            headers=auth_headers,
        )
        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_site_score_invalid_longitude(
        self, client: AsyncClient, auth_headers: dict
    ):
        """Test site score with invalid longitude."""
        response = await client.post(
            "/api/v1/analytics/site-score",
            json={
                "lat": 47.6062,
                "lng": -181,  # Invalid: must be between -180 and 180
                "business_type": "coffee_shop",
            },
            headers=auth_headers,
        )
        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_site_score_radius_validation(
        self, client: AsyncClient, auth_headers: dict
    ):
        """Test site score radius limits."""
        # Too small radius
        response = await client.post(
            "/api/v1/analytics/site-score",
            json={
                "lat": 47.6062,
                "lng": -122.3321,
                "business_type": "coffee_shop",
                "radius_meters": 50,  # Below minimum of 100
            },
            headers=auth_headers,
        )
        assert response.status_code == 422

        # Too large radius
        response = await client.post(
            "/api/v1/analytics/site-score",
            json={
                "lat": 47.6062,
                "lng": -122.3321,
                "business_type": "coffee_shop",
                "radius_meters": 15000,  # Above maximum of 10000
            },
            headers=auth_headers,
        )
        assert response.status_code == 422


class TestCatchmentEndpoint:
    """Tests for POST /api/v1/analytics/catchment endpoint."""

    @pytest.mark.asyncio
    async def test_catchment_requires_auth(self, client: AsyncClient):
        """Test that catchment endpoint requires authentication."""
        response = await client.post(
            "/api/v1/analytics/catchment",
            json={
                "lat": 47.6062,
                "lng": -122.3321,
                "mode": "drive",
                "minutes": 10,
            },
        )
        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_catchment_valid_request(
        self, client: AsyncClient, auth_headers: dict
    ):
        """Test catchment with valid request."""
        response = await client.post(
            "/api/v1/analytics/catchment",
            json={
                "lat": 47.6062,
                "lng": -122.3321,
                "mode": "drive",
                "minutes": 10,
                "include_demographics": True,
            },
            headers=auth_headers,
        )

        assert response.status_code == 200
        data = response.json()

        # Verify response structure
        assert "polygon" in data
        assert data["polygon"]["type"] in ["Polygon", "MultiPolygon"]
        assert "area_sq_km" in data
        assert data["area_sq_km"] > 0
        assert "location" in data
        assert "mode" in data
        assert "minutes" in data

    @pytest.mark.asyncio
    async def test_catchment_walk_mode(
        self, client: AsyncClient, auth_headers: dict
    ):
        """Test catchment with walk mode."""
        response = await client.post(
            "/api/v1/analytics/catchment",
            json={
                "lat": 47.6062,
                "lng": -122.3321,
                "mode": "walk",
                "minutes": 15,
            },
            headers=auth_headers,
        )

        assert response.status_code == 200
        data = response.json()
        assert data["mode"] == "walk"
        # Walk catchment should be smaller than drive
        assert data["area_sq_km"] > 0

    @pytest.mark.asyncio
    async def test_catchment_invalid_minutes(
        self, client: AsyncClient, auth_headers: dict
    ):
        """Test catchment with invalid minutes."""
        response = await client.post(
            "/api/v1/analytics/catchment",
            json={
                "lat": 47.6062,
                "lng": -122.3321,
                "mode": "drive",
                "minutes": 0,  # Invalid: must be >= 1
            },
            headers=auth_headers,
        )
        assert response.status_code == 422


class TestDemandEndpoint:
    """Tests for POST /api/v1/analytics/demand endpoint."""

    @pytest.mark.asyncio
    async def test_demand_requires_auth(self, client: AsyncClient):
        """Test that demand endpoint requires authentication."""
        response = await client.post(
            "/api/v1/analytics/demand",
            json={
                "lat": 47.6062,
                "lng": -122.3321,
                "business_type": "restaurant",
            },
        )
        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_demand_valid_request(
        self, client: AsyncClient, auth_headers: dict
    ):
        """Test demand with valid request."""
        response = await client.post(
            "/api/v1/analytics/demand",
            json={
                "lat": 47.6062,
                "lng": -122.3321,
                "business_type": "restaurant",
                "radius_meters": 1000,
            },
            headers=auth_headers,
        )

        assert response.status_code == 200
        data = response.json()

        # Verify response structure
        assert "daily_visitors" in data
        assert data["daily_visitors"] > 0
        assert "weekly_visitors" in data
        assert "monthly_visitors" in data
        assert "confidence" in data
        assert 0 <= data["confidence"] <= 1
        assert "confidence_interval" in data
        assert len(data["confidence_interval"]) == 2
        assert "factors" in data
        assert "location" in data
        assert "business_type" in data

    @pytest.mark.asyncio
    async def test_demand_seasonality(
        self, client: AsyncClient, auth_headers: dict
    ):
        """Test demand includes seasonality data."""
        response = await client.post(
            "/api/v1/analytics/demand",
            json={
                "lat": 47.6062,
                "lng": -122.3321,
                "business_type": "coffee_shop",
            },
            headers=auth_headers,
        )

        assert response.status_code == 200
        data = response.json()

        assert "seasonality" in data
        if data["seasonality"]:
            assert "day_of_week_multipliers" in data["seasonality"]
            assert "monthly_multipliers" in data["seasonality"]


class TestRiskEndpoint:
    """Tests for POST /api/v1/analytics/risk endpoint."""

    @pytest.mark.asyncio
    async def test_risk_requires_auth(self, client: AsyncClient):
        """Test that risk endpoint requires authentication."""
        response = await client.post(
            "/api/v1/analytics/risk",
            json={
                "lat": 47.6062,
                "lng": -122.3321,
            },
        )
        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_risk_valid_request(
        self, client: AsyncClient, auth_headers: dict
    ):
        """Test risk with valid request."""
        response = await client.post(
            "/api/v1/analytics/risk",
            json={
                "lat": 47.6062,
                "lng": -122.3321,
                "business_type": "coffee_shop",
                "radius_meters": 1000,
            },
            headers=auth_headers,
        )

        assert response.status_code == 200
        data = response.json()

        # Verify response structure
        assert "overall_score" in data
        assert 0 <= data["overall_score"] <= 100
        assert "overall_level" in data
        assert data["overall_level"] in ["low", "medium", "high", "critical"]
        assert "flood_risk" in data
        assert "crime_risk" in data
        assert "competition_risk" in data
        assert "recommendations" in data
        assert "location" in data

    @pytest.mark.asyncio
    async def test_risk_without_business_type(
        self, client: AsyncClient, auth_headers: dict
    ):
        """Test risk assessment without business type."""
        response = await client.post(
            "/api/v1/analytics/risk",
            json={
                "lat": 47.6062,
                "lng": -122.3321,
            },
            headers=auth_headers,
        )

        assert response.status_code == 200
        data = response.json()
        assert data["business_type"] is None


class TestFullAnalyticsEndpoint:
    """Tests for POST /api/v1/analytics/full endpoint."""

    @pytest.mark.asyncio
    async def test_full_analytics_requires_auth(self, client: AsyncClient):
        """Test that full analytics endpoint requires authentication."""
        response = await client.post(
            "/api/v1/analytics/full",
            json={
                "lat": 47.6062,
                "lng": -122.3321,
                "business_type": "coffee_shop",
            },
        )
        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_full_analytics_all_enabled(
        self, client: AsyncClient, auth_headers: dict
    ):
        """Test full analytics with all analyses enabled."""
        response = await client.post(
            "/api/v1/analytics/full",
            json={
                "lat": 47.6062,
                "lng": -122.3321,
                "business_type": "coffee_shop",
                "include_site_score": True,
                "include_catchment": True,
                "include_demand": True,
                "include_risk": True,
            },
            headers=auth_headers,
        )

        assert response.status_code == 200
        data = response.json()

        # Verify all components present
        assert "site_score" in data and data["site_score"] is not None
        assert "catchment" in data and data["catchment"] is not None
        assert "demand" in data and data["demand"] is not None
        assert "risk" in data and data["risk"] is not None
        assert "summary" in data
        assert "location" in data

    @pytest.mark.asyncio
    async def test_full_analytics_partial(
        self, client: AsyncClient, auth_headers: dict
    ):
        """Test full analytics with only some analyses enabled."""
        response = await client.post(
            "/api/v1/analytics/full",
            json={
                "lat": 47.6062,
                "lng": -122.3321,
                "business_type": "restaurant",
                "include_site_score": True,
                "include_catchment": False,
                "include_demand": True,
                "include_risk": False,
            },
            headers=auth_headers,
        )

        assert response.status_code == 200
        data = response.json()

        # Verify only requested components present
        assert data["site_score"] is not None
        assert data["catchment"] is None
        assert data["demand"] is not None
        assert data["risk"] is None


class TestUtilityEndpoints:
    """Tests for utility endpoints."""

    @pytest.mark.asyncio
    async def test_list_business_types(self, client: AsyncClient):
        """Test listing business types (no auth required)."""
        response = await client.get("/api/v1/analytics/business-types")

        assert response.status_code == 200
        data = response.json()
        assert "business_types" in data
        assert len(data["business_types"]) > 0

        # Verify structure
        for bt in data["business_types"]:
            assert "value" in bt
            assert "label" in bt

    @pytest.mark.asyncio
    async def test_list_travel_modes(self, client: AsyncClient):
        """Test listing travel modes (no auth required)."""
        response = await client.get("/api/v1/analytics/travel-modes")

        assert response.status_code == 200
        data = response.json()
        assert "travel_modes" in data
        assert len(data["travel_modes"]) >= 4  # drive, walk, bike, transit

        # Verify expected modes present
        modes = {tm["value"] for tm in data["travel_modes"]}
        assert "drive" in modes
        assert "walk" in modes

