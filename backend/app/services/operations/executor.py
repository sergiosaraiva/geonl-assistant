"""
Operation Executor - Orchestrates geometric operation execution.

Handles the full lifecycle:
1. Parse natural language → OperationIntent
2. Validate operation
3. Generate preview (for confirmation)
4. Execute operation
5. Store results
6. Generate explanation
"""
import json
import logging
import time
from functools import lru_cache
from typing import Union
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.operation import (
    ChainedOperationIntent,
    OperationConfirmRequest,
    OperationError,
    OperationIntent,
    OperationPreview,
    OperationRequest,
    OperationResult,
    OperationType,
    TemporaryLayer,
)
from app.schemas.query import QueryIntent
from app.services.gis.operation_builder import OperationSQLBuilder
from app.services.gis.reference_resolver import ReferenceError, ReferenceResolver
from app.services.gis.result_manager import ResultManager, get_result_manager
from app.services.gis.security import (
    OperationSecurityGuard,
    SecurityError,
    get_operation_security_guard,
)
from app.services.llm.classifier import IntentClassifier, IntentType
from app.services.llm.operation_parser import OperationParser, get_operation_parser

logger = logging.getLogger(__name__)


class OperationParseError(Exception):
    """Error parsing operation from natural language."""
    pass


class OperationExecutionError(Exception):
    """Error executing operation."""
    pass


class OperationNotFoundError(Exception):
    """Operation ID not found (expired or invalid)."""
    pass


# In-memory storage for pending operations awaiting confirmation
_pending_operations: dict[str, dict] = {}


class OperationExecutor:
    """
    Orchestrates geometric operation execution.

    Flow:
    1. Parse natural language query → OperationIntent
    2. Validate operation (security, limits)
    3. Generate preview with estimates
    4. (User confirms)
    5. Build and execute SQL
    6. Store results as temp layer
    7. Generate explanation
    """

    def __init__(
        self,
        parser: OperationParser,
        sql_builder: OperationSQLBuilder,
        security_guard: OperationSecurityGuard,
        result_manager: ResultManager,
        reference_resolver: ReferenceResolver,
    ):
        self.parser = parser
        self.sql_builder = sql_builder
        self.security_guard = security_guard
        self.result_manager = result_manager
        self.reference_resolver = reference_resolver
        self.classifier = IntentClassifier()

    async def parse_and_preview(
        self,
        query: str,
        session_id: str | None,
        db: AsyncSession,
    ) -> OperationPreview:
        """
        Parse natural language and generate operation preview.

        Args:
            query: Natural language query
            session_id: Optional session ID for context
            db: Database session for counting features

        Returns:
            OperationPreview for user confirmation

        Raises:
            OperationParseError: If parsing fails
        """
        try:
            # Get session context if available
            context = None
            if session_id:
                state = self.result_manager.get_session_state(session_id)
                if state.temporary_layers:
                    context = "\n".join([
                        f"- ${layer.name}: {layer.feature_count} {layer.geometry_type} features"
                        for layer in state.temporary_layers
                    ])

            # Parse query
            intent = await self.parser.parse(query, context)

            # Route based on intent type
            if isinstance(intent, QueryIntent):
                raise OperationParseError(
                    "This appears to be a query, not an operation. "
                    "Use /api/v1/query for data retrieval queries."
                )

            if isinstance(intent, ChainedOperationIntent):
                # For chains, preview the first operation
                operation = intent.chain[0]
            else:
                operation = intent

            # Validate operation
            self.security_guard.validate_operation(operation)

            # Resolve any references
            if session_id and self.reference_resolver.has_references(operation):
                operation = self.reference_resolver.resolve_operation(
                    operation, session_id
                )

            # Count source features
            source_count = await self._count_source_features(
                operation.source_layer, operation.source_filter, db
            )

            # Estimate results
            estimated_count = self._estimate_result_count(operation, source_count)
            estimated_time = self._estimate_execution_time(operation, source_count)

            # Generate warnings
            warnings = self._generate_warnings(operation, source_count)

            # Determine if confirmation needed
            requires_confirmation = self._requires_confirmation(
                operation, source_count
            )

            # Generate operation ID and store pending operation
            operation_id = str(uuid4())
            _pending_operations[operation_id] = {
                "intent": intent if isinstance(intent, ChainedOperationIntent) else operation,
                "query": query,
                "session_id": session_id,
                "created_at": time.time(),
            }

            return OperationPreview(
                operation_id=operation_id,
                operation_type=operation.operation,
                description=self._generate_description(operation, source_count),
                estimated_features=estimated_count,
                estimated_execution_time_ms=estimated_time,
                source_feature_count=source_count,
                warnings=warnings,
                requires_confirmation=requires_confirmation,
            )

        except SecurityError as e:
            raise OperationParseError(f"Security validation failed: {e}")
        except ReferenceError as e:
            raise OperationParseError(f"Reference error: {e}")
        except ValueError as e:
            raise OperationParseError(str(e))

    async def execute(
        self,
        operation_id: str,
        output_name: str | None,
        db: AsyncSession,
    ) -> OperationResult:
        """
        Execute a confirmed operation.

        Args:
            operation_id: The operation ID from preview
            output_name: Optional custom output layer name
            db: Database session

        Returns:
            OperationResult with GeoJSON and metadata

        Raises:
            OperationNotFoundError: If operation ID not found
            OperationExecutionError: If execution fails
        """
        # Get pending operation
        if operation_id not in _pending_operations:
            raise OperationNotFoundError(
                "Operation not found. It may have expired or was already executed."
            )

        pending = _pending_operations.pop(operation_id)
        intent = pending["intent"]
        query = pending["query"]
        session_id = pending.get("session_id")

        # Update output name if provided
        if isinstance(intent, OperationIntent) and output_name:
            intent = intent.model_copy(update={"output_name": output_name})

        start_time = time.time()

        try:
            # Build SQL
            if isinstance(intent, ChainedOperationIntent):
                # For chains, execute each step
                # (Simplified - full implementation would use CTEs)
                result = await self._execute_chain(intent, db)
            else:
                result = await self._execute_single(intent, db)

            execution_time_ms = int((time.time() - start_time) * 1000)

            # Store result as temp layer
            if session_id:
                layer = self.result_manager.store_result(
                    session_id=session_id,
                    operation_id=operation_id,
                    intent=intent if isinstance(intent, OperationIntent) else intent.chain[-1],
                    geojson=result["geojson"],
                )
                output_layer_id = f"${layer.name}"
            else:
                output_layer_id = f"$result_{operation_id[:8]}"

            # Generate explanation
            explanation = await self._generate_explanation(
                query,
                intent if isinstance(intent, OperationIntent) else intent.chain[-1],
                result["count"],
            )

            # Generate suggestions
            suggestions = await self._generate_suggestions(
                query,
                intent if isinstance(intent, OperationIntent) else intent.chain[-1],
                result["count"],
            )

            return OperationResult(
                success=True,
                operation_id=operation_id,
                operation_type=intent.operation if isinstance(intent, OperationIntent) else intent.chain[-1].operation,
                query=query,
                generated_sql=result.get("sql"),
                result_count=result["count"],
                geojson=result["geojson"],
                explanation=explanation,
                output_layer_id=output_layer_id,
                execution_time_ms=execution_time_ms,
                warnings=result.get("warnings", []),
                suggestions=suggestions,
            )

        except Exception as e:
            logger.exception(f"Operation execution failed: {e}")
            raise OperationExecutionError(f"Execution failed: {e}")

    async def _execute_single(
        self,
        intent: OperationIntent,
        db: AsyncSession,
    ) -> dict:
        """Execute a single operation."""
        # Build SQL
        sql, params = self.sql_builder.build(intent)

        logger.info(f"Executing operation SQL: {sql[:200]}...")
        logger.debug(f"Parameters: {params}")

        # Execute query
        result = await db.execute(text(sql), params)
        rows = result.fetchall()

        # Convert to GeoJSON
        features = []
        for row in rows:
            row_dict = row._asdict()
            geometry = row_dict.pop("geometry", None)

            if geometry:
                try:
                    geom_obj = json.loads(geometry)
                except (json.JSONDecodeError, TypeError):
                    geom_obj = None
            else:
                geom_obj = None

            feature = {
                "type": "Feature",
                "geometry": geom_obj,
                "properties": {k: v for k, v in row_dict.items() if k != "geometry"},
            }
            features.append(feature)

        geojson = {
            "type": "FeatureCollection",
            "features": features,
        }

        return {
            "geojson": geojson,
            "count": len(features),
            "sql": sql,
            "warnings": [],
        }

    async def _execute_chain(
        self,
        chain: ChainedOperationIntent,
        db: AsyncSession,
    ) -> dict:
        """Execute a chained operation."""
        # Simplified implementation - execute first operation
        # Full implementation would build CTEs
        first_op = chain.chain[0]
        return await self._execute_single(first_op, db)

    async def _count_source_features(
        self,
        source_layer: str,
        source_filter,
        db: AsyncSession,
    ) -> int:
        """Count features in source layer."""
        table = f"geo_{source_layer}" if not source_layer.startswith("geo_") else source_layer

        # Build WHERE clause if filter exists
        where = ""
        params = {}
        if source_filter:
            where = f"WHERE {source_filter.column} {source_filter.operator} :filter_val"
            params["filter_val"] = source_filter.value

        sql = f"SELECT COUNT(*) FROM {table} {where}"

        try:
            result = await db.execute(text(sql), params)
            count = result.scalar()
            return count or 0
        except Exception as e:
            logger.warning(f"Could not count source features: {e}")
            return 0

    def _estimate_result_count(
        self,
        operation: OperationIntent,
        source_count: int,
    ) -> int:
        """Estimate number of result features."""
        op = operation.operation

        if op == OperationType.UNION:
            # Union typically produces 1 result (merged)
            return 1
        elif op == OperationType.DISSOLVE:
            # Estimate based on typical group count
            return min(source_count // 10, 100)
        elif op == OperationType.AREA and hasattr(operation.parameters, "aggregate"):
            if operation.parameters.aggregate:
                return 1
        elif op in (OperationType.BUFFER, OperationType.CENTROID):
            # Same count as source
            return source_count

        return source_count

    def _estimate_execution_time(
        self,
        operation: OperationIntent,
        source_count: int,
    ) -> int:
        """Estimate execution time in ms."""
        # Base time per feature (ms)
        base_times = {
            OperationType.BUFFER: 10,
            OperationType.UNION: 20,
            OperationType.INTERSECTION: 30,
            OperationType.CENTROID: 5,
            OperationType.AREA: 5,
            OperationType.LENGTH: 5,
            OperationType.DISSOLVE: 15,
            OperationType.CLIP: 25,
            OperationType.DIFFERENCE: 30,
        }

        base = base_times.get(operation.operation, 10)
        return min(base * source_count + 100, 60000)  # Cap at 60s

    def _generate_warnings(
        self,
        operation: OperationIntent,
        source_count: int,
    ) -> list[str]:
        """Generate warnings for operation."""
        warnings = []

        if source_count > 10000:
            warnings.append(
                f"Large dataset: {source_count} features may take longer to process"
            )

        if operation.operation == OperationType.UNION and source_count > 1000:
            warnings.append(
                "Union of many features can be slow and produce complex geometry"
            )

        if operation.operation == OperationType.BUFFER:
            from app.schemas.operation import BufferParameters
            params = operation.parameters
            if isinstance(params, BufferParameters):
                if params.distance.to_meters() > 10000:
                    warnings.append(
                        f"Large buffer distance ({params.distance}) may produce very large geometries"
                    )

        return warnings

    def _requires_confirmation(
        self,
        operation: OperationIntent,
        source_count: int,
    ) -> bool:
        """Determine if operation requires confirmation."""
        # Always confirm these operations
        if operation.operation in (OperationType.UNION, OperationType.DISSOLVE):
            return True

        # Confirm large operations
        if source_count > 100:
            return True

        # Confirm large buffers
        if operation.operation == OperationType.BUFFER:
            from app.schemas.operation import BufferParameters
            params = operation.parameters
            if isinstance(params, BufferParameters):
                if params.distance.to_meters() > 5000:
                    return True

        return False

    def _generate_description(
        self,
        operation: OperationIntent,
        source_count: int,
    ) -> str:
        """Generate human-readable description."""
        op = operation.operation.value
        layer = operation.source_layer

        descriptions = {
            "buffer": f"Create buffer zones around {source_count} {layer} features",
            "union": f"Merge {source_count} {layer} features into one geometry",
            "intersection": f"Find overlapping areas between {layer} and target layer",
            "centroid": f"Calculate center points for {source_count} {layer} features",
            "area": f"Calculate area for {source_count} {layer} features",
            "length": f"Calculate length for {source_count} {layer} features",
            "dissolve": f"Merge {source_count} {layer} features by common attribute",
            "clip": f"Clip {source_count} {layer} features to boundary",
            "difference": f"Subtract geometry from {source_count} {layer} features",
            "convex_hull": f"Create convex hull for {source_count} {layer} features",
        }

        return descriptions.get(op, f"Execute {op} on {source_count} {layer} features")

    async def _generate_explanation(
        self,
        query: str,
        intent: OperationIntent,
        result_count: int,
    ) -> str:
        """Generate natural language explanation."""
        try:
            return await self.parser.generate_explanation(
                query,
                intent.operation.value,
                result_count,
                intent.source_layer,
            )
        except Exception as e:
            logger.warning(f"Failed to generate explanation: {e}")
            return f"Completed {intent.operation.value} operation with {result_count} results."

    async def _generate_suggestions(
        self,
        query: str,
        intent: OperationIntent,
        result_count: int,
    ) -> list[str]:
        """Generate follow-up suggestions."""
        try:
            return await self.parser.generate_suggestions(
                query,
                intent.operation.value,
                intent.source_layer,
                result_count,
            )
        except Exception as e:
            logger.warning(f"Failed to generate suggestions: {e}")
            return ["Export results", "Use in another operation"]


@lru_cache(maxsize=1)
def get_operation_executor() -> OperationExecutor:
    """Get or create the OperationExecutor singleton."""
    parser = get_operation_parser()
    security_guard = get_operation_security_guard()
    sql_builder = OperationSQLBuilder(security_guard)
    result_manager = get_result_manager()
    reference_resolver = ReferenceResolver(result_manager)

    return OperationExecutor(
        parser=parser,
        sql_builder=sql_builder,
        security_guard=security_guard,
        result_manager=result_manager,
        reference_resolver=reference_resolver,
    )
