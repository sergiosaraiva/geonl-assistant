"""
Unit tests for Site Selection Service.
"""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

from app.schemas.analytics import SiteScoreRequest
from app.services.ml.site_selection import (
    SiteSelectionService,
    SiteSelectionError,
    get_site_selection_service,
    BUSINESS_WEIGHTS,
    GRADE_THRESHOLDS,
)


class TestSiteSelectionService:
    """Tests for SiteSelectionService."""

    @pytest.fixture
    def service(self):
        """Create a fresh service instance for each test."""
        return SiteSelectionService()

    @pytest.fixture
    def mock_db(self):
        """Create a mock database session."""
        db = AsyncMock()
        return db

    @pytest.fixture
    def sample_request(self):
        """Create a sample site score request."""
        return SiteScoreRequest(
            lat=47.6062,
            lng=-122.3321,
            business_type="coffee_shop",
            radius_meters=1000,
        )

    # =========================================================================
    # Business Type Tests
    # =========================================================================

    def test_normalize_business_type_string(self, service):
        """Test normalizing string business type."""
        assert service._normalize_business_type("Coffee Shop") == "coffee_shop"
        assert service._normalize_business_type("RESTAURANT") == "restaurant"
        assert service._normalize_business_type("gym fitness") == "gym_fitness"

    def test_normalize_business_type_enum(self, service):
        """Test normalizing BusinessType enum."""
        from app.schemas.analytics import BusinessType

        assert service._normalize_business_type(BusinessType.COFFEE_SHOP) == "coffee_shop"
        assert service._normalize_business_type(BusinessType.RESTAURANT) == "restaurant"

    def test_get_weights_known_business_type(self, service):
        """Test getting weights for known business types."""
        weights = service._get_weights("coffee_shop")
        assert weights == BUSINESS_WEIGHTS["coffee_shop"]
        assert abs(sum(weights.values()) - 1.0) < 0.001  # Weights sum to 1

    def test_get_weights_unknown_business_type(self, service):
        """Test getting default weights for unknown business types."""
        weights = service._get_weights("unknown_type")
        assert weights == BUSINESS_WEIGHTS["default"]

    # =========================================================================
    # Score Calculation Tests
    # =========================================================================

    def test_score_to_grade(self, service):
        """Test score to grade conversion."""
        assert service._score_to_grade(95) == "A"
        assert service._score_to_grade(90) == "A"
        assert service._score_to_grade(85) == "A-"
        assert service._score_to_grade(80) == "B+"
        assert service._score_to_grade(75) == "B"
        assert service._score_to_grade(50) == "D+"
        assert service._score_to_grade(30) == "F"
        assert service._score_to_grade(0) == "F"

    def test_compute_overall_score(self, service):
        """Test weighted overall score computation."""
        from app.schemas.analytics import ScoreFactor

        factors = [
            ScoreFactor(
                name="foot_traffic", score=80, weight=0.30,
                description="High foot traffic"
            ),
            ScoreFactor(
                name="competition", score=60, weight=0.20,
                description="Moderate competition"
            ),
            ScoreFactor(
                name="demographics", score=70, weight=0.20,
                description="Good demographics"
            ),
            ScoreFactor(
                name="accessibility", score=90, weight=0.15,
                description="Excellent accessibility"
            ),
            ScoreFactor(
                name="complementary", score=50, weight=0.15,
                description="Limited complementary"
            ),
        ]

        # Expected: 80*0.30 + 60*0.20 + 70*0.20 + 90*0.15 + 50*0.15
        # = 24 + 12 + 14 + 13.5 + 7.5 = 71
        score = service._compute_overall_score(factors)
        assert score == 71

    # =========================================================================
    # Foot Traffic Tests
    # =========================================================================

    @pytest.mark.asyncio
    async def test_compute_foot_traffic_high(self, service, mock_db):
        """Test foot traffic score for high POI density."""
        # Mock database response with high POI count
        mock_result = MagicMock()
        mock_result.fetchone.return_value = (10, 5, 3)  # restaurants, parks, hospitals
        mock_db.execute.return_value = mock_result

        result = await service._compute_foot_traffic_score(
            mock_db, 47.6, -122.3, 1000
        )

        assert result["score"] >= 80
        assert "high" in result["description"].lower() or "excellent" in result["description"].lower()
        assert result["details"]["total_pois"] == 18

    @pytest.mark.asyncio
    async def test_compute_foot_traffic_low(self, service, mock_db):
        """Test foot traffic score for low POI density."""
        mock_result = MagicMock()
        mock_result.fetchone.return_value = (1, 0, 0)
        mock_db.execute.return_value = mock_result

        result = await service._compute_foot_traffic_score(
            mock_db, 47.6, -122.3, 1000
        )

        assert result["score"] <= 40
        assert "low" in result["description"].lower()

    @pytest.mark.asyncio
    async def test_compute_foot_traffic_error_handling(self, service, mock_db):
        """Test foot traffic score returns neutral on error."""
        mock_db.execute.side_effect = Exception("Database error")

        result = await service._compute_foot_traffic_score(
            mock_db, 47.6, -122.3, 1000
        )

        assert result["score"] == 50
        assert "error" in result["details"]

    # =========================================================================
    # Competition Tests
    # =========================================================================

    @pytest.mark.asyncio
    async def test_compute_competition_none(self, service, mock_db):
        """Test competition score with no competitors."""
        mock_result = MagicMock()
        mock_result.fetchone.return_value = (0,)
        mock_db.execute.return_value = mock_result

        result = await service._compute_competition_score(
            mock_db, 47.6, -122.3, 1000, "coffee_shop"
        )

        assert result["score"] >= 85
        assert "minimal" in result["description"].lower() or "excellent" in result["description"].lower()

    @pytest.mark.asyncio
    async def test_compute_competition_saturated(self, service, mock_db):
        """Test competition score with saturated market."""
        mock_result = MagicMock()
        mock_result.fetchone.return_value = (15,)
        mock_db.execute.return_value = mock_result

        result = await service._compute_competition_score(
            mock_db, 47.6, -122.3, 1000, "coffee_shop"
        )

        assert result["score"] <= 30
        assert "high" in result["description"].lower() or "saturated" in result["description"].lower()

    # =========================================================================
    # Demographics Tests
    # =========================================================================

    @pytest.mark.asyncio
    async def test_compute_demographics_urban(self, service, mock_db):
        """Test demographics score for urban area."""
        mock_result = MagicMock()
        mock_result.fetchone.return_value = (15, 10, 5)  # High feature count
        mock_db.execute.return_value = mock_result

        result = await service._compute_demographics_score(
            mock_db, 47.6, -122.3, 1000, "coffee_shop"
        )

        assert result["score"] >= 75
        assert "urban" in result["description"].lower()

    @pytest.mark.asyncio
    async def test_compute_demographics_warehouse_preference(self, service, mock_db):
        """Test that warehouses prefer less urban areas."""
        mock_result = MagicMock()
        mock_result.fetchone.return_value = (2, 1, 0)  # Low feature count
        mock_db.execute.return_value = mock_result

        result = await service._compute_demographics_score(
            mock_db, 47.6, -122.3, 1000, "warehouse"
        )

        # Warehouses should score better in less urban areas
        assert result["score"] >= 50

    # =========================================================================
    # Integration Test
    # =========================================================================

    @pytest.mark.asyncio
    async def test_compute_site_score_full(self, service, mock_db, sample_request):
        """Test full site score computation."""
        # Mock all database queries
        mock_result = MagicMock()
        mock_result.fetchone.return_value = (5, 3, 2)
        mock_db.execute.return_value = mock_result

        result = await service.compute_site_score(mock_db, sample_request)

        # Verify response structure
        assert 0 <= result.score <= 100
        assert result.grade in ["A", "A-", "B+", "B", "B-", "C+", "C", "C-", "D+", "D", "D-", "F"]
        assert len(result.factors) == 5
        assert result.location.lat == sample_request.lat
        assert result.location.lng == sample_request.lng
        assert result.business_type == "coffee_shop"
        assert result.radius_meters == 1000

    @pytest.mark.asyncio
    async def test_compute_site_score_error_handling(self, service, mock_db, sample_request):
        """Test site score computation handles individual factor errors gracefully."""
        # When individual factor computations fail, the service returns neutral scores
        # instead of raising an exception
        mock_db.execute.side_effect = Exception("Critical database error")

        # Should not raise exception - gracefully handles errors
        result = await service.compute_site_score(mock_db, sample_request)

        # Verify response structure is valid
        assert 0 <= result.score <= 100
        assert result.grade in ["A", "A-", "B+", "B", "B-", "C+", "C", "C-", "D+", "D", "D-", "F"]
        assert len(result.factors) == 5

        # All factors should have neutral scores (50) due to errors
        for factor in result.factors:
            assert factor.score == 50
            assert "unable" in factor.description.lower() or "error" in str(factor.details).lower()

    # =========================================================================
    # Recommendations Tests
    # =========================================================================

    def test_generate_recommendations_low_foot_traffic(self, service):
        """Test recommendations for low foot traffic."""
        from app.schemas.analytics import ScoreFactor

        factors = [
            ScoreFactor(
                name="foot_traffic", score=30, weight=0.30,
                description="Low foot traffic"
            ),
            ScoreFactor(
                name="competition", score=80, weight=0.20,
                description="Low competition"
            ),
            ScoreFactor(
                name="demographics", score=70, weight=0.20,
                description="Good demographics"
            ),
            ScoreFactor(
                name="accessibility", score=70, weight=0.15,
                description="Good accessibility"
            ),
            ScoreFactor(
                name="complementary_businesses", score=70, weight=0.15,
                description="Good complementary"
            ),
        ]

        recommendations = service._generate_recommendations(factors, "coffee_shop")

        assert any("marketing" in r.lower() or "foot traffic" in r.lower() for r in recommendations)

    def test_generate_recommendations_high_competition(self, service):
        """Test recommendations for high competition."""
        from app.schemas.analytics import ScoreFactor

        factors = [
            ScoreFactor(
                name="foot_traffic", score=80, weight=0.30,
                description="High foot traffic"
            ),
            ScoreFactor(
                name="competition", score=25, weight=0.20,
                description="High competition"
            ),
            ScoreFactor(
                name="demographics", score=70, weight=0.20,
                description="Good demographics"
            ),
            ScoreFactor(
                name="accessibility", score=70, weight=0.15,
                description="Good accessibility"
            ),
            ScoreFactor(
                name="complementary_businesses", score=70, weight=0.15,
                description="Good complementary"
            ),
        ]

        recommendations = service._generate_recommendations(factors, "restaurant")

        assert any("differentiation" in r.lower() or "competition" in r.lower() for r in recommendations)


class TestGetSiteSelectionService:
    """Tests for service singleton."""

    def test_singleton_returns_same_instance(self):
        """Test that get_site_selection_service returns the same instance."""
        service1 = get_site_selection_service()
        service2 = get_site_selection_service()
        assert service1 is service2

    def test_singleton_is_site_selection_service(self):
        """Test that singleton is a SiteSelectionService instance."""
        service = get_site_selection_service()
        assert isinstance(service, SiteSelectionService)
