"""
Authentication API endpoints.
"""
import logging

from fastapi import APIRouter, Depends, HTTPException, Request, status
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUser
from app.core.database import get_db
from app.core.tracing import get_correlation_id
from app.models.audit import AuditAction, AuditResourceType
from app.schemas.user import Token, UserCreate, UserLogin, UserResponse
from app.services.audit import get_audit_service
from app.services.auth import get_auth_service

logger = logging.getLogger(__name__)

router = APIRouter()

# Rate limiter for auth endpoints
limiter = Limiter(key_func=get_remote_address)


async def _log_audit(
    db: AsyncSession,
    request: Request,
    action: AuditAction,
    user_id=None,
    success: bool = True,
    error_message: str | None = None,
    details: dict | None = None,
) -> None:
    """Helper to log audit events."""
    audit_service = get_audit_service()
    await audit_service.log(
        db,
        action=action,
        resource_type=AuditResourceType.USER,
        user_id=user_id,
        resource_id=user_id,
        details=details or {},
        ip_address=get_remote_address(request),
        user_agent=request.headers.get("user-agent"),
        request_id=get_correlation_id(),
        success=success,
        error_message=error_message,
        data_subject_id=user_id,
    )


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit("3/minute")
async def register(
    request: Request,
    user_data: UserCreate,
    db: AsyncSession = Depends(get_db),
) -> UserResponse:
    """
    Register a new user.

    - **email**: Valid email address (must be unique)
    - **username**: Username (3-50 characters, must be unique)
    - **password**: Password (8-100 characters)
    """
    auth_service = get_auth_service()

    try:
        user = await auth_service.register(db, user_data)

        # Log successful registration
        await _log_audit(
            db,
            request,
            AuditAction.REGISTER,
            user_id=user.id,
            details={"email": user.email, "username": user.username},
        )

        await db.commit()
        return UserResponse(
            id=user.id,
            email=user.email,
            username=user.username,
            is_active=user.is_active,
            created_at=user.created_at,
        )
    except ValueError as e:
        # Log failed registration (no user_id since registration failed)
        await _log_audit(
            db,
            request,
            AuditAction.REGISTER,
            success=False,
            error_message=str(e),
            details={"email": user_data.email, "username": user_data.username},
        )
        await db.commit()

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        ) from e


@router.post("/login", response_model=Token)
@limiter.limit("5/minute")
async def login(
    request: Request,
    credentials: UserLogin,
    db: AsyncSession = Depends(get_db),
) -> Token:
    """
    Authenticate and get access token.

    - **email**: User email
    - **password**: User password

    Returns JWT access token on success.
    """
    auth_service = get_auth_service()

    user = await auth_service.authenticate(db, credentials.email, credentials.password)

    if not user:
        # Log failed login
        await _log_audit(
            db,
            request,
            AuditAction.LOGIN_FAILED,
            success=False,
            error_message="Invalid email or password",
            details={"email": credentials.email},
        )
        await db.commit()

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Log successful login
    await _log_audit(
        db,
        request,
        AuditAction.LOGIN,
        user_id=user.id,
        details={"email": user.email},
    )
    await db.commit()

    return auth_service.create_tokens(user.id)


@router.get("/me", response_model=UserResponse)
async def get_current_user_info(
    current_user: CurrentUser,
) -> UserResponse:
    """
    Get current authenticated user info.

    Requires valid JWT token in Authorization header.
    """
    return UserResponse(
        id=current_user.id,
        email=current_user.email,
        username=current_user.username,
        is_active=current_user.is_active,
        created_at=current_user.created_at,
    )
