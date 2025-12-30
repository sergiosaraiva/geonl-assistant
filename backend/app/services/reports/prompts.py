"""
LLM prompts for report content generation.

These prompts are designed to generate professional, structured content
for GIS analysis reports in various formats.
"""

# =============================================================================
# System Prompts
# =============================================================================

EXECUTIVE_SUMMARY_SYSTEM = """You are a professional GIS analyst writing executive reports.
Your summaries are clear, concise, and focused on business value.
You emphasize actionable insights and key findings that drive decisions."""

DETAILED_ANALYSIS_SYSTEM = """You are a senior GIS analyst writing comprehensive technical reports.
You provide thorough methodology explanations, detailed findings, and data-driven conclusions.
Your analysis considers spatial patterns, statistical relationships, and data quality."""

PRESENTATION_SYSTEM = """You are creating a professional presentation for business stakeholders.
Your slides are visually organized with concise bullet points and clear messaging.
Each slide has a clear purpose and contributes to the overall narrative."""

# =============================================================================
# Executive Summary Prompts
# =============================================================================

EXECUTIVE_SUMMARY_PROMPT = """
Generate an executive summary for a GIS spatial analysis report.

Report Title: {title}

Query Context:
{query_context}

Results: {feature_count} features found

Sample Data (first 5 records):
{sample_data}

{user_prompt_section}

Generate a JSON response with exactly this structure:
{{
    "summary": "2-3 paragraph executive summary with key business implications",
    "key_findings": [
        "First key finding with specific numbers",
        "Second key finding with specific numbers",
        "Third key finding with specific numbers"
    ],
    "recommendations": [
        "First actionable recommendation",
        "Second actionable recommendation",
        "Third actionable recommendation"
    ],
    "metrics": {{
        "total_features": {feature_count},
        "primary_metric_name": "metric value",
        "secondary_metric_name": "metric value"
    }}
}}

Guidelines:
- Focus on business value and actionable insights
- Use clear, non-technical language suitable for executives
- Include specific numbers and percentages where possible
- Recommendations should be concrete and actionable
- Keep the summary concise but comprehensive
"""

# =============================================================================
# Detailed Analysis Prompts
# =============================================================================

DETAILED_ANALYSIS_PROMPT = """
Generate a comprehensive analysis for a GIS spatial analysis report.

Report Title: {title}

Query Context:
{query_context}

Results: {feature_count} features found

Sample Data (first 10 records):
{sample_data}

Statistics:
{statistics}

Workflow Steps:
{workflow_steps}

Generate a JSON response with exactly this structure:
{{
    "methodology": "Description of analysis approach and methods (2-3 paragraphs)",
    "data_description": "Description of the data sources, coverage, and quality considerations",
    "findings": {{
        "primary": "Main findings with supporting data (2-3 paragraphs)",
        "spatial_patterns": "Identified spatial patterns and distributions",
        "statistical": "Statistical analysis results if applicable"
    }},
    "analysis": "In-depth analysis of patterns, trends, and relationships (3-4 paragraphs)",
    "limitations": "Data limitations and caveats to consider",
    "conclusions": "Summary of conclusions and implications (2 paragraphs)",
    "recommendations": [
        {{
            "title": "Recommendation title",
            "description": "Detailed description",
            "priority": "high|medium|low",
            "rationale": "Why this is recommended based on the data"
        }}
    ]
}}

Guidelines:
- Provide technical depth appropriate for analysts
- Include specific statistics and spatial metrics
- Discuss data quality and limitations honestly
- Connect findings to practical implications
- Structure recommendations by priority
"""

# =============================================================================
# Presentation Prompts
# =============================================================================

PRESENTATION_PROMPT = """
Generate presentation slide content for a GIS analysis.

Title: {title}

Query Context:
{query_context}

Results: {feature_count} features found

Statistics:
{statistics}

Generate exactly {num_slides} slides as a JSON array. Each slide should follow this structure:
{{
    "slide_number": 1,
    "title": "Slide title (max 50 characters)",
    "layout": "title|content|two_column|image|chart",
    "bullets": ["Point 1 (max 10 words)", "Point 2 (max 10 words)", "Point 3 (max 10 words)"],
    "notes": "Detailed speaker notes for this slide (2-3 sentences)",
    "visualization": "map|chart|table|none"
}}

Slide Sequence:
1. Title slide with report name
2. Executive summary (key message)
3. Methodology overview
4-6. Key findings slides (one per major finding)
7. Data visualization description
8. Analysis insights
9. Recommendations
10. Next steps / Q&A

Guidelines:
- Keep bullet points concise (max 7 words each)
- Each slide should have 3-5 bullets maximum
- Speaker notes should provide context not on the slide
- Mark slides that should include map or chart visualizations
- Use active voice and action-oriented language
"""

# =============================================================================
# Web Report Prompts
# =============================================================================

WEB_REPORT_PROMPT = """
Generate content for an interactive web report.

Title: {title}

Query Context:
{query_context}

Results: {feature_count} features found

Statistics:
{statistics}

Generate a JSON response with content for each section:
{{
    "hero": {{
        "title": "{title}",
        "subtitle": "One-line summary of the analysis"
    }},
    "summary": {{
        "content": "3-4 sentence executive summary",
        "highlights": [
            {{"label": "Metric name", "value": "123", "description": "Brief context"}},
            {{"label": "Metric name", "value": "45%", "description": "Brief context"}},
            {{"label": "Metric name", "value": "$1.2M", "description": "Brief context"}}
        ]
    }},
    "map_description": "2 sentences describing what the map shows and how to interpret it",
    "findings": [
        {{
            "title": "Finding title",
            "content": "2-3 sentence description",
            "icon": "chart|map|trend|alert"
        }}
    ],
    "methodology": "Brief methodology description (2 sentences)",
    "data_source": "Description of data sources used",
    "footer": {{
        "generated_date": "Report generation date",
        "disclaimer": "Standard data disclaimer"
    }}
}}

Guidelines:
- Content should be scannable and web-friendly
- Use metrics and numbers that stand out visually
- Map description should help users understand the visualization
- Keep all text concise for web reading
"""

# =============================================================================
# Recommendations Prompt
# =============================================================================

RECOMMENDATIONS_PROMPT = """
Based on the following GIS analysis results, generate actionable recommendations.

Analysis Context:
{context}

Findings:
{findings}

Statistics:
{statistics}

Generate 3-5 specific, actionable recommendations as a JSON array:
[
    {{
        "title": "Short recommendation title",
        "description": "Detailed description of the recommendation (2-3 sentences)",
        "priority": "high|medium|low",
        "category": "operational|strategic|tactical|research",
        "rationale": "Why this recommendation is supported by the data",
        "next_steps": [
            "Specific action step 1",
            "Specific action step 2"
        ],
        "metrics": "How to measure success of this recommendation"
    }}
]

Guidelines:
- Recommendations must be directly supported by the data
- Include specific, measurable next steps
- Prioritize by impact and urgency
- Consider implementation feasibility
- Each recommendation should be independent and actionable
"""

# =============================================================================
# Data Interpretation Prompt
# =============================================================================

DATA_INTERPRETATION_PROMPT = """
Interpret the following GIS query results and provide insights.

Query: {query_description}
Results: {feature_count} features

Data Sample:
{sample_data}

Calculated Statistics:
{statistics}

Provide interpretation as JSON:
{{
    "interpretation": "What do these results mean? (2-3 sentences)",
    "notable_patterns": ["Pattern 1", "Pattern 2"],
    "outliers": "Any notable outliers or anomalies",
    "confidence": "high|medium|low",
    "caveats": ["Important caveat 1", "Important caveat 2"],
    "suggested_followup": "Suggested next analysis step"
}}
"""


def format_user_prompt_section(prompt: str | None) -> str:
    """Format the optional user prompt section."""
    if prompt:
        return f"\nUser's Specific Request:\n{prompt}\n"
    return "\nGenerate a professional report based on the data provided."
