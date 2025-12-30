"""
Workspace API endpoints - Team collaboration and member management.

Provides endpoints for:
- Creating and managing workspaces
- Inviting and managing members
- Role-based access control
- Comments on workspace content
"""
import logging
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUser, CurrentUserOrAPIKey, require_scope
from app.core.database import get_db
from app.models.collaboration import WorkspaceRole
from app.models.user import User
from app.schemas.collaboration import (
    CollaborationErrorCode,
    CommentInfo,
    CommentListResponse,
    CommentResponse,
    ContentType,
    CreateCommentRequest,
    DeleteCommentResponse,
    InviteMemberRequest,
    InviteMemberResponse,
    MemberInfo,
    MemberListResponse,
    RemoveMemberResponse,
    UpdateCommentRequest,
    UpdateMemberRoleRequest,
    WorkspaceCreate,
    WorkspaceDetail,
    WorkspaceListResponse,
    WorkspaceResponse,
    WorkspaceSummary,
    WorkspaceUpdate,
)
from app.services.collaboration import (
    CannotRemoveOwnerError,
    CommentNotFoundError,
    MemberAlreadyExistsError,
    MemberNotFoundError,
    WorkspaceAccessDeniedError,
    WorkspaceNotFoundError,
    get_comment_service,
    get_workspace_service,
)
from app.services.collaboration.comment_service import CommentAccessDeniedError
from app.services.collaboration.workspace_service import UserNotFoundError

logger = logging.getLogger(__name__)

# Rate limiter for workspace endpoints
limiter = Limiter(key_func=get_remote_address)

router = APIRouter()


# =============================================================================
# Workspace CRUD Endpoints
# =============================================================================


@router.post("/workspaces", response_model=WorkspaceResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit("20/minute")
async def create_workspace(
    request: Request,
    workspace_data: WorkspaceCreate,
    current_user: CurrentUserOrAPIKey,
    _has_scope: None = Depends(require_scope("workspaces:write")),
    db: AsyncSession = Depends(get_db),
) -> WorkspaceResponse:
    """
    Create a new workspace.

    The creating user becomes the workspace owner.
    """
    workspace_service = get_workspace_service()

    settings = workspace_data.settings.model_dump() if workspace_data.settings else {}

    workspace = await workspace_service.create_workspace(
        db=db,
        owner_id=current_user.id,
        name=workspace_data.name,
        description=workspace_data.description,
        settings=settings,
    )
    await db.commit()

    member_count = await workspace_service.get_member_count(db, workspace.id)

    return WorkspaceResponse(
        success=True,
        workspace=WorkspaceDetail(
            id=workspace.id,
            name=workspace.name,
            description=workspace.description,
            owner_id=workspace.owner_id,
            settings=workspace.settings,
            created_at=workspace.created_at,
            updated_at=workspace.updated_at,
            member_count=member_count,
            current_user_role=WorkspaceRole.OWNER,
        ),
    )


@router.get("/workspaces", response_model=WorkspaceListResponse)
@limiter.limit("60/minute")
async def list_workspaces(
    request: Request,
    current_user: CurrentUserOrAPIKey,
    _has_scope: None = Depends(require_scope("workspaces:read")),
    db: AsyncSession = Depends(get_db),
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> WorkspaceListResponse:
    """
    List all workspaces the current user is a member of.
    """
    workspace_service = get_workspace_service()

    workspaces, total = await workspace_service.list_user_workspaces(
        db=db,
        user_id=current_user.id,
        limit=limit,
        offset=offset,
    )

    summaries = []
    for ws in workspaces:
        member_count = await workspace_service.get_member_count(db, ws.id)
        summaries.append(
            WorkspaceSummary(
                id=ws.id,
                name=ws.name,
                description=ws.description,
                owner_id=ws.owner_id,
                member_count=member_count,
                created_at=ws.created_at,
                updated_at=ws.updated_at,
            )
        )

    return WorkspaceListResponse(workspaces=summaries, total=total)


@router.get("/workspaces/{workspace_id}", response_model=WorkspaceResponse)
@limiter.limit("60/minute")
async def get_workspace(
    request: Request,
    workspace_id: UUID,
    current_user: CurrentUserOrAPIKey,
    _has_scope: None = Depends(require_scope("workspaces:read")),
    db: AsyncSession = Depends(get_db),
) -> WorkspaceResponse:
    """
    Get workspace details.

    User must be a member of the workspace.
    """
    workspace_service = get_workspace_service()

    try:
        workspace = await workspace_service.get_workspace(db, workspace_id, current_user.id)
        member_count = await workspace_service.get_member_count(db, workspace.id)
        user_role = await workspace_service.get_user_role(db, workspace_id, current_user.id)

        return WorkspaceResponse(
            success=True,
            workspace=WorkspaceDetail(
                id=workspace.id,
                name=workspace.name,
                description=workspace.description,
                owner_id=workspace.owner_id,
                settings=workspace.settings,
                created_at=workspace.created_at,
                updated_at=workspace.updated_at,
                member_count=member_count,
                current_user_role=user_role,
            ),
        )

    except WorkspaceNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workspace not found",
        ) from None
    except WorkspaceAccessDeniedError:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied to this workspace",
        ) from None


@router.put("/workspaces/{workspace_id}", response_model=WorkspaceResponse)
@limiter.limit("30/minute")
async def update_workspace(
    request: Request,
    workspace_id: UUID,
    workspace_data: WorkspaceUpdate,
    current_user: CurrentUserOrAPIKey,
    _has_scope: None = Depends(require_scope("workspaces:write")),
    db: AsyncSession = Depends(get_db),
) -> WorkspaceResponse:
    """
    Update workspace settings.

    Requires 'can_change_settings' permission (Admin or Owner).
    """
    workspace_service = get_workspace_service()

    try:
        settings = workspace_data.settings.model_dump() if workspace_data.settings else None

        workspace = await workspace_service.update_workspace(
            db=db,
            workspace_id=workspace_id,
            user_id=current_user.id,
            name=workspace_data.name,
            description=workspace_data.description,
            settings=settings,
        )
        await db.commit()

        member_count = await workspace_service.get_member_count(db, workspace.id)
        user_role = await workspace_service.get_user_role(db, workspace_id, current_user.id)

        return WorkspaceResponse(
            success=True,
            workspace=WorkspaceDetail(
                id=workspace.id,
                name=workspace.name,
                description=workspace.description,
                owner_id=workspace.owner_id,
                settings=workspace.settings,
                created_at=workspace.created_at,
                updated_at=workspace.updated_at,
                member_count=member_count,
                current_user_role=user_role,
            ),
        )

    except WorkspaceNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workspace not found",
        ) from None
    except WorkspaceAccessDeniedError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e),
        ) from None


@router.delete("/workspaces/{workspace_id}", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit("10/minute")
async def delete_workspace(
    request: Request,
    workspace_id: UUID,
    current_user: CurrentUserOrAPIKey,
    _has_scope: None = Depends(require_scope("workspaces:write")),
    db: AsyncSession = Depends(get_db),
) -> None:
    """
    Delete a workspace.

    Only the workspace owner can delete it.
    This will delete all members, shares, comments, and published maps.
    """
    workspace_service = get_workspace_service()

    try:
        await workspace_service.delete_workspace(db, workspace_id, current_user.id)
        await db.commit()

    except WorkspaceNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workspace not found",
        ) from None
    except WorkspaceAccessDeniedError:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the workspace owner can delete it",
        ) from None


# =============================================================================
# Member Management Endpoints
# =============================================================================


@router.get("/workspaces/{workspace_id}/members", response_model=MemberListResponse)
@limiter.limit("60/minute")
async def list_members(
    request: Request,
    workspace_id: UUID,
    current_user: CurrentUserOrAPIKey,
    _has_scope: None = Depends(require_scope("workspaces:read")),
    db: AsyncSession = Depends(get_db),
) -> MemberListResponse:
    """
    List all members of a workspace.

    User must be a member of the workspace.
    """
    workspace_service = get_workspace_service()

    try:
        members_with_users = await workspace_service.list_members(
            db, workspace_id, current_user.id
        )

        members = []
        for member, user in members_with_users:
            # Get inviter username
            inviter_username = None
            if member.invited_by:
                inviter = await db.get(User, member.invited_by)
                inviter_username = inviter.username if inviter else None

            members.append(
                MemberInfo(
                    id=member.id,
                    user_id=member.user_id,
                    username=user.username,
                    email=user.email,
                    role=WorkspaceRole(member.role),
                    invited_at=member.invited_at,
                    accepted_at=member.accepted_at,
                    invited_by_username=inviter_username,
                )
            )

        return MemberListResponse(members=members, total=len(members))

    except WorkspaceNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workspace not found",
        ) from None
    except WorkspaceAccessDeniedError:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied to this workspace",
        ) from None


@router.post("/workspaces/{workspace_id}/members", response_model=InviteMemberResponse)
@limiter.limit("10/minute")
async def invite_member(
    request: Request,
    workspace_id: UUID,
    invite_data: InviteMemberRequest,
    current_user: CurrentUserOrAPIKey,
    _has_scope: None = Depends(require_scope("workspaces:write")),
    db: AsyncSession = Depends(get_db),
) -> InviteMemberResponse:
    """
    Invite a user to a workspace by email.

    Requires 'can_manage_members' permission (Admin or Owner).
    """
    workspace_service = get_workspace_service()

    try:
        member, user = await workspace_service.invite_member(
            db=db,
            workspace_id=workspace_id,
            inviter_id=current_user.id,
            email=invite_data.email,
            role=invite_data.role,
        )
        await db.commit()

        return InviteMemberResponse(
            success=True,
            message=f"User {user.email} invited successfully",
            member=MemberInfo(
                id=member.id,
                user_id=member.user_id,
                username=user.username,
                email=user.email,
                role=WorkspaceRole(member.role),
                invited_at=member.invited_at,
                accepted_at=member.accepted_at,
                invited_by_username=current_user.username,
            ),
        )

    except WorkspaceNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workspace not found",
        ) from None
    except WorkspaceAccessDeniedError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e),
        ) from None
    except UserNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User with email {invite_data.email} not found",
        ) from None
    except MemberAlreadyExistsError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User is already a member of this workspace",
        ) from None


@router.put("/workspaces/{workspace_id}/members/{user_id}", response_model=InviteMemberResponse)
@limiter.limit("20/minute")
async def update_member_role(
    request: Request,
    workspace_id: UUID,
    user_id: UUID,
    role_data: UpdateMemberRoleRequest,
    current_user: CurrentUserOrAPIKey,
    _has_scope: None = Depends(require_scope("workspaces:write")),
    db: AsyncSession = Depends(get_db),
) -> InviteMemberResponse:
    """
    Update a member's role.

    Requires 'can_manage_members' permission (Admin or Owner).
    Cannot change the owner's role or assign owner role.
    """
    workspace_service = get_workspace_service()

    try:
        member = await workspace_service.update_member_role(
            db=db,
            workspace_id=workspace_id,
            updater_id=current_user.id,
            member_user_id=user_id,
            new_role=role_data.role,
        )
        await db.commit()

        user = await db.get(User, member.user_id)

        return InviteMemberResponse(
            success=True,
            message=f"Role updated to {role_data.role.value}",
            member=MemberInfo(
                id=member.id,
                user_id=member.user_id,
                username=user.username if user else "Unknown",
                email=user.email if user else "",
                role=WorkspaceRole(member.role),
                invited_at=member.invited_at,
                accepted_at=member.accepted_at,
            ),
        )

    except WorkspaceNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workspace not found",
        ) from None
    except MemberNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Member not found in workspace",
        ) from None
    except WorkspaceAccessDeniedError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e),
        ) from None


@router.delete("/workspaces/{workspace_id}/members/{user_id}", response_model=RemoveMemberResponse)
@limiter.limit("10/minute")
async def remove_member(
    request: Request,
    workspace_id: UUID,
    user_id: UUID,
    current_user: CurrentUserOrAPIKey,
    _has_scope: None = Depends(require_scope("workspaces:write")),
    db: AsyncSession = Depends(get_db),
) -> RemoveMemberResponse:
    """
    Remove a member from a workspace.

    Users can remove themselves. Admins/Owners can remove other members.
    Cannot remove the workspace owner.
    """
    workspace_service = get_workspace_service()

    try:
        await workspace_service.remove_member(
            db=db,
            workspace_id=workspace_id,
            remover_id=current_user.id,
            member_user_id=user_id,
        )
        await db.commit()

        return RemoveMemberResponse(
            success=True,
            message="Member removed successfully",
        )

    except WorkspaceNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workspace not found",
        ) from None
    except MemberNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Member not found in workspace",
        ) from None
    except CannotRemoveOwnerError:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot remove the workspace owner",
        ) from None
    except WorkspaceAccessDeniedError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e),
        ) from None


# =============================================================================
# Comment Endpoints
# =============================================================================


@router.post("/workspaces/{workspace_id}/comments", response_model=CommentResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit("30/minute")
async def create_comment(
    request: Request,
    workspace_id: UUID,
    comment_data: CreateCommentRequest,
    current_user: CurrentUserOrAPIKey,
    _has_scope: None = Depends(require_scope("workspaces:write")),
    db: AsyncSession = Depends(get_db),
) -> CommentResponse:
    """
    Add a comment to workspace content.

    Requires 'can_comment' permission.
    Comments can optionally include a map location.
    """
    workspace_service = get_workspace_service()
    comment_service = get_comment_service()

    try:
        # Check workspace access and permission
        await workspace_service.check_permission(
            db, workspace_id, current_user.id, "can_comment"
        )

        comment = await comment_service.create_comment(
            db=db,
            workspace_id=workspace_id,
            user_id=current_user.id,
            content_type=comment_data.content_type,
            content_id=comment_data.content_id,
            body=comment_data.body,
            parent_id=comment_data.parent_id,
            location=comment_data.location,
        )
        await db.commit()

        # Get location if it was set
        location = await comment_service.get_comment_location(db, comment)

        # Count replies
        comments_with_info, _ = await comment_service.list_comments(
            db, workspace_id, parent_id=comment.id, limit=0
        )
        reply_count = len(comments_with_info)

        return CommentResponse(
            success=True,
            comment=CommentInfo(
                id=comment.id,
                workspace_id=comment.workspace_id,
                content_type=ContentType(comment.content_type),
                content_id=comment.content_id,
                user_id=comment.user_id,
                username=current_user.username,
                parent_id=comment.parent_id,
                body=comment.body,
                location=location,
                created_at=comment.created_at,
                updated_at=comment.updated_at,
                reply_count=reply_count,
            ),
        )

    except WorkspaceAccessDeniedError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e),
        ) from None


@router.get("/workspaces/{workspace_id}/comments", response_model=CommentListResponse)
@limiter.limit("60/minute")
async def list_comments(
    request: Request,
    workspace_id: UUID,
    current_user: CurrentUserOrAPIKey,
    _has_scope: None = Depends(require_scope("workspaces:read")),
    db: AsyncSession = Depends(get_db),
    content_type: Annotated[ContentType | None, Query()] = None,
    content_id: Annotated[UUID | None, Query()] = None,
    parent_id: Annotated[UUID | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> CommentListResponse:
    """
    List comments in a workspace.

    Optionally filter by content type, content ID, or parent comment.
    """
    workspace_service = get_workspace_service()
    comment_service = get_comment_service()

    try:
        # Check workspace access
        await workspace_service.get_workspace(db, workspace_id, current_user.id)

        comments_with_info, total = await comment_service.list_comments(
            db=db,
            workspace_id=workspace_id,
            content_type=content_type,
            content_id=content_id,
            parent_id=parent_id,
            limit=limit,
            offset=offset,
        )

        comments = []
        for comment, user, reply_count in comments_with_info:
            location = await comment_service.get_comment_location(db, comment)
            comments.append(
                CommentInfo(
                    id=comment.id,
                    workspace_id=comment.workspace_id,
                    content_type=ContentType(comment.content_type),
                    content_id=comment.content_id,
                    user_id=comment.user_id,
                    username=user.username,
                    parent_id=comment.parent_id,
                    body=comment.body,
                    location=location,
                    created_at=comment.created_at,
                    updated_at=comment.updated_at,
                    reply_count=reply_count,
                )
            )

        return CommentListResponse(comments=comments, total=total)

    except WorkspaceAccessDeniedError:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied to this workspace",
        ) from None


@router.delete("/comments/{comment_id}", response_model=DeleteCommentResponse)
@limiter.limit("20/minute")
async def delete_comment(
    request: Request,
    comment_id: UUID,
    current_user: CurrentUserOrAPIKey,
    _has_scope: None = Depends(require_scope("workspaces:write")),
    db: AsyncSession = Depends(get_db),
) -> DeleteCommentResponse:
    """
    Delete a comment.

    Users can delete their own comments. Admins/Owners can delete any comment.
    """
    workspace_service = get_workspace_service()
    comment_service = get_comment_service()

    try:
        comment = await comment_service.get_comment(db, comment_id)

        # Check if user is admin/owner for this workspace
        is_admin = False
        try:
            await workspace_service.check_permission(
                db, comment.workspace_id, current_user.id, "can_manage_members"
            )
            is_admin = True
        except WorkspaceAccessDeniedError:
            pass

        await comment_service.delete_comment(db, comment_id, current_user.id, is_admin)
        await db.commit()

        return DeleteCommentResponse(
            success=True,
            message="Comment deleted successfully",
        )

    except CommentNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Comment not found",
        ) from None
    except CommentAccessDeniedError:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot delete this comment",
        ) from None
