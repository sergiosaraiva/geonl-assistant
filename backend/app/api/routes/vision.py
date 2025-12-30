"""
Vision API endpoints for multimodal input analysis.

Provides endpoints for:
- Image analysis with GPT-4 Vision
- PDF document processing and address extraction
- Map image to GeoJSON conversion
- Landmark detection and geolocation
- Vision analysis history
"""

import json
import logging
import re
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUser
from app.core.config import settings
from app.core.database import get_db
from app.models.vision import VisionAnalysis
from app.schemas.vision import (
    AddressComponents,
    AddressExtractionResult,
    AnalysisStatus,
    AnalysisType,
    DetectedFeature,
    DetectedLandmark,
    ExtractedAddressResponse,
    GeocodedLocation,
    GeocodingAccuracy,
    ImageAnalysisResult,
    LandmarkDetectionResult,
    LandmarkLocation,
    LocationReference,
    MapToGeoJSONResult,
    VisionAnalysisDetail,
    VisionAnalysisListResponse,
    VisionAnalysisSummary,
)
from app.services.vision import (
    GeocodingError,
    ImageAnalysisError,
    VisionError,
    get_address_extractor,
    get_document_processor,
    get_file_validator,
    get_geocoder,
    get_image_analyzer,
)

logger = logging.getLogger(__name__)

router = APIRouter()
limiter = Limiter(key_func=get_remote_address)

# Rate limits for vision endpoints (more restrictive due to API costs)
VISION_RATE_LIMITS = {
    "analyze": settings.vision_rate_limit_analyze,
    "extract_addresses": settings.vision_rate_limit_extract,
    "map_to_geojson": settings.vision_rate_limit_map,
    "detect_landmarks": settings.vision_rate_limit_landmark,
    "list_analyses": "60/minute",
    "get_analysis": "60/minute",
    "delete_analysis": "30/minute",
}

# Maximum JSON input size for form fields (from settings)
MAX_JSON_INPUT_SIZE = settings.vision_max_json_input_kb * 1024


def sanitize_filename(filename: str | None) -> str | None:
    """
    Sanitize filename to prevent path traversal attacks.

    Removes path separators, null bytes, and other dangerous characters.
    """
    if filename is None:
        return None

    # Get only the basename (remove any path components)
    filename = Path(filename).name

    # Remove null bytes and other control characters
    filename = re.sub(r"[\x00-\x1f\x7f]", "", filename)

    # Remove path separators that might have snuck through
    filename = filename.replace("/", "_").replace("\\", "_")

    # Remove .. sequences
    filename = filename.replace("..", "_")

    # Limit length
    if len(filename) > 255:
        # Preserve extension if possible
        parts = filename.rsplit(".", 1)
        if len(parts) == 2 and len(parts[1]) <= 10:
            ext = parts[1]
            filename = parts[0][:255 - len(ext) - 1] + "." + ext
        else:
            filename = filename[:255]

    return filename if filename else "unnamed"


# =============================================================================
# Image Analysis Endpoints
# =============================================================================


# Maximum prompt length to prevent excessive API costs and DoS
MAX_PROMPT_LENGTH = 2000


@router.post("/vision/analyze", response_model=ImageAnalysisResult)
@limiter.limit(VISION_RATE_LIMITS["analyze"])
async def analyze_image(
    request: Request,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
    file: UploadFile = File(...),
    prompt: str = Form(default="Describe this image in the context of geographic information."),
    analysis_type: str = Form(default="general"),
    extract_locations: bool = Form(default=True),
    max_tokens: int = Form(default=1000, ge=100, le=4000),
) -> ImageAnalysisResult:
    """
    Analyze an image using GPT-4 Vision.

    Supports:
    - Satellite/aerial imagery analysis
    - Photo landmark detection
    - Map image interpretation
    - General image analysis with spatial context
    """
    start_time = time.time()

    # Validate prompt length
    if len(prompt) > MAX_PROMPT_LENGTH:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Prompt too long (max {MAX_PROMPT_LENGTH} characters)",
        )

    # Validate file
    file_data = await file.read()
    validator = get_file_validator()

    validation_result = validator.validate_image(
        file_data=file_data,
        content_type=file.content_type or "application/octet-stream",
        filename=file.filename or "unknown",
    )

    if not validation_result.valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=validation_result.error,
        )

    # Validate analysis type
    try:
        analysis_type_enum = AnalysisType(analysis_type)
    except ValueError:
        analysis_type_enum = AnalysisType.GENERAL

    # Perform analysis
    try:
        analyzer = get_image_analyzer()
        result = await analyzer.analyze_image(
            image_data=file_data,
            prompt=prompt,
            analysis_type=analysis_type,
            max_tokens=max_tokens,
        )

        processing_time_ms = int((time.time() - start_time) * 1000)

        # Create analysis record
        safe_filename = sanitize_filename(file.filename)
        analysis = VisionAnalysis(
            id=uuid.uuid4(),
            user_id=current_user.id,
            analysis_type=analysis_type_enum.value,
            original_filename=safe_filename,
            content_type=file.content_type,
            file_size_bytes=len(file_data),
            analysis_result=result,
            status=AnalysisStatus.COMPLETED.value,
            processing_time_ms=processing_time_ms,
            model_used=analyzer.VISION_MODEL,
            completed_at=datetime.now(UTC),
        )
        db.add(analysis)
        await db.commit()
        await db.refresh(analysis)

        # Parse detected features and locations
        detected_features = [
            DetectedFeature(
                feature_type=f.get("feature_type", "unknown"),
                description=f.get("description", ""),
                confidence=float(f.get("confidence", 0.5)),
            )
            for f in result.get("features", [])
        ]

        location_references = [
            LocationReference(
                text=loc.get("text", ""),
                location_type=loc.get("type", "unknown"),
                geocoded_lat=loc.get("lat"),
                geocoded_lon=loc.get("lon"),
                confidence=float(loc.get("confidence", 0.5)),
            )
            for loc in result.get("locations", [])
        ]

        return ImageAnalysisResult(
            analysis_id=analysis.id,
            description=result.get("description", ""),
            detected_features=detected_features,
            location_references=location_references,
            confidence=float(result.get("confidence", 0.7)),
            model_used=analyzer.VISION_MODEL,
            processing_time_ms=processing_time_ms,
        )

    except ImageAnalysisError as e:
        logger.error(f"Image analysis failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        ) from e
    except Exception as e:
        logger.error(f"Unexpected error in image analysis: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Image analysis failed. Please try again.",
        ) from e


# =============================================================================
# Address Extraction Endpoints
# =============================================================================


@router.post("/vision/extract-addresses", response_model=AddressExtractionResult)
@limiter.limit(VISION_RATE_LIMITS["extract_addresses"])
async def extract_addresses(
    request: Request,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
    file: UploadFile = File(...),
    geocode_addresses: bool = Form(default=True),
    country_bias: str | None = Form(default=None),
    max_addresses: int = Form(default=100, ge=1, le=500),
) -> AddressExtractionResult:
    """
    Extract addresses from a PDF document and optionally geocode them.

    Returns extracted addresses with parsed components and optional
    geocoded coordinates.
    """
    start_time = time.time()

    # Validate country_bias format (ISO 3166-1 alpha-2)
    if country_bias is not None:
        country_bias = country_bias.strip().upper()
        if not re.match(r"^[A-Z]{2}$", country_bias):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="country_bias must be a 2-letter ISO country code (e.g., 'US', 'GB')",
            )

    # Validate file
    file_data = await file.read()
    validator = get_file_validator()

    validation_result = validator.validate_document(
        file_data=file_data,
        content_type=file.content_type or "application/octet-stream",
        filename=file.filename or "unknown",
    )

    if not validation_result.valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=validation_result.error,
        )

    try:
        # Process PDF to extract text
        doc_processor = get_document_processor()
        doc_result = await doc_processor.process_pdf(
            file_data=file_data,
            extract_images=False,
            extract_tables=True,
        )

        # Extract addresses from text
        address_extractor = get_address_extractor()
        extraction_result = await address_extractor.extract_addresses(
            text=doc_result.text_content,
            max_addresses=max_addresses,
        )

        # Geocode addresses if requested
        addresses_response: list[ExtractedAddressResponse] = []
        geocoder = get_geocoder() if geocode_addresses else None
        geojson_features: list[dict] = []

        for addr in extraction_result.addresses:
            geocoded = None

            if geocoder and addr.normalized:
                try:
                    geo_result = await geocoder.geocode_address(
                        addr.normalized,
                        country_bias=country_bias,
                    )
                    if geo_result:
                        geocoded = GeocodedLocation(
                            lat=geo_result.lat,
                            lon=geo_result.lon,
                            accuracy=GeocodingAccuracy(geo_result.accuracy),
                            source=geo_result.source,
                        )
                        # Add to GeoJSON
                        geojson_features.append({
                            "type": "Feature",
                            "geometry": {
                                "type": "Point",
                                "coordinates": [geo_result.lon, geo_result.lat],
                            },
                            "properties": {
                                "raw_text": addr.raw_text,
                                "normalized": addr.normalized,
                                "confidence": addr.confidence,
                                "accuracy": geo_result.accuracy,
                            },
                        })
                except GeocodingError as e:
                    logger.warning(f"Geocoding failed for {addr.raw_text}: {e}")

            components = None
            if addr.components:
                components = AddressComponents(
                    street=addr.components.street,
                    city=addr.components.city,
                    state=addr.components.state,
                    postal_code=addr.components.postal_code,
                    country=addr.components.country,
                )

            addresses_response.append(ExtractedAddressResponse(
                raw_text=addr.raw_text,
                normalized=addr.normalized,
                components=components,
                confidence=addr.confidence,
                geocoded=geocoded,
            ))

        processing_time_ms = int((time.time() - start_time) * 1000)

        # Create GeoJSON FeatureCollection if we have geocoded addresses
        geojson = None
        if geojson_features:
            geojson = {
                "type": "FeatureCollection",
                "features": geojson_features,
            }

        # Save analysis record
        safe_filename = sanitize_filename(file.filename)
        analysis = VisionAnalysis(
            id=uuid.uuid4(),
            user_id=current_user.id,
            analysis_type=AnalysisType.DOCUMENT.value,
            original_filename=safe_filename,
            content_type=file.content_type,
            file_size_bytes=len(file_data),
            analysis_result={"pages": doc_result.total_pages},
            extracted_features=geojson,
            extracted_addresses=[a.model_dump() for a in addresses_response],
            status=AnalysisStatus.COMPLETED.value,
            processing_time_ms=processing_time_ms,
            completed_at=datetime.now(UTC),
        )
        db.add(analysis)
        await db.commit()

        return AddressExtractionResult(
            analysis_id=analysis.id,
            document_pages=doc_result.total_pages,
            total_addresses_found=len(addresses_response),
            addresses=addresses_response,
            geojson=geojson,
            processing_time_ms=processing_time_ms,
        )

    except VisionError as e:
        logger.error(f"Address extraction failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        ) from e
    except Exception as e:
        logger.error(f"Unexpected error in address extraction: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Address extraction failed. Please try again.",
        ) from e


# =============================================================================
# Map Interpretation Endpoints
# =============================================================================


@router.post("/vision/map-to-geojson", response_model=MapToGeoJSONResult)
@limiter.limit(VISION_RATE_LIMITS["map_to_geojson"])
async def convert_map_to_geojson(
    request: Request,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
    file: UploadFile = File(...),
    reference_points: str = Form(default="[]"),  # JSON array
    feature_types: str = Form(default='["point", "line", "polygon"]'),  # JSON array
) -> MapToGeoJSONResult:
    """
    Interpret a map image and extract features as GeoJSON.

    Optionally use reference points for georeferencing.
    """
    start_time = time.time()

    # Validate file
    file_data = await file.read()
    validator = get_file_validator()

    validation_result = validator.validate_image(
        file_data=file_data,
        content_type=file.content_type or "application/octet-stream",
        filename=file.filename or "unknown",
    )

    if not validation_result.valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=validation_result.error,
        )

    # Validate JSON input size to prevent DoS
    if len(reference_points) > MAX_JSON_INPUT_SIZE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"reference_points JSON too large (max {MAX_JSON_INPUT_SIZE // 1024}KB)",
        )
    if len(feature_types) > MAX_JSON_INPUT_SIZE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"feature_types JSON too large (max {MAX_JSON_INPUT_SIZE // 1024}KB)",
        )

    # Parse reference points
    try:
        ref_points = json.loads(reference_points)
        if not isinstance(ref_points, list):
            ref_points = []
        # Limit number of reference points
        if len(ref_points) > 100:
            ref_points = ref_points[:100]
    except json.JSONDecodeError:
        ref_points = []

    try:
        # Analyze map image
        analyzer = get_image_analyzer()
        result = await analyzer.interpret_map_image(
            image_data=file_data,
            reference_points=ref_points if ref_points else None,
        )

        processing_time_ms = int((time.time() - start_time) * 1000)

        # Build GeoJSON response
        geojson = result.get("geojson", {
            "type": "FeatureCollection",
            "features": [],
        })

        if not isinstance(geojson, dict):
            geojson = {"type": "FeatureCollection", "features": []}

        # Limit features to prevent memory issues
        MAX_GEOJSON_FEATURES = 1000
        features = geojson.get("features", [])
        if len(features) > MAX_GEOJSON_FEATURES:
            features = features[:MAX_GEOJSON_FEATURES]
            geojson["features"] = features
            if "warnings" not in result:
                result["warnings"] = []
            result["warnings"].append(
                f"Feature count limited to {MAX_GEOJSON_FEATURES} (original: {len(features)})"
            )

        feature_count = len(features)
        georeferenced = len(ref_points) >= 2
        warnings = result.get("warnings", [])

        # Save analysis record
        safe_filename = sanitize_filename(file.filename)
        analysis = VisionAnalysis(
            id=uuid.uuid4(),
            user_id=current_user.id,
            analysis_type=AnalysisType.MAP.value,
            original_filename=safe_filename,
            content_type=file.content_type,
            file_size_bytes=len(file_data),
            analysis_result=result,
            extracted_features=geojson,
            status=AnalysisStatus.COMPLETED.value,
            processing_time_ms=processing_time_ms,
            model_used=analyzer.VISION_MODEL,
            completed_at=datetime.now(UTC),
        )
        db.add(analysis)
        await db.commit()

        return MapToGeoJSONResult(
            analysis_id=analysis.id,
            geojson=geojson,
            feature_count=feature_count,
            georeferenced=georeferenced,
            crs="EPSG:4326" if georeferenced else "local",
            warnings=warnings,
            processing_time_ms=processing_time_ms,
        )

    except ImageAnalysisError as e:
        logger.error(f"Map interpretation failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        ) from e
    except Exception as e:
        logger.error(f"Unexpected error in map interpretation: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Map interpretation failed. Please try again.",
        ) from e


# =============================================================================
# Landmark Detection Endpoints
# =============================================================================


@router.post("/vision/detect-landmarks", response_model=LandmarkDetectionResult)
@limiter.limit(VISION_RATE_LIMITS["detect_landmarks"])
async def detect_landmarks(
    request: Request,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
    file: UploadFile = File(...),
    search_radius_km: float = Form(default=100, ge=1, le=1000),
) -> LandmarkDetectionResult:
    """
    Detect landmarks in a photo and attempt to geolocate.
    """
    start_time = time.time()

    # Validate file
    file_data = await file.read()
    validator = get_file_validator()

    validation_result = validator.validate_image(
        file_data=file_data,
        content_type=file.content_type or "application/octet-stream",
        filename=file.filename or "unknown",
    )

    if not validation_result.valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=validation_result.error,
        )

    try:
        # Detect landmarks
        analyzer = get_image_analyzer()
        result = await analyzer.detect_landmarks(image_data=file_data)

        processing_time_ms = int((time.time() - start_time) * 1000)

        # Parse landmarks from result
        landmarks: list[DetectedLandmark] = []
        raw_landmarks = result.get("landmarks", [])

        for lm in raw_landmarks:
            possible_locations: list[LandmarkLocation] = []

            for loc in lm.get("possible_locations", []):
                possible_locations.append(LandmarkLocation(
                    name=loc.get("name", "Unknown"),
                    lat=float(loc.get("lat", 0)),
                    lon=float(loc.get("lon", 0)),
                    country=loc.get("country", "Unknown"),
                    match_score=float(loc.get("match_score", 0.5)),
                ))

            landmarks.append(DetectedLandmark(
                name=lm.get("name", "Unknown"),
                description=lm.get("description", ""),
                confidence=float(lm.get("confidence", 0.5)),
                possible_locations=possible_locations,
            ))

        # Determine most likely location
        most_likely = None
        if landmarks and landmarks[0].possible_locations:
            best_loc = landmarks[0].possible_locations[0]
            most_likely = GeocodedLocation(
                lat=best_loc.lat,
                lon=best_loc.lon,
                accuracy=GeocodingAccuracy.CITY,
                source="landmark_detection",
            )

        # Save analysis record
        safe_filename = sanitize_filename(file.filename)
        analysis = VisionAnalysis(
            id=uuid.uuid4(),
            user_id=current_user.id,
            analysis_type=AnalysisType.LANDMARK.value,
            original_filename=safe_filename,
            content_type=file.content_type,
            file_size_bytes=len(file_data),
            analysis_result=result,
            status=AnalysisStatus.COMPLETED.value,
            processing_time_ms=processing_time_ms,
            model_used=analyzer.VISION_MODEL,
            completed_at=datetime.now(UTC),
        )
        db.add(analysis)
        await db.commit()

        # Overall confidence
        overall_confidence = 0.5
        if landmarks:
            overall_confidence = sum(lm.confidence for lm in landmarks) / len(landmarks)

        return LandmarkDetectionResult(
            analysis_id=analysis.id,
            landmarks=landmarks,
            most_likely_location=most_likely,
            confidence=overall_confidence,
            processing_time_ms=processing_time_ms,
        )

    except ImageAnalysisError as e:
        logger.error(f"Landmark detection failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        ) from e
    except Exception as e:
        logger.error(f"Unexpected error in landmark detection: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Landmark detection failed. Please try again.",
        ) from e


# =============================================================================
# History/Management Endpoints
# =============================================================================


@router.get("/vision/analyses", response_model=VisionAnalysisListResponse)
@limiter.limit(VISION_RATE_LIMITS["list_analyses"])
async def list_vision_analyses(
    request: Request,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
    page: int = 1,
    page_size: int = 20,
    analysis_type: str | None = None,
) -> VisionAnalysisListResponse:
    """
    List user's vision analysis history.
    """
    if page < 1:
        page = 1
    if page_size < 1 or page_size > 100:
        page_size = 20

    offset = (page - 1) * page_size

    # Build query
    query = select(VisionAnalysis).where(VisionAnalysis.user_id == current_user.id)

    if analysis_type:
        query = query.where(VisionAnalysis.analysis_type == analysis_type)

    # Get total count
    count_query = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_query)).scalar() or 0

    # Get paginated results
    query = query.order_by(VisionAnalysis.created_at.desc())
    query = query.offset(offset).limit(page_size)
    result = await db.execute(query)
    analyses = result.scalars().all()

    summaries = [
        VisionAnalysisSummary(
            id=a.id,
            analysis_type=AnalysisType(a.analysis_type),
            original_filename=a.original_filename,
            status=AnalysisStatus(a.status),
            result_summary=_get_result_summary(a),
            feature_count=_count_features(a),
            address_count=len(a.extracted_addresses or []),
            created_at=a.created_at,
            completed_at=a.completed_at,
        )
        for a in analyses
    ]

    return VisionAnalysisListResponse(
        analyses=summaries,
        total=total,
        page=page,
        page_size=page_size,
        has_more=(offset + len(analyses)) < total,
    )


@router.get("/vision/analyses/{analysis_id}", response_model=VisionAnalysisDetail)
@limiter.limit(VISION_RATE_LIMITS["get_analysis"])
async def get_vision_analysis(
    request: Request,
    analysis_id: uuid.UUID,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> VisionAnalysisDetail:
    """
    Get details of a specific vision analysis.
    """
    result = await db.execute(
        select(VisionAnalysis).where(
            VisionAnalysis.id == analysis_id,
            VisionAnalysis.user_id == current_user.id,
        )
    )
    analysis = result.scalar_one_or_none()

    if not analysis:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Analysis not found",
        )

    return VisionAnalysisDetail(
        id=analysis.id,
        analysis_type=AnalysisType(analysis.analysis_type),
        original_filename=analysis.original_filename,
        content_type=analysis.content_type,
        file_size_bytes=analysis.file_size_bytes,
        status=AnalysisStatus(analysis.status),
        analysis_result=analysis.analysis_result,
        extracted_features=analysis.extracted_features,
        extracted_addresses=analysis.extracted_addresses,
        processing_time_ms=analysis.processing_time_ms,
        model_used=analysis.model_used,
        tokens_used=analysis.tokens_used,
        error_message=analysis.error_message,
        created_at=analysis.created_at,
        completed_at=analysis.completed_at,
    )


@router.delete("/vision/analyses/{analysis_id}", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit(VISION_RATE_LIMITS["delete_analysis"])
async def delete_vision_analysis(
    request: Request,
    analysis_id: uuid.UUID,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> None:
    """
    Delete a vision analysis.
    """
    result = await db.execute(
        select(VisionAnalysis).where(
            VisionAnalysis.id == analysis_id,
            VisionAnalysis.user_id == current_user.id,
        )
    )
    analysis = result.scalar_one_or_none()

    if not analysis:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Analysis not found",
        )

    await db.delete(analysis)
    await db.commit()


# =============================================================================
# Helper Functions
# =============================================================================


def _get_result_summary(analysis: VisionAnalysis) -> str | None:
    """Get a brief summary of the analysis result."""
    if analysis.analysis_result:
        desc = analysis.analysis_result.get("description", "")
        if desc:
            return desc[:200] + "..." if len(desc) > 200 else desc
    return None


def _count_features(analysis: VisionAnalysis) -> int | None:
    """Count features in extracted features GeoJSON."""
    if analysis.extracted_features:
        features = analysis.extracted_features.get("features", [])
        return len(features)
    return None
