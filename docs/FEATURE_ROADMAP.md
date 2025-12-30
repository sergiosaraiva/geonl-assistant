# GeoNL Assistant - Strategic Feature Roadmap

**Document Version**: 2.0
**Last Updated**: December 29, 2024
**Purpose**: Track feature implementation status and guide future development

---

## Overview

### Strategic Goal
Transform GeoNL into the **worldwide reference platform for natural language GIS** by implementing features that create competitive moats, expand addressable markets, enable enterprise sales, and drive viral growth.

### Current Capabilities (December 2024)
| Category | Features |
|----------|----------|
| **Core** | NL query processing (GPT-4), JWT auth, layer upload with quotas, spatial queries, geometric operations, export (GeoJSON/CSV/Shapefile/KML), query history |
| **AI/ML** | Agentic GIS workflows, predictive location analytics, multimodal input (image/PDF), NL report generation |
| **Visualization** | Heatmaps, clusters, 3D extrusions, choropleths, temporal animation, visual query builder |
| **Data** | Geospatial Data Observatory with tier-based access |
| **Collaboration** | Team workspaces, RBAC, real-time collaboration, sharing, publishing |
| **Enterprise** | SSO/SAML (Okta, Azure AD, Google), audit logging, GDPR/SOC2/HIPAA compliance |
| **Developer** | API keys, scoped permissions, rate limiting, usage tracking |

### Market Context
- GIS Market: $14.5B (2024) → $24.6B (2029)
- Key competitors: CARTO, Esri ArcGIS, Google Earth Engine, Mapbox
- Opportunity: 67% of professionals need spatial insights, only 12% have access

---

## Implementation Progress

### Status Legend
- [x] Completed | [ ] Not Started | [~] In Progress | [!] Blocked

### Tier 1: Critical Differentiators (5/5 Complete)
| # | Feature | Status | Tests | Notes |
|---|---------|--------|-------|-------|
| 1 | Agentic GIS | [x] | 909 | Multi-step spatial reasoning, WebSocket progress, circuit breaker |
| 2 | Data Observatory | [x] | 78 | Dataset catalog, tier access, SQL allowlist integration |
| 3 | Visual Query Builder | [x] | 1355 | Draw/select on map, buffer slider, A+ security |
| 4 | Collaborative Workspaces | [x] | 187 | RBAC, real-time WebSocket, sharing, publishing |
| 5 | Predictive Analytics | [x] | 76 | Site scoring, catchment, demand prediction, risk assessment |

### Tier 2: Market Accelerators (4/5 Complete)
| # | Feature | Status | Tests | Notes |
|---|---------|--------|-------|-------|
| 6 | API Platform + SDK | [x] | 1384 | API keys, scopes, rate limiting, usage tracking |
| 7 | Real-Time Streaming | [ ] | - | P3: Niche use cases (IoT, fleet) |
| 8 | Advanced Visualization | [x] | - | Heatmap, cluster, 3D, choropleth, temporal |
| 9 | NL Report Generation | [x] | 105 | PDF/PPTX/HTML, GPT-4 content, share links |
| 10 | Integrations Ecosystem | [ ] | - | P2: Zapier, Slack, Google Sheets |

### Tier 3: Enterprise Requirements (2/5 Complete)
| # | Feature | Status | Tests | Notes |
|---|---------|--------|-------|-------|
| 11 | SSO/SAML Enterprise Auth | [x] | 65+ | SAML 2.0, OIDC, Okta/Azure AD/Google |
| 12 | Audit Logging + Compliance | [x] | 82 | SHA-256 hash chain, GDPR/SOC2/HIPAA |
| 13 | Private Deployment | [ ] | - | P3: High complexity, limited demand |
| 14 | RBAC | [ ] | - | P3: Covered by Workspaces (#4) |
| 15 | Usage Analytics Dashboard | [ ] | - | P3: Nice to have |

### Tier 4: Innovation Differentiators (1/5 Complete)
| # | Feature | Status | Tests | Notes |
|---|---------|--------|-------|-------|
| 16 | Multimodal Input | [x] | 87 | GPT-4 Vision, PDF processing, geocoding |
| 17 | Voice Interface | [ ] | - | P3: Limited demand |
| 18 | Mobile Native | [ ] | - | P3: High effort, web-first |
| 19 | Foundation Models | [ ] | - | P2: Emerging tech (Prithvi, Clay) |
| 20 | Digital Twin | [ ] | - | P3: Very high complexity |

### Tier 5: Growth Accelerators (1/4 Complete)
| # | Feature | Status | Tests | Notes |
|---|---------|--------|-------|-------|
| 21 | Templates + Wizards | [x] | 65 | Template CRUD, execution engine, categories |
| 22 | Community Gallery | [ ] | - | P2: Viral growth, SEO |
| 23 | Embeddable Widgets | [ ] | - | P2: Distribution channel |
| 24 | Query Optimization | [ ] | - | P3: Nice to have |

**Summary**: 13/24 features completed (54%)

---

## Implementation Roadmap

### ✅ Phase 1-3: Complete
| Phase | Features | Status |
|-------|----------|--------|
| Phase 1: Quick Wins | #21 Templates, #6 API Platform | ✅ Complete |
| Phase 2: Differentiation | #16 Multimodal, #9 Reports | ✅ Complete |
| Phase 3: Enterprise | #11 SSO, #12 Audit | ✅ Complete |

### 📈 Phase 4: Growth & Distribution (Next)
| Order | Feature | Rationale |
|-------|---------|-----------|
| 7 | #22 Community Gallery | Viral growth, SEO, user-generated content |
| 8 | #23 Embeddable Widgets | Distribution, "Powered by GeoNL" visibility |
| 9 | #10 Integrations | Zapier, Slack - extends to existing workflows |

### 🔮 Phase 5: Future Innovation (Defer)
| Feature | Rationale |
|---------|-----------|
| #19 Foundation Models | Wait for Prithvi/Clay to mature |
| #7, #13-15, #17-18, #20, #24 | Low priority - niche or high complexity |

---

## Completed Features Reference

### Feature 1: Agentic GIS - Multi-Step Spatial Reasoning ✅
**What**: Autonomous agent that plans and executes multi-step spatial analysis workflows from natural language goals.

**Key Components**:
- `app/services/agents/` - Planner, executor, state manager, tools
- `app/models/workflow.py` - Workflow and step models
- `app/api/routes/workflow.py` - WebSocket progress streaming

**Endpoints**: `POST /workflow`, `GET /workflow/{id}`, `POST /workflow/{id}/execute`, `DELETE /workflow/{id}`

---

### Feature 2: Geospatial Data Observatory ✅
**What**: Curated dataset catalog (public/premium) users can instantly query without uploading data.

**Key Components**:
- `app/services/observatory/` - Catalog service, data service, ingestion
- `app/models/observatory.py` - Dataset, user access models
- `app/api/routes/observatory.py` - 9 endpoints with rate limiting

**Endpoints**: `GET /observatory/datasets`, `POST /observatory/datasets/{slug}/enable`, `GET /observatory/datasets/{slug}/preview`

**Security**: Table name validation, LIKE escaping, tier-based access, rate limiting (10-100/min)

---

### Feature 3: Visual Query Builder + Map Selection ✅
**What**: Draw shapes on map to define query areas, select features by clicking, combine with NL queries.

**Key Components**:
- Backend: `app/services/gis/spatial_context_validator.py`, `app/schemas/query.py` (SpatialContext)
- Frontend: `stores/mapInteractionStore.ts`, `components/map/Drawing*.tsx`, `components/map/SelectionLayer.tsx`

**Security (A+ Grade)**: Max 1000 vertices, max 100km radius, coordinate bounds validation, parameterized geometry

---

### Feature 4: Collaborative Workspaces ✅
**What**: Team workspaces with RBAC, real-time collaboration, shareable maps, and publishing.

**Key Components**:
- `app/services/collaboration/` - Workspace, sharing, comment, publishing, WebSocket manager
- `app/models/collaboration.py` - Workspace, member, share, comment, published map
- `app/api/routes/workspaces.py`, `sharing.py`, `publishing.py`, `collaboration_ws.py`

**Roles**: Owner, Admin, Editor, Viewer

**Real-time**: Presence, cursors, typing indicators, comment notifications

**Security**: JWT before WS accept, origin validation, rate limiting (20/sec cursor), connection limits (50/workspace)

---

### Feature 5: Predictive Location Analytics ✅
**What**: Pre-built ML models for site selection, catchment analysis, demand prediction, risk assessment.

**Key Components**:
- `app/services/ml/` - site_selection.py, catchment.py, demand_prediction.py, risk_assessment.py
- `app/api/routes/analytics.py` - 4 endpoints
- Frontend: `components/analytics/`, `stores/analyticsStore.ts`

**Endpoints**: `POST /analytics/site-score`, `/catchment`, `/demand`, `/risk`

---

### Feature 6: API-First Platform + Developer SDK ✅
**What**: API key management with scoped permissions, rate limiting, and usage tracking.

**Key Components**:
- `app/models/api_key.py` - API key with scopes, rate limits
- `app/services/api_key_service.py` - CRUD, validation, usage tracking
- `app/api/routes/developer.py` - 6 endpoints

**Endpoints**: `POST /developer/api-keys`, `GET /developer/api-keys`, `DELETE /developer/api-keys/{id}`, `GET /developer/usage`

**Auth**: `Authorization: Bearer geonl_sk_...`, scopes: read/write/admin

---

### Feature 8: Advanced Visualization Suite ✅
**What**: Rich visualization options - heatmaps, 3D extrusions, clusters, temporal animations, choropleths.

**Key Components**:
- Frontend 2D (Leaflet): HeatmapLayer, ClusterLayer, ChoroplethLayer, GraduatedSymbolLayer, TemporalLayer
- Frontend 3D (deck.gl + MapLibre): MapView3D, ExtrudedPolygonLayer, Extruded3DChoropleth
- `components/map/controls/` - ViewToggle, BasemapSwitcher, VisualizationSelector

---

### Feature 9: Natural Language Report Generation ✅
**What**: AI-generated professional reports (PDF/PPTX/HTML) from spatial analyses with shareable links.

**Key Components**:
- `app/services/reports/` - report_service, content_generator, pdf_generator, pptx_generator
- `app/models/report.py` - Report model with status, sharing
- `app/api/routes/reports.py` - 10 endpoints

**Report Types**: Executive summary, detailed analysis, presentation, web report

**Security**: 64-char share tokens, 100 reports/user quota, 50MB max

---

### Feature 11: SSO/SAML + Enterprise Auth ✅
**What**: Single sign-on for enterprise identity providers with JIT user provisioning.

**Key Components**:
- `app/services/sso/` - config_service, saml_service, oidc_service, provisioning_service, state_service
- `app/services/sso/providers/` - okta.py, azure_ad.py, google.py
- `app/api/routes/sso.py` - SAML/OIDC endpoints

**Protocols**: SAML 2.0, OpenID Connect (OIDC)
**Providers**: Okta, Azure AD, Google Workspace

**Security**: Replay attack prevention, encrypted secrets (Fernet + PBKDF2), database-backed state

---

### Feature 12: Audit Logging + Compliance ✅
**What**: Comprehensive tamper-evident audit trail for SOC2/GDPR/HIPAA compliance.

**Key Components**:
- `app/services/audit/` - audit_service, retention_service
- `app/models/audit.py` - AuditLog, AuditRetentionPolicy, AuditExport
- `app/api/routes/audit.py` - 13 endpoints

**Tables**: audit_logs, audit_retention_policies, audit_exports (Migration 0018)

**Features**:
- SHA-256 hash chain for tamper-evident logging
- Configurable retention per workspace (default/auth/query/export)
- GDPR Article 15 (data export) and Article 17 (anonymization)
- SOC2 (7-year) and HIPAA (6-year) compliance modes
- Integrity verification endpoint

---

### Feature 16: Multimodal Input (Image/Document) ✅
**What**: Upload images/PDFs and ask spatial questions using GPT-4 Vision.

**Key Components**:
- `app/services/vision/` - image_analyzer, document_processor, address_extractor, geocoder, validators
- `app/models/vision.py` - VisionAnalysis, ExtractedAddress
- `app/api/routes/vision.py` - 7 endpoints

**Endpoints**: `POST /vision/analyze`, `/extract-addresses`, `/map-to-geojson`, `/detect-landmarks`

**Security**: Magic byte validation, bounded LRU cache (10K), dimension limits, circuit breaker

---

### Feature 21: Templates + Quick-Start Wizards ✅
**What**: Pre-built analysis templates for common use cases with wizard-style execution.

**Key Components**:
- `app/services/templates/template_service.py` - CRUD, execution, filtering
- `app/models/template.py` - Template, TemplateExecution
- `app/api/routes/templates.py` - 11 endpoints

**Categories**: Retail, Logistics, Marketing, Public Sector, Environmental, Custom

---

## Pending Features Specification

### Feature 10: Integrations Ecosystem (P2)
**Goal**: Native integrations with Zapier, Slack, Google Sheets, Tableau, Power BI.

**Priority Integrations**:
| Type | Integrations |
|------|--------------|
| Data Sources | Google Sheets, Airtable, Salesforce, Snowflake, BigQuery |
| BI Tools | Tableau, Power BI, Looker |
| Automation | Zapier, Make, n8n |
| Communication | Slack, Microsoft Teams |

**Zapier Triggers**: New query result, layer updated, workflow completed
**Zapier Actions**: Run query, create layer, export data, start workflow

---

### Feature 22: Community Gallery + Public Maps (P2)
**Goal**: Discover and fork analyses created by the community for viral growth and SEO.

**Features**: Browse public maps, search by topic/location, fork to workspace, likes/comments, featured section

**Schema**: `gallery_items` (content_type, title, tags, fork_count, view_count, like_count, is_featured)

---

### Feature 23: Embeddable Widgets (P2)
**Goal**: Embed live maps in external websites with iframe or JavaScript SDK.

**Embed Options**: Map only, map + table, map + legend, full analysis view

```html
<iframe src="https://embed.geonl.com/map/abc123" width="600" height="400"></iframe>
```

---

### Feature 19: Geospatial Foundation Models (P2)
**Goal**: Integrate IBM/NASA Prithvi or Clay models for satellite imagery analysis.

**Capabilities**: Land use classification, change detection, crop identification, building extraction, flood mapping

**Status**: Waiting for models to mature

---

### Low Priority Features (P3 - Deferred)

| # | Feature | Complexity | Notes |
|---|---------|------------|-------|
| 7 | Real-Time Streaming | High | Niche: IoT, fleet tracking. WebSocket API for live updates. |
| 13 | Private Deployment | Very High | Helm charts, Terraform, air-gapped support, bring-your-own-LLM |
| 14 | RBAC | Medium | Mostly covered by Workspaces (#4). Custom roles if needed. |
| 15 | Usage Analytics | Medium | Admin dashboard for usage, costs, team activity |
| 17 | Voice Interface | Medium | Web Speech API, limited browser support |
| 18 | Mobile Native | High | React Native, offline maps, GPS, field collection |
| 20 | Digital Twin | Very High | CesiumJS, 3D Tiles, IoT overlays, indoor mapping |
| 24 | Query Optimization | Low | AI suggestions for better queries |

---

## Technical Guidelines

### Priority Matrix
| Priority | Criteria |
|----------|----------|
| **P0/P1** | High business value + Low/Medium complexity + No blockers |
| **P2** | High value + High complexity OR Medium value + Low complexity |
| **P3** | Low value OR Very high complexity OR Niche use cases |

### Security Requirements
All features must implement:
- Input validation (Pydantic schemas)
- Rate limiting (slowapi)
- Parameterized SQL queries
- JWT/API key authentication
- Workspace-based authorization

### Testing Requirements
- Unit tests for services (pytest + AsyncMock)
- Integration tests for API endpoints
- Minimum 80% coverage for new features
