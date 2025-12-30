"""
Unit tests for Geocoder service.
"""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from geopy.exc import GeocoderTimedOut, GeocoderUnavailable

from app.services.vision.exceptions import GeocodingError
from app.services.vision.geocoder import Geocoder, get_geocoder


class TestGeocoder:
    """Tests for Geocoder class."""

    @pytest.fixture
    def geocoder(self) -> Geocoder:
        """Get a fresh geocoder instance."""
        return Geocoder()

    @pytest.fixture
    def mock_location(self):
        """Create a mock geocoding location result."""
        mock = MagicMock()
        mock.latitude = 40.7128
        mock.longitude = -74.0060
        mock.address = "New York, NY, USA"
        mock.raw = {
            "osm_type": "node",
            "class": "place",
            "type": "city",
            "address": {
                "city": "New York",
                "state": "New York",
                "country": "USA",
                "postcode": "10001",
            },
        }
        return mock

    @pytest.mark.asyncio
    async def test_geocode_address_success(self, geocoder: Geocoder, mock_location):
        """Test successful forward geocoding."""
        mock_geolocator = AsyncMock()
        mock_geolocator.geocode = AsyncMock(return_value=mock_location)
        mock_geolocator.__aenter__ = AsyncMock(return_value=mock_geolocator)
        mock_geolocator.__aexit__ = AsyncMock(return_value=None)

        with patch.object(geocoder, "_get_geocoder", return_value=mock_geolocator):
            result = await geocoder.geocode_address("New York, NY")

        assert result is not None
        assert result.lat == 40.7128
        assert result.lon == -74.0060
        assert result.source == "nominatim"
        assert result.accuracy == "city"

    @pytest.mark.asyncio
    async def test_geocode_address_not_found(self, geocoder: Geocoder):
        """Test geocoding when address is not found."""
        mock_geolocator = AsyncMock()
        mock_geolocator.geocode = AsyncMock(return_value=None)
        mock_geolocator.__aenter__ = AsyncMock(return_value=mock_geolocator)
        mock_geolocator.__aexit__ = AsyncMock(return_value=None)

        with patch.object(geocoder, "_get_geocoder", return_value=mock_geolocator):
            result = await geocoder.geocode_address("Nonexistent Place XYZ")

        assert result is None

    @pytest.mark.asyncio
    async def test_geocode_address_caching(self, geocoder: Geocoder, mock_location):
        """Test that geocoding results are cached."""
        mock_geolocator = AsyncMock()
        mock_geolocator.geocode = AsyncMock(return_value=mock_location)
        mock_geolocator.__aenter__ = AsyncMock(return_value=mock_geolocator)
        mock_geolocator.__aexit__ = AsyncMock(return_value=None)

        with patch.object(geocoder, "_get_geocoder", return_value=mock_geolocator):
            # First call
            result1 = await geocoder.geocode_address("New York, NY")
            # Second call should use cache
            result2 = await geocoder.geocode_address("New York, NY")

        # Should only call API once due to caching
        assert mock_geolocator.geocode.call_count == 1
        assert result1.lat == result2.lat

    @pytest.mark.asyncio
    async def test_geocode_address_timeout(self, geocoder: Geocoder):
        """Test geocoding timeout handling."""
        mock_geolocator = AsyncMock()
        mock_geolocator.geocode = AsyncMock(side_effect=GeocoderTimedOut("Timeout"))
        mock_geolocator.__aenter__ = AsyncMock(return_value=mock_geolocator)
        mock_geolocator.__aexit__ = AsyncMock(return_value=None)

        with patch.object(geocoder, "_get_geocoder", return_value=mock_geolocator):
            with pytest.raises(GeocodingError) as exc_info:
                await geocoder.geocode_address("Some Address")

        assert "timed out" in str(exc_info.value).lower()

    @pytest.mark.asyncio
    async def test_geocode_address_unavailable(self, geocoder: Geocoder):
        """Test geocoding service unavailable handling."""
        mock_geolocator = AsyncMock()
        mock_geolocator.geocode = AsyncMock(side_effect=GeocoderUnavailable("Service down"))
        mock_geolocator.__aenter__ = AsyncMock(return_value=mock_geolocator)
        mock_geolocator.__aexit__ = AsyncMock(return_value=None)

        with patch.object(geocoder, "_get_geocoder", return_value=mock_geolocator):
            with pytest.raises(GeocodingError) as exc_info:
                await geocoder.geocode_address("Some Address")

        assert "unavailable" in str(exc_info.value).lower()

    @pytest.mark.asyncio
    async def test_batch_geocode(self, geocoder: Geocoder, mock_location):
        """Test batch geocoding multiple addresses."""
        mock_geolocator = AsyncMock()
        mock_geolocator.geocode = AsyncMock(return_value=mock_location)
        mock_geolocator.__aenter__ = AsyncMock(return_value=mock_geolocator)
        mock_geolocator.__aexit__ = AsyncMock(return_value=None)

        addresses = ["New York, NY", "Los Angeles, CA", "Chicago, IL"]

        with patch.object(geocoder, "_get_geocoder", return_value=mock_geolocator):
            results = await geocoder.batch_geocode(addresses)

        assert len(results) == 3
        for result in results:
            assert result is not None
            assert result.lat == 40.7128

    @pytest.mark.asyncio
    async def test_batch_geocode_with_failure(self, geocoder: Geocoder, mock_location):
        """Test batch geocoding handles individual failures gracefully."""
        mock_geolocator = AsyncMock()

        # First succeeds, second fails, third succeeds
        mock_geolocator.geocode = AsyncMock(
            side_effect=[mock_location, GeocoderTimedOut("Timeout"), mock_location]
        )
        mock_geolocator.__aenter__ = AsyncMock(return_value=mock_geolocator)
        mock_geolocator.__aexit__ = AsyncMock(return_value=None)

        addresses = ["Address 1", "Address 2", "Address 3"]

        with patch.object(geocoder, "_get_geocoder", return_value=mock_geolocator):
            results = await geocoder.batch_geocode(addresses)

        assert len(results) == 3
        assert results[0] is not None
        assert results[1] is None  # Failed
        assert results[2] is not None

    @pytest.mark.asyncio
    async def test_reverse_geocode_success(self, geocoder: Geocoder):
        """Test successful reverse geocoding."""
        mock_location = MagicMock()
        mock_location.address = "123 Main St, New York, NY, USA"
        mock_location.raw = {
            "address": {
                "road": "Main St",
                "city": "New York",
                "state": "New York",
                "country": "USA",
                "postcode": "10001",
            }
        }

        mock_geolocator = AsyncMock()
        mock_geolocator.reverse = AsyncMock(return_value=mock_location)
        mock_geolocator.__aenter__ = AsyncMock(return_value=mock_geolocator)
        mock_geolocator.__aexit__ = AsyncMock(return_value=None)

        with patch.object(geocoder, "_get_geocoder", return_value=mock_geolocator):
            result = await geocoder.reverse_geocode(40.7128, -74.0060)

        assert result is not None
        assert result.address == "123 Main St, New York, NY, USA"
        assert result.city == "New York"
        assert result.street == "Main St"

    @pytest.mark.asyncio
    async def test_reverse_geocode_not_found(self, geocoder: Geocoder):
        """Test reverse geocoding when location is not found."""
        mock_geolocator = AsyncMock()
        mock_geolocator.reverse = AsyncMock(return_value=None)
        mock_geolocator.__aenter__ = AsyncMock(return_value=mock_geolocator)
        mock_geolocator.__aexit__ = AsyncMock(return_value=None)

        with patch.object(geocoder, "_get_geocoder", return_value=mock_geolocator):
            result = await geocoder.reverse_geocode(0.0, 0.0)

        assert result is None

    def test_determine_accuracy_rooftop(self, geocoder: Geocoder):
        """Test accuracy determination for building-level results."""
        raw = {"osm_type": "node", "class": "building", "type": "house"}
        assert geocoder._determine_accuracy(raw) == "rooftop"

    def test_determine_accuracy_street(self, geocoder: Geocoder):
        """Test accuracy determination for street-level results."""
        raw = {"osm_type": "way", "class": "highway", "type": "street"}
        assert geocoder._determine_accuracy(raw) == "street"

    def test_determine_accuracy_city(self, geocoder: Geocoder):
        """Test accuracy determination for city-level results."""
        raw = {"osm_type": "node", "class": "place", "type": "city"}
        assert geocoder._determine_accuracy(raw) == "city"

    def test_determine_accuracy_region(self, geocoder: Geocoder):
        """Test accuracy determination for region-level results."""
        raw = {"osm_type": "relation", "class": "boundary", "type": "state"}
        assert geocoder._determine_accuracy(raw) == "region"

    def test_determine_accuracy_country(self, geocoder: Geocoder):
        """Test accuracy determination for country-level results."""
        raw = {"osm_type": "relation", "class": "boundary", "type": "country"}
        assert geocoder._determine_accuracy(raw) == "country"

    def test_calculate_confidence(self, geocoder: Geocoder):
        """Test confidence calculation from accuracy."""
        assert geocoder._calculate_confidence("rooftop") == 0.95
        assert geocoder._calculate_confidence("street") == 0.85
        assert geocoder._calculate_confidence("city") == 0.7
        assert geocoder._calculate_confidence("region") == 0.5
        assert geocoder._calculate_confidence("country") == 0.3

    async def test_clear_cache(self, geocoder: Geocoder):
        """Test cache clearing."""
        # Add some items to cache using async API
        await geocoder._cache.set("test", MagicMock())
        await geocoder._reverse_cache.set("test", MagicMock())

        await geocoder.clear_cache()

        assert len(geocoder._cache) == 0
        assert len(geocoder._reverse_cache) == 0

    def test_get_geocoder_singleton(self):
        """Test that get_geocoder returns the same instance."""
        g1 = get_geocoder()
        g2 = get_geocoder()
        assert g1 is g2
