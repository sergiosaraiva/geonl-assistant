"""
Intent Classifier - Quick classification of user input before LLM parsing.

Classifies user requests as:
- QUERY: Read-only data retrieval
- OPERATION: Geometric transformation
- CHAIN: Multi-step operation
- CLARIFICATION: Need more info
- UNSUPPORTED: Cannot process
"""
import re
from enum import Enum


class IntentType(str, Enum):
    """Types of user intents."""
    QUERY = "query"  # Read-only data retrieval
    OPERATION = "operation"  # Geometric transformation
    CHAIN = "chain"  # Multi-step operation
    CLARIFICATION = "clarification"  # Need more info
    UNSUPPORTED = "unsupported"  # Cannot process


class IntentClassifier:
    """
    Classifies user input as query vs operation.

    Uses keyword matching for quick pre-classification before LLM parsing.
    This helps route to the appropriate parser and prompt.
    """

    # Keywords that strongly indicate an OPERATION
    OPERATION_KEYWORDS = frozenset([
        # Buffer indicators
        "buffer", "zone around", "radius around", "expand by", "grow by",
        "create buffer", "make buffer", "add buffer",
        # Union indicators
        "merge", "combine", "union", "join together", "consolidate",
        "merge all", "combine all", "unify",
        # Intersection indicators
        "overlap", "intersection", "common area", "shared area",
        "where meet", "find overlap", "overlapping",
        # Centroid indicators
        "center", "centroid", "middle point", "center point",
        "find center", "calculate center",
        # Measurement indicators - note: single word "area" is not included
        # to avoid false positives with "in the area"
        "calculate area", "measure area", "how big", "total area",
        "the area of",  # Captures "calculate the area of"
        "calculate length", "how long", "measure length",
        "calculate perimeter", "perimeter of",
        # Dissolve indicators
        "dissolve", "merge by", "group and combine", "combine by",
        "aggregate by", "group and merge",
        # Clip indicators
        "clip", "cut to", "trim to", "extract within", "crop to",
        # Difference indicators
        "subtract", "remove from", "exclude", "difference", "minus",
        # Convex hull indicators
        "convex hull", "bounding polygon", "enclosing polygon",
    ])

    # Keywords that indicate a QUERY (read-only)
    QUERY_KEYWORDS = frozenset([
        "show", "find", "list", "get", "display", "what", "view",
        "where is", "which", "how many", "count", "search",
        "locate", "identify", "see", "retrieve",
    ])

    # Patterns for chained operations
    CHAIN_PATTERNS = [
        r"buffer.*then",
        r"merge.*then",
        r"create.*then find",
        r"calculate.*then",
        r"first.*then",
        r"after.*find",
        r"and then",
        r"use (those|them|it|that|the result)",
    ]

    def __init__(self):
        self._chain_regexes = [
            re.compile(pattern, re.IGNORECASE)
            for pattern in self.CHAIN_PATTERNS
        ]

    def classify(self, text: str) -> IntentType:
        """
        Quick classification before LLM parsing.

        This is a heuristic-based classification that helps:
        1. Route to the appropriate LLM prompt
        2. Set expectations for the response format
        3. Optimize token usage

        Args:
            text: The user's input text

        Returns:
            IntentType indicating the likely intent
        """
        text_lower = text.lower()

        # Check for chain patterns first
        for regex in self._chain_regexes:
            if regex.search(text_lower):
                return IntentType.CHAIN

        # Count keyword matches
        operation_score = self._count_keyword_matches(text_lower, self.OPERATION_KEYWORDS)
        query_score = self._count_keyword_matches(text_lower, self.QUERY_KEYWORDS)

        # Apply scoring weights
        # Operation keywords are more specific, so weight them higher
        if operation_score > 0 and operation_score >= query_score:
            return IntentType.OPERATION
        elif query_score > 0:
            return IntentType.QUERY
        else:
            # Default to query - let LLM decide
            return IntentType.QUERY

    def _count_keyword_matches(self, text: str, keywords: frozenset[str]) -> int:
        """Count how many keywords appear in the text."""
        return sum(1 for kw in keywords if kw in text)

    def get_likely_operation(self, text: str) -> str | None:
        """
        Guess the likely operation type based on keywords.

        This is used to provide better context to the LLM.

        Args:
            text: The user's input text

        Returns:
            Likely operation type or None if uncertain
        """
        text_lower = text.lower()

        operation_hints = {
            "buffer": ["buffer", "zone around", "radius", "expand"],
            "union": ["merge", "combine", "union", "consolidate"],
            "intersection": ["overlap", "intersection", "common area", "intersect"],
            "centroid": ["center", "centroid", "middle point"],
            "area": ["calculate area", "measure area", "how big", "total area", "area of"],
            "length": ["calculate length", "how long", "perimeter", "length of"],
            "dissolve": ["dissolve", "merge by", "group and combine", "aggregate by"],
            "clip": ["clip", "cut to", "trim to", "crop"],
            "difference": ["subtract", "remove", "exclude", "difference", "minus"],
            "convex_hull": ["convex hull", "bounding polygon", "enclosing"],
        }

        for op_type, hints in operation_hints.items():
            if any(hint in text_lower for hint in hints):
                return op_type

        return None

    def is_follow_up(self, text: str) -> bool:
        """
        Check if text appears to be a follow-up to previous results.

        Args:
            text: The user's input text

        Returns:
            True if this seems to be a follow-up query
        """
        follow_up_patterns = [
            r"\bthose\b",
            r"\bthem\b",
            r"\bthese\b",
            r"\bthe results?\b",
            r"\bthe ones?\b",
            r"\bit\b",
            r"\bthat\b",
            r"\bthe same\b",
            r"\bnow\b",
            r"\balso\b",
            r"\btoo\b",
            r"\bas well\b",
        ]

        text_lower = text.lower()
        return any(re.search(pattern, text_lower) for pattern in follow_up_patterns)
