# GeoNL Assistant

> Natural Language GIS Query Assistant - Query geographic data using plain English

## Overview

GeoNL Assistant is a web application that enables users to query geographic databases using natural language. Ask questions like "Show me all hospitals within 5km of flood zones" and get instant maps, data tables, and insights.

## Features

- **Natural Language Queries**: Ask questions in plain English
- **Interactive Maps**: Visualize results on Leaflet-powered maps with 3D support via Deck.gl
- **Smart SQL Generation**: AI converts your questions to optimized PostGIS queries
- **Multiple Export Formats**: GeoJSON, Shapefile, CSV, KML
- **Conversational Context**: Follow-up questions understand previous context
- **Visual Query Builder**: Draw shapes on maps, select features, combine with NL queries
- **Geospatial Data Observatory**: Browse and enable curated datasets (census, infrastructure, POIs)
- **Multi-Step Workflows**: Agentic GIS for complex spatial analysis with step-by-step execution
- **Custom Layer Upload**: Upload your own geospatial data (GeoJSON, Shapefile, KML, CSV)
- **Geometric Operations**: Buffer, intersection, union, difference with preview

## Quick Start

### Prerequisites

- Docker & Docker Compose
- Node.js 18+
- Python 3.11+
- Anthropic API Key

### Setup

1. **Clone and configure environment**
   ```bash
   cd geonl-assistant
   cp .env.example .env
   # Edit .env with your API keys
   ```

2. **Start development environment**
   ```bash
   docker-compose -f docker/docker-compose.dev.yml up -d
   ```

3. **Install dependencies**
   ```bash
   # Backend
   cd backend
   python -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt

   # Frontend
   cd ../frontend
   npm install
   ```

4. **Initialize database**
   ```bash
   cd backend
   alembic upgrade head
   python scripts/load_sample_data.py
   ```

5. **Start development servers**
   ```bash
   # Terminal 1 - Backend
   cd backend && uvicorn app.main:app --reload

   # Terminal 2 - Frontend
   cd frontend && npm run dev
   ```

6. **Open the app**
   - Frontend: http://localhost:3000
   - API Docs: http://localhost:8000/docs

## Example Queries

- "Show all restaurants in downtown Seattle"
- "Find hospitals within 10 miles of the earthquake epicenter"
- "Which parks are larger than 100 acres?"
- "List schools that intersect flood zones"
- "How many fire stations are in each district?"

## Tech Stack

- **Backend**: Python, FastAPI, PostGIS, SQLAlchemy
- **Frontend**: Next.js, TypeScript, Mapbox GL JS, Tailwind CSS
- **AI**: Anthropic Claude API
- **Database**: PostgreSQL + PostGIS

## Documentation

- [Business Document](docs/BUSINESS_DOCUMENT.md) - Product requirements and business case
- [Feature Roadmap](docs/FEATURE_ROADMAP.md) - Implementation status and technical specs
- [GIS+AI Market Research](docs/GIS_AI_MARKET_RESEARCH.md) - Industry analysis
- [GeoAI Trends](docs/GEOAI_TRENDS_RESEARCH.md) - Emerging technology trends

## License

MIT
