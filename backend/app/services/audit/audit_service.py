"""
Audit Service for logging, querying, and managing audit logs.

Provides tamper-evident logging with SHA-256 hash chains for
SOC 2, GDPR, and HIPAA compliance.
"""
import csv
import hashlib
import io
import json
import logging
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import and_, desc, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.models.audit import (
    AuditAction,
    AuditExport,
    AuditLog,
    AuditResourceType,
    AuditRetentionPolicy,
)
from app.models.user import User
from app.schemas.audit import (
    AuditActionStats,
    AuditExportRequest,
    AuditLogFilter,
    AuditLogQuery,
    AuditStatsResponse,
    AuditTimeSeriesPoint,
    AuditUserActivity,
    IntegrityCheckResponse,
    IntegrityCheckResult,
)

logger = logging.getLogger(__name__)


class AuditService:
    """
    Service for audit log operations.

    Features:
    - Async logging with minimal latency impact
    - Tamper-evident hash chains (SHA-256)
    - Configurable retention policies
    - GDPR data subject request support
    - Export to CSV/JSON with integrity hashes
    """

    async def log(
        self,
        db: AsyncSession,
        action: str | AuditAction,
        resource_type: str | AuditResourceType,
        *,
        workspace_id: UUID | None = None,
        user_id: UUID | None = None,
        resource_id: UUID | None = None,
        details: dict[str, Any] | None = None,
        ip_address: str | None = None,
        user_agent: str | None = None,
        request_id: str | None = None,
        success: bool = True,
        error_message: str | None = None,
        data_subject_id: UUID | None = None,
    ) -> AuditLog:
        """
        Create a new audit log entry with tamper-evident checksum.

        This method is designed for minimal latency:
        - Gets next sequence number efficiently
        - Calculates checksum inline
        - Single insert operation

        Args:
            db: Database session
            action: Action type (from AuditAction enum or string)
            resource_type: Resource type (from AuditResourceType enum)
            workspace_id: Optional workspace context
            user_id: User who performed the action
            resource_id: ID of the affected resource
            details: Additional structured details
            ip_address: Client IP address
            user_agent: Client user agent
            request_id: Correlation ID for distributed tracing
            success: Whether the action succeeded
            error_message: Error message if action failed
            data_subject_id: GDPR data subject ID

        Returns:
            Created AuditLog entry
        """
        # Convert enums to strings
        action_str = action.value if isinstance(action, AuditAction) else action
        resource_type_str = (
            resource_type.value if isinstance(resource_type, AuditResourceType) else resource_type
        )

        # Sanitize details - remove sensitive fields
        safe_details = self._sanitize_details(details or {})

        # Get next sequence number and previous checksum
        sequence_number, previous_checksum = await self._get_sequence_info(db, workspace_id)

        # Get retention policy for this workspace
        retention_days = await self._get_retention_days(db, workspace_id, action_str)
        expires_at = datetime.now(UTC) + timedelta(days=retention_days)

        # Create audit log entry
        audit_log = AuditLog(
            workspace_id=workspace_id,
            user_id=user_id,
            action=action_str,
            resource_type=resource_type_str,
            resource_id=resource_id,
            details=safe_details,
            ip_address=ip_address,
            user_agent=user_agent[:500] if user_agent else None,  # Truncate long user agents
            request_id=request_id,
            success=success,
            error_message=error_message[:1000] if error_message else None,  # Truncate errors
            data_subject_id=data_subject_id,
            sequence_number=sequence_number,
            previous_checksum=previous_checksum,
            retention_days=retention_days,
            expires_at=expires_at,
            timestamp=datetime.now(UTC),
        )

        # Calculate checksum
        audit_log.checksum = audit_log.calculate_checksum(previous_checksum)

        db.add(audit_log)
        await db.flush()

        logger.debug(
            f"Audit log created: action={action_str}, "
            f"resource={resource_type_str}/{resource_id}, "
            f"user={user_id}, "
            f"seq={sequence_number}"
        )

        return audit_log

    async def query(
        self,
        db: AsyncSession,
        query: AuditLogQuery,
    ) -> tuple[list[AuditLog], int]:
        """
        Query audit logs with filters and pagination.

        Args:
            db: Database session
            query: Query parameters with filters and pagination

        Returns:
            Tuple of (list of audit logs, total count)
        """
        # Build base query
        stmt = select(AuditLog)

        # Apply filters
        conditions = self._build_filter_conditions(query)
        if conditions:
            stmt = stmt.where(and_(*conditions))

        # Get total count
        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = (await db.execute(count_stmt)).scalar() or 0

        # Apply sorting
        if query.sort_order == "desc":
            stmt = stmt.order_by(desc(AuditLog.timestamp))
        else:
            stmt = stmt.order_by(AuditLog.timestamp)

        # Apply pagination
        offset = (query.page - 1) * query.page_size
        stmt = stmt.offset(offset).limit(query.page_size)

        # Include user relationship if needed
        if query.include_user_email:
            stmt = stmt.options(joinedload(AuditLog.user))

        result = await db.execute(stmt)
        logs = list(result.scalars().unique().all())

        return logs, total

    async def get_by_id(self, db: AsyncSession, log_id: UUID) -> AuditLog | None:
        """Get a single audit log by ID."""
        result = await db.execute(
            select(AuditLog).where(AuditLog.id == log_id)
        )
        return result.scalar_one_or_none()

    async def get_statistics(
        self,
        db: AsyncSession,
        workspace_id: UUID,
        from_date: datetime | None = None,
        to_date: datetime | None = None,
    ) -> AuditStatsResponse:
        """
        Get audit statistics for a workspace.

        Args:
            db: Database session
            workspace_id: Workspace to get stats for
            from_date: Start of date range (defaults to 30 days ago)
            to_date: End of date range (defaults to now)

        Returns:
            AuditStatsResponse with aggregated statistics
        """
        # Default to last 30 days
        if not from_date:
            from_date = datetime.now(UTC) - timedelta(days=30)
        if not to_date:
            to_date = datetime.now(UTC)

        # Base filter
        base_filter = and_(
            AuditLog.workspace_id == workspace_id,
            AuditLog.timestamp >= from_date,
            AuditLog.timestamp <= to_date,
        )

        # Total events
        total_result = await db.execute(
            select(func.count()).select_from(AuditLog).where(base_filter)
        )
        total_events = total_result.scalar() or 0

        # Success/failure counts
        success_result = await db.execute(
            select(func.count())
            .select_from(AuditLog)
            .where(and_(base_filter, AuditLog.success == True))  # noqa: E712
        )
        success_count = success_result.scalar() or 0
        failure_count = total_events - success_count

        # Unique users
        users_result = await db.execute(
            select(func.count(func.distinct(AuditLog.user_id)))
            .select_from(AuditLog)
            .where(base_filter)
        )
        unique_users = users_result.scalar() or 0

        # Unique IPs
        ips_result = await db.execute(
            select(func.count(func.distinct(AuditLog.ip_address)))
            .select_from(AuditLog)
            .where(base_filter)
        )
        unique_ips = ips_result.scalar() or 0

        # Actions by category (prefix before first '.')
        actions_result = await db.execute(
            select(
                func.split_part(AuditLog.action, ".", 1).label("category"),
                func.count().label("count"),
            )
            .where(base_filter)
            .group_by(func.split_part(AuditLog.action, ".", 1))
        )
        actions_by_category = {row.category: row.count for row in actions_result}

        # Top actions
        top_actions_result = await db.execute(
            select(
                AuditLog.action,
                func.count().label("total"),
                func.count().filter(AuditLog.success == True).label("success"),  # noqa: E712
            )
            .where(base_filter)
            .group_by(AuditLog.action)
            .order_by(desc("total"))
            .limit(10)
        )
        top_actions = [
            AuditActionStats(
                action=row.action,
                count=row.total,
                success_count=row.success,
                failure_count=row.total - row.success,
            )
            for row in top_actions_result
        ]

        # Events by day
        events_by_day_result = await db.execute(
            select(
                func.date_trunc("day", AuditLog.timestamp).label("day"),
                func.count().label("count"),
            )
            .where(base_filter)
            .group_by("day")
            .order_by("day")
        )
        events_by_day = [
            AuditTimeSeriesPoint(timestamp=row.day, count=row.count)
            for row in events_by_day_result
        ]

        # Failed logins
        failed_logins_result = await db.execute(
            select(func.count())
            .select_from(AuditLog)
            .where(
                and_(
                    base_filter,
                    AuditLog.action == AuditAction.LOGIN_FAILED.value,
                )
            )
        )
        failed_logins = failed_logins_result.scalar() or 0

        # Unique login IPs
        login_ips_result = await db.execute(
            select(func.count(func.distinct(AuditLog.ip_address)))
            .select_from(AuditLog)
            .where(
                and_(
                    base_filter,
                    AuditLog.action.in_([
                        AuditAction.LOGIN.value,
                        AuditAction.LOGIN_FAILED.value,
                        AuditAction.SSO_LOGIN.value,
                    ]),
                )
            )
        )
        unique_login_ips = login_ips_result.scalar() or 0

        return AuditStatsResponse(
            workspace_id=workspace_id,
            from_date=from_date,
            to_date=to_date,
            total_events=total_events,
            success_count=success_count,
            failure_count=failure_count,
            unique_users=unique_users,
            unique_ips=unique_ips,
            actions_by_category=actions_by_category,
            top_actions=top_actions,
            events_by_day=events_by_day,
            failed_logins=failed_logins,
            unique_login_ips=unique_login_ips,
        )

    async def get_user_activity(
        self,
        db: AsyncSession,
        workspace_id: UUID,
        from_date: datetime | None = None,
        to_date: datetime | None = None,
        limit: int = 100,
    ) -> list[AuditUserActivity]:
        """Get user activity summary for a workspace."""
        if not from_date:
            from_date = datetime.now(UTC) - timedelta(days=30)
        if not to_date:
            to_date = datetime.now(UTC)

        # Get user activity with aggregations
        result = await db.execute(
            select(
                AuditLog.user_id,
                func.count().label("event_count"),
                func.max(AuditLog.timestamp).label("last_activity"),
            )
            .where(
                and_(
                    AuditLog.workspace_id == workspace_id,
                    AuditLog.timestamp >= from_date,
                    AuditLog.timestamp <= to_date,
                    AuditLog.user_id.is_not(None),
                )
            )
            .group_by(AuditLog.user_id)
            .order_by(desc("event_count"))
            .limit(limit)
        )

        users = []
        for row in result:
            # Get action breakdown for user
            actions_result = await db.execute(
                select(AuditLog.action, func.count().label("count"))
                .where(
                    and_(
                        AuditLog.workspace_id == workspace_id,
                        AuditLog.user_id == row.user_id,
                        AuditLog.timestamp >= from_date,
                        AuditLog.timestamp <= to_date,
                    )
                )
                .group_by(AuditLog.action)
            )
            actions = {r.action: r.count for r in actions_result}

            # Get user email
            user_result = await db.execute(
                select(User.email).where(User.id == row.user_id)
            )
            user_email = user_result.scalar_one_or_none()

            users.append(
                AuditUserActivity(
                    user_id=row.user_id,
                    user_email=user_email,
                    event_count=row.event_count,
                    last_activity=row.last_activity,
                    actions=actions,
                )
            )

        return users

    async def export_logs(
        self,
        db: AsyncSession,
        workspace_id: UUID,
        user_id: UUID,
        request: AuditExportRequest,
    ) -> tuple[bytes, str, AuditExport]:
        """
        Export audit logs to CSV or JSON format.

        Args:
            db: Database session
            workspace_id: Workspace to export from
            user_id: User requesting the export
            request: Export request with filters and format

        Returns:
            Tuple of (file content bytes, content type, export record)
        """
        # Build query
        filters = request.filters.model_copy(update={"workspace_id": workspace_id})
        query = AuditLogQuery(
            **filters.model_dump(),
            page=1,
            page_size=100000,  # Max export size
            include_user_email=True,
        )

        logs, total = await self.query(db, query)

        # Generate export content
        if request.format.value == "csv":
            content, content_type = self._generate_csv(logs)
        else:
            content, content_type = self._generate_json(logs)

        # Calculate file hash for integrity
        file_hash = hashlib.sha256(content).hexdigest()

        # Record the export
        export_record = AuditExport(
            workspace_id=workspace_id,
            requested_by=user_id,
            format=request.format.value,
            filters=filters.model_dump(exclude_none=True),
            row_count=len(logs),
            file_size_bytes=len(content),
            file_hash=file_hash,
            data_subject_request=request.data_subject_request,
            data_subject_id=request.data_subject_id,
            expires_at=datetime.now(UTC) + timedelta(days=7),  # Export links expire in 7 days
        )
        db.add(export_record)

        # Also log the export action
        await self.log(
            db,
            action=AuditAction.DATA_EXPORT,
            resource_type=AuditResourceType.EXPORT,
            workspace_id=workspace_id,
            user_id=user_id,
            resource_id=export_record.id,
            details={
                "format": request.format.value,
                "row_count": len(logs),
                "data_subject_request": request.data_subject_request,
            },
        )

        return content, content_type, export_record

    async def verify_integrity(
        self,
        db: AsyncSession,
        workspace_id: UUID,
        from_sequence: int | None = None,
        to_sequence: int | None = None,
        sample_size: int | None = None,
    ) -> IntegrityCheckResponse:
        """
        Verify integrity of audit log chain.

        Checks that checksums form a valid chain and haven't been tampered with.

        Args:
            db: Database session
            workspace_id: Workspace to verify
            from_sequence: Start sequence (optional)
            to_sequence: End sequence (optional)
            sample_size: Random sample size (optional, for large logs)

        Returns:
            IntegrityCheckResponse with verification results
        """
        # Build query for logs to check
        conditions = [AuditLog.workspace_id == workspace_id]

        if from_sequence is not None:
            conditions.append(AuditLog.sequence_number >= from_sequence)
        if to_sequence is not None:
            conditions.append(AuditLog.sequence_number <= to_sequence)

        stmt = select(AuditLog).where(and_(*conditions)).order_by(AuditLog.sequence_number)

        if sample_size:
            # Random sample for large logs
            stmt = stmt.order_by(func.random()).limit(sample_size)

        result = await db.execute(stmt)
        logs = list(result.scalars().all())

        # Verify each log's checksum
        invalid_entries = []
        valid_count = 0

        for log in logs:
            expected = log.calculate_checksum(log.previous_checksum)
            is_valid = log.checksum == expected

            if is_valid:
                valid_count += 1
            else:
                invalid_entries.append(
                    IntegrityCheckResult(
                        log_id=log.id,
                        sequence_number=log.sequence_number,
                        expected_checksum=expected,
                        actual_checksum=log.checksum,
                        is_valid=False,
                    )
                )

        # Check chain continuity (only for sequential checks, not samples)
        is_chain_valid = len(invalid_entries) == 0
        if not sample_size and len(logs) > 1:
            for i in range(1, len(logs)):
                if logs[i].previous_checksum != logs[i - 1].checksum:
                    is_chain_valid = False
                    break

        return IntegrityCheckResponse(
            workspace_id=workspace_id,
            checked_count=len(logs),
            valid_count=valid_count,
            invalid_count=len(invalid_entries),
            is_chain_valid=is_chain_valid,
            invalid_entries=invalid_entries[:100],  # Limit returned invalid entries
            verified_at=datetime.now(UTC),
        )

    # =========================================================================
    # Private Methods
    # =========================================================================

    def _sanitize_details(self, details: dict[str, Any]) -> dict[str, Any]:
        """
        Remove or mask sensitive fields from audit details.

        Ensures passwords, tokens, and other secrets are not logged.
        """
        sensitive_keys = {
            "password",
            "token",
            "access_token",
            "refresh_token",
            "api_key",
            "secret",
            "client_secret",
            "idp_certificate",
            "private_key",
            "authorization",
            "cookie",
        }

        def mask_sensitive(obj: Any, depth: int = 0) -> Any:
            if depth > 10:  # Prevent deep recursion
                return "[TRUNCATED]"

            if isinstance(obj, dict):
                return {
                    k: "[REDACTED]" if k.lower() in sensitive_keys else mask_sensitive(v, depth + 1)
                    for k, v in obj.items()
                }
            elif isinstance(obj, list):
                return [mask_sensitive(item, depth + 1) for item in obj[:100]]  # Limit list size
            elif isinstance(obj, str) and len(obj) > 10000:
                return obj[:10000] + "...[TRUNCATED]"
            return obj

        return mask_sensitive(details)

    async def _get_sequence_info(
        self,
        db: AsyncSession,
        workspace_id: UUID | None,
    ) -> tuple[int, str | None]:
        """
        Get next sequence number and previous checksum for workspace.

        Uses SELECT FOR UPDATE to prevent race conditions.
        """
        # Get the latest entry for this workspace
        result = await db.execute(
            select(AuditLog.sequence_number, AuditLog.checksum)
            .where(AuditLog.workspace_id == workspace_id)
            .order_by(desc(AuditLog.sequence_number))
            .limit(1)
            .with_for_update()
        )
        row = result.one_or_none()

        if row:
            return row.sequence_number + 1, row.checksum
        return 1, None

    async def _get_retention_days(
        self,
        db: AsyncSession,
        workspace_id: UUID | None,
        action: str,
    ) -> int:
        """Get retention days for action based on workspace policy."""
        if not workspace_id:
            return 365  # Default retention

        # Get workspace retention policy
        result = await db.execute(
            select(AuditRetentionPolicy).where(
                AuditRetentionPolicy.workspace_id == workspace_id
            )
        )
        policy = result.scalar_one_or_none()

        if policy:
            return policy.get_retention_days(action)

        return 365  # Default retention

    def _build_filter_conditions(self, query: AuditLogFilter) -> list:
        """Build SQLAlchemy filter conditions from query."""
        conditions = []

        if query.workspace_id:
            conditions.append(AuditLog.workspace_id == query.workspace_id)
        if query.user_id:
            conditions.append(AuditLog.user_id == query.user_id)
        if query.action:
            # Support prefix matching (e.g., "auth." matches all auth actions)
            if query.action.endswith("."):
                conditions.append(AuditLog.action.startswith(query.action))
            else:
                conditions.append(AuditLog.action == query.action)
        if query.resource_type:
            conditions.append(AuditLog.resource_type == query.resource_type)
        if query.resource_id:
            conditions.append(AuditLog.resource_id == query.resource_id)
        if query.from_date:
            conditions.append(AuditLog.timestamp >= query.from_date)
        if query.to_date:
            conditions.append(AuditLog.timestamp <= query.to_date)
        if query.ip_address:
            conditions.append(AuditLog.ip_address == query.ip_address)
        if query.success is not None:
            conditions.append(AuditLog.success == query.success)
        if query.data_subject_id:
            conditions.append(
                or_(
                    AuditLog.data_subject_id == query.data_subject_id,
                    AuditLog.user_id == query.data_subject_id,
                )
            )

        return conditions

    def _generate_csv(self, logs: list[AuditLog]) -> tuple[bytes, str]:
        """Generate CSV export from audit logs."""
        output = io.StringIO()
        writer = csv.writer(output)

        # Header
        writer.writerow([
            "id",
            "timestamp",
            "workspace_id",
            "user_id",
            "user_email",
            "action",
            "resource_type",
            "resource_id",
            "success",
            "ip_address",
            "user_agent",
            "request_id",
            "error_message",
            "checksum",
            "sequence_number",
            "details",
        ])

        # Data rows
        for log in logs:
            user_email = log.user.email if log.user else None
            writer.writerow([
                str(log.id),
                log.timestamp.isoformat(),
                str(log.workspace_id) if log.workspace_id else "",
                str(log.user_id) if log.user_id else "",
                user_email or "",
                log.action,
                log.resource_type,
                str(log.resource_id) if log.resource_id else "",
                log.success,
                log.ip_address or "",
                log.user_agent or "",
                log.request_id or "",
                log.error_message or "",
                log.checksum,
                log.sequence_number,
                json.dumps(log.details),
            ])

        content = output.getvalue().encode("utf-8")
        return content, "text/csv"

    def _generate_json(self, logs: list[AuditLog]) -> tuple[bytes, str]:
        """Generate JSON export from audit logs."""
        data = []
        for log in logs:
            user_email = log.user.email if log.user else None
            data.append({
                "id": str(log.id),
                "timestamp": log.timestamp.isoformat(),
                "workspace_id": str(log.workspace_id) if log.workspace_id else None,
                "user_id": str(log.user_id) if log.user_id else None,
                "user_email": user_email,
                "action": log.action,
                "resource_type": log.resource_type,
                "resource_id": str(log.resource_id) if log.resource_id else None,
                "success": log.success,
                "ip_address": log.ip_address,
                "user_agent": log.user_agent,
                "request_id": log.request_id,
                "error_message": log.error_message,
                "checksum": log.checksum,
                "sequence_number": log.sequence_number,
                "details": log.details,
            })

        content = json.dumps({"logs": data, "count": len(data)}, indent=2).encode("utf-8")
        return content, "application/json"


# Singleton instance
_audit_service: AuditService | None = None


def get_audit_service() -> AuditService:
    """Get the singleton AuditService instance."""
    global _audit_service
    if _audit_service is None:
        _audit_service = AuditService()
    return _audit_service
