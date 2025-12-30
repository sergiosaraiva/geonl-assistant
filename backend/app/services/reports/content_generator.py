"""
LLM-powered content generation for reports.

Generates professional report content using GPT-4 for:
- Executive summaries
- Detailed analyses
- Presentation slides
- Web report content
"""
import json
import logging
import time
from functools import lru_cache
from typing import Any

from openai import AsyncOpenAI, OpenAIError

from app.core.config import settings
from app.core.metrics import record_llm_usage
from app.services.reports.prompts import (
    DETAILED_ANALYSIS_PROMPT,
    DETAILED_ANALYSIS_SYSTEM,
    EXECUTIVE_SUMMARY_PROMPT,
    EXECUTIVE_SUMMARY_SYSTEM,
    PRESENTATION_PROMPT,
    PRESENTATION_SYSTEM,
    RECOMMENDATIONS_PROMPT,
    WEB_REPORT_PROMPT,
    format_user_prompt_section,
)

logger = logging.getLogger(__name__)


class ContentGenerationError(Exception):
    """Raised when content generation fails."""

    pass


class ContentGenerator:
    """Generate report content using LLM."""

    def __init__(self):
        self.client = AsyncOpenAI(api_key=settings.openai_api_key)
        self.model = settings.openai_model

    async def _call_llm(
        self,
        system_prompt: str,
        user_prompt: str,
        operation: str,
        temperature: float = 0.3,
        max_tokens: int = 2000,
    ) -> str:
        """
        Make an LLM API call with error handling and metrics.

        Args:
            system_prompt: System message for the LLM
            user_prompt: User message for the LLM
            operation: Name of the operation for metrics
            temperature: LLM temperature (0-1)
            max_tokens: Maximum tokens in response

        Returns:
            LLM response text

        Raises:
            ContentGenerationError: If the API call fails
        """
        start_time = time.time()
        success = False
        response = None

        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=temperature,
                max_tokens=max_tokens,
            )

            success = True
            return response.choices[0].message.content or ""

        except OpenAIError as e:
            logger.error(f"LLM API call failed for {operation}: {e}")
            raise ContentGenerationError(f"Failed to generate content: {e}") from e

        finally:
            # Record LLM usage metrics
            duration = time.time() - start_time
            if response and response.usage:
                try:
                    record_llm_usage(
                        model=self.model,
                        operation=f"report_{operation}",
                        prompt_tokens=int(response.usage.prompt_tokens or 0),
                        completion_tokens=int(response.usage.completion_tokens or 0),
                        duration_seconds=duration,
                        success=success,
                    )
                except (TypeError, ValueError):
                    pass

    def _extract_sample_data(
        self,
        geojson: dict[str, Any] | None,
        max_samples: int = 5,
    ) -> list[dict]:
        """Extract sample feature properties from GeoJSON."""
        if not geojson or "features" not in geojson:
            return []

        samples = []
        for feature in geojson.get("features", [])[:max_samples]:
            props = feature.get("properties", {})
            # Remove internal fields and geometry
            clean_props = {
                k: v
                for k, v in props.items()
                if not k.startswith("_") and v is not None and k != "geom"
            }
            samples.append(clean_props)

        return samples

    def _calculate_statistics(self, geojson: dict[str, Any] | None) -> dict:
        """Calculate basic statistics from GeoJSON features."""
        if not geojson or "features" not in geojson:
            return {"total_count": 0}

        features = geojson.get("features", [])
        stats = {"total_count": len(features)}

        if not features:
            return stats

        # Find numeric columns and calculate stats
        sample_props = features[0].get("properties", {})
        for key, value in sample_props.items():
            if isinstance(value, (int, float)) and not key.startswith("_"):
                values = [
                    f.get("properties", {}).get(key)
                    for f in features
                    if f.get("properties", {}).get(key) is not None
                    and isinstance(f.get("properties", {}).get(key), (int, float))
                ]
                if values:
                    stats[f"{key}_min"] = min(values)
                    stats[f"{key}_max"] = max(values)
                    stats[f"{key}_avg"] = round(sum(values) / len(values), 2)

        return stats

    def _parse_json_response(self, response: str, fallback: Any) -> Any:
        """Parse JSON response from LLM, with fallback for invalid JSON."""
        # Try to extract JSON from markdown code blocks
        if "```json" in response:
            start = response.find("```json") + 7
            end = response.find("```", start)
            if end > start:
                response = response[start:end].strip()
        elif "```" in response:
            start = response.find("```") + 3
            end = response.find("```", start)
            if end > start:
                response = response[start:end].strip()

        try:
            return json.loads(response)
        except json.JSONDecodeError:
            logger.warning(f"Failed to parse LLM response as JSON: {response[:200]}...")
            return fallback

    async def generate_executive_summary(
        self,
        title: str,
        query_context: dict[str, Any],
        geojson: dict[str, Any] | None,
        natural_language_prompt: str | None = None,
    ) -> dict[str, Any]:
        """
        Generate executive summary content.

        Args:
            title: Report title
            query_context: Context from the query/workflow
            geojson: Query results as GeoJSON
            natural_language_prompt: Optional user prompt

        Returns:
            Dict with summary, key_findings, recommendations, metrics
        """
        feature_count = len(geojson.get("features", [])) if geojson else 0
        sample_data = self._extract_sample_data(geojson, max_samples=5)

        prompt = EXECUTIVE_SUMMARY_PROMPT.format(
            title=title,
            query_context=json.dumps(query_context, indent=2, default=str),
            feature_count=feature_count,
            sample_data=json.dumps(sample_data, indent=2, default=str),
            user_prompt_section=format_user_prompt_section(natural_language_prompt),
        )

        response = await self._call_llm(
            system_prompt=EXECUTIVE_SUMMARY_SYSTEM,
            user_prompt=prompt,
            operation="executive_summary",
            max_tokens=1500,
        )

        fallback = {
            "summary": f"Analysis of {feature_count} features for {title}.",
            "key_findings": [f"Found {feature_count} features matching criteria."],
            "recommendations": ["Review the results and consider further analysis."],
            "metrics": {"total_features": feature_count},
        }

        return self._parse_json_response(response, fallback)

    async def generate_detailed_analysis(
        self,
        title: str,
        query_context: dict[str, Any],
        geojson: dict[str, Any] | None,
        workflow_steps: list[dict] | None = None,
    ) -> dict[str, Any]:
        """
        Generate detailed analysis content.

        Args:
            title: Report title
            query_context: Context from the query/workflow
            geojson: Query results as GeoJSON
            workflow_steps: Steps from workflow execution

        Returns:
            Dict with methodology, findings, analysis, conclusions, recommendations
        """
        feature_count = len(geojson.get("features", [])) if geojson else 0
        sample_data = self._extract_sample_data(geojson, max_samples=10)
        stats = self._calculate_statistics(geojson)

        prompt = DETAILED_ANALYSIS_PROMPT.format(
            title=title,
            query_context=json.dumps(query_context, indent=2, default=str),
            feature_count=feature_count,
            sample_data=json.dumps(sample_data, indent=2, default=str),
            statistics=json.dumps(stats, indent=2, default=str),
            workflow_steps=json.dumps(workflow_steps, indent=2, default=str)
            if workflow_steps
            else "N/A",
        )

        response = await self._call_llm(
            system_prompt=DETAILED_ANALYSIS_SYSTEM,
            user_prompt=prompt,
            operation="detailed_analysis",
            max_tokens=3000,
        )

        fallback = {
            "methodology": "Spatial analysis using PostGIS queries.",
            "data_description": f"Analysis of {feature_count} features.",
            "findings": {
                "primary": f"Found {feature_count} features matching criteria.",
                "spatial_patterns": "Spatial patterns identified in the data.",
                "statistical": f"Total count: {feature_count}",
            },
            "analysis": "Further analysis recommended.",
            "limitations": "Results are based on available data.",
            "conclusions": "See findings for details.",
            "recommendations": [],
        }

        return self._parse_json_response(response, fallback)

    async def generate_presentation_content(
        self,
        title: str,
        query_context: dict[str, Any],
        geojson: dict[str, Any] | None,
        num_slides: int = 10,
    ) -> list[dict[str, Any]]:
        """
        Generate presentation slide content.

        Args:
            title: Presentation title
            query_context: Context from the query/workflow
            geojson: Query results as GeoJSON
            num_slides: Target number of slides

        Returns:
            List of slide dicts with title, bullets, notes, layout
        """
        feature_count = len(geojson.get("features", [])) if geojson else 0
        stats = self._calculate_statistics(geojson)

        prompt = PRESENTATION_PROMPT.format(
            title=title,
            query_context=json.dumps(query_context, indent=2, default=str),
            feature_count=feature_count,
            statistics=json.dumps(stats, indent=2, default=str),
            num_slides=num_slides,
        )

        response = await self._call_llm(
            system_prompt=PRESENTATION_SYSTEM,
            user_prompt=prompt,
            operation="presentation",
            max_tokens=2500,
        )

        fallback = [
            {
                "slide_number": 1,
                "title": title,
                "layout": "title",
                "bullets": [],
                "notes": "Title slide",
                "visualization": "none",
            },
            {
                "slide_number": 2,
                "title": "Summary",
                "layout": "content",
                "bullets": [f"Analyzed {feature_count} features", "See map for details"],
                "notes": "Executive summary of findings",
                "visualization": "none",
            },
        ]

        result = self._parse_json_response(response, fallback)
        return result if isinstance(result, list) else fallback

    async def generate_web_report_content(
        self,
        title: str,
        query_context: dict[str, Any],
        geojson: dict[str, Any] | None,
    ) -> dict[str, Any]:
        """
        Generate content for an interactive web report.

        Args:
            title: Report title
            query_context: Context from the query/workflow
            geojson: Query results as GeoJSON

        Returns:
            Dict with hero, summary, findings, etc.
        """
        feature_count = len(geojson.get("features", [])) if geojson else 0
        stats = self._calculate_statistics(geojson)

        prompt = WEB_REPORT_PROMPT.format(
            title=title,
            query_context=json.dumps(query_context, indent=2, default=str),
            feature_count=feature_count,
            statistics=json.dumps(stats, indent=2, default=str),
        )

        response = await self._call_llm(
            system_prompt=EXECUTIVE_SUMMARY_SYSTEM,
            user_prompt=prompt,
            operation="web_report",
            max_tokens=2000,
        )

        fallback = {
            "hero": {
                "title": title,
                "subtitle": f"Analysis of {feature_count} features",
            },
            "summary": {
                "content": f"This report analyzes {feature_count} geographic features.",
                "highlights": [
                    {
                        "label": "Total Features",
                        "value": str(feature_count),
                        "description": "Features analyzed",
                    }
                ],
            },
            "map_description": "The map shows the geographic distribution of analyzed features.",
            "findings": [
                {
                    "title": "Analysis Complete",
                    "content": f"Found {feature_count} features matching criteria.",
                    "icon": "chart",
                }
            ],
            "methodology": "Spatial analysis using PostGIS queries.",
            "data_source": "User-provided GeoJSON data.",
            "footer": {
                "generated_date": "Generated by GeoNL Assistant",
                "disclaimer": "Results based on provided data.",
            },
        }

        return self._parse_json_response(response, fallback)

    async def generate_recommendations(
        self,
        context: dict[str, Any],
        findings: dict[str, Any],
        statistics: dict[str, Any],
    ) -> list[dict[str, Any]]:
        """
        Generate recommendations based on analysis results.

        Args:
            context: Analysis context
            findings: Key findings
            statistics: Calculated statistics

        Returns:
            List of recommendation dicts
        """
        prompt = RECOMMENDATIONS_PROMPT.format(
            context=json.dumps(context, indent=2, default=str),
            findings=json.dumps(findings, indent=2, default=str),
            statistics=json.dumps(statistics, indent=2, default=str),
        )

        response = await self._call_llm(
            system_prompt=DETAILED_ANALYSIS_SYSTEM,
            user_prompt=prompt,
            operation="recommendations",
            max_tokens=1500,
        )

        fallback = [
            {
                "title": "Review Results",
                "description": "Carefully review the analysis results and consider next steps.",
                "priority": "medium",
                "category": "operational",
                "rationale": "Standard follow-up action.",
                "next_steps": ["Review data", "Validate findings"],
                "metrics": "Completion of review",
            }
        ]

        result = self._parse_json_response(response, fallback)
        return result if isinstance(result, list) else fallback


@lru_cache(maxsize=1)
def get_content_generator() -> ContentGenerator:
    """Get or create the ContentGenerator singleton."""
    return ContentGenerator()
