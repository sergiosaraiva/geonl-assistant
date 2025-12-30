# Continuation Prompt: Feature #9 - Natural Language Report Generation

**Copy this entire prompt into a new Claude Code session to implement Feature #9.**

---

## Context

You are continuing development of the GeoNL Assistant, a natural language GIS platform. Read the project documentation before starting:

1. **Read `CLAUDE.md`** in the project root for architecture, code patterns, and security requirements
2. **Read `docs/FEATURE_ROADMAP.md`** for Feature #9 specification (Natural Language Report Generation)

## Current Implementation Status

**Completed Features:**
- Tier 1 Critical Differentiators: #1 (Agentic GIS), #2 (Observatory), #3 (Visual Query Builder), #4 (Collaborative Workspaces), #5 (Predictive Analytics)
- Tier 2 Market Accelerators: #6 (API Platform), #8 (Advanced Visualization)
- Tier 4 Innovation: #16 (Multimodal Input - 87 tests)
- Tier 5 Growth: #21 (Templates)

**Phase 2 Progress:** 1/2 complete (Feature #16 done, Feature #9 is NEXT)

## Task: Implement Feature #9 - Natural Language Report Generation

### Feature Overview

AI-generated professional reports from spatial analyses, exportable as PDF, PowerPoint, or shareable web reports. This feature has **high enterprise value** and leverages the existing Agentic GIS (Feature #1) workflow system.

### User Stories

```
AS A business analyst
I WANT TO generate a professional report from my site selection analysis
SO THAT I can share results with stakeholders without manual formatting

AS A consultant
I WANT TO export my spatial analysis as a PowerPoint presentation
SO THAT I can present findings to clients professionally

AS A journalist
I WANT TO create a shareable web report from my map analysis
SO THAT readers can interact with the data online
```

### Report Types Required

1. **Executive Summary** (1-2 pages) - High-level findings, key metrics, recommendations
2. **Detailed Analysis** (5-15 pages) - Full methodology, data tables, all visualizations
3. **Presentation Deck** (10-20 slides) - PowerPoint with editable elements
4. **Web Report** (shareable link) - Interactive HTML report

### Technical Specification

**Backend Components to Create:**
```
backend/app/
├── services/
│   └── reports/
│       ├── __init__.py
│       ├── generator.py          # LLM-based content generation
│       ├── templates/
│       │   ├── executive_summary.jinja2
│       │   ├── detailed_analysis.jinja2
│       │   └── presentation.jinja2
│       ├── pdf_renderer.py       # WeasyPrint or ReportLab
│       ├── pptx_renderer.py      # python-pptx
│       └── web_renderer.py       # HTML generation
├── models/
│   └── report.py                 # Report, ReportSection models
├── schemas/
│   └── report.py                 # Request/response schemas
└── api/routes/
    └── reports.py                # API endpoints
```

**Database Schema:**
```sql
CREATE TABLE reports (
    id UUID PRIMARY KEY,
    user_id UUID REFERENCES users(id) ON DELETE CASCADE,
    workflow_id UUID REFERENCES workflows(id),  -- Optional: link to workflow
    query_id UUID,                               -- Optional: link to query history

    -- Report metadata
    title VARCHAR(255) NOT NULL,
    report_type VARCHAR(50) NOT NULL,  -- executive_summary, detailed, presentation, web
    format VARCHAR(20) NOT NULL,        -- pdf, pptx, html
    template VARCHAR(100),

    -- Content
    sections JSONB NOT NULL,           -- Array of report sections
    generated_content TEXT,            -- Full generated text

    -- Status
    status VARCHAR(20) DEFAULT 'pending',  -- pending, generating, completed, failed
    error_message TEXT,

    -- File storage
    file_path TEXT,
    file_size_bytes BIGINT,

    -- Timestamps
    created_at TIMESTAMP DEFAULT NOW(),
    completed_at TIMESTAMP,

    -- Sharing
    share_token VARCHAR(64) UNIQUE,
    is_public BOOLEAN DEFAULT false
);

CREATE INDEX idx_reports_user ON reports(user_id);
CREATE INDEX idx_reports_workflow ON reports(workflow_id);
```

**API Endpoints:**
```
POST /api/v1/reports/generate
  Body: {
    "workflow_id": "...",           # Optional: generate from workflow
    "query_id": "...",              # Optional: generate from query
    "geojson": {...},               # Optional: generate from GeoJSON data
    "title": "Site Selection Report",
    "report_type": "detailed",      # executive_summary, detailed, presentation, web
    "format": "pdf",                # pdf, pptx, html
    "template": "site_selection",   # Optional template
    "custom_sections": [...]        # Optional custom sections
  }
  Response: { "report_id": "...", "status": "generating" }

GET /api/v1/reports/{id}
  Response: { "id": "...", "status": "completed", "download_url": "..." }

GET /api/v1/reports/{id}/download
  Response: File stream (PDF/PPTX/HTML)

GET /api/v1/reports
  Query: ?page=1&page_size=20
  Response: { "reports": [...], "total": 45 }

DELETE /api/v1/reports/{id}
  Response: 204 No Content

POST /api/v1/reports/{id}/share
  Response: { "share_url": "https://app.geonl.com/reports/share/abc123" }

GET /api/v1/reports/share/{token}
  Response: Public report view (no auth required)

GET /api/v1/reports/templates
  Response: { "templates": ["site_selection", "market_analysis", ...] }
```

### LLM Report Generation

Use GPT-4 to generate report content:

```python
REPORT_GENERATION_PROMPT = """
You are a professional GIS analyst writing a {report_type} report.

ANALYSIS DATA:
{analysis_data}

MAPS AND VISUALIZATIONS:
{visualization_descriptions}

KEY METRICS:
{metrics}

Generate a professional {report_type} with the following sections:
{required_sections}

Output format: JSON with sections array, each containing:
- section_title
- content (markdown)
- key_findings (array of strings)
- visualizations_needed (array of visualization IDs to include)
"""
```

### Report Templates

**Site Selection Template:**
- Executive Summary with score ranking
- Methodology section
- Location-by-location analysis
- Comparison table
- Recommendations
- Appendix with raw data

**Market Analysis Template:**
- Market Overview
- Competitor Analysis
- Demographics breakdown
- Opportunity areas
- Strategic recommendations

### Dependencies

Recommended Python packages:
```
weasyprint>=60.0        # PDF generation from HTML
python-pptx>=0.6.21     # PowerPoint generation
jinja2>=3.1.0           # Template rendering
markdown>=3.5           # Markdown to HTML
plotly>=5.18.0          # Interactive charts for web reports
kaleido>=0.2.1          # Static chart export for PDF
```

### Acceptance Criteria

- [ ] Reports include all maps and visualizations from analysis
- [ ] PDF renders correctly with embedded images
- [ ] PowerPoint has editable text and charts
- [ ] Web report is shareable via link
- [ ] Custom branding option (logo, colors)
- [ ] Report generation < 30 seconds
- [ ] Proper error handling for failed generations
- [ ] Rate limiting on generation endpoint
- [ ] User can only access their own reports

### Security Requirements

Follow the project's security standards (see CLAUDE.md):
- Rate limiting on generation endpoints (expensive operation)
- File size limits for generated reports
- Validate workflow_id/query_id ownership before generating
- Sanitize any user input in report titles
- Secure file storage for generated reports
- Share tokens should be cryptographically random

### Testing Requirements

Create comprehensive tests:
```
backend/tests/
├── unit/services/reports/
│   ├── test_generator.py         # LLM content generation
│   ├── test_pdf_renderer.py      # PDF rendering
│   ├── test_pptx_renderer.py     # PowerPoint rendering
│   └── test_web_renderer.py      # HTML generation
└── integration/
    └── test_reports_api.py       # API endpoint tests
```

### Implementation Steps

1. **Database Setup**
   - Create Alembic migration for reports table
   - Create SQLAlchemy models

2. **Report Generator Service**
   - Implement LLM-based content generation
   - Create Jinja2 templates for each report type

3. **Renderers**
   - PDF renderer with WeasyPrint
   - PowerPoint renderer with python-pptx
   - HTML renderer for web reports

4. **API Endpoints**
   - Implement all CRUD endpoints
   - Add rate limiting
   - Add file streaming for downloads

5. **Sharing**
   - Implement share token generation
   - Create public report view endpoint

6. **Tests**
   - Unit tests for each service
   - Integration tests for API
   - Security tests for access control

### Agent Instructions

Use the project's agents to ensure production-ready code:

1. **Start with exploration:**
   ```
   Use the Explore agent to understand existing patterns in:
   - backend/app/services/ (service patterns)
   - backend/app/api/routes/ (endpoint patterns)
   - backend/tests/ (test patterns)
   ```

2. **Plan before implementing:**
   - Enter plan mode for the implementation approach
   - Get user approval on architecture decisions

3. **Follow existing patterns:**
   - Use SQLAlchemy 2.0 async patterns (see other services)
   - Use Pydantic v2 for schemas
   - Use FastAPI dependency injection
   - Follow the error handling patterns in existing code

4. **Security audit:**
   - Run security audit agent after implementation
   - Fix all critical and high issues before marking complete

5. **Testing:**
   - Aim for 80%+ code coverage
   - Include edge cases and error scenarios
   - Test rate limiting and access control

### Definition of Done

- [ ] All acceptance criteria met
- [ ] 60+ tests passing (unit + integration)
- [ ] Security audit passed (no critical issues)
- [ ] Linting passes (ruff check)
- [ ] Server starts without errors
- [ ] API documentation updated
- [ ] FEATURE_ROADMAP.md updated with implementation details

---

**Start by reading CLAUDE.md and docs/FEATURE_ROADMAP.md, then explore the existing codebase patterns before implementing.**
