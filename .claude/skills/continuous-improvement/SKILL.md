---
name: improving-agent-skills
description: Process error reports, analyze framework gaps, and evolve skills to prevent recurring mistakes. Use when reviewing errors, performing maintenance, or improving skill accuracy based on real-world usage.
---

# Continuous Improvement Skill

## Purpose

Transform errors into framework improvements through systematic analysis, ground-truth verification, and iterative refinement.

## Quick Reference

```
Error Captured → Root Cause Analysis → Ground Truth Verification → Update Skill → Add Test → Validate
```

**Key Principle**: Every skill update must cite actual codebase files. Never update skills based on assumptions.

## When to Use

- Error report filed against agent/skill behavior
- Weekly error review session
- Quarterly maintenance cycle
- Skill accuracy drops below threshold
- Pattern drift detected in codebase

## When NOT to Use

- User misunderstood how to use the tool (training issue)
- Legitimate design trade-offs (document as "known behavior")
- Feature request (route to requirements-analyst)
- Bug in actual code (route to code-engineer)

## Workflow

### Phase 1: Error Capture (Immediate)

When an error occurs:

1. **Developer fills error template**: `.claude/improvement/error-template.md`
2. **Saves to errors directory**: `.claude/improvement/errors/YYYY-MM-DD-[description].md`
3. **Tags severity**: Critical/High get immediate attention
4. **Continues work**: Don't block on the report

**Critical**: Include the exact scenario that failed - this becomes the regression test.

### Phase 2: Root Cause Analysis (Within 48h for High/Critical)

For each error report:

```
1. Classify Error Type
   ├── Hallucination → Verify against codebase
   ├── Outdated Pattern → Find current pattern
   ├── Missing Skill → Evaluate if new skill needed
   ├── Wrong Routing → Check skill-router scoring
   ├── Incomplete Skill → Identify gap
   ├── Agent Logic Error → Trace workflow
   └── Guardrail Gap → Design check

2. Verify Ground Truth
   ├── Read actual codebase files
   ├── Find working examples
   ├── Check project documentation
   └── Consult team if needed

3. Document Evidence
   └── Cite file:line for every claim
```

**Ground Truth Verification Checklist**:
- [ ] Found exact file where pattern is implemented
- [ ] Verified pattern is current (not deprecated code)
- [ ] Confirmed with at least 2 usage examples
- [ ] Checked CLAUDE.md for relevant guidelines

### Phase 3: Framework Updates

Apply fixes based on error type:

#### For Hallucinations
```markdown
## In the affected skill, add to "Common Mistakes" section:

### Hallucination: [Description]
**Wrong**: [What was incorrectly stated]
**Correct**: [Verified truth from codebase]
**Source**: `[file:line]`
```

#### For Outdated Patterns
```markdown
## Update the affected pattern section:

### [Pattern Name]
**Current Implementation** (as of YYYY-MM-DD):
```python
# Source: backend/app/services/example.py:45-60
[Updated code pattern]
```

**Previous Pattern** (deprecated):
<details>
<summary>Old approach (pre-YYYY-MM)</summary>
[Old pattern - kept for reference]
</details>
```

#### For Missing Skills
1. Evaluate if gap is common enough to warrant new skill
2. If yes, create skill following naming convention: `[gerund]-[domain].md`
3. Include minimum viable content:
   - YAML frontmatter with name and description
   - Quick Reference
   - When to Use / When NOT to Use
   - At least one codebase-cited example

#### For Wrong Routing
Update `.claude/skills/skill-router/IMPLEMENTATION.md`:
```python
# Add keywords that should have triggered correct skill
"[skill-name]": {
    "keywords": [..., "[new-keyword]"],
    ...
}
```

#### For Guardrail Gaps
Add validation check to skill:
```markdown
## Quality Checklist (add item)
- [ ] [New check based on error]
```

### Phase 4: Validation

Before closing error report:

1. **Re-run original scenario**
   ```
   Input: [Exact input from error report]
   Expected: [Correct behavior]
   Result: [Actual result after fix]
   ```

2. **Add to test suite**
   Create entry in `.claude/improvement/validation-tests.md`

3. **Verify no regressions**
   Run related test scenarios

### Phase 5: Knowledge Sharing (Monthly)

1. **Analyze error trends**
   ```
   - Most common error types
   - Skills with most errors
   - Agents with most errors
   - Patterns causing confusion
   ```

2. **Identify systemic issues**
   - Same error across multiple skills → Update shared guidance
   - Pattern drift → Run codebase discovery
   - Routing issues → Recalibrate scoring

3. **Update team**
   - Share learnings
   - Update onboarding materials
   - Revise skill-router metadata

## Error Classification Guide

### Hallucination Indicators
- Agent states something not in any file
- Agent invents API endpoints, function names, or parameters
- Agent describes behavior that doesn't match code

**Fix**: Add explicit grounding, cite sources, add "I don't know" permission

### Outdated Pattern Indicators
- Pattern exists but code has moved/changed
- Examples use old API versions
- File paths no longer valid

**Fix**: Re-run pattern discovery, update with current files

### Missing Skill Indicators
- Error type has no matching skill
- Skill-router returns low confidence
- Agent improvises without guidance

**Fix**: Create new skill if gap is common, otherwise document as edge case

### Wrong Routing Indicators
- Correct skill exists but wasn't selected
- Skill-router chose superficially similar skill
- Keywords didn't trigger correct skill

**Fix**: Update skill-router metadata, add keywords, adjust scoring

## Quality Gates

| Gate | Requirement |
|------|-------------|
| Evidence | Every fix cites actual codebase file |
| Verification | Ground truth confirmed before update |
| Testing | Regression test added and passes |
| No Staleness | Error reports resolved within 14 days |
| Recurrence | Same error doesn't repeat |

## Metrics

Track these metrics weekly:

| Metric | Target | Action if Below |
|--------|--------|-----------------|
| Error recurrence rate | <5% | Strengthen guardrails |
| Resolution time | <7 days | Add resources |
| Ground truth verification rate | 100% | Enforce checklist |
| Test coverage for errors | 100% | Add tests before closing |
| Skill alignment score | >85% | Run pattern discovery |

## Decision Trees

### Should This Error Create a New Skill?

```
Is this error type recurring?
├── No → Add to existing skill as edge case
└── Yes → Is there a related skill?
    ├── Yes → Extend existing skill
    └── No → Does it represent a distinct capability?
        ├── Yes → Create new skill
        └── No → Add to general guidance in CLAUDE.md
```

### Should This Error Update Skill-Router?

```
Was the correct skill available?
├── No → Create skill first, then update router
└── Yes → Did router select it?
    ├── Yes → Issue is in skill content, not routing
    └── No → Why not?
        ├── Low score → Add keywords/adjust weights
        ├── Wrong layer detected → Fix layer patterns
        └── Task type mismatch → Add task type
```

## Related Files

- Error template: `.claude/improvement/error-template.md`
- Errors directory: `.claude/improvement/errors/`
- Maintenance checklist: `.claude/improvement/maintenance-checklist.md`
- Validation tests: `.claude/improvement/validation-tests.md`
- Skill-router: `.claude/skills/skill-router/SKILL.md`

## Common Mistakes

### Updating Without Verification
**Wrong**: Update skill based on what "should" be true
**Correct**: Read actual codebase files, cite file:line
**Why**: Assumptions lead to hallucinations

### Closing Without Test
**Wrong**: Mark error resolved after updating skill
**Correct**: Add regression test, run it, then close
**Why**: Untested fixes may not actually work

### Over-Engineering Fix
**Wrong**: Refactor entire skill for one edge case
**Correct**: Add minimal fix with clear documentation
**Why**: Skills should remain concise (<500 lines)

### Ignoring Pattern Drift
**Wrong**: Fix individual errors without checking for drift
**Correct**: If >3 errors in same skill, run pattern discovery
**Why**: May indicate systemic outdated patterns
