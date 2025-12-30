"""
Unit tests for IntentClassifier.

Tests classification of user input into:
- Query (read-only)
- Operation (geometric transformation)
- Chain (multi-step)
"""
import importlib.util
from pathlib import Path

import pytest

# Direct import to avoid services __init__.py chain
backend_path = Path(__file__).parent.parent.parent.parent
spec = importlib.util.spec_from_file_location(
    "classifier_direct",
    backend_path / "app" / "services" / "llm" / "classifier.py"
)
classifier_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(classifier_module)

IntentClassifier = classifier_module.IntentClassifier
IntentType = classifier_module.IntentType


@pytest.fixture
def classifier():
    """Create classifier instance."""
    return IntentClassifier()


# =============================================================================
# Query Classification Tests
# =============================================================================

class TestQueryClassification:
    """Tests for query intent classification."""

    def test_show_all_is_query(self, classifier):
        """'Show all' should be classified as query."""
        assert classifier.classify("Show all parks") == IntentType.QUERY

    def test_find_is_query(self, classifier):
        """'Find' should be classified as query."""
        assert classifier.classify("Find restaurants near Central Park") == IntentType.QUERY

    def test_list_is_query(self, classifier):
        """'List' should be classified as query."""
        assert classifier.classify("List all hospitals") == IntentType.QUERY

    def test_what_is_query(self, classifier):
        """'What' questions should be queries."""
        assert classifier.classify("What restaurants have high ratings?") == IntentType.QUERY

    def test_how_many_is_query(self, classifier):
        """'How many' should be query."""
        assert classifier.classify("How many parks are in Manhattan?") == IntentType.QUERY

    def test_where_is_query(self, classifier):
        """'Where' should be query."""
        assert classifier.classify("Where is the nearest hospital?") == IntentType.QUERY


# =============================================================================
# Operation Classification Tests
# =============================================================================

class TestOperationClassification:
    """Tests for operation intent classification."""

    def test_create_buffer_is_operation(self, classifier):
        """'Create buffer' should be operation."""
        assert classifier.classify("Create a 500m buffer around hospitals") == IntentType.OPERATION

    def test_buffer_alone_is_operation(self, classifier):
        """'Buffer' alone should be operation."""
        assert classifier.classify("Buffer all parks by 1km") == IntentType.OPERATION

    def test_merge_is_operation(self, classifier):
        """'Merge' should be operation."""
        assert classifier.classify("Merge all flood zones") == IntentType.OPERATION

    def test_combine_is_operation(self, classifier):
        """'Combine' should be operation."""
        assert classifier.classify("Combine parks into one polygon") == IntentType.OPERATION

    def test_calculate_area_is_operation(self, classifier):
        """'Calculate area' should be operation."""
        assert classifier.classify("Calculate the area of each park") == IntentType.OPERATION

    def test_find_overlap_is_operation(self, classifier):
        """'Find overlap' should be operation."""
        assert classifier.classify("Find where parks overlap flood zones") == IntentType.OPERATION

    def test_clip_is_operation(self, classifier):
        """'Clip' should be operation."""
        assert classifier.classify("Clip restaurants to downtown district") == IntentType.OPERATION

    def test_dissolve_is_operation(self, classifier):
        """'Dissolve' should be operation."""
        assert classifier.classify("Dissolve districts by county") == IntentType.OPERATION

    def test_centroid_is_operation(self, classifier):
        """'Center' should be operation."""
        assert classifier.classify("Find the center of each district") == IntentType.OPERATION


# =============================================================================
# Chain Classification Tests
# =============================================================================

class TestChainClassification:
    """Tests for chained operation classification."""

    def test_buffer_then_find_is_chain(self, classifier):
        """'Buffer then find' should be chain."""
        result = classifier.classify("Buffer hospitals by 1km then find restaurants in those areas")
        assert result == IntentType.CHAIN

    def test_first_then_is_chain(self, classifier):
        """'First... then...' should be chain."""
        result = classifier.classify("First merge all parks, then calculate total area")
        assert result == IntentType.CHAIN

    def test_and_then_is_chain(self, classifier):
        """'And then' should indicate chain."""
        result = classifier.classify("Create buffer around schools and then show restaurants")
        assert result == IntentType.CHAIN

    def test_use_those_is_chain(self, classifier):
        """'Use those' should indicate chain."""
        result = classifier.classify("Buffer hospitals, then use those to find nearby restaurants")
        assert result == IntentType.CHAIN


# =============================================================================
# Likely Operation Tests
# =============================================================================

class TestLikelyOperation:
    """Tests for likely operation type guessing."""

    def test_likely_buffer(self, classifier):
        """Should identify buffer operation."""
        assert classifier.get_likely_operation("Create 500m buffer around hospitals") == "buffer"

    def test_likely_union(self, classifier):
        """Should identify union operation."""
        assert classifier.get_likely_operation("Merge all parks together") == "union"

    def test_likely_intersection(self, classifier):
        """Should identify intersection operation."""
        assert classifier.get_likely_operation("Find overlap between parks and flood zones") == "intersection"

    def test_likely_area(self, classifier):
        """Should identify area operation."""
        assert classifier.get_likely_operation("Calculate the area of each park") == "area"

    def test_likely_centroid(self, classifier):
        """Should identify centroid operation."""
        assert classifier.get_likely_operation("Find the center point of districts") == "centroid"

    def test_likely_clip(self, classifier):
        """Should identify clip operation."""
        assert classifier.get_likely_operation("Clip roads to boundary") == "clip"

    def test_likely_dissolve(self, classifier):
        """Should identify dissolve operation."""
        assert classifier.get_likely_operation("Dissolve by county") == "dissolve"

    def test_no_likely_operation(self, classifier):
        """Query without clear operation should return None."""
        assert classifier.get_likely_operation("Show all parks") is None


# =============================================================================
# Follow-up Detection Tests
# =============================================================================

class TestFollowUpDetection:
    """Tests for follow-up query detection."""

    def test_those_is_followup(self, classifier):
        """'Those' indicates follow-up."""
        assert classifier.is_follow_up("Show those on the map") is True

    def test_them_is_followup(self, classifier):
        """'Them' indicates follow-up."""
        assert classifier.is_follow_up("Filter them by rating") is True

    def test_the_results_is_followup(self, classifier):
        """'The results' indicates follow-up."""
        assert classifier.is_follow_up("Export the results") is True

    def test_now_is_followup(self, classifier):
        """'Now' can indicate follow-up."""
        assert classifier.is_follow_up("Now calculate the area") is True

    def test_new_query_not_followup(self, classifier):
        """Fresh query should not be follow-up."""
        assert classifier.is_follow_up("Show all parks in Manhattan") is False


# =============================================================================
# Edge Cases
# =============================================================================

class TestEdgeCases:
    """Tests for edge cases and ambiguous inputs."""

    def test_empty_string(self, classifier):
        """Empty string should default to query."""
        assert classifier.classify("") == IntentType.QUERY

    def test_ambiguous_defaults_to_query(self, classifier):
        """Ambiguous input should default to query."""
        assert classifier.classify("parks") == IntentType.QUERY

    def test_mixed_keywords(self, classifier):
        """When both query and operation keywords present, operation wins."""
        # "Create buffer" should win over "show"
        result = classifier.classify("Create buffer around parks and show results")
        assert result == IntentType.OPERATION

    def test_case_insensitive(self, classifier):
        """Classification should be case-insensitive."""
        assert classifier.classify("CREATE BUFFER around parks") == IntentType.OPERATION
        assert classifier.classify("SHOW all parks") == IntentType.QUERY
