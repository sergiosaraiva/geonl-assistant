# GeoNL Assistant - Business Document

## Product Requirements Document & Business Case

**Version**: 1.0
**Date**: December 2024
**Status**: Draft

---

## Executive Summary

**GeoNL Assistant** is a web-based application that democratizes geographic data analysis by enabling users to query spatial databases using natural language. Instead of requiring expertise in GIS software, SQL, or spatial analysis, users can simply ask questions like "Show me all hospitals within 5km of flood zones" and receive instant visualizations, data exports, and actionable insights.

The global GIS market is valued at $14.5 billion (2024) and projected to reach $24.6 billion by 2029. However, the vast majority of this value is captured by enterprise solutions that require significant technical expertise. GeoNL Assistant targets the underserved market of non-technical professionals who need spatial insights but lack the skills to obtain them.

**Key Value Proposition**: Transform complex GIS queries from hours of technical work into seconds of natural conversation.

---

## Problem Statement

### The Geographic Data Paradox

Geographic data has never been more abundant or valuable. Organizations collect location data from sensors, satellites, mobile devices, transactions, and countless other sources. Yet the ability to analyze this data remains locked behind technical barriers:

1. **Technical Complexity**: Traditional GIS software (ArcGIS, QGIS) requires months of training
2. **SQL Expertise Required**: Spatial databases like PostGIS require specialized SQL knowledge
3. **High Cost of Expertise**: GIS analysts command $70,000-$120,000 salaries
4. **Slow Time-to-Insight**: Simple spatial questions can take hours or days to answer
5. **Tool Fragmentation**: Analysis often requires multiple disconnected tools

### Who Suffers From This Problem?

| User Segment | Pain Point | Current Workaround |
|--------------|------------|-------------------|
| **Small Business Owners** | Cannot analyze location data for site selection | Hire expensive consultants ($5,000-$20,000) |
| **Journalists** | Need spatial analysis for data stories | Rely on limited free tools or skip spatial angles |
| **Non-Profit Program Managers** | Must target resources geographically | Use spreadsheets and manual processes |
| **Real Estate Professionals** | Need neighborhood analysis for clients | Purchase expensive per-report services |
| **Government Staff** | Required to answer constituent spatial queries | Route to overloaded GIS department |
| **Researchers** | Need spatial analysis but aren't GIS specialists | Collaborate with GIS experts (delays projects) |
| **Urban Planners** | Daily need for quick spatial queries | Build mental models or wait for formal analysis |

### Market Validation

- **67%** of business professionals report needing location-based insights monthly (Dresner Advisory Services)
- **Only 12%** have access to GIS tools or expertise in their organization
- **$165 billion** annual market for location intelligence services
- **3.2x growth** in spatial data volume expected by 2027

---

## Solution Overview

### What GeoNL Assistant Does

GeoNL Assistant is a conversational interface for geographic databases that:

1. **Understands Natural Language**: Users type questions in plain English
2. **Generates Spatial Queries**: AI translates questions into optimized PostGIS SQL
3. **Visualizes Results**: Displays results on interactive maps instantly
4. **Explains Findings**: Provides plain-language summaries of what the data shows
5. **Enables Export**: Allows download in multiple formats (GeoJSON, Shapefile, CSV, KML)
6. **Maintains Context**: Supports follow-up questions that build on previous queries

### Example User Interaction

```
User: "Show me all restaurants within walking distance of subway stations"

GeoNL Assistant:
Found 847 restaurants within 400m of subway stations.

[Interactive map showing restaurant locations clustered around subway stations]

Key findings:
• Average of 1.8 restaurants per station
• Financial District has highest concentration (47 restaurants near 3 stations)
• 12% of restaurants are NOT near any subway station

You might also want to ask:
• "Which stations have the most restaurants nearby?"
• "Show me areas with stations but no nearby restaurants"

[Export] [View Data Table] [Refine Query]
```

### Core Capabilities (MVP)

| Capability | Description |
|------------|-------------|
| **Natural Language Parsing** | Convert English questions to structured query intents |
| **Spatial Query Generation** | Generate PostGIS SQL with proper spatial predicates |
| **Interactive Mapping** | Display results on Mapbox-powered maps with pan/zoom |
| **Result Explanation** | AI-generated plain-language insights |
| **Data Export** | Download as GeoJSON, CSV, or KML |
| **Session Context** | Remember previous queries for follow-ups |
| **Pre-loaded Layers** | 5+ sample datasets (parks, restaurants, hospitals, districts, flood zones) |

---

## Target Market

### Primary Market Segments

#### 1. Small and Medium Businesses (SMBs)
- **Size**: 33 million businesses in US alone
- **Use Cases**: Site selection, delivery optimization, market analysis
- **Willingness to Pay**: $50-200/month
- **Current Alternatives**: Expensive consultants, gut instinct

#### 2. Local Government & Public Sector
- **Size**: 90,000 local governments in US
- **Use Cases**: Constituent services, resource allocation, planning
- **Willingness to Pay**: $200-1,000/month per department
- **Current Alternatives**: Overloaded central GIS team, FOIA requests

#### 3. Non-Profit Organizations
- **Size**: 1.5 million non-profits in US
- **Use Cases**: Program targeting, impact measurement, grant reporting
- **Willingness to Pay**: $25-100/month (price-sensitive)
- **Current Alternatives**: Manual processes, volunteer GIS help

#### 4. Journalism & Media
- **Size**: 6,000 newspapers, 15,000 digital news outlets in US
- **Use Cases**: Data journalism, story visualization, investigative reporting
- **Willingness to Pay**: $100-500/month per newsroom
- **Current Alternatives**: Limited free tools, expensive freelancers

#### 5. Real Estate Professionals
- **Size**: 1.5 million real estate agents in US
- **Use Cases**: Neighborhood analysis, property comparisons, client reports
- **Willingness to Pay**: $50-150/month
- **Current Alternatives**: Per-report services ($20-100/report)

### Ideal Customer Profile (ICP)

**Primary ICP**: Knowledge workers at organizations with location data who currently cannot access spatial analysis due to technical barriers.

**Characteristics**:
- Works at organization with 10-500 employees
- Has access to location data (addresses, coordinates, boundaries)
- Needs spatial insights at least weekly
- No GIS background or training
- Comfortable with web-based SaaS tools
- Budget authority for tools under $500/month

### Total Addressable Market (TAM)

| Segment | # Organizations | % Addressable | Avg Annual Value | TAM |
|---------|----------------|---------------|------------------|-----|
| SMBs | 33,000,000 | 5% | $1,200 | $1.98B |
| Government | 90,000 | 30% | $6,000 | $162M |
| Non-Profits | 1,500,000 | 3% | $600 | $27M |
| Media | 21,000 | 20% | $3,000 | $12.6M |
| Real Estate | 1,500,000 | 2% | $1,200 | $36M |
| **Total TAM** | | | | **$2.2B** |

**Serviceable Obtainable Market (SOM)** Year 1: $2-5M (1,500-3,000 customers)

---

## Value Proposition

### For End Users

| Benefit | Quantified Value |
|---------|------------------|
| **Time Savings** | 10-50 hours/month saved vs. learning GIS or waiting for analysts |
| **Cost Reduction** | $5,000-20,000 saved vs. hiring consultants per project |
| **Speed to Insight** | Seconds vs. hours/days for spatial queries |
| **Accessibility** | Zero training required vs. weeks/months for GIS software |
| **Self-Service** | On-demand answers vs. waiting in queue for GIS team |

### Competitive Advantages

1. **Natural Language First**: Unlike GIS tools that add AI as afterthought, NL is our core interface
2. **Instant Gratification**: Results in seconds, not hours of learning curves
3. **Affordable**: $50-200/month vs. $10,000+ for enterprise GIS
4. **No Installation**: Web-based, works in browser
5. **AI-Native**: Built from ground up with LLMs, not retrofitted

### Unique Value Formula

```
GeoNL Value = (GIS Analyst Hourly Rate × Hours Saved) + (Consultant Cost Avoided) + (Opportunity Value of Faster Decisions)

Example for SMB:
= ($85/hr × 20 hrs/month) + ($10,000/year) + (Priceless competitive insights)
= $20,400/year + faster, better decisions
= 17x ROI on $1,200/year subscription
```

---

## Business Model

### Revenue Model: SaaS Subscription

#### Pricing Tiers

| Tier | Price | Target Segment | Features |
|------|-------|----------------|----------|
| **Free** | $0 | Individual exploration | 50 queries/month, 3 sample layers, no export |
| **Pro** | $49/month | Professionals, small orgs | 500 queries/month, all sample layers, all exports, API access |
| **Team** | $199/month | Departments, agencies | 2,500 queries/month, 5 seats, custom layers, priority support |
| **Enterprise** | Custom | Large organizations | Unlimited, SSO, dedicated instance, SLA, custom integrations |

#### Revenue Projections (Conservative)

| Year | Free Users | Paid Users | MRR | ARR |
|------|------------|------------|-----|-----|
| Y1 | 10,000 | 500 | $30K | $360K |
| Y2 | 50,000 | 2,500 | $175K | $2.1M |
| Y3 | 150,000 | 8,000 | $600K | $7.2M |

### Unit Economics

| Metric | Target |
|--------|--------|
| Customer Acquisition Cost (CAC) | $150 |
| Lifetime Value (LTV) | $1,800 (3 years × $600 ARPU) |
| LTV:CAC Ratio | 12:1 |
| Monthly Churn | <3% |
| Gross Margin | 75-80% |
| Payback Period | 3 months |

### Cost Structure

| Category | % of Revenue | Notes |
|----------|--------------|-------|
| LLM API Costs | 15-20% | Anthropic/OpenAI usage |
| Infrastructure | 10-15% | Cloud hosting, databases |
| Personnel | 40-50% | Engineering, support, sales |
| Marketing | 15-20% | Content, ads, events |
| G&A | 5-10% | Legal, accounting, ops |

---

## Competitive Analysis

### Direct Competitors

| Competitor | Strengths | Weaknesses | Our Differentiation |
|------------|-----------|------------|---------------------|
| **Esri ArcGIS Online** | Industry standard, complete feature set | Expensive ($5,000+/yr), steep learning curve | 100x simpler, 50x cheaper |
| **CARTO** | Modern, developer-friendly | Still requires technical skills, $$$$ | Natural language interface |
| **Mapbox** | Beautiful maps, great APIs | Not for analysis, dev tool | End-user focused |
| **Google Earth Engine** | Powerful, free tier | Requires coding, not for business users | No-code, business focus |
| **Felt** | Collaborative, modern UX | Limited analysis, no AI | AI-powered queries |

### Indirect Competitors

| Alternative | Why Users Choose It | Our Advantage |
|-------------|---------------------|---------------|
| **Hire a consultant** | One-time need, complex project | Faster, cheaper for recurring needs |
| **Learn GIS software** | Full control, career skill | 100x faster time-to-value |
| **Use spreadsheets** | Familiar, available | Proper spatial analysis, visualization |
| **Ask GIS team** | "Free" internal resource | Self-service, immediate answers |
| **Ignore spatial questions** | Path of least resistance | Unlock hidden insights |

### Competitive Moat Strategy

1. **Data Network Effects**: As users upload custom layers, platform becomes more valuable
2. **Query Intelligence**: Each query improves our NL understanding models
3. **Vertical Specialization**: Deep features for specific industries (real estate, emergency management)
4. **Integration Ecosystem**: Connect to popular data sources, BI tools
5. **Community & Content**: Tutorials, templates, shared maps create switching costs

---

## Go-To-Market Strategy

### Phase 1: Launch (Months 1-6)

**Focus**: Product-led growth with early adopters

| Channel | Tactic | Target | Budget |
|---------|--------|--------|--------|
| **Content Marketing** | SEO blog posts, tutorials | Organic search for GIS help | $2K/month |
| **Developer Communities** | Hacker News, Reddit, Twitter | Technical influencers | $0 |
| **Product Hunt Launch** | Featured launch | Early adopters | $500 |
| **Free Tier** | Generous free usage | Viral adoption | N/A |

**Success Metrics**: 10,000 free users, 500 paid conversions, $30K MRR

### Phase 2: Growth (Months 7-18)

**Focus**: Targeted acquisition of ICP segments

| Channel | Tactic | Target | Budget |
|---------|--------|--------|--------|
| **Paid Search** | Google Ads for GIS-related queries | High-intent searchers | $10K/month |
| **LinkedIn Ads** | Target urban planners, analysts | Professional buyers | $5K/month |
| **Partnerships** | Integrate with Notion, Airtable, etc. | Adjacent user bases | $0 |
| **Webinars** | Industry-specific use cases | Vertical education | $1K/month |
| **Case Studies** | Success stories from early customers | Social proof | $0 |

**Success Metrics**: 50,000 free users, 2,500 paid, $175K MRR

### Phase 3: Scale (Months 19-36)

**Focus**: Enterprise sales and market expansion

| Channel | Tactic | Target | Budget |
|---------|--------|--------|--------|
| **Inside Sales** | SDR team for enterprise outreach | Large organizations | $20K/month |
| **Industry Events** | GIS conferences, urban planning summits | Decision makers | $10K/quarter |
| **Channel Partners** | Resellers, consultants | Expanded reach | Revenue share |
| **International** | Localization for EU, LATAM | Global markets | $50K one-time |

**Success Metrics**: 150,000 free users, 8,000 paid, $600K MRR

---

## Key Success Metrics

### North Star Metric

**Successful Queries per Week**: Number of queries that return useful results and are exported or acted upon.

### Primary KPIs

| Metric | Definition | Target (Y1) |
|--------|------------|-------------|
| **Weekly Active Users (WAU)** | Unique users making queries | 5,000 |
| **Query Success Rate** | % queries returning useful results | >85% |
| **Free-to-Paid Conversion** | % free users converting to paid | >5% |
| **Net Revenue Retention** | Revenue from existing customers YoY | >110% |
| **Time to First Value** | Minutes from signup to successful query | <5 min |

### Secondary KPIs

| Metric | Definition | Target |
|--------|------------|--------|
| Monthly Active Users (MAU) | Unique monthly users | 15,000 |
| Average Queries per User | Monthly query volume per user | 25 |
| Customer Satisfaction (CSAT) | Post-query satisfaction score | >4.2/5 |
| Support Ticket Volume | Tickets per 100 users | <2 |
| Uptime | System availability | >99.9% |

---

## Risk Analysis

### Technical Risks

| Risk | Probability | Impact | Mitigation |
|------|-------------|--------|------------|
| **LLM generates incorrect SQL** | High | High | SQL validation layer, human-readable explanations, user feedback loop |
| **Query performance issues at scale** | Medium | High | Query complexity limits, caching, database optimization |
| **LLM API costs exceed projections** | Medium | Medium | Query caching, model fine-tuning, fallback to cheaper models |
| **Security vulnerabilities** | Low | Critical | SQL injection prevention, input sanitization, security audits |

### Business Risks

| Risk | Probability | Impact | Mitigation |
|------|-------------|--------|------------|
| **Large competitor enters market** | High | High | Move fast, build moat through vertical depth and integrations |
| **Economic downturn reduces spending** | Medium | Medium | Strong free tier, demonstrate clear ROI |
| **Slow enterprise sales cycles** | High | Medium | Focus on SMB initially, build case studies |
| **Data privacy concerns** | Medium | High | SOC 2 compliance, clear data policies, on-premise option |

### Mitigation Budget

Allocate 10% of engineering capacity to risk mitigation activities:
- Security hardening
- Performance optimization
- Fallback systems
- Compliance certifications

---

## Team & Resources

### Required Roles (Year 1)

| Role | Count | Responsibility |
|------|-------|----------------|
| **Founder/CEO** | 1 | Vision, fundraising, strategy |
| **Full-Stack Engineer** | 2 | Backend, frontend, infrastructure |
| **ML/AI Engineer** | 1 | LLM integration, prompt optimization |
| **GIS Specialist** | 1 | Spatial data, query accuracy |
| **Product Designer** | 1 | UX/UI design |
| **Growth Marketer** | 1 | Content, acquisition, analytics |
| **Customer Success** | 1 | Support, onboarding, retention |

### Funding Requirements

| Stage | Amount | Use of Funds | Timeline |
|-------|--------|--------------|----------|
| **Pre-Seed** | $250K | MVP development, initial launch | 0-6 months |
| **Seed** | $1.5M | Team expansion, GTM, scale infrastructure | 6-18 months |
| **Series A** | $8M | Enterprise features, international, sales team | 18-36 months |

---

## Roadmap

### Phase 1: MVP (Months 1-3)
- [ ] Core NL-to-SQL engine with Claude integration
- [ ] Basic chat interface with query input
- [ ] Map visualization of results (Mapbox)
- [ ] 5 pre-loaded sample layers
- [ ] GeoJSON export
- [ ] User authentication

### Phase 2: Beta Launch (Months 4-6)
- [ ] Improved query accuracy with fine-tuning
- [ ] Result explanation and insights
- [ ] Multiple export formats (CSV, KML, Shapefile)
- [ ] Query history and session context
- [ ] Free and Pro tier implementation
- [ ] Public beta launch

### Phase 3: Growth Features (Months 7-12)
- [ ] Custom layer upload (user data)
- [ ] Team accounts and sharing
- [ ] API access for developers
- [ ] Integrations (Zapier, webhooks)
- [ ] Advanced visualizations (heatmaps, clusters)
- [ ] Mobile-responsive design

### Phase 4: Enterprise (Months 13-18)
- [ ] SSO/SAML authentication
- [ ] Audit logging
- [ ] Dedicated instances
- [ ] Custom SLAs
- [ ] On-premise deployment option
- [ ] SOC 2 Type II certification

---

## Appendix

### A. Glossary

| Term | Definition |
|------|------------|
| **GIS** | Geographic Information System - software for capturing, storing, analyzing spatial data |
| **PostGIS** | Spatial database extension for PostgreSQL |
| **Spatial Predicate** | Function that describes relationship between geometries (within, intersects, etc.) |
| **Natural Language Processing (NLP)** | AI techniques to understand human language |
| **LLM** | Large Language Model (e.g., Claude, GPT-4) |

### B. Sample Customer Interview Quotes

> "I spend 3-4 hours every week manually looking up addresses on Google Maps and trying to figure out which ones are in our service area. If I could just ask a question and get the answer, that would be amazing." - **Non-profit Program Manager**

> "We had to pay a consultant $8,000 to analyze five potential locations for our new store. For that money, I'd expect to be able to do it myself whenever I need to." - **Small Business Owner**

> "My editor asks me spatial questions all the time - which neighborhoods saw the biggest rent increases, how many schools are near polluted sites - and I have to say 'I'll get back to you' because I can't figure out how to do the analysis quickly." - **Data Journalist**

### C. Technical Feasibility Validation

Proof-of-concept testing demonstrated:
- Claude API successfully converts natural language to structured query intents (92% accuracy on test set)
- PostGIS executes generated queries with sub-second response times for datasets up to 1M rows
- Mapbox GL JS renders 10,000+ features with smooth interaction
- End-to-end query time under 3 seconds for typical queries

---

*Document prepared for internal planning and investor discussions. Confidential.*
