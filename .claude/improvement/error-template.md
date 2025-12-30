# Framework Error Report

Use this template when agent/skill behavior doesn't match expectations. Save completed reports to `.claude/improvement/errors/YYYY-MM-DD-[description].md`.

---

## Error Information

| Field | Value |
|-------|-------|
| Date | [YYYY-MM-DD] |
| Reporter | [Name] |
| Severity | [Critical / High / Medium / Low] |
| Error ID | [Auto: ERR-YYYY-MM-DD-NNN] |

### Severity Guide
- **Critical**: Security issue, data loss, or completely wrong guidance
- **High**: Major workflow blocked, incorrect pattern causes bugs
- **Medium**: Suboptimal guidance, inefficient approach suggested
- **Low**: Minor inaccuracies, cosmetic issues, outdated examples

---

## Context

### Task Description
[What was being attempted? Be specific.]

### Agent Used
[Which agent was invoked? e.g., code-engineer, solution-architect]

### Skill Invoked
[Which skill was selected? Was it the right choice?]

### Files Involved
```
[List affected files]
```

### Conversation Context
[Provide relevant conversation history or screenshots if helpful]

---

## What Went Wrong

### Expected Behavior
[What should have happened based on project patterns?]

### Actual Behavior
[What actually happened?]

### Evidence
```
[Code snippet, output, or screenshot reference showing the problem]
```

### Impact
[How did this affect development? Time lost? Bugs introduced?]

---

## Root Cause Analysis

### Error Type
Select primary error type:

- [ ] **Hallucination** - Agent made up facts not in codebase or documentation
- [ ] **Outdated Pattern** - Codebase changed, skill didn't update
- [ ] **Missing Skill** - No skill exists for this use case
- [ ] **Wrong Routing** - Skill-router selected inappropriate skill
- [ ] **Incomplete Skill** - Skill exists but lacks guidance for this scenario
- [ ] **Agent Logic Error** - Workflow or decision tree bug
- [ ] **Guardrail Gap** - Didn't catch invalid approach
- [ ] **Ambiguous Instructions** - Skill instructions unclear or contradictory

### Root Cause
[Detailed explanation of why this happened]

### Ground Truth Verification
How was the correct answer confirmed?

- [ ] Checked actual codebase files (cite files)
- [ ] Consulted team expert (who?)
- [ ] Reviewed official documentation (which?)
- [ ] Tested alternative approach (results?)
- [ ] Found working example in codebase (where?)

### Verification Evidence
```
[Cite the file:line or documentation that proves ground truth]
```

---

## Remediation Plan

### Changes Needed
Select all that apply:

- [ ] Update skill: `[skill-name]`
- [ ] Create new skill: `[proposed-skill-name]`
- [ ] Fix agent workflow: `[agent-name]`
- [ ] Improve skill-router: `[specific change]`
- [ ] Add guardrails: `[what to check]`
- [ ] Update CLAUDE.md: `[which section]`

### Specific Updates Required

**File 1**: `.claude/skills/[category]/[skill-name].md`
- **Section**: [Which section to update]
- **Current Content**:
```markdown
[Current problematic content]
```
- **Corrected Content**:
```markdown
[New correct content with codebase citations]
```

**File 2**: [If additional files need updates]

### Guardrail Addition
If this error should be prevented by a check:
```markdown
## Common Mistakes (add to skill)
- **[Mistake Name]**: [Description of what went wrong]
  - **Wrong**: [Incorrect pattern]
  - **Correct**: [Correct pattern from codebase]
  - **Why**: [Explanation]
```

---

## Test Case

### Regression Test
Create a test to prevent recurrence:

| Field | Value |
|-------|-------|
| Scenario | [Task description that triggered the error] |
| Input | [Exact input that caused the problem] |
| Expected Output | [What the correct behavior should be] |
| Validation | [How to verify correctness] |

### Test Example
```markdown
**Test ID**: TEST-[error-id]
**Input**: "[The exact query or task]"
**Context Files**: [List relevant files]
**Expected**:
- Agent should select: [correct skill]
- Output should include: [correct pattern]
- Output should NOT include: [incorrect pattern]
**Validation**: [Manual check / automated test / grep pattern]
```

---

## Implementation Checklist

Before closing this error report:

- [ ] Root cause identified with evidence
- [ ] Codebase files verified for ground truth
- [ ] Affected skill/agent files updated
- [ ] Example added to skill documentation showing correct approach
- [ ] Skill-router updated (if routing issue)
- [ ] Guardrail added to prevent recurrence
- [ ] Test case added to validation suite
- [ ] Re-ran scenario to verify fix works
- [ ] Changes committed with descriptive message

### Commit Reference
```
[Git commit hash after fix is applied]
```

---

## Resolution

| Field | Value |
|-------|-------|
| Status | [Open / In Progress / Resolved / Won't Fix] |
| Resolution Date | [YYYY-MM-DD] |
| Resolved By | [Name] |
| Fix Verified | [Yes / No] |

### Resolution Notes
[Summary of what was fixed and any lessons learned]

---

## Related Errors

Link any related error reports:
- [ERR-YYYY-MM-DD-NNN] - [Brief description]
