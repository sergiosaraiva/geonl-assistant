# GeoNL Assistant - Continuation Prompt for Next Feature

## Session Context

This is a continuation of the GeoNL Assistant development. The previous sessions completed:

### Completed Features (Phases 1 + Tier 1)
- ✅ Feature #1: Agentic GIS - Multi-Step Reasoning
- ✅ Feature #2: Geospatial Data Observatory
- ✅ Feature #3: Visual Query Builder + Map Selection
- ✅ Feature #4: Collaborative Workspaces
- ✅ Feature #5: Predictive Location Analytics
- ✅ Feature #6: API-First Platform + SDK
- ✅ Feature #8: Advanced Visualization Suite
- ✅ Feature #21: Templates + Quick-Start Wizards

### Current Test Status
- **Backend**: 1384 tests passing, 1 skipped (rate limit edge case)
- All code is production-ready

---

## Next Feature: #16 - Multimodal Input (Image/Document Analysis)

**Priority**: P1 (High)
**Business Value**: 8/10
**Complexity**: High
**Phase**: 2 - Market Differentiation

### Why This Feature Next
1. **Major differentiator** - GPT-4 Vision integration is unique in the GIS market
2. **No dependencies** - Can be built independently
3. **High user value** - Enables document/map image analysis, address extraction, photo geolocation
4. **Competitive moat** - Difficult for competitors to replicate quickly

### Feature Specification

Read the full specification in `docs/FEATURE_ROADMAP.md` under **Feature 16: Multimodal Input (Image/Document Analysis)**.

Key capabilities to implement:
1. **Image Analysis** - Upload satellite/aerial images, ask spatial questions
2. **Document Processing** - Extract addresses from PDFs, geocode them
3. **Map Understanding** - Analyze screenshots of maps, recreate with our data
4. **Photo Geolocation** - Identify where photos were taken from landmarks

---

## Prompt for Claude Code

Copy and paste this prompt into a new Claude Code session:

```
# GeoNL Assistant - Implement Feature #16: Multimodal Input (Image/Document Analysis)

## Context
Read the project instructions in CLAUDE.md and the feature roadmap in docs/FEATURE_ROADMAP.md.

This is a Phase 2 feature that will add GPT-4 Vision integration to enable:
- Image upload and spatial analysis
- PDF document processing with address extraction
- Map image understanding
- Photo geolocation from landmarks

## Reference Documents
- `CLAUDE.md` - Project architecture, conventions, security requirements
- `docs/FEATURE_ROADMAP.md` - Feature #16 full specification (search for "Feature 16")

## Implementation Requirements

### 1. Backend Components
Create the following structure:
```
backend/app/
├── services/
│   └── vision/
│       ├── __init__.py
│       ├── image_analyzer.py     # GPT-4 Vision integration
│       ├── document_processor.py # PDF text/image extraction
│       ├── address_extractor.py  # NER for addresses
│       └── geocoder.py           # Address to coordinates
├── schemas/
│   └── vision.py                 # Request/response schemas
└── api/routes/
    └── vision.py                 # API endpoints
```

### 2. API Endpoints
- `POST /api/v1/vision/analyze` - Analyze image with prompt
- `POST /api/v1/vision/extract-addresses` - Extract addresses from PDF
- `POST /api/v1/vision/map-to-geojson` - Convert map image to GeoJSON

### 3. Security Requirements
- File size limits (10MB max)
- Allowed file types validation (JPEG, PNG, PDF)
- Rate limiting on vision endpoints (expensive API calls)
- Input sanitization for prompts
- No storage of uploaded images (process and discard)

### 4. Testing Requirements
- Unit tests for all services
- Integration tests for API endpoints
- Security tests for file upload validation

## Workflow

1. **Use the Plan agent** to design the implementation approach
2. **Use the Coder agent** to implement backend services and API
3. **Use the Tester agent** to write and run comprehensive tests
4. **Use the Guardian agent** to audit security
5. Deliver production-ready code with all tests passing

## Acceptance Criteria
- [ ] Image upload and analysis works with GPT-4 Vision
- [ ] PDF text extraction accurate
- [ ] Address extraction finds 90%+ of addresses
- [ ] Geocoding works for extracted addresses
- [ ] Results mappable on frontend
- [ ] Handles images up to 10MB
- [ ] All tests passing
- [ ] Security audit passed

## Commands to Verify

```bash
# Run backend tests
cd backend && source venv/bin/activate
pytest tests/unit/services/vision/ -v
pytest tests/integration/test_vision_api.py -v

# Run full test suite
pytest tests/ -v

# Check linting
ruff check app/
```

Start by reading CLAUDE.md and docs/FEATURE_ROADMAP.md, then use the Plan agent to design the implementation.
```

---

## Alternative: Feature #9 - Natural Language Report Generation

If you prefer to implement report generation instead (also Phase 2):

```
# GeoNL Assistant - Implement Feature #9: Natural Language Report Generation

## Context
Read CLAUDE.md and docs/FEATURE_ROADMAP.md for Feature #9 specification.

This feature generates professional reports from spatial analyses:
- Executive summaries (1-2 pages)
- Detailed analysis reports (5-15 pages)
- PowerPoint presentations (10-20 slides)
- Web-shareable reports

## Implementation Requirements

### Backend Components
```
backend/app/
├── services/
│   └── reports/
│       ├── __init__.py
│       ├── generator.py          # LLM-based content generation
│       ├── templates/            # Jinja2 templates
│       ├── pdf_renderer.py       # WeasyPrint/ReportLab
│       └── pptx_renderer.py      # python-pptx
└── api/routes/
    └── reports.py
```

### Workflow
1. Plan agent → Design report generation architecture
2. Coder agent → Implement services and API
3. Tester agent → Write comprehensive tests
4. Guardian agent → Security audit
5. Deliver production-ready code

Start by reading CLAUDE.md and docs/FEATURE_ROADMAP.md.
```

---

## Notes for the Session

1. **Always refer to** `docs/FEATURE_ROADMAP.md` for the complete feature specification
2. **Follow patterns** established in existing services (see `app/services/` for examples)
3. **Security first** - All file uploads must be validated, no arbitrary code execution
4. **Test thoroughly** - Aim for >90% coverage on new code
5. **Update the roadmap** when the feature is complete

---

*Generated: December 2024*
*Current Status: Phase 1 Complete, Phase 2 Starting*
