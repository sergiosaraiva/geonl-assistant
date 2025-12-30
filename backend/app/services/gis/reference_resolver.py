"""
Reference Resolver - Resolves references to temporary layers in queries/operations.

Handles $layer_name references in:
- spatial_relation.reference fields
- source_layer fields in chained operations
"""
import logging
import re
from typing import TYPE_CHECKING, Union

from app.schemas.operation import (
    ChainedOperationIntent,
    IntersectionParameters,
    ClipParameters,
    DifferenceParameters,
    OperationIntent,
)
from app.schemas.query import QueryIntent

if TYPE_CHECKING:
    from app.services.gis.result_manager import ResultManager

logger = logging.getLogger(__name__)


class ReferenceError(Exception):
    """Error resolving layer references."""
    pass


class ReferenceResolver:
    """
    Resolves references to temporary layers in queries/operations.

    Handles $-prefixed layer names that refer to previous operation results.
    Example: "find restaurants within $hospital_buffers"
    """

    # Pattern to find $-prefixed references
    REFERENCE_PATTERN = re.compile(r"\$([a-zA-Z_][a-zA-Z0-9_]*)")

    def __init__(self, result_manager: "ResultManager"):
        """
        Initialize resolver with result manager.

        Args:
            result_manager: The result manager for accessing temp layers
        """
        self.result_manager = result_manager

    def resolve_query(
        self,
        intent: QueryIntent,
        session_id: str,
    ) -> QueryIntent:
        """
        Resolve layer references in a QueryIntent.

        Checks spatial_relation.reference_layer for $-prefixed names
        and resolves them to actual temp layer references.

        Args:
            intent: The query intent to resolve
            session_id: The session ID for looking up layers

        Returns:
            Modified QueryIntent with resolved references

        Raises:
            ReferenceError: If a referenced layer doesn't exist
        """
        if not intent.spatial_relation:
            return intent

        ref_layer = intent.spatial_relation.reference_layer

        # Check if it's a temp layer reference
        if ref_layer.startswith("$"):
            layer_name = ref_layer[1:]  # Remove $
            temp_layer = self.result_manager.get_layer_by_name(session_id, layer_name)

            if not temp_layer:
                available = self._get_available_layer_names(session_id)
                raise ReferenceError(
                    f"Layer '${layer_name}' not found. "
                    f"Available: {', '.join(available) if available else 'none'}"
                )

            # Mark as temp layer reference for query builder
            # The query builder will need to handle this specially
            logger.info(f"Resolved ${layer_name} to temp layer {temp_layer.layer_id}")

            # Return modified intent with resolved reference
            # For now, we mark the reference layer with special prefix
            new_spatial = intent.spatial_relation.model_copy()
            new_spatial.reference_layer = f"__temp__{temp_layer.layer_id}"

            return intent.model_copy(update={"spatial_relation": new_spatial})

        return intent

    def resolve_operation(
        self,
        intent: OperationIntent,
        session_id: str,
    ) -> OperationIntent:
        """
        Resolve layer references in an OperationIntent.

        Checks source_layer and operation parameters for $-prefixed names.

        Args:
            intent: The operation intent to resolve
            session_id: The session ID

        Returns:
            Modified OperationIntent with resolved references

        Raises:
            ReferenceError: If a referenced layer doesn't exist
        """
        updates = {}

        # Check source_layer
        if intent.source_layer.startswith("$"):
            resolved = self._resolve_layer_reference(
                intent.source_layer, session_id
            )
            updates["source_layer"] = resolved

        # Check parameters for target/clip layers
        params = intent.parameters
        if isinstance(params, IntersectionParameters):
            if params.target_layer.startswith("$"):
                resolved = self._resolve_layer_reference(
                    params.target_layer, session_id
                )
                params = params.model_copy(update={"target_layer": resolved})
                updates["parameters"] = params

        elif isinstance(params, ClipParameters):
            if params.clip_layer.startswith("$"):
                resolved = self._resolve_layer_reference(
                    params.clip_layer, session_id
                )
                params = params.model_copy(update={"clip_layer": resolved})
                updates["parameters"] = params

        elif isinstance(params, DifferenceParameters):
            if params.subtract_layer.startswith("$"):
                resolved = self._resolve_layer_reference(
                    params.subtract_layer, session_id
                )
                params = params.model_copy(update={"subtract_layer": resolved})
                updates["parameters"] = params

        if updates:
            return intent.model_copy(update=updates)

        return intent

    def resolve_chain(
        self,
        chain: ChainedOperationIntent,
        session_id: str,
    ) -> ChainedOperationIntent:
        """
        Resolve references in a chained operation.

        Handles both external temp layer references and internal
        references between chain steps (output_alias -> source).

        Args:
            chain: The chained operation intent
            session_id: The session ID

        Returns:
            Modified ChainedOperationIntent with resolved references
        """
        resolved_chain = []
        # Track output aliases defined in this chain
        chain_aliases: dict[str, int] = {}

        for i, op in enumerate(chain.chain):
            # Track output alias
            if op.output_name:
                chain_aliases[f"${op.output_name}"] = i

            # Resolve external references
            resolved_op = self.resolve_operation(op, session_id)

            # Check for chain-internal references
            if resolved_op.source_layer.startswith("$"):
                ref = f"${resolved_op.source_layer[1:]}"  # Normalize
                if ref in chain_aliases:
                    # Internal chain reference - mark for CTE handling
                    step_idx = chain_aliases[ref]
                    resolved_op = resolved_op.model_copy(
                        update={"source_layer": f"__step_{step_idx}__"}
                    )

            resolved_chain.append(resolved_op)

        return ChainedOperationIntent(chain=resolved_chain)

    def _resolve_layer_reference(
        self,
        ref: str,
        session_id: str,
    ) -> str:
        """
        Resolve a single layer reference.

        Args:
            ref: The $-prefixed layer reference
            session_id: The session ID

        Returns:
            Resolved layer identifier

        Raises:
            ReferenceError: If layer not found
        """
        if not ref.startswith("$"):
            return ref

        layer_name = ref[1:]
        temp_layer = self.result_manager.get_layer_by_name(session_id, layer_name)

        if not temp_layer:
            available = self._get_available_layer_names(session_id)
            raise ReferenceError(
                f"Layer '${layer_name}' not found. "
                f"Available: {', '.join(available) if available else 'none'}"
            )

        logger.info(f"Resolved ${layer_name} to temp layer {temp_layer.layer_id}")

        # Return with special prefix for temp layer handling
        return f"__temp__{temp_layer.layer_id}"

    def _get_available_layer_names(self, session_id: str) -> list[str]:
        """Get list of available temp layer names for error messages."""
        layers = self.result_manager.get_session_layers(session_id)
        return [f"${layer.name}" for layer in layers]

    def has_references(
        self,
        intent: Union[QueryIntent, OperationIntent, ChainedOperationIntent],
    ) -> bool:
        """
        Check if intent contains any $-prefixed references.

        Args:
            intent: The intent to check

        Returns:
            True if contains references
        """
        intent_json = intent.model_dump_json()
        return bool(self.REFERENCE_PATTERN.search(intent_json))

    def find_references(
        self,
        intent: Union[QueryIntent, OperationIntent, ChainedOperationIntent],
    ) -> list[str]:
        """
        Find all $-prefixed references in an intent.

        Args:
            intent: The intent to scan

        Returns:
            List of reference names (without $ prefix)
        """
        intent_json = intent.model_dump_json()
        matches = self.REFERENCE_PATTERN.findall(intent_json)
        return list(set(matches))  # Unique
