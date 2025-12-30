"""
Retention Service for audit log cleanup and GDPR data management.

Handles:
- Automatic cleanup of expired audit logs
- GDPR data subject access requests (DSAR)
- GDPR right to be forgotten (anonymization)
- Retention policy management
"""
import hashlib
import logging
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import and_, delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit import AuditExport, AuditLog, AuditRetentionPolicy
from app.models.query_history import QueryHistory
from app.schemas.audit import (
    GDPRDataDeletionResponse,
    GDPRDataExportRequest,
    GDPRDataExportResponse,
    RetentionPolicyCreate,
    RetentionPolicyUpdate,
)

logger = logging.getLogger(__name__)


class RetentionService:
    """
    Service for audit log retention and GDPR compliance.

    Features:
    - Automatic cleanup of expired logs
    - Retention policy management per workspace
    - GDPR data subject access requests
    - GDPR right to be forgotten (anonymization)
    """

    # =========================================================================
    # Retention Policy Management
    # =========================================================================

    async def get_retention_policy(
        self,
        db: AsyncSession,
        workspace_id: UUID,
    ) -> AuditRetentionPolicy | None:
        """Get retention policy for a workspace."""
        result = await db.execute(
            select(AuditRetentionPolicy).where(
                AuditRetentionPolicy.workspace_id == workspace_id
            )
        )
        return result.scalar_one_or_none()

    async def create_retention_policy(
        self,
        db: AsyncSession,
        workspace_id: UUID,
        policy: RetentionPolicyCreate,
    ) -> AuditRetentionPolicy:
        """Create retention policy for a workspace."""
        # Check if policy already exists
        existing = await self.get_retention_policy(db, workspace_id)
        if existing:
            raise ValueError("Retention policy already exists for this workspace")

        retention_policy = AuditRetentionPolicy(
            workspace_id=workspace_id,
            **policy.model_dump(),
        )
        db.add(retention_policy)
        await db.flush()

        logger.info(f"Created retention policy for workspace {workspace_id}")
        return retention_policy

    async def update_retention_policy(
        self,
        db: AsyncSession,
        workspace_id: UUID,
        policy: RetentionPolicyUpdate,
    ) -> AuditRetentionPolicy:
        """Update retention policy for a workspace."""
        existing = await self.get_retention_policy(db, workspace_id)
        if not existing:
            raise ValueError("Retention policy not found for this workspace")

        # Update only provided fields
        update_data = policy.model_dump(exclude_none=True)
        for key, value in update_data.items():
            setattr(existing, key, value)

        await db.flush()

        logger.info(f"Updated retention policy for workspace {workspace_id}")
        return existing

    async def get_or_create_retention_policy(
        self,
        db: AsyncSession,
        workspace_id: UUID,
    ) -> AuditRetentionPolicy:
        """Get existing policy or create default."""
        policy = await self.get_retention_policy(db, workspace_id)
        if not policy:
            policy = await self.create_retention_policy(
                db,
                workspace_id,
                RetentionPolicyCreate(),
            )
        return policy

    # =========================================================================
    # Automatic Cleanup
    # =========================================================================

    async def cleanup_expired_logs(
        self,
        db: AsyncSession,
        batch_size: int = 10000,
        dry_run: bool = False,
    ) -> dict[str, int]:
        """
        Delete audit logs that have exceeded their retention period.

        Args:
            db: Database session
            batch_size: Maximum logs to delete per call
            dry_run: If True, only count without deleting

        Returns:
            Dictionary with cleanup statistics
        """
        now = datetime.now(UTC)

        # Count expired logs
        count_result = await db.execute(
            select(func.count())
            .select_from(AuditLog)
            .where(
                and_(
                    AuditLog.expires_at.is_not(None),
                    AuditLog.expires_at < now,
                )
            )
        )
        total_expired = count_result.scalar() or 0

        if dry_run:
            logger.info(f"Dry run: {total_expired} expired audit logs found")
            return {
                "total_expired": total_expired,
                "deleted": 0,
                "dry_run": True,
            }

        # Delete in batches to avoid locking
        deleted = 0
        while deleted < batch_size:
            # Get batch of expired log IDs
            batch_result = await db.execute(
                select(AuditLog.id)
                .where(
                    and_(
                        AuditLog.expires_at.is_not(None),
                        AuditLog.expires_at < now,
                    )
                )
                .limit(min(1000, batch_size - deleted))
            )
            batch_ids = [row[0] for row in batch_result]

            if not batch_ids:
                break

            # Delete batch
            await db.execute(
                delete(AuditLog).where(AuditLog.id.in_(batch_ids))
            )
            deleted += len(batch_ids)

        logger.info(f"Cleaned up {deleted} expired audit logs")
        return {
            "total_expired": total_expired,
            "deleted": deleted,
            "dry_run": False,
        }

    async def cleanup_expired_exports(
        self,
        db: AsyncSession,
    ) -> int:
        """Delete expired audit export records."""
        now = datetime.now(UTC)

        result = await db.execute(
            delete(AuditExport).where(
                and_(
                    AuditExport.expires_at.is_not(None),
                    AuditExport.expires_at < now,
                )
            )
        )

        deleted = result.rowcount
        logger.info(f"Cleaned up {deleted} expired audit exports")
        return deleted

    async def recalculate_expiration(
        self,
        db: AsyncSession,
        workspace_id: UUID,
    ) -> int:
        """
        Recalculate expiration dates for existing logs based on current policy.

        Used when retention policy is updated.
        """
        policy = await self.get_retention_policy(db, workspace_id)
        if not policy:
            return 0

        # Get logs for workspace
        result = await db.execute(
            select(AuditLog).where(AuditLog.workspace_id == workspace_id)
        )
        logs = result.scalars().all()

        updated = 0
        for log in logs:
            retention_days = policy.get_retention_days(log.action)
            new_expires = log.timestamp + timedelta(days=retention_days)

            if log.expires_at != new_expires:
                log.expires_at = new_expires
                log.retention_days = retention_days
                updated += 1

        logger.info(f"Recalculated expiration for {updated} logs in workspace {workspace_id}")
        return updated

    # =========================================================================
    # GDPR Data Subject Access Request (DSAR)
    # =========================================================================

    async def get_data_subject_data(
        self,
        db: AsyncSession,
        request: GDPRDataExportRequest,
        workspace_id: UUID | None = None,
    ) -> dict[str, Any]:
        """
        Get all data for a data subject (GDPR Article 15).

        Args:
            db: Database session
            request: GDPR export request
            workspace_id: Optional workspace filter

        Returns:
            Dictionary containing all data subject's data
        """
        data_subject_id = request.data_subject_id
        result: dict[str, Any] = {
            "data_subject_id": str(data_subject_id),
            "exported_at": datetime.now(UTC).isoformat(),
            "data": {},
        }

        # Audit logs
        if request.include_audit_logs:
            conditions = [
                AuditLog.user_id == data_subject_id,
            ]
            if workspace_id:
                conditions.append(AuditLog.workspace_id == workspace_id)

            logs_result = await db.execute(
                select(AuditLog)
                .where(and_(*conditions))
                .order_by(AuditLog.timestamp)
                .limit(100000)
            )
            logs = logs_result.scalars().all()

            result["data"]["audit_logs"] = [
                {
                    "id": str(log.id),
                    "timestamp": log.timestamp.isoformat(),
                    "action": log.action,
                    "resource_type": log.resource_type,
                    "resource_id": str(log.resource_id) if log.resource_id else None,
                    "ip_address": log.ip_address,
                    "user_agent": log.user_agent,
                    "details": log.details,
                }
                for log in logs
            ]

        # Query history
        if request.include_queries:
            conditions = [QueryHistory.user_id == data_subject_id]

            queries_result = await db.execute(
                select(QueryHistory)
                .where(and_(*conditions))
                .order_by(QueryHistory.created_at)
                .limit(100000)
            )
            queries = queries_result.scalars().all()

            result["data"]["query_history"] = [
                {
                    "id": str(q.id),
                    "created_at": q.created_at.isoformat(),
                    "query": q.query,
                    "success": q.success,
                }
                for q in queries
            ]

        # Export history
        if request.include_exports:
            conditions = [AuditExport.requested_by == data_subject_id]
            if workspace_id:
                conditions.append(AuditExport.workspace_id == workspace_id)

            exports_result = await db.execute(
                select(AuditExport)
                .where(and_(*conditions))
                .order_by(AuditExport.created_at)
            )
            exports = exports_result.scalars().all()

            result["data"]["exports"] = [
                {
                    "id": str(e.id),
                    "created_at": e.created_at.isoformat(),
                    "format": e.format,
                    "row_count": e.row_count,
                }
                for e in exports
            ]

        return result

    async def create_gdpr_export(
        self,
        db: AsyncSession,
        request: GDPRDataExportRequest,
        workspace_id: UUID,
        requested_by: UUID,
    ) -> GDPRDataExportResponse:
        """
        Create GDPR data export request.

        This is a placeholder - in production, this would:
        1. Create background job to compile all data
        2. Generate secure download link
        3. Notify data subject when ready
        """

        # Get data (synchronously for now - should be async job in production)
        data = await self.get_data_subject_data(db, request, workspace_id)

        # Create export record
        export = AuditExport(
            workspace_id=workspace_id,
            requested_by=requested_by,
            format="json",
            filters={"data_subject_id": str(request.data_subject_id)},
            row_count=sum(len(v) for v in data.get("data", {}).values() if isinstance(v, list)),
            data_subject_request=True,
            data_subject_id=request.data_subject_id,
            expires_at=datetime.now(UTC) + timedelta(days=30),
        )
        db.add(export)
        await db.flush()

        logger.info(
            f"GDPR data export created for subject {request.data_subject_id} "
            f"in workspace {workspace_id}"
        )

        return GDPRDataExportResponse(
            request_id=export.id,
            data_subject_id=request.data_subject_id,
            export_url=None,  # Would be signed URL in production
            expires_at=export.expires_at,
            status="ready",
            created_at=export.created_at,
        )

    # =========================================================================
    # GDPR Right to Be Forgotten
    # =========================================================================

    async def anonymize_data_subject(
        self,
        db: AsyncSession,
        data_subject_id: UUID,
        workspace_id: UUID | None = None,
        anonymize_audit_logs: bool = True,
        delete_queries: bool = True,
        delete_exports: bool = True,
    ) -> GDPRDataDeletionResponse:
        """
        Anonymize/delete data subject's data (GDPR Article 17).

        Note: Audit logs are anonymized (not deleted) to maintain
        compliance audit trail integrity.

        Args:
            db: Database session
            data_subject_id: User ID to anonymize
            workspace_id: Optional workspace filter
            anonymize_audit_logs: Whether to anonymize audit logs
            delete_queries: Whether to delete query history
            delete_exports: Whether to delete export records

        Returns:
            GDPRDataDeletionResponse with deletion counts
        """
        import uuid

        logs_anonymized = 0
        queries_deleted = 0
        exports_deleted = 0

        # Anonymize audit logs (replace user_id with hash, remove identifying details)
        if anonymize_audit_logs:
            # Create anonymous ID
            anonymous_hash = hashlib.sha256(str(data_subject_id).encode()).hexdigest()[:16]
            anonymous_id = f"ANON-{anonymous_hash}"

            conditions = [
                AuditLog.user_id == data_subject_id,
            ]
            if workspace_id:
                conditions.append(AuditLog.workspace_id == workspace_id)

            # Get logs to anonymize
            result = await db.execute(
                select(AuditLog).where(and_(*conditions))
            )
            logs = result.scalars().all()

            for log in logs:
                # Clear identifying information
                log.user_id = None
                log.ip_address = None
                log.user_agent = None
                log.data_subject_id = None

                # Replace identifying details with anonymous ID
                if "email" in log.details:
                    log.details["email"] = f"{anonymous_id}@anonymized.local"
                if "username" in log.details:
                    log.details["username"] = anonymous_id
                if "user_id" in log.details:
                    log.details["user_id"] = anonymous_id

                logs_anonymized += 1

        # Delete query history
        if delete_queries:
            result = await db.execute(
                delete(QueryHistory).where(
                    QueryHistory.user_id == data_subject_id
                )
            )
            queries_deleted = result.rowcount

        # Delete export records
        if delete_exports:
            conditions = [AuditExport.requested_by == data_subject_id]
            if workspace_id:
                conditions.append(AuditExport.workspace_id == workspace_id)

            result = await db.execute(
                delete(AuditExport).where(and_(*conditions))
            )
            exports_deleted = result.rowcount

        logger.info(
            f"GDPR deletion completed for subject {data_subject_id}: "
            f"logs_anonymized={logs_anonymized}, "
            f"queries_deleted={queries_deleted}, "
            f"exports_deleted={exports_deleted}"
        )

        return GDPRDataDeletionResponse(
            request_id=uuid.uuid4(),
            data_subject_id=data_subject_id,
            audit_logs_anonymized=logs_anonymized,
            queries_deleted=queries_deleted,
            exports_deleted=exports_deleted,
            completed_at=datetime.now(UTC),
        )

    # =========================================================================
    # Statistics
    # =========================================================================

    async def get_retention_stats(
        self,
        db: AsyncSession,
        workspace_id: UUID,
    ) -> dict[str, Any]:
        """Get retention statistics for a workspace."""
        now = datetime.now(UTC)

        # Total logs
        total_result = await db.execute(
            select(func.count())
            .select_from(AuditLog)
            .where(AuditLog.workspace_id == workspace_id)
        )
        total_logs = total_result.scalar() or 0

        # Logs expiring soon (next 30 days)
        expiring_result = await db.execute(
            select(func.count())
            .select_from(AuditLog)
            .where(
                and_(
                    AuditLog.workspace_id == workspace_id,
                    AuditLog.expires_at.is_not(None),
                    AuditLog.expires_at > now,
                    AuditLog.expires_at < now + timedelta(days=30),
                )
            )
        )
        expiring_soon = expiring_result.scalar() or 0

        # Storage estimate (rough approximation)
        # Average audit log row ~ 500 bytes
        estimated_storage_mb = (total_logs * 500) / (1024 * 1024)

        # Get policy
        policy = await self.get_retention_policy(db, workspace_id)

        return {
            "workspace_id": str(workspace_id),
            "total_logs": total_logs,
            "expiring_soon_30d": expiring_soon,
            "estimated_storage_mb": round(estimated_storage_mb, 2),
            "policy": {
                "default_retention_days": policy.default_retention_days if policy else 365,
                "soc2_compliance": policy.soc2_compliance if policy else False,
                "gdpr_compliance": policy.gdpr_compliance if policy else False,
                "hipaa_compliance": policy.hipaa_compliance if policy else False,
            } if policy else None,
        }


# Singleton instance
_retention_service: RetentionService | None = None


def get_retention_service() -> RetentionService:
    """Get the singleton RetentionService instance."""
    global _retention_service
    if _retention_service is None:
        _retention_service = RetentionService()
    return _retention_service
