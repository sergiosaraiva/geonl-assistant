# Skill Router Implementation

Detailed implementation of the skill router functions. See [SKILL.md](SKILL.md) for overview.

## Function 1: analyzeContext

Extracts layer, task type, and keywords from the input.

```python
def analyzeContext(task: str, files: list[str], context: str = "") -> dict:
    """
    Analyze task and files to extract routing context.

    Returns:
        {
            "layer": str,
            "task_type": str,
            "keywords": list[str],
            "confidence": float
        }
    """
    result = {
        "layer": "unknown",
        "task_type": "feature",
        "keywords": [],
        "confidence": 0.5
    }

    # === Layer Detection from File Paths ===
    layer_patterns = {
        "frontend": [
            r"frontend/", r"src/components/", r"src/app/", r"src/pages/",
            r"\.tsx?$", r"\.jsx?$", r"\.vue$", r"\.svelte$",
            r"stores/", r"hooks/", r"styles/"
        ],
        "backend": [
            r"backend/", r"app/api/", r"app/services/", r"app/core/",
            r"routes/", r"controllers/", r"services/",
            r"\.py$", r"\.go$", r"\.java$", r"\.cs$"
        ],
        "database": [
            r"migrations/", r"models/", r"schemas/", r"database/",
            r"\.sql$", r"alembic/", r"seeds/"
        ],
        "testing": [
            r"tests/", r"test_", r"\.test\.", r"\.spec\.",
            r"__tests__/", r"conftest\.py", r"fixtures/"
        ],
        "infrastructure": [
            r"docker/", r"\.dockerfile$", r"docker-compose",
            r"terraform/", r"\.tf$", r"kubernetes/", r"\.yaml$",
            r"infrastructure/", r"deploy/"
        ]
    }

    layer_scores = {layer: 0 for layer in layer_patterns}

    for file_path in files:
        file_lower = file_path.lower()
        for layer, patterns in layer_patterns.items():
            for pattern in patterns:
                if re.search(pattern, file_lower):
                    layer_scores[layer] += 1

    if max(layer_scores.values()) > 0:
        result["layer"] = max(layer_scores, key=layer_scores.get)
        result["confidence"] += 0.2

    # === Task Type Detection ===
    task_lower = (task + " " + context).lower()

    task_type_keywords = {
        "feature": ["add", "create", "implement", "new", "build", "introduce"],
        "bugfix": ["fix", "bug", "issue", "error", "broken", "wrong", "incorrect"],
        "refactor": ["refactor", "clean", "improve", "optimize", "restructure"],
        "test": ["test", "spec", "coverage", "assert", "mock", "verify"],
        "migration": ["migrate", "migration", "upgrade", "schema", "alembic"],
        "documentation": ["document", "docs", "readme", "comment", "explain"]
    }

    task_type_scores = {tt: 0 for tt in task_type_keywords}

    for task_type, keywords in task_type_keywords.items():
        for keyword in keywords:
            if keyword in task_lower:
                task_type_scores[task_type] += 1

    if max(task_type_scores.values()) > 0:
        result["task_type"] = max(task_type_scores, key=task_type_scores.get)
        result["confidence"] += 0.15

    # === Keyword Extraction ===
    domain_keywords = [
        # Frontend
        "component", "state", "ui", "button", "form", "modal", "layout",
        "responsive", "style", "css", "animation", "hook", "store",
        # Backend
        "endpoint", "api", "service", "validation", "auth", "middleware",
        "request", "response", "error", "exception", "logging",
        # Database
        "query", "sql", "schema", "table", "index", "constraint",
        "spatial", "geometry", "postgis", "migration",
        # GIS-specific
        "map", "layer", "geojson", "coordinate", "distance", "polygon",
        # Security
        "security", "injection", "sanitize", "validate", "auth", "permission",
        # Testing
        "unit", "integration", "mock", "fixture", "coverage", "assertion"
    ]

    found_keywords = []
    for keyword in domain_keywords:
        if keyword in task_lower:
            found_keywords.append(keyword)

    result["keywords"] = found_keywords
    result["confidence"] = min(result["confidence"] + len(found_keywords) * 0.05, 0.99)

    return result
```

## Function 2: buildSkillRegistry

Scans and indexes available skills.

```python
def buildSkillRegistry(skills_path: str = ".claude/skills") -> list[dict]:
    """
    Scan skills directory and build registry with metadata.

    Returns:
        List of skill metadata dictionaries
    """
    registry = []

    # Skill categories and their files
    skill_categories = {
        "frontend": [
            "implementing-react-components",
            "managing-zustand-state",
            "using-tanstack-query",
            "building-api-client"
        ],
        "backend": [
            "designing-api-endpoints",
            "implementing-service-layer",
            "writing-pydantic-schemas",
            "building-llm-prompts",
            "validating-llm-sql"
        ],
        "database": [
            "designing-postgis-schemas",
            "writing-spatial-queries"
        ],
        "testing": [
            "writing-unit-tests",
            "writing-api-tests"
        ],
        "quality-security": [
            "reviewing-code-quality",
            "scanning-security-vulnerabilities"
        ],
        "deployment": [
            "verifying-builds"
        ],
        "commands": [
            "quick-commands"
        ],
        "continuous-improvement": [
            "improving-agent-skills"
        ]
    }

    # Skill metadata (derived from YAML frontmatter and content)
    skill_metadata = {
        "implementing-react-components": {
            "layer": "frontend",
            "task_types": ["feature", "bugfix", "refactor"],
            "keywords": ["component", "react", "ui", "tsx", "props", "state", "hook"],
            "description": "Creates React components with TypeScript and shadcn/ui"
        },
        "managing-zustand-state": {
            "layer": "frontend",
            "task_types": ["feature", "refactor"],
            "keywords": ["state", "store", "zustand", "global", "selector"],
            "description": "Manages global state with Zustand stores"
        },
        "using-tanstack-query": {
            "layer": "frontend",
            "task_types": ["feature", "refactor"],
            "keywords": ["query", "mutation", "hook", "api", "fetch", "server", "cache"],
            "description": "Creates TanStack Query mutations and queries for API data"
        },
        "building-api-client": {
            "layer": "frontend",
            "task_types": ["feature", "refactor"],
            "keywords": ["api", "client", "fetch", "request", "response", "error"],
            "description": "Creates typed API client functions with error handling"
        },
        "designing-api-endpoints": {
            "layer": "backend",
            "task_types": ["feature", "refactor"],
            "keywords": ["api", "endpoint", "route", "rest", "fastapi", "pydantic"],
            "description": "Creates FastAPI endpoints with Pydantic validation"
        },
        "implementing-service-layer": {
            "layer": "backend",
            "task_types": ["feature", "refactor"],
            "keywords": ["service", "business", "logic", "async", "dependency"],
            "description": "Creates service classes for business logic"
        },
        "writing-pydantic-schemas": {
            "layer": "backend",
            "task_types": ["feature", "refactor"],
            "keywords": ["schema", "pydantic", "validation", "model", "request", "response", "dto"],
            "description": "Creates Pydantic 2.0 schemas with validation and serialization"
        },
        "building-llm-prompts": {
            "layer": "backend",
            "task_types": ["feature", "refactor"],
            "keywords": ["llm", "prompt", "openai", "gpt", "template", "parser", "ai"],
            "description": "Creates LLM prompts and structured output parsers"
        },
        "validating-llm-sql": {
            "layer": "backend",
            "task_types": ["feature", "bugfix", "security"],
            "keywords": ["sql", "injection", "security", "validation", "llm", "query"],
            "description": "Validates LLM-generated SQL for security"
        },
        "designing-postgis-schemas": {
            "layer": "database",
            "task_types": ["feature", "migration"],
            "keywords": ["schema", "postgis", "table", "migration", "geometry", "index"],
            "description": "Designs PostGIS schemas with spatial indexing"
        },
        "writing-spatial-queries": {
            "layer": "database",
            "task_types": ["feature", "bugfix"],
            "keywords": ["query", "spatial", "postgis", "distance", "within", "intersects"],
            "description": "Writes PostGIS spatial queries"
        },
        "writing-unit-tests": {
            "layer": "testing",
            "task_types": ["test", "feature"],
            "keywords": ["unit", "test", "pytest", "mock", "fixture", "assert"],
            "description": "Creates pytest unit tests with mocks"
        },
        "writing-api-tests": {
            "layer": "testing",
            "task_types": ["test", "feature"],
            "keywords": ["integration", "api", "test", "httpx", "endpoint", "fixture"],
            "description": "Creates FastAPI integration tests"
        },
        "reviewing-code-quality": {
            "layer": "quality",
            "task_types": ["review", "refactor"],
            "keywords": ["review", "quality", "pattern", "convention", "type", "lint"],
            "description": "Reviews code for quality and patterns"
        },
        "scanning-security-vulnerabilities": {
            "layer": "security",
            "task_types": ["security", "review"],
            "keywords": ["security", "vulnerability", "injection", "auth", "scan"],
            "description": "Scans code for security vulnerabilities"
        },
        "verifying-builds": {
            "layer": "deployment",
            "task_types": ["deployment", "test"],
            "keywords": ["build", "deploy", "docker", "ci", "verify", "pipeline"],
            "description": "Verifies builds and deployment readiness"
        },
        "quick-commands": {
            "layer": "infrastructure",
            "task_types": ["deployment", "test", "migration"],
            "keywords": ["dev", "test", "db", "lint", "deploy", "gen", "start", "migrate", "seed"],
            "description": "Quick development commands for starting services, testing, database ops, and code generation"
        },
        "improving-agent-skills": {
            "layer": "meta",
            "task_types": ["review", "maintenance", "improvement"],
            "keywords": ["error", "fix", "improve", "skill", "agent", "maintenance", "review", "report"],
            "description": "Process error reports and improve agent-skill framework accuracy"
        }
    }

    for category, skills in skill_categories.items():
        for skill_name in skills:
            if skill_name in skill_metadata:
                meta = skill_metadata[skill_name]
                registry.append({
                    "name": skill_name,
                    "category": category,
                    "path": f".claude/skills/{category}/{skill_name}.md",
                    "layer": meta["layer"],
                    "task_types": meta["task_types"],
                    "keywords": meta["keywords"],
                    "description": meta["description"]
                })

    return registry
```

## Function 3: scoreSkills

Ranks skills by relevance to the context.

```python
def scoreSkills(context: dict, registry: list[dict], exclude: list[str] = []) -> list[dict]:
    """
    Score and rank skills by relevance to the analyzed context.

    Scoring Algorithm:
    - Layer/path match: +50 points
    - Task type match: +30 points
    - Keyword match: +10 points per keyword
    - Maximum score: 100 (capped)

    Returns:
        Sorted list of skills with scores
    """
    scored_skills = []

    for skill in registry:
        if skill["name"] in exclude:
            continue

        score_breakdown = {
            "path_match": 0,
            "task_type_match": 0,
            "keyword_matches": 0,
            "total": 0
        }
        reasons = []

        # === Layer/Path Match (+50) ===
        if context["layer"] == skill["layer"]:
            score_breakdown["path_match"] = 50
            reasons.append(f"Layer match: {context['layer']}")
        elif context["layer"] == "unknown":
            score_breakdown["path_match"] = 10

        # === Task Type Match (+30) ===
        if context["task_type"] in skill["task_types"]:
            score_breakdown["task_type_match"] = 30
            reasons.append(f"Task type match: {context['task_type']}")

        # === Keyword Matches (+10 each, max 30) ===
        matched_keywords = []
        for keyword in context["keywords"]:
            if keyword in skill["keywords"]:
                matched_keywords.append(keyword)

        keyword_score = min(len(matched_keywords) * 10, 30)
        score_breakdown["keyword_matches"] = keyword_score
        if matched_keywords:
            reasons.append(f"Keywords: {', '.join(matched_keywords)}")

        # === Total Score ===
        total = sum([
            score_breakdown["path_match"],
            score_breakdown["task_type_match"],
            score_breakdown["keyword_matches"]
        ])
        score_breakdown["total"] = min(total, 100)

        # === Confidence (normalized 0-1) ===
        confidence = score_breakdown["total"] / 100

        scored_skills.append({
            "skill": skill["name"],
            "skill_path": skill["path"],
            "category": skill["category"],
            "description": skill["description"],
            "confidence": confidence,
            "score_breakdown": score_breakdown,
            "reason": "; ".join(reasons) if reasons else "No strong matches found",
            "next_steps": generateNextSteps(skill, context)
        })

    scored_skills.sort(key=lambda x: x["confidence"], reverse=True)

    for i, skill in enumerate(scored_skills):
        skill["rank"] = i + 1

    return scored_skills[:5]


def generateNextSteps(skill: dict, context: dict) -> list[str]:
    """Generate recommended next steps for a skill."""
    next_steps_map = {
        "implementing-react-components": [
            "Read component patterns from skill",
            "Check existing similar components",
            "Implement following shadcn/ui patterns"
        ],
        "managing-zustand-state": [
            "Review existing stores in stores/",
            "Design state shape and actions",
            "Implement with selectors"
        ],
        "using-tanstack-query": [
            "Define query key structure",
            "Create mutation with onSuccess handlers",
            "Connect to Zustand store for state updates"
        ],
        "building-api-client": [
            "Define typed request/response interfaces",
            "Create fetch function with error handling",
            "Export ApiError class for error typing"
        ],
        "designing-api-endpoints": [
            "Define Pydantic request/response schemas",
            "Create route with proper dependencies",
            "Add to router registration"
        ],
        "implementing-service-layer": [
            "Design service with dependency injection",
            "Implement async methods",
            "Add structured logging"
        ],
        "writing-pydantic-schemas": [
            "Define base model with model_config",
            "Add Field validators with constraints",
            "Use Enums for constrained choices"
        ],
        "building-llm-prompts": [
            "Design system prompt with clear instructions",
            "Create JSON schema for structured output",
            "Implement response parser with validation"
        ],
        "validating-llm-sql": [
            "Review all SQL generation paths",
            "Verify parameterized queries",
            "Check table/function allowlists"
        ],
        "designing-postgis-schemas": [
            "Design table with SRID 4326",
            "Create GiST index on geometry",
            "Add ST_IsValid constraint"
        ],
        "writing-spatial-queries": [
            "Use ::geography for distances",
            "Include ST_AsGeoJSON output",
            "Ensure LIMIT clause present"
        ],
        "writing-unit-tests": [
            "Create test fixtures",
            "Mock external dependencies",
            "Test edge cases and errors"
        ],
        "writing-api-tests": [
            "Set up test database fixtures",
            "Test success and error paths",
            "Verify authentication handling"
        ],
        "reviewing-code-quality": [
            "Check type hints completeness",
            "Verify error handling patterns",
            "Review against quality checklist"
        ],
        "scanning-security-vulnerabilities": [
            "Check SQL injection vectors",
            "Verify authentication on endpoints",
            "Scan for hardcoded secrets"
        ],
        "verifying-builds": [
            "Run type checkers (mypy/tsc)",
            "Run linters (ruff/eslint)",
            "Execute test suite"
        ],
        "improving-agent-skills": [
            "Review error report for root cause",
            "Verify ground truth against codebase",
            "Update affected skill with citations",
            "Add regression test"
        ]
    }

    return next_steps_map.get(skill["name"], ["Apply skill guidelines", "Verify implementation"])
```

## Function 4: routeTask (Main Entry Point)

Orchestrates the routing process.

```python
def routeTask(input_data: dict) -> dict:
    """
    Main routing function that analyzes context, scores skills, and returns recommendations.

    Args:
        input_data: {
            "task": str,
            "files": list[str],
            "context": str (optional),
            "forceSkill": str (optional),
            "excludeSkills": list[str] (optional)
        }

    Returns:
        Routing result with recommendations
    """
    decision_log = []

    # === Handle Force Override ===
    if input_data.get("forceSkill"):
        forced = input_data["forceSkill"]
        decision_log.append(f"Force override: using {forced}")
        return {
            "success": True,
            "routing": {
                "analyzed_context": None,
                "recommendations": [{
                    "rank": 1,
                    "skill": forced,
                    "confidence": 1.0,
                    "reason": "Manually specified via forceSkill",
                    "next_steps": ["Load and apply skill directly"]
                }],
                "selected_skill": forced,
                "decision_log": decision_log
            }
        }

    # === Step 1: Analyze Context ===
    decision_log.append("Step 1: Analyzing context...")

    context = analyzeContext(
        task=input_data["task"],
        files=input_data.get("files", []),
        context=input_data.get("context", "")
    )

    decision_log.append(f"  Layer detected: {context['layer']}")
    decision_log.append(f"  Task type: {context['task_type']}")
    decision_log.append(f"  Keywords: {context['keywords']}")
    decision_log.append(f"  Context confidence: {context['confidence']:.2f}")

    # === Step 2: Build Skill Registry ===
    decision_log.append("Step 2: Building skill registry...")

    registry = buildSkillRegistry()
    decision_log.append(f"  Found {len(registry)} skills")

    # === Step 3: Score Skills ===
    decision_log.append("Step 3: Scoring skills...")

    exclude = input_data.get("excludeSkills", [])
    ranked_skills = scoreSkills(context, registry, exclude)

    for skill in ranked_skills[:3]:
        decision_log.append(
            f"  {skill['rank']}. {skill['skill']} "
            f"(confidence: {skill['confidence']:.2f})"
        )

    # === Step 4: Select Best Skill ===
    decision_log.append("Step 4: Selecting skill...")

    if ranked_skills and ranked_skills[0]["confidence"] >= 0.3:
        selected = ranked_skills[0]["skill"]
        decision_log.append(f"  Selected: {selected}")
    else:
        selected = None
        decision_log.append("  No skill with sufficient confidence")

    return {
        "success": True,
        "routing": {
            "analyzed_context": context,
            "recommendations": ranked_skills[:3],
            "selected_skill": selected,
            "decision_log": decision_log
        }
    }
```
