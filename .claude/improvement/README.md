# Agent-Skill Framework Continuous Improvement

This directory contains the continuous improvement system for the GeoNL Agent-Skill framework.

## Overview

The Agent-Skill framework learns from mistakes through systematic error capture, root cause analysis, and iterative refinement. Every error becomes an opportunity to improve.

```
┌─────────────────────────────────────────────────────────────────┐
│                    Continuous Improvement Cycle                  │
│                                                                  │
│    ┌──────────┐    ┌──────────┐    ┌──────────┐    ┌─────────┐ │
│    │  Error   │───▶│  Root    │───▶│  Ground  │───▶│  Update │ │
│    │  Occurs  │    │  Cause   │    │  Truth   │    │  Skill  │ │
│    └──────────┘    │ Analysis │    │  Verify  │    └────┬────┘ │
│         ▲          └──────────┘    └──────────┘         │      │
│         │                                               │      │
│         │          ┌──────────┐    ┌──────────┐        │      │
│         └──────────│  Monitor │◀───│   Test   │◀───────┘      │
│                    │  Usage   │    │   Fix    │               │
│                    └──────────┘    └──────────┘               │
└─────────────────────────────────────────────────────────────────┘
```

## Directory Structure

```
.claude/improvement/
├── README.md                      # This file
├── error-template.md              # Template for reporting errors
├── maintenance-checklist.md       # Quarterly maintenance checklist
├── validation-tests.md            # Regression test suite
└── errors/                        # Error reports directory
    └── YYYY-MM-DD-description.md  # Individual error reports

.claude/skills/continuous-improvement/
├── SKILL.md                       # Improvement workflow skill
└── IMPLEMENTATION.md              # Detailed procedures
```

## When to Report Framework Errors

### DO Report When:

| Situation | Example |
|-----------|---------|
| Agent gives wrong guidance | "Use Mapbox" when project uses Leaflet |
| Skill references outdated pattern | Service pattern changed, skill shows old way |
| Skill-router selects wrong skill | Asked for "create component", routed to backend skill |
| Agent misses important consideration | Didn't mention security for auth endpoint |
| Quality checks don't catch real issue | Approved code with SQL injection |
| Agent hallucinates facts | Invents API endpoints that don't exist |

### DON'T Report When:

| Situation | Why |
|-----------|-----|
| User error | Training issue, not framework bug |
| Legitimate trade-offs | Document as "known alternative" |
| Known limitations | Already documented |
| Feature requests | Route to requirements-analyst |
| Actual code bugs | Route to code-engineer |

## How to Report an Error

### Step 1: Copy the Template
```bash
cp .claude/improvement/error-template.md .claude/improvement/errors/$(date +%Y-%m-%d)-[short-description].md
```

### Step 2: Fill Out All Sections
- Be specific about what happened
- Include exact input/output
- Note the expected vs actual behavior

### Step 3: Verify Ground Truth
- Check actual codebase files
- Cite file:line for correct pattern
- Don't guess - verify

### Step 4: Save and Continue
- Save the error report
- Tag for review if High/Critical
- Continue your work (don't block)

## Error Severity Guide

| Severity | Definition | Response Time |
|----------|------------|---------------|
| **Critical** | Security issue, data loss, completely wrong guidance that could cause production issues | Same day |
| **High** | Major workflow blocked, incorrect pattern causes bugs in new code | Within 48 hours |
| **Medium** | Suboptimal guidance, inefficient approach, missing considerations | Within 1 week |
| **Low** | Minor inaccuracies, cosmetic issues, outdated examples | Within 2 weeks |

## Review Cadence

| Review Type | Frequency | Focus |
|-------------|-----------|-------|
| **Triage** | Daily | Critical/High errors |
| **Weekly Review** | Weekly | All open errors, patterns |
| **Maintenance** | Quarterly | Full framework health |

## Quality Gates

Every fix must meet these requirements before closing:

- [ ] **Evidence**: Fix cites actual codebase file
- [ ] **Verification**: Ground truth confirmed before update
- [ ] **Testing**: Regression test added and passes
- [ ] **No Staleness**: Resolved within 14 days

## Metrics Targets

| Metric | Target |
|--------|--------|
| Error recurrence rate | <5% |
| Average resolution time | <7 days |
| Ground truth verification rate | 100% |
| Test coverage for errors | 100% |
| Skill alignment score | >85% |

## Key Principles

### 1. Ground Truth Over Assumptions

**Wrong**: "I think the pattern should be X"
**Right**: "The pattern in `backend/app/services/orchestrator.py:45` is X"

Every skill update must cite actual codebase files.

### 2. Test Before Close

**Wrong**: Update skill, mark resolved
**Right**: Update skill, add test, run test, verify pass, then resolve

### 3. Minimal Effective Fix

**Wrong**: Refactor entire skill for one edge case
**Right**: Add targeted fix with clear documentation

### 4. Pattern Over Instance

If the same error happens 3+ times:
- It's a systemic issue, not an edge case
- Run pattern discovery on the affected area
- Consider whether multiple skills need update

## Getting Help

- **Skill Router Issues**: Check `.claude/skills/skill-router/SKILL.md`
- **Agent Workflow Issues**: Check `.claude/agents/[agent-name].md`
- **Pattern Discovery**: Run codebase analysis from `.claude/discovery/`
- **Best Practices**: See [Anthropic Agent Skills Documentation](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices)

## Related Documentation

- [SKILL.md](../skills/continuous-improvement/SKILL.md) - Improvement workflow
- [IMPLEMENTATION.md](../skills/continuous-improvement/IMPLEMENTATION.md) - Detailed procedures
- [Skill-Router](../skills/skill-router/SKILL.md) - How skills are selected
- [CLAUDE.md](../../CLAUDE.md) - Project guidelines
