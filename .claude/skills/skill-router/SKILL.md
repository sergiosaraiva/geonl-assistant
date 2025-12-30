---
name: routing-skills
description: Meta-skill that dynamically discovers, ranks, and invokes appropriate skills based on task context, file paths, and domain analysis. Use when agents need to select the right skill for a given task without hardcoded references.
---

# Skill Router

A meta-skill that enables agents to dynamically discover and invoke appropriate skills based on context analysis, eliminating the need for hardcoded skill references.

## Quick Reference

- Analyze task context: file paths → layer, description → task type, keywords → domain
- Scan `.claude/skills/` to build skill registry
- Score skills: file path match (+50), task type match (+30), keyword match (+10 each)
- Return top 3 skills with confidence scores and reasoning
- Allow manual override via `forceSkill` parameter

## When to Use

- Agent needs to select appropriate skill for a task
- Working with unfamiliar code area where skill mapping is unclear
- Cross-cutting tasks that may involve multiple skills
- Automated pipelines that route tasks to specialists
- When skill selection should be transparent and auditable

## When NOT to Use

- Skill is explicitly specified by user or upstream agent
- Simple, single-skill tasks where routing overhead isn't justified
- When skill registry hasn't been initialized

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        Skill Router                              │
│  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐  │
│  │ Context Analyzer│  │  Skill Registry │  │  Skill Invoker  │  │
│  │                 │  │                 │  │                 │  │
│  │ • Parse paths   │  │ • Scan skills/  │  │ • Load skill    │  │
│  │ • Extract type  │  │ • Parse YAML    │  │ • Apply context │  │
│  │ • Find keywords │  │ • Build index   │  │ • Return result │  │
│  └─────────────────┘  └─────────────────┘  └─────────────────┘  │
│           │                   │                    │            │
│           └───────────────────┼────────────────────┘            │
│                               │                                  │
│                    ┌──────────▼──────────┐                      │
│                    │   Scoring Engine    │                      │
│                    │ • Path: +50 points  │                      │
│                    │ • Type: +30 points  │                      │
│                    │ • Keywords: +10 ea  │                      │
│                    └─────────────────────┘                      │
└─────────────────────────────────────────────────────────────────┘
```

## Input/Output Contract

### Input Schema

```json
{
  "task": "string - Description of the task to perform",
  "files": ["array of file paths affected by the task"],
  "context": "string - Additional context (optional)",
  "forceSkill": "string - Skip routing and use this skill (optional)",
  "excludeSkills": ["array of skills to exclude (optional)"]
}
```

### Output Schema

```json
{
  "success": true,
  "routing": {
    "analyzed_context": {
      "layer": "frontend | backend | database | testing | infrastructure",
      "task_type": "feature | bugfix | refactor | test | migration",
      "keywords": ["extracted", "keywords"],
      "confidence": 0.85
    },
    "recommendations": [
      {
        "rank": 1,
        "skill": "skill-name",
        "skill_path": ".claude/skills/category/skill-name.md",
        "confidence": 0.92,
        "reason": "Why this skill was selected",
        "next_steps": ["Recommended actions"]
      }
    ],
    "selected_skill": "skill-name",
    "decision_log": ["Step-by-step routing decisions"]
  }
}
```

## Decision Tree

```
Routing Request Received
│
├─ forceSkill provided?
│   └─ Yes → Return forced skill immediately
│
├─ Step 1: Analyze Context
│   ├─ Parse file paths → Determine layer
│   ├─ Analyze task → Determine task type
│   └─ Extract keywords → Build keyword list
│
├─ Step 2: Build Skill Registry
│   └─ Load skill metadata from .claude/skills/
│
├─ Step 3: Score Each Skill
│   ├─ Layer match? → +50 points
│   ├─ Task type match? → +30 points
│   └─ Keyword matches? → +10 each (max 30)
│
├─ Step 4: Rank and Select
│   ├─ Sort by total score
│   ├─ Top skill confidence >= 0.3?
│   │   ├─ Yes → Select top skill
│   │   └─ No → Return "no confident match"
│   └─ Return top 3 recommendations
│
└─ Output: Routing result with decision log
```

## Skill Registry

| Category | Skills | Layer |
|----------|--------|-------|
| frontend | implementing-react-components, managing-zustand-state, using-tanstack-query, building-api-client, implementing-leaflet-maps | frontend |
| backend | designing-api-endpoints, implementing-service-layer, writing-pydantic-schemas, integrating-llm-services, validating-llm-sql | backend |
| database | working-with-postgis | database |
| testing | writing-tests | testing |
| quality-security | reviewing-code-quality, scanning-security-vulnerabilities | quality/security |
| commands | running-dev-commands | infrastructure |
| continuous-improvement | improving-agent-skills | meta |

**Total: 17 skills**

### Skill Dependencies
Some skills invoke other skills:
- `using-tanstack-query` often pairs with `building-api-client`
- `designing-api-endpoints` often pairs with `writing-pydantic-schemas`
- `implementing-service-layer` may invoke `integrating-llm-services` for LLM features
- `working-with-postgis` pairs with `validating-llm-sql` for query security

## Quick Example

**Input:**
```json
{
  "task": "Add user authentication to the saved queries endpoint",
  "files": ["backend/app/api/routes/saved_queries.py"]
}
```

**Result:**
```
1. designing-api-endpoints (confidence: 0.80)
   Reason: Layer match: backend; Keywords: auth, endpoint
2. scanning-security-vulnerabilities (confidence: 0.60)
3. implementing-service-layer (confidence: 0.55)

Selected: designing-api-endpoints
```

## Advanced Features

For detailed implementation, see:
- **[IMPLEMENTATION.md](IMPLEMENTATION.md)** - Full function implementations (analyzeContext, buildSkillRegistry, scoreSkills, routeTask)
- **[EXAMPLES.md](EXAMPLES.md)** - Comprehensive usage examples with agent integration patterns

## Quality Checklist

- [ ] Context analysis extracts correct layer from file paths
- [ ] Task type detection handles common keywords
- [ ] Scoring produces expected rankings for known scenarios
- [ ] Decision log is clear and debuggable
- [ ] Force override works correctly
- [ ] Exclude list prevents unwanted skill selection
- [ ] Confidence threshold prevents poor matches

## Common Mistakes

- **Ignoring file path signals**: File paths are strong indicators → Always consider in scoring
- **Over-weighting keywords**: Single keyword shouldn't override layer match → Use balanced scoring
- **No fallback for unknown**: Tasks may not match any skill → Handle gracefully with low confidence
- **Hardcoding skill paths**: Skills may move → Use registry-based discovery

## Validation

- [ ] Test with frontend task → routes to frontend skill
- [ ] Test with backend task → routes to backend skill
- [ ] Test with ambiguous task → returns multiple recommendations
- [ ] Test with forceSkill → respects override
- [ ] Test with excludeSkills → excludes correctly

## Related Skills

All skills in `.claude/skills/` are potential routing targets:

### Frontend Skills (5)
- [implementing-react-components](../frontend/implementing-react-components.md)
- [managing-zustand-state](../frontend/managing-zustand-state.md)
- [using-tanstack-query](../frontend/using-tanstack-query.md)
- [building-api-client](../frontend/building-api-client.md)
- [implementing-leaflet-maps](../frontend/implementing-leaflet-maps.md)

### Backend Skills (5)
- [designing-api-endpoints](../backend/designing-api-endpoints.md)
- [implementing-service-layer](../backend/implementing-service-layer.md)
- [writing-pydantic-schemas](../backend/writing-pydantic-schemas.md)
- [integrating-llm-services](../backend/integrating-llm-services.md)
- [validating-llm-sql](../backend/validating-llm-sql.md)

### Database Skills (1)
- [working-with-postgis](../database/working-with-postgis.md)

### Testing Skills (1)
- [writing-tests](../testing/writing-tests.md)

### Quality & Security Skills (2)
- [reviewing-code-quality](../quality-security/reviewing-code-quality.md)
- [scanning-security-vulnerabilities](../quality-security/scanning-security-vulnerabilities.md)

### Commands (1)
- [running-dev-commands](../commands/running-dev-commands.md)

### Continuous Improvement (1)
- [improving-agent-skills](../continuous-improvement/SKILL.md)

### Meta (1)
- [routing-skills](../skill-router/SKILL.md) (this skill)
