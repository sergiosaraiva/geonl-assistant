# GeoNL Assistant - Codebase Patterns Discovery

This document catalogs the development patterns discovered in the GeoNL Assistant codebase, organized by frequency of use and importance for creating Claude Code Skills.

---

## Table of Contents
1. [Technology Stack](#1-technology-stack)
2. [Architecture Patterns](#2-architecture-patterns)
3. [Backend Patterns](#3-backend-patterns)
4. [Frontend Patterns](#4-frontend-patterns)
5. [Domain-Specific Patterns](#5-domain-specific-patterns)
6. [Testing Patterns](#6-testing-patterns)
7. [Security Patterns](#7-security-patterns)
8. [Skill Recommendations](#8-skill-recommendations)

---

## 1. Technology Stack

### Backend Stack
| Technology | Version | Purpose |
|------------|---------|---------|
| Python | 3.11+ | Core language |
| FastAPI | >=0.109.0 | Web framework |
| SQLAlchemy | >=2.0.25 | Async ORM |
| asyncpg | >=0.29.0 | PostgreSQL async driver |
| GeoAlchemy2 | >=0.14.3 | PostGIS ORM extension |
| Pydantic | >=2.6.0 | Data validation |
| OpenAI | >=1.12.0 | LLM integration |
| GeoPandas | >=0.14.2 | GIS data manipulation |
| python-jose | >=3.3.0 | JWT authentication |
| slowapi | >=0.1.9 | Rate limiting |
| sqlparse | >=0.4.4 | SQL security validation |
| structlog | >=24.1.0 | Structured logging |

### Frontend Stack
| Technology | Version | Purpose |
|------------|---------|---------|
| Next.js | 14.2.35 | React framework (App Router) |
| React | 18.2.0 | UI library |
| TypeScript | ^5.3.3 | Type-safe JavaScript |
| Leaflet | ^1.9.4 | Mapping library |
| react-leaflet | ^4.2.1 | React Leaflet bindings |
| Zustand | ^4.5.0 | State management |
| TanStack Query | ^5.17.19 | Server state management |
| next-auth | ^4.24.5 | Authentication |
| Tailwind CSS | ^3.4.1 | Styling |
| shadcn/ui (Radix) | Various | UI components |

### Development Tools
| Tool | Purpose |
|------|---------|
| Black | Python formatter |
| isort | Import sorting |
| ruff | Python linting |
| ESLint | TypeScript linting |
| Prettier | Code formatting |
| pytest | Python testing |
| Jest | JavaScript testing |
| Playwright | E2E testing |

---

## 2. Architecture Patterns

### Layered Architecture
```
┌──────────────────────────────────────────────────────────────┐
│                    Presentation Layer                        │
│    Next.js Pages │ React Components │ Leaflet │ TanStack     │
├──────────────────────────────────────────────────────────────┤
│                    API Gateway Layer                         │
│    FastAPI Routes │ Validation │ Rate Limiting │ JWT Auth    │
├──────────────────────────────────────────────────────────────┤
│                    Application Layer                         │
│    Orchestrator │ LLM Service │ Layer Service │ Validators   │
├──────────────────────────────────────────────────────────────┤
│                    Domain Layer                              │
│    Query Builder │ SQL Validator │ Export │ Result Manager   │
├──────────────────────────────────────────────────────────────┤
│                   Infrastructure Layer                       │
│    PostgreSQL/PostGIS │ OpenAI API │ Async SQLAlchemy        │
└──────────────────────────────────────────────────────────────┘
```

### Directory Structure Pattern
```
backend/
├── app/
│   ├── api/
│   │   ├── deps.py              # Dependency injection
│   │   └── routes/              # API endpoints by domain
│   │       ├── auth.py
│   │       ├── query.py
│   │       └── layers.py
│   ├── core/                    # Application core
│   │   ├── config.py            # Settings
│   │   ├── database.py          # DB setup
│   │   └── security.py          # Auth helpers
│   ├── models/                  # SQLAlchemy models
│   ├── schemas/                 # Pydantic schemas
│   ├── services/                # Business logic
│   │   ├── gis/                 # GIS-specific services
│   │   ├── llm/                 # LLM integration
│   │   └── layers/              # Layer management
│   └── main.py                  # App entry point

frontend/
├── src/
│   ├── app/                     # Next.js App Router pages
│   ├── components/              # React components by domain
│   │   ├── chat/
│   │   ├── map/
│   │   └── ui/                  # shadcn/ui components
│   ├── hooks/                   # Custom React hooks
│   ├── lib/                     # Utilities
│   ├── stores/                  # Zustand stores
│   └── types/                   # TypeScript types
```

---

## 3. Backend Patterns

### Pattern 3.1: Service Singleton via lru_cache (HIGH FREQUENCY)

**Description**: Services are created as singletons using `@lru_cache(maxsize=1)` for thread-safe lazy initialization.

**Examples**:
- `backend/app/services/orchestrator.py:397`
- `backend/app/services/gis/validators.py:406`
- `backend/app/services/layers/layer_service.py:589`

```python
from functools import lru_cache

class QueryOrchestrator:
    """Orchestrates the complete query execution flow."""

    def __init__(self):
        self.openai_service = get_openai_service()
        self.query_builder = QueryBuilder()
        self.sql_validator = get_sql_validator()

    async def execute(self, natural_query: str, db: AsyncSession, ...) -> QueryResponse:
        # Implementation
        pass

@lru_cache(maxsize=1)
def get_orchestrator() -> QueryOrchestrator:
    """Get or create the orchestrator singleton (thread-safe via lru_cache)."""
    return QueryOrchestrator()
```

**When to use**: For services that maintain state or expensive initialization.
**When NOT to use**: For services that need per-request configuration.

---

### Pattern 3.2: Pydantic Schema with Field Validation (HIGH FREQUENCY)

**Description**: Use Pydantic models for request/response validation with detailed Field specifications.

**Examples**:
- `backend/app/schemas/query.py`
- `backend/app/schemas/layers.py`

```python
from pydantic import BaseModel, ConfigDict, Field
from enum import Enum
from typing import Literal, Any

class SpatialPredicate(str, Enum):
    """Supported spatial relationship predicates."""
    WITHIN = "within"
    CONTAINS = "contains"
    INTERSECTS = "intersects"
    DWITHIN = "dwithin"

class Filter(BaseModel):
    """A single filter condition."""
    column: str
    operator: FilterOperator | str = FilterOperator.EQ
    value: Any

class QueryIntent(BaseModel):
    """Structured representation of a natural language GIS query."""
    action: Literal["select", "count", "aggregate"] = "select"
    target_layer: str
    columns: list[str] = Field(default_factory=lambda: ["*"])
    filters: list[Filter] = Field(default_factory=list)
    spatial_relation: SpatialRelation | None = None
    limit: int = Field(default=100, ge=1, le=1000)

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "action": "select",
                "target_layer": "geo_restaurants",
                # ... example data
            }
        }
    )
```

**Quality Criteria**:
- Use `str` Enum for serialization-friendly enums
- Use `Field()` with `default_factory` for mutable defaults
- Include `model_config` with examples for documentation
- Use `Literal` for constrained string options

---

### Pattern 3.3: FastAPI Route with Dependency Injection (HIGH FREQUENCY)

**Description**: API routes use FastAPI's dependency injection for auth, database, and rate limiting.

**Examples**:
- `backend/app/api/routes/query.py:26`
- `backend/app/api/routes/layers.py`

```python
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request, status
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUser, RateLimitedUser, require_scope, track_api_key_usage
from app.core.config import settings
from app.core.database import get_db
from app.schemas.query import QueryRequest, QueryResponse
from app.services.orchestrator import get_orchestrator

router = APIRouter()
limiter = Limiter(key_func=get_remote_address)

@router.post("/query", response_model=QueryResponse)
@limiter.limit(f"{settings.rate_limit_per_minute}/minute")
async def execute_query(
    request: Request,  # Required for rate limiter
    query_request: QueryRequest,
    background_tasks: BackgroundTasks,
    current_user: RateLimitedUser,  # JWT or API key with rate limiting
    scoped_user: User = Depends(require_scope("query")),  # Scope check
    db: AsyncSession = Depends(get_db),
) -> QueryResponse:
    """
    Execute a natural language GIS query.

    Docstring describes the flow and return type.
    """
    orchestrator = get_orchestrator()
    response = await orchestrator.execute(
        natural_query=query_request.query,
        db=db,
        user_id=current_user.id,
    )

    # Background task for usage tracking
    background_tasks.add_task(
        track_api_key_usage,
        db=db,
        user=current_user,
        endpoint="POST /api/v1/query",
        is_error=not response.success,
    )

    return response
```

**Key Dependencies**:
- `CurrentUser`: Annotated type for authenticated user
- `RateLimitedUser`: User with rate limit checking
- `require_scope(scope)`: Factory for scope validation
- `get_db`: Async database session

---

### Pattern 3.4: SQLAlchemy 2.0 Async Model (HIGH FREQUENCY)

**Description**: Database models using SQLAlchemy 2.0 style with `Mapped` type hints.

**Example**: `backend/app/models/user.py`

```python
import uuid
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.api_key import APIKey
    from app.models.layers import UserLayer

class User(Base):
    """User model for authentication."""

    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    email: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        index=True,
        nullable=False,
    )
    hashed_password: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )

    # Relationships
    layers: Mapped[list["UserLayer"]] = relationship(
        "UserLayer",
        back_populates="user",
        cascade="all, delete-orphan",
    )
```

**Quality Criteria**:
- Use `TYPE_CHECKING` for forward references to avoid circular imports
- Use `Mapped[type]` for all columns
- Use `mapped_column()` instead of `Column()`
- Use `datetime.now(UTC)` for timezone-aware timestamps
- Define `cascade="all, delete-orphan"` for owned relationships

---

### Pattern 3.5: Async Service with Type Hints (HIGH FREQUENCY)

**Description**: Service classes with async methods, comprehensive type hints, and docstrings.

**Example**: `backend/app/services/layers/layer_service.py`

```python
import logging
from functools import lru_cache
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.layers import UserLayer
from app.schemas.layers import ColumnSchema, GeometryType

logger = logging.getLogger(__name__)

class LayerServiceError(Exception):
    """Base exception for LayerService errors."""
    pass

class LayerNotFoundError(LayerServiceError):
    """Raised when a layer is not found."""
    pass

class LayerService:
    """
    Manage user layers and public datasets.

    Provides methods for:
    - Creating/dropping PostGIS tables
    - CRUD operations on layer metadata
    """

    async def get_user_layer(
        self,
        db: AsyncSession,
        layer_id: UUID,
        user_id: UUID,
    ) -> UserLayer | None:
        """
        Get a specific user layer.

        Args:
            db: Database session
            layer_id: Layer UUID
            user_id: User's UUID (for authorization)

        Returns:
            UserLayer or None if not found
        """
        result = await db.execute(
            select(UserLayer).where(
                UserLayer.id == layer_id,
                UserLayer.user_id == user_id,
            )
        )
        return result.scalar_one_or_none()

    async def get_allowed_tables(
        self,
        db: AsyncSession,
        user_id: UUID,
    ) -> frozenset[str]:
        """
        Get all table names a user can query.

        Returns:
            Immutable set of allowed table names
        """
        allowed = set(DEFAULT_TABLES)
        layers = await self.get_user_layers(db, user_id)
        for layer in layers:
            allowed.add(layer.get_table_name())
        return frozenset(allowed)

@lru_cache(maxsize=1)
def get_layer_service() -> LayerService:
    """Get or create the LayerService singleton."""
    return LayerService()
```

**Quality Criteria**:
- Define custom exception hierarchy
- Use Google-style docstrings with Args/Returns
- Return `frozenset` for immutable collections
- Combine `where()` clauses in single call

---

### Pattern 3.6: Configuration with pydantic-settings (MEDIUM FREQUENCY)

**Description**: Type-safe configuration loaded from environment variables.

**Example**: `backend/app/core/config.py`

```python
import logging
from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)

class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # Application
    app_name: str = "GeoNL Assistant"
    debug: bool = False
    log_level: str = "INFO"

    # Database
    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/geonl"

    # OpenAI
    openai_api_key: str = ""
    openai_model: str = "gpt-4-turbo"

    # Security
    secret_key: str = "dev-only-change-in-production-32ch"

    # Rate limiting
    rate_limit_per_minute: int = 30

    @field_validator("openai_api_key")
    @classmethod
    def validate_openai_key(cls, v: str) -> str:
        """Validate OpenAI API key is set."""
        if not v or len(v) < 20:
            logger.warning("OpenAI API key not set - LLM features will fail")
        return v

    @property
    def is_production(self) -> bool:
        """Check if running in production mode."""
        return not self.debug

@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()

settings = get_settings()
```

---

## 4. Frontend Patterns

### Pattern 4.1: Zustand Store with Actions (HIGH FREQUENCY)

**Description**: Global state management with typed state and actions.

**Example**: `frontend/src/stores/appStore.ts`

```typescript
import { create } from "zustand";
import type { FeatureCollection, Feature, Geometry } from "geojson";
import type { Message, MapState, TemporaryLayer } from "@/types";

interface AppState {
  // State
  sessionId: string;
  messages: Message[];
  isQuerying: boolean;
  queryResults: FeatureCollection | null;
  selectedFeature: Feature<Geometry> | null;

  // Actions
  addMessage: (message: Omit<Message, "id" | "timestamp">) => void;
  updateLastMessage: (updates: Partial<Message>) => void;
  clearMessages: () => void;
  setQuerying: (isQuerying: boolean) => void;
  setQueryResults: (results: FeatureCollection | null) => void;
}

export const useAppStore = create<AppState>((set) => ({
  // Initial state
  sessionId: crypto.randomUUID(),
  messages: [],
  isQuerying: false,
  queryResults: null,
  selectedFeature: null,

  // Actions
  addMessage: (message) =>
    set((state) => ({
      messages: [
        ...state.messages,
        {
          ...message,
          id: crypto.randomUUID(),
          timestamp: new Date(),
        },
      ],
    })),

  updateLastMessage: (updates) =>
    set((state) => {
      const messages = [...state.messages];
      if (messages.length > 0) {
        messages[messages.length - 1] = {
          ...messages[messages.length - 1],
          ...updates,
        };
      }
      return { messages };
    }),

  clearMessages: () =>
    set({
      messages: [],
      queryResults: null,
      sessionId: crypto.randomUUID(),
    }),

  setQuerying: (isQuerying) => set({ isQuerying }),
  setQueryResults: (queryResults) => set({ queryResults }),
}));
```

**Quality Criteria**:
- Separate state interface from actions
- Use `Omit<>` for action parameters that exclude auto-generated fields
- Use `Partial<>` for update actions
- Generate IDs inside actions, not callers

---

### Pattern 4.2: TanStack Query Mutation Hook (HIGH FREQUENCY)

**Description**: Custom hooks wrapping TanStack Query mutations with side effects.

**Example**: `frontend/src/hooks/useNLQuery.ts`

```typescript
"use client";

import { useMutation } from "@tanstack/react-query";
import { useSession } from "next-auth/react";
import { executeNLQuery } from "@/lib/api";
import { useAppStore } from "@/stores/appStore";
import type { QueryRequest, QueryResponse } from "@/types";

export function useNLQuery() {
  const { data: session } = useSession();
  const { addMessage, updateLastMessage, setQuerying, setQueryResults } = useAppStore();

  return useMutation({
    mutationFn: async (request: QueryRequest) => {
      const token = session?.accessToken;
      return executeNLQuery(request, token);
    },
    onMutate: () => {
      setQuerying(true);
      // Add placeholder loading message
      addMessage({
        role: "assistant",
        content: "",
        isLoading: true,
      });
    },
    onSuccess: (data: QueryResponse) => {
      updateLastMessage({
        content: data.explanation || `Found ${data.result_count} results.`,
        isLoading: false,
        geojson: data.geojson,
        suggestions: data.suggestions,
      });

      if (data.geojson) {
        setQueryResults(data.geojson);
      }
    },
    onError: (error: Error) => {
      updateLastMessage({
        content: "Sorry, I couldn't process your query.",
        isLoading: false,
        error: error.message,
      });
    },
    onSettled: () => {
      setQuerying(false);
    },
  });
}
```

**Quality Criteria**:
- Add `"use client"` directive for client components
- Use `onMutate` for optimistic updates
- Use `onSettled` for cleanup regardless of success/failure
- Extract store actions at hook level, not inside callbacks

---

### Pattern 4.3: Typed API Client Functions (HIGH FREQUENCY)

**Description**: Type-safe API functions with consistent error handling.

**Example**: `frontend/src/lib/api.ts`

```typescript
import type {
  QueryRequest,
  QueryResponse,
  ErrorResponse,
} from "@/types";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

class ApiError extends Error {
  code: string;
  details?: string;

  constructor(code: string, message: string, details?: string) {
    super(message);
    this.name = "ApiError";
    this.code = code;
    this.details = details;
  }
}

async function handleResponse<T>(response: Response): Promise<T> {
  if (!response.ok) {
    const error = (await response.json().catch(() => ({
      error: { code: "UNKNOWN", message: `HTTP ${response.status}` },
    }))) as ErrorResponse;

    throw new ApiError(
      error.error?.code || "UNKNOWN",
      error.error?.message || "Request failed",
      error.error?.details
    );
  }

  return response.json();
}

export async function executeNLQuery(
  request: QueryRequest,
  token?: string
): Promise<QueryResponse> {
  const response = await fetch(`${API_URL}/api/v1/query`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...(token && { Authorization: `Bearer ${token}` }),
    },
    body: JSON.stringify(request),
  });

  return handleResponse<QueryResponse>(response);
}

export { ApiError };
```

**Quality Criteria**:
- Define custom `ApiError` class with code and details
- Use generic `handleResponse<T>` for type-safe responses
- Spread optional headers conditionally
- Export error class for catch-block type checking

---

### Pattern 4.4: React Component with Props Interface (HIGH FREQUENCY)

**Description**: Functional components with TypeScript interfaces and composition.

**Example**: `frontend/src/components/chat/ChatInterface.tsx`

```typescript
"use client";

import { useEffect, useRef } from "react";
import { ScrollArea } from "@/components/ui";
import { MessageBubble } from "./MessageBubble";
import { QueryInput } from "./QueryInput";
import { useAppStore } from "@/stores/appStore";
import { useNLQuery } from "@/hooks/useNLQuery";
import { Map, MessageSquare, Trash2 } from "lucide-react";
import { Button } from "@/components/ui";

interface ChatInterfaceProps {
  className?: string;
}

export function ChatInterface({ className }: ChatInterfaceProps) {
  const { messages, isQuerying, clearMessages, addMessage, sessionId } = useAppStore();
  const { mutate: executeQuery } = useNLQuery();
  const scrollRef = useRef<HTMLDivElement>(null);

  // Auto-scroll to bottom on new messages
  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages]);

  const handleSubmit = (query: string) => {
    addMessage({
      role: "user",
      content: query,
    });
    executeQuery({ query, session_id: sessionId });
  };

  return (
    <div className={`flex h-full flex-col ${className || ""}`}>
      <header className="flex items-center justify-between border-b p-4">
        {/* Header content */}
      </header>

      <ScrollArea className="flex-1" ref={scrollRef}>
        <div className="space-y-4 p-4">
          {messages.length === 0 ? (
            <EmptyState />
          ) : (
            messages.map((message) => (
              <MessageBubble key={message.id} message={message} />
            ))
          )}
        </div>
      </ScrollArea>

      <footer className="border-t p-4">
        <QueryInput onSubmit={handleSubmit} isLoading={isQuerying} />
      </footer>
    </div>
  );
}

// Helper component in same file
function EmptyState() {
  return (
    <div className="flex flex-col items-center justify-center py-12 text-center">
      {/* Empty state content */}
    </div>
  );
}
```

**Quality Criteria**:
- Interface name: `{ComponentName}Props`
- Use `className?: string` for composable styling
- Extract handlers to named functions
- Co-locate simple helper components

---

### Pattern 4.5: Next.js Page with Auth (MEDIUM FREQUENCY)

**Description**: Page components with session handling and redirects.

**Example**: `frontend/src/app/page.tsx`

```typescript
"use client";

import { useState } from "react";
import { useSession } from "next-auth/react";
import { redirect } from "next/navigation";
import { ChatInterface } from "@/components/chat";
import { MapView } from "@/components/map";
import { useAppStore } from "@/stores/appStore";

export default function Home() {
  const { data: session, status } = useSession();
  const { queryResults } = useAppStore();
  const [showTable, setShowTable] = useState(false);

  // Loading state
  if (status === "loading") {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <div className="text-muted-foreground">Loading...</div>
      </div>
    );
  }

  // Auth redirect
  if (status === "unauthenticated") {
    redirect("/login");
  }

  const hasResults = queryResults && queryResults.features?.length > 0;

  return (
    <main className="flex h-screen overflow-hidden">
      {/* Layout content */}
    </main>
  );
}
```

---

## 5. Domain-Specific Patterns

### Pattern 5.1: LLM Prompt Template System (HIGH FREQUENCY - Domain Critical)

**Description**: Structured prompt templates with dynamic layer injection.

**Example**: `backend/app/services/llm/prompts.py`

```python
from dataclasses import dataclass

@dataclass
class LayerInfo:
    """Layer metadata for prompt building."""
    table_name: str
    display_name: str
    description: str | None
    geometry_type: str
    columns: list[dict]

# Base prompt header
QUERY_PARSING_SYSTEM_PROMPT_HEADER = """You are a GIS query parser. Convert natural language queries into structured JSON."""

# Layer descriptions (static)
DEFAULT_LAYER_DESCRIPTIONS = """
1. **geo_parks** - Parks and recreational areas
   - name (varchar): Park name
   - area_acres (numeric): Area in acres
   - geom (geometry): MultiPolygon
...
"""

# Schema and rules (constant)
QUERY_PARSING_SCHEMA_AND_RULES = """
## Output JSON Schema (QueryIntent)

```json
{
  "action": "select",
  "target_layer": "geo_parks|geo_restaurants|...",
  "columns": ["*"],
  "filters": [...],
  "spatial_relation": {...},
  "limit": 100
}
```

## Spatial Predicates
- **dwithin**: Within a distance (requires distance_meters)
- **within**: Completely inside another geometry
...

## Examples
Query: "Find restaurants within 500 meters of Central Park"
```json
{...}
```
"""

def format_layer_description(layer: LayerInfo, index: int) -> str:
    """Format a single layer's description for the LLM prompt."""
    desc = layer.description or f"User-uploaded {layer.geometry_type.lower()} data"
    lines = [f"{index}. **{layer.table_name}** - {layer.display_name} ({desc})"]

    for col in layer.columns:
        lines.append(f"   - {col.get('name')} ({col.get('type')})")

    lines.append(f"   - geom (geometry): {layer.geometry_type}")
    return "\n".join(lines)

def build_context_aware_prompt(
    conversation_context: str | None = None,
    user_layers: list[LayerInfo] | None = None,
) -> str:
    """Build the full system prompt with dynamic layers."""
    parts = [QUERY_PARSING_SYSTEM_PROMPT_HEADER]

    # Add layer descriptions
    parts.append("\n\n## Available Layers\n")
    parts.append(build_layer_descriptions(user_layers))

    # Add schema and rules
    parts.append(QUERY_PARSING_SCHEMA_AND_RULES)

    # Add context if provided
    if conversation_context:
        parts.append(CONTEXT_AWARE_RULES)
        parts.append(conversation_context)

    return "".join(parts)
```

**Quality Criteria**:
- Separate static template parts from dynamic content
- Use dataclasses for structured prompt data
- Include concrete examples in prompts
- Build prompts via composition, not string formatting

---

### Pattern 5.2: Multi-Layer SQL Security Validator (CRITICAL - Security)

**Description**: Defense-in-depth SQL validation with multiple security layers.

**Example**: `backend/app/services/gis/validators.py`

```python
import re
from dataclasses import dataclass
from functools import lru_cache

import sqlparse

@dataclass
class ValidationResult:
    """Result of SQL validation."""
    is_valid: bool
    error: str | None = None
    risk_level: str = "low"  # low, medium, high

class SQLValidator:
    """
    Multi-layer SQL validation to prevent injection attacks.

    Validation Layers:
    1. Pattern blocking (dangerous keywords/sequences)
    2. Statement type validation (only SELECT allowed)
    3. Table allowlist enforcement
    4. Function allowlist enforcement
    5. Query complexity scoring
    6. LIMIT requirement
    """

    BLOCKED_PATTERNS = [
        r";\s*DROP", r";\s*DELETE", r";\s*UPDATE", r";\s*INSERT",
        r"--", r"/\*", r"UNION\s+SELECT",
        r"pg_sleep", r"information_schema", r"pg_catalog",
    ]

    ALLOWED_FUNCTIONS = frozenset([
        "st_within", "st_contains", "st_intersects", "st_dwithin",
        "st_asgeojson", "st_buffer", "st_distance",
        "count", "sum", "avg", "min", "max",
        "lower", "upper", "trim", "coalesce",
    ])

    def __init__(self):
        self._blocked_regexes = [
            re.compile(pattern, re.IGNORECASE)
            for pattern in self.BLOCKED_PATTERNS
        ]

    def validate(
        self,
        sql: str,
        allowed_tables: frozenset[str] | None = None,
    ) -> ValidationResult:
        """Validate SQL through all security layers."""
        tables_to_check = allowed_tables or self.ALLOWED_TABLES

        # Layer 1: Pattern blocking
        result = self._check_blocked_patterns(sql)
        if not result.is_valid:
            return result

        # Layer 2: Statement type (SELECT only)
        result = self._check_statement_type(sql)
        if not result.is_valid:
            return result

        # Layer 3: Table allowlist
        result = self._check_tables(sql, tables_to_check)
        if not result.is_valid:
            return result

        # Layer 4: Function allowlist
        result = self._check_functions(sql)
        if not result.is_valid:
            return result

        # Layer 5: Complexity scoring
        result = self._check_complexity(sql)
        if not result.is_valid:
            return result

        # Layer 6: LIMIT requirement
        result = self._check_limit(sql)
        if not result.is_valid:
            return result

        return ValidationResult(is_valid=True)

    def _check_blocked_patterns(self, sql: str) -> ValidationResult:
        for regex in self._blocked_regexes:
            if regex.search(sql):
                return ValidationResult(
                    is_valid=False,
                    error="Blocked SQL pattern detected",
                    risk_level="high",
                )
        return ValidationResult(is_valid=True)
```

**Quality Criteria**:
- Pre-compile regex patterns in `__init__`
- Return structured validation results
- Include risk level for logging/monitoring
- Accept dynamic allowlists for user-specific tables

---

### Pattern 5.3: Orchestrator Pattern for Complex Workflows (HIGH FREQUENCY)

**Description**: Coordinate multi-step business processes with clear step-by-step flow.

**Example**: `backend/app/services/orchestrator.py`

```python
class QueryOrchestrator:
    """Orchestrates the complete query execution flow."""

    def __init__(self):
        self.openai_service = get_openai_service()
        self.query_builder = QueryBuilder()
        self.sql_validator = get_sql_validator()
        self.context_service = get_session_context_service()
        self.layer_service = get_layer_service()

    async def execute(
        self,
        natural_query: str,
        db: AsyncSession,
        session_id: str | None = None,
        user_id: UUID | None = None,
    ) -> QueryResponse:
        """Execute a natural language GIS query end-to-end."""
        start_time = time.time()

        try:
            # Step 1: Get conversation context
            conversation_context = None
            if session_id:
                session_context = self.context_service.get_context(session_id)
                if session_context.history:
                    conversation_context = session_context.get_conversation_summary()

            # Step 2: Fetch user's available layers
            allowed_tables = None
            if user_id:
                allowed_tables = await self.layer_service.get_allowed_tables(db, user_id)

            # Step 3: Parse natural language to QueryIntent
            query_intent = await self.openai_service.parse_query(
                natural_query, conversation_context
            )

            # Step 4: Build parameterized SQL
            sql, params = self.query_builder.build(query_intent, allowed_tables)

            # Step 5: Validate SQL for security
            validation = self.sql_validator.validate(sql, allowed_tables)
            if not validation.is_valid:
                return QueryResponse(
                    success=False,
                    query=natural_query,
                    explanation=f"Query blocked: {validation.error}",
                )

            # Step 6: Execute query
            geojson, result_count = await self._execute_query(db, sql, params)

            # Step 7: Generate explanation
            explanation = await self.openai_service.generate_explanation(
                natural_query, result_count, query_intent.target_layer
            )

            # Step 8: Update session context
            if session_id:
                self.context_service.update_context(
                    session_id=session_id,
                    natural_query=natural_query,
                    query_intent=query_intent,
                    result_count=result_count,
                )

            return QueryResponse(
                success=True,
                query=natural_query,
                generated_sql=sql,
                result_count=result_count,
                geojson=geojson,
                explanation=explanation,
                execution_time_ms=int((time.time() - start_time) * 1000),
            )

        except ValueError as e:
            return QueryResponse(
                success=False,
                query=natural_query,
                explanation="I couldn't understand that query.",
            )

        except Exception as e:
            logger.exception(f"Query execution error: {e}")
            return QueryResponse(
                success=False,
                query=natural_query,
                explanation="Something went wrong. Please try again.",
            )
```

**Quality Criteria**:
- Number steps in comments for clarity
- Inject dependencies via `__init__`
- Return success/failure in same response type
- Catch specific exceptions before generic

---

## 6. Testing Patterns

### Pattern 6.1: Parametrized Security Tests (CRITICAL)

**Description**: Comprehensive attack vector testing using pytest parametrize.

**Example**: `backend/tests/unit/services/test_validators.py`

```python
import pytest
from app.services.gis.validators import SQLValidator
from tests.fixtures.attack_vectors import (
    ALL_ATTACK_VECTORS,
    DML_DDL_ATTACKS,
    UNION_ATTACKS,
    VALID_QUERIES,
)

class TestSQLValidatorSecurity:
    """Test SQL validator security features."""

    @pytest.fixture
    def validator(self):
        """Get a fresh validator instance."""
        return SQLValidator()

    @pytest.mark.parametrize("attack", DML_DDL_ATTACKS)
    def test_blocks_dml_ddl_attacks(self, validator, attack):
        """DML/DDL statements must be blocked."""
        result = validator.validate(attack)
        assert not result.is_valid, f"Should block: {attack}"
        assert result.risk_level == "high"

    @pytest.mark.parametrize("attack", UNION_ATTACKS)
    def test_blocks_union_attacks(self, validator, attack):
        """UNION-based attacks must be blocked."""
        result = validator.validate(attack)
        assert not result.is_valid, f"Should block: {attack}"

    @pytest.mark.parametrize("query", VALID_QUERIES)
    def test_allows_valid_queries(self, validator, query):
        """Valid queries should pass validation."""
        result = validator.validate(query)
        assert result.is_valid, f"Should allow: {query}"

    @pytest.mark.parametrize("attack", ALL_ATTACK_VECTORS)
    def test_blocks_all_attack_vectors(self, validator, attack):
        """ALL attack vectors must be blocked."""
        result = validator.validate(attack)
        assert not result.is_valid, f"SECURITY FAILURE: {attack}"


class TestDynamicTableAllowlist:
    """Test dynamic table allowlist for user-uploaded layers."""

    @pytest.fixture
    def validator(self):
        return SQLValidator()

    def test_allows_user_table_when_in_allowlist(self, validator):
        """User tables should be allowed when in allowlist."""
        user_table = "geo_user_abc12345_coffee_shops"
        allowed_tables = frozenset([
            "geo_parks", "geo_restaurants", user_table,
        ])

        sql = f"SELECT * FROM {user_table} LIMIT 100"
        result = validator.validate(sql, allowed_tables=allowed_tables)
        assert result.is_valid

    def test_blocks_cross_user_spatial_query(self, validator):
        """Cannot spatially query another user's layer."""
        allowed = frozenset(["geo_parks", "geo_user_aaa_stores"])

        sql = """
        SELECT * FROM geo_user_aaa_stores t, geo_user_bbb_secret r
        WHERE ST_DWithin(t.geom::geography, r.geom::geography, 1000)
        LIMIT 100
        """

        result = validator.validate(sql, allowed_tables=allowed)
        assert not result.is_valid
```

**Quality Criteria**:
- Organize tests by security category
- Use fixtures for test instances
- Include meaningful assertion messages
- Test both positive and negative cases
- Use shared attack vector fixtures

---

## 7. Security Patterns

### Pattern 7.1: Dependency Injection for Auth (HIGH FREQUENCY)

**Description**: Type-annotated auth dependencies with scope checking.

**Example**: `backend/app/api/deps.py`

```python
from typing import Annotated
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer, APIKeyHeader

security = HTTPBearer(auto_error=False)
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)

async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(security)],
    db: AsyncSession = Depends(get_db),
) -> User:
    """Get the current authenticated user. Raises 401 if not authenticated."""
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )
    # ... validation logic
    return user

# Type aliases for clean endpoint signatures
CurrentUser = Annotated[User, Depends(get_current_user)]
OptionalUser = Annotated[User | None, Depends(get_current_user_optional)]
RateLimitedUser = Annotated[User, Depends(check_api_key_rate_limit)]

def require_scope(scope: str):
    """Factory for scope-checking dependencies."""
    async def scope_checker(user: CurrentUserOrAPIKey) -> User:
        if not hasattr(user, "_api_key"):
            return user  # JWT users bypass scope checks

        api_key = user._api_key
        if scope not in api_key.scopes:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Scope required: {scope}",
            )
        return user

    return scope_checker
```

---

## 8. Skill Recommendations

Based on the discovered patterns, here are recommended Claude Code Skills to create:

### 8.1 Backend API Route Skill
**Trigger**: "Create a new API endpoint", "Add route for..."
**Coverage**: FastAPI routes, dependency injection, rate limiting, Pydantic schemas

### 8.2 Service Layer Skill
**Trigger**: "Create a service for...", "Add business logic..."
**Coverage**: Service class pattern, singleton via lru_cache, async methods, error handling

### 8.3 Database Model Skill
**Trigger**: "Create a model for...", "Add database table..."
**Coverage**: SQLAlchemy 2.0 models, relationships, UUID primary keys

### 8.4 React Component Skill
**Trigger**: "Create a component for...", "Add UI for..."
**Coverage**: TypeScript interfaces, hooks, Zustand integration, shadcn/ui

### 8.5 Test Writing Skill
**Trigger**: "Write tests for...", "Add test coverage..."
**Coverage**: pytest patterns, parametrized tests, fixtures, security tests

### 8.6 LLM Prompt Engineering Skill
**Trigger**: "Create a prompt for...", "Add LLM feature..."
**Coverage**: Prompt templates, few-shot examples, structured outputs

### 8.7 Security Validation Skill
**Trigger**: "Add validation for...", "Secure the..."
**Coverage**: Input validation, SQL injection prevention, auth patterns

---

## Appendix: File Reference Index

| Pattern | Primary Example File |
|---------|---------------------|
| Service Singleton | `backend/app/services/orchestrator.py` |
| Pydantic Schema | `backend/app/schemas/query.py` |
| FastAPI Route | `backend/app/api/routes/query.py` |
| SQLAlchemy Model | `backend/app/models/user.py` |
| Config Settings | `backend/app/core/config.py` |
| Auth Dependencies | `backend/app/api/deps.py` |
| SQL Validator | `backend/app/services/gis/validators.py` |
| LLM Prompts | `backend/app/services/llm/prompts.py` |
| Zustand Store | `frontend/src/stores/appStore.ts` |
| Query Hook | `frontend/src/hooks/useNLQuery.ts` |
| API Client | `frontend/src/lib/api.ts` |
| React Component | `frontend/src/components/chat/ChatInterface.tsx` |
| Next.js Page | `frontend/src/app/page.tsx` |
| Security Tests | `backend/tests/unit/services/test_validators.py` |
