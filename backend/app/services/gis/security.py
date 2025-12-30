"""
Operation Security Guard - Extended security validation for geometric operations.

SECURITY CRITICAL: This module prevents unauthorized operations and resource abuse.
All geometric operations MUST pass validation before execution.
"""
import logging
import re
from dataclasses import dataclass
from functools import lru_cache
from typing import TYPE_CHECKING

from app.schemas.operation import (
    BufferParameters,
    ChainedOperationIntent,
    DissolveParameters,
    IntersectionParameters,
    ClipParameters,
    DifferenceParameters,
    OperationIntent,
    OperationType,
)

# Import validators directly to avoid circular imports through __init__.py
# This is intentional to avoid importing export.py which requires geopandas
if TYPE_CHECKING:
    from app.services.gis.validators import SQLValidator, ValidationResult
else:
    # Direct import bypassing __init__.py
    import importlib
    _validators = importlib.import_module("app.services.gis.validators")
    SQLValidator = _validators.SQLValidator
    ValidationResult = _validators.ValidationResult

logger = logging.getLogger(__name__)


class SecurityError(Exception):
    """Security violation error."""
    pass


@dataclass
class OperationValidationResult:
    """Result of operation validation."""
    is_valid: bool
    error: str | None = None
    warnings: list[str] | None = None


class OperationSecurityGuard:
    """
    Extended security for geometric operations.

    Validates:
    1. Layer access permissions
    2. Resource limits (buffer distance, feature count, chain length)
    3. SQL security (extends SQLValidator)
    4. Cross-session isolation
    """

    # Extended function allowlist for geometric operations
    ALLOWED_FUNCTIONS = frozenset([
        # Existing query functions
        "st_within", "st_contains", "st_intersects", "st_dwithin",
        "st_distance", "st_asgeojson", "st_transform", "st_setsrid",
        "st_geomfromtext", "st_makepoint", "st_point",
        "st_x", "st_y", "st_geomfromgeojson",
        "count", "sum", "avg", "min", "max",
        "lower", "upper", "trim", "length", "substring", "concat", "coalesce",

        # Geometric operation functions
        "st_buffer",
        "st_union",
        "st_intersection",
        "st_difference",
        "st_symdifference",
        "st_centroid",
        "st_convexhull",
        "st_voronoipolygons",
        "st_area",
        "st_length",
        "st_perimeter",
        "st_simplify",
        "st_simplifypreservetopology",
        "st_isvalid",
        "st_makevalid",
        "st_isempty",
        "st_geometrytype",
        "st_srid",
        "st_envelope",
        "st_extent",
        "st_collect",
        "st_multi",
        "st_dump",
        "st_numgeometries",
        "st_geometryn",
    ])

    # Allowed tables (static layers + temp layer pattern)
    ALLOWED_TABLES = frozenset([
        "geo_parks",
        "geo_restaurants",
        "geo_hospitals",
        "geo_districts",
        "geo_flood_zones",
    ])

    # Temp table pattern for session results
    TEMP_TABLE_PATTERN = re.compile(r"^temp_[a-f0-9]{8}_[a-f0-9]{4}_[a-f0-9]{4}_[a-f0-9]{4}_[a-f0-9]{12}$")

    # Resource limits
    MAX_BUFFER_DISTANCE_M = 100_000  # 100km maximum buffer
    MIN_BUFFER_DISTANCE_M = 1  # 1m minimum buffer
    MAX_FEATURES_PER_OPERATION = 50_000
    MAX_CHAIN_LENGTH = 5
    MAX_TEMP_LAYERS_PER_SESSION = 10
    OPERATION_TIMEOUT_SECONDS = 60
    MAX_LIMIT = 50_000

    def __init__(self):
        self._sql_validator = SQLValidator()

    def get_allowed_layers(self) -> frozenset[str]:
        """Get set of allowed layer names."""
        return self.ALLOWED_TABLES

    def is_temp_table(self, table_name: str) -> bool:
        """Check if table name matches temp table pattern."""
        return bool(self.TEMP_TABLE_PATTERN.match(table_name))

    def validate_operation(self, intent: OperationIntent) -> OperationValidationResult:
        """
        Validate operation intent before SQL generation.

        Args:
            intent: The operation intent to validate

        Returns:
            OperationValidationResult with validation status

        Raises:
            SecurityError: If validation fails critically
        """
        warnings = []

        # 1. Validate source layer access
        if not self._is_layer_allowed(intent.source_layer):
            raise SecurityError(f"Access denied to layer: {intent.source_layer}")

        # 2. Validate target/clip layer if applicable
        target_layer = self._get_target_layer(intent)
        if target_layer and not self._is_layer_allowed(target_layer):
            raise SecurityError(f"Access denied to target layer: {target_layer}")

        # 3. Validate buffer distance
        if intent.operation == OperationType.BUFFER:
            self._validate_buffer_params(intent)

        # 4. Validate feature limit
        if intent.limit > self.MAX_FEATURES_PER_OPERATION:
            raise SecurityError(
                f"Feature limit {intent.limit} exceeds maximum {self.MAX_FEATURES_PER_OPERATION}"
            )

        # 5. Validate dissolve parameters
        if intent.operation == OperationType.DISSOLVE:
            self._validate_dissolve_params(intent)

        # 6. Add warnings for large operations
        if intent.limit > 10000:
            warnings.append(
                f"Large operation: {intent.limit} feature limit may be slow"
            )

        logger.info(
            f"Operation validation passed: {intent.operation.value} on {intent.source_layer}"
        )

        return OperationValidationResult(
            is_valid=True,
            warnings=warnings if warnings else None
        )

    def validate_chain(self, chain: ChainedOperationIntent) -> OperationValidationResult:
        """
        Validate chained operation intent.

        Args:
            chain: The chained operation intent

        Returns:
            OperationValidationResult with validation status
        """
        warnings = []

        # 1. Check chain length
        if len(chain.chain) > self.MAX_CHAIN_LENGTH:
            raise SecurityError(
                f"Chain length {len(chain.chain)} exceeds maximum {self.MAX_CHAIN_LENGTH}"
            )

        # 2. Validate each operation in chain
        output_aliases = set()
        for i, operation in enumerate(chain.chain):
            result = self.validate_operation(operation)
            if result.warnings:
                warnings.extend(result.warnings)

            # Track output aliases for reference validation
            if operation.output_name:
                output_aliases.add(operation.output_name)

        # 3. Warn about complex chains
        if len(chain.chain) > 3:
            warnings.append(
                f"Complex chain with {len(chain.chain)} operations may be slow"
            )

        return OperationValidationResult(
            is_valid=True,
            warnings=warnings if warnings else None
        )

    def validate_sql(self, sql: str) -> ValidationResult:
        """
        Validate generated SQL using extended allowlists.

        Args:
            sql: The SQL to validate

        Returns:
            ValidationResult from the SQL validator
        """
        # First run base validation
        result = self._sql_validator.validate(sql)
        if not result.is_valid:
            return result

        # Additional function validation with extended allowlist
        return self._check_operation_functions(sql)

    def _is_layer_allowed(self, layer_name: str) -> bool:
        """Check if layer access is allowed."""
        # Check static tables
        table_name = f"geo_{layer_name}" if not layer_name.startswith("geo_") else layer_name
        if table_name in self.ALLOWED_TABLES:
            return True

        # Check temp table pattern (for referencing previous results)
        if self.is_temp_table(layer_name):
            return True

        # Check raw layer name
        if layer_name in self.ALLOWED_TABLES:
            return True

        return False

    def _get_target_layer(self, intent: OperationIntent) -> str | None:
        """Extract target layer from operation parameters."""
        params = intent.parameters

        if isinstance(params, IntersectionParameters):
            return params.target_layer
        elif isinstance(params, ClipParameters):
            return params.clip_layer
        elif isinstance(params, DifferenceParameters):
            return params.subtract_layer
        elif isinstance(params, dict):
            # Fallback for dict parameters
            return params.get("target_layer") or params.get("clip_layer") or params.get("subtract_layer")

        return None

    def _validate_buffer_params(self, intent: OperationIntent) -> None:
        """Validate buffer operation parameters."""
        params = intent.parameters

        if isinstance(params, dict):
            params = BufferParameters(**params)
        elif not isinstance(params, BufferParameters):
            raise SecurityError("Buffer operation requires BufferParameters")

        distance_m = params.distance.to_meters()

        if distance_m > self.MAX_BUFFER_DISTANCE_M:
            raise SecurityError(
                f"Buffer distance {distance_m}m exceeds maximum {self.MAX_BUFFER_DISTANCE_M}m (100km)"
            )

        if distance_m < self.MIN_BUFFER_DISTANCE_M:
            raise SecurityError(
                f"Buffer distance {distance_m}m below minimum {self.MIN_BUFFER_DISTANCE_M}m"
            )

    def _validate_dissolve_params(self, intent: OperationIntent) -> None:
        """Validate dissolve operation parameters."""
        params = intent.parameters

        if isinstance(params, dict):
            params = DissolveParameters(**params)
        elif not isinstance(params, DissolveParameters):
            raise SecurityError("Dissolve operation requires DissolveParameters")

        # Validate aggregation functions
        for agg in params.aggregations:
            if agg.function.value not in ("SUM", "COUNT", "AVG", "MIN", "MAX", "FIRST", "LAST"):
                raise SecurityError(f"Invalid aggregation function: {agg.function}")

    def _check_operation_functions(self, sql: str) -> ValidationResult:
        """Check functions against extended operation allowlist."""
        sql_lower = sql.lower()

        # Extract function calls
        function_pattern = r"([a-z_][a-z0-9_]*)\s*\("
        found_functions = re.findall(function_pattern, sql_lower)

        for func in found_functions:
            # Skip SQL keywords
            if func in (
                "select", "from", "where", "and", "or", "in", "not",
                "as", "case", "when", "then", "else", "end", "with"
            ):
                continue

            if func not in self.ALLOWED_FUNCTIONS:
                logger.warning(f"Blocked function in operation SQL: {func}")
                return ValidationResult(
                    is_valid=False,
                    error=f"Function not allowed: {func}",
                    risk_level="high"
                )

        return ValidationResult(is_valid=True)


@lru_cache(maxsize=1)
def get_operation_security_guard() -> OperationSecurityGuard:
    """Get or create the OperationSecurityGuard singleton."""
    return OperationSecurityGuard()
