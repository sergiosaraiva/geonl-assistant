"""
Geocoder - Address to coordinates conversion using Nominatim.

Handles:
- Forward geocoding (address to coordinates)
- Reverse geocoding (coordinates to address)
- Batch geocoding with rate limiting
"""

import asyncio
import logging
from collections import OrderedDict
from dataclasses import dataclass
from functools import lru_cache
from typing import Any, Generic, TypeVar

from geopy.adapters import AioHTTPAdapter
from geopy.exc import GeocoderServiceError, GeocoderTimedOut, GeocoderUnavailable
from geopy.geocoders import Nominatim

from app.core.config import settings
from app.services.vision.exceptions import GeocodingError

logger = logging.getLogger(__name__)

# Rate limiting for Nominatim (1 request per second)
NOMINATIM_RATE_LIMIT = 1.0

# Maximum cache sizes from settings to prevent memory exhaustion
MAX_GEOCODE_CACHE_SIZE = settings.vision_geocode_cache_size
MAX_REVERSE_CACHE_SIZE = settings.vision_reverse_geocode_cache_size

T = TypeVar("T")


class BoundedLRUCache(Generic[T]):
    """
    Thread-safe bounded LRU cache implementation.

    Evicts least recently used entries when max_size is exceeded.
    """

    def __init__(self, max_size: int = 1000):
        self._cache: OrderedDict[str, T] = OrderedDict()
        self._max_size = max_size
        self._lock = asyncio.Lock()

    async def get(self, key: str) -> T | None:
        """Get item and move to end (most recently used)."""
        async with self._lock:
            if key in self._cache:
                self._cache.move_to_end(key)
                return self._cache[key]
            return None

    async def set(self, key: str, value: T) -> None:
        """Set item and evict oldest if necessary."""
        async with self._lock:
            if key in self._cache:
                self._cache.move_to_end(key)
            self._cache[key] = value
            # Evict oldest entries if over limit
            while len(self._cache) > self._max_size:
                self._cache.popitem(last=False)

    async def clear(self) -> None:
        """Clear all cached entries."""
        async with self._lock:
            self._cache.clear()

    def __len__(self) -> int:
        return len(self._cache)


@dataclass
class GeocodingResult:
    """Result of forward geocoding."""

    lat: float
    lon: float
    display_name: str
    accuracy: str  # rooftop, street, city, region, country
    source: str
    confidence: float
    raw_response: dict[str, Any] | None = None


@dataclass
class ReverseGeocodingResult:
    """Result of reverse geocoding."""

    address: str
    street: str | None = None
    city: str | None = None
    state: str | None = None
    country: str | None = None
    postal_code: str | None = None
    raw_response: dict[str, Any] | None = None


class Geocoder:
    """
    Service for address geocoding using OpenStreetMap Nominatim.

    Features:
    - Forward geocoding (address to lat/lon)
    - Reverse geocoding (lat/lon to address)
    - Batch geocoding with rate limiting
    - Bounded LRU caching to prevent memory exhaustion
    """

    def __init__(self):
        self._cache: BoundedLRUCache[GeocodingResult] = BoundedLRUCache(MAX_GEOCODE_CACHE_SIZE)
        self._reverse_cache: BoundedLRUCache[ReverseGeocodingResult] = BoundedLRUCache(
            MAX_REVERSE_CACHE_SIZE
        )
        self._last_request_time = 0.0
        self._rate_lock = asyncio.Lock()

    async def _get_geocoder(self) -> Nominatim:
        """Get an async Nominatim geocoder instance."""
        return Nominatim(
            user_agent="geonl-assistant",
            adapter_factory=AioHTTPAdapter,
        )

    async def _rate_limit(self) -> None:
        """Ensure we respect Nominatim's rate limit."""
        async with self._rate_lock:
            import time

            current_time = time.time()
            elapsed = current_time - self._last_request_time

            if elapsed < NOMINATIM_RATE_LIMIT:
                await asyncio.sleep(NOMINATIM_RATE_LIMIT - elapsed)

            self._last_request_time = time.time()

    async def geocode_address(
        self,
        address: str,
        country_bias: str | None = None,
    ) -> GeocodingResult | None:
        """
        Geocode an address to coordinates.

        Args:
            address: Address string to geocode
            country_bias: ISO country code for biasing results

        Returns:
            GeocodingResult with coordinates, or None if not found

        Raises:
            GeocodingError: If geocoding service fails
        """
        # Normalize address for caching
        cache_key = f"{address.lower().strip()}:{country_bias or ''}"

        # Check cache
        cached = await self._cache.get(cache_key)
        if cached is not None:
            logger.debug(f"Cache hit for address: {address}")
            return cached

        # Rate limit
        await self._rate_limit()

        try:
            async with await self._get_geocoder() as geolocator:
                # Build query
                query = address
                country_codes = country_bias if country_bias else None

                location = await geolocator.geocode(
                    query,
                    country_codes=country_codes,
                    addressdetails=True,
                    exactly_one=True,
                    timeout=10,
                )

                if not location:
                    logger.debug(f"No geocoding result for: {address}")
                    return None

                # Determine accuracy based on result type
                accuracy = self._determine_accuracy(location.raw)

                result = GeocodingResult(
                    lat=location.latitude,
                    lon=location.longitude,
                    display_name=location.address,
                    accuracy=accuracy,
                    source="nominatim",
                    confidence=self._calculate_confidence(accuracy),
                    raw_response=location.raw,
                )

                # Cache result
                await self._cache.set(cache_key, result)

                return result

        except GeocoderTimedOut as e:
            logger.warning(f"Geocoding timed out for: {address}")
            raise GeocodingError(f"Geocoding timed out for address: {address}") from e
        except GeocoderUnavailable as e:
            logger.error(f"Geocoder unavailable: {e}")
            raise GeocodingError(f"Geocoding service unavailable: {e}") from e
        except GeocoderServiceError as e:
            logger.error(f"Geocoder service error: {e}")
            raise GeocodingError(f"Geocoding service error: {e}") from e
        except Exception as e:
            logger.error(f"Unexpected geocoding error: {e}")
            raise GeocodingError(f"Geocoding failed: {e}") from e

    async def batch_geocode(
        self,
        addresses: list[str],
        country_bias: str | None = None,
        max_concurrent: int = 1,  # Nominatim requires 1 req/sec
    ) -> list[GeocodingResult | None]:
        """
        Geocode multiple addresses.

        Args:
            addresses: List of addresses to geocode
            country_bias: ISO country code for biasing results
            max_concurrent: Maximum concurrent requests (default 1 for Nominatim)

        Returns:
            List of GeocodingResult (None for failed lookups)
        """
        results: list[GeocodingResult | None] = []

        for address in addresses:
            try:
                result = await self.geocode_address(address, country_bias)
                results.append(result)
            except GeocodingError as e:
                logger.warning(f"Batch geocoding failed for '{address}': {e}")
                results.append(None)

        return results

    async def reverse_geocode(
        self,
        lat: float,
        lon: float,
    ) -> ReverseGeocodingResult | None:
        """
        Reverse geocode coordinates to an address.

        Args:
            lat: Latitude
            lon: Longitude

        Returns:
            ReverseGeocodingResult with address, or None if not found
        """
        # Check cache
        cache_key = f"{lat:.6f},{lon:.6f}"
        cached = await self._reverse_cache.get(cache_key)
        if cached is not None:
            return cached

        # Rate limit
        await self._rate_limit()

        try:
            async with await self._get_geocoder() as geolocator:
                location = await geolocator.reverse(
                    (lat, lon),
                    addressdetails=True,
                    exactly_one=True,
                    timeout=10,
                )

                if not location:
                    return None

                # Parse address components from raw response
                raw_addr = location.raw.get("address", {})

                result = ReverseGeocodingResult(
                    address=location.address,
                    street=raw_addr.get("road") or raw_addr.get("street"),
                    city=(
                        raw_addr.get("city")
                        or raw_addr.get("town")
                        or raw_addr.get("village")
                    ),
                    state=raw_addr.get("state"),
                    country=raw_addr.get("country"),
                    postal_code=raw_addr.get("postcode"),
                    raw_response=location.raw,
                )

                # Cache result
                await self._reverse_cache.set(cache_key, result)

                return result

        except Exception as e:
            logger.error(f"Reverse geocoding failed: {e}")
            raise GeocodingError(f"Reverse geocoding failed: {e}") from e

    def _determine_accuracy(self, raw_response: dict) -> str:
        """Determine geocoding accuracy from Nominatim response."""
        place_class = raw_response.get("class", "")
        place_type = raw_response.get("type", "")

        # High accuracy - building/address level
        if place_type in ("house", "building", "residential"):
            return "rooftop"

        # Street level
        if place_type in ("street", "road", "path") or place_class == "highway":
            return "street"

        # City level
        if place_type in ("city", "town", "village", "suburb", "neighbourhood"):
            return "city"

        # Region level
        if place_type in ("state", "county", "province", "region"):
            return "region"

        # Country level
        if place_type == "country":
            return "country"

        # Default to city for most place results
        if place_class == "place":
            return "city"

        return "region"

    def _calculate_confidence(self, accuracy: str) -> float:
        """Calculate confidence score based on accuracy level."""
        confidence_map = {
            "rooftop": 0.95,
            "street": 0.85,
            "city": 0.7,
            "region": 0.5,
            "country": 0.3,
        }
        return confidence_map.get(accuracy, 0.5)

    async def clear_cache(self) -> None:
        """Clear the geocoding cache."""
        await self._cache.clear()
        await self._reverse_cache.clear()


@lru_cache(maxsize=1)
def get_geocoder() -> Geocoder:
    """Get or create the Geocoder singleton."""
    return Geocoder()
