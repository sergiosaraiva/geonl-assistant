"""
Health check endpoint for monitoring and load balancers.
"""
import logging

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/health")
async def health_check(db: AsyncSession = Depends(get_db)):
    """
    Health check endpoint.
    Returns status of application and database connection.
    """
    # Check database connection
    db_status = "healthy"
    postgis_version = None

    try:
        result = await db.execute(text("SELECT PostGIS_Version()"))
        row = result.fetchone()
        if row:
            postgis_version = row[0]
    except Exception as e:
        # Log detailed error internally, return generic status externally
        logger.error(f"Health check database error: {type(e).__name__}")
        db_status = "unhealthy"

    return {
        "status": "ok" if db_status == "healthy" else "degraded",
        "database": db_status,
        "postgis_version": postgis_version,
    }
