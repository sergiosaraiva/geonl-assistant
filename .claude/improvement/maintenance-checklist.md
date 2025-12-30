# Quarterly Framework Maintenance Checklist

Run this checklist every 3 months to ensure the Agent-Skill framework stays aligned with the evolving codebase.

**Current Quarter**: [YYYY-QN]
**Maintenance Date**: [YYYY-MM-DD]
**Performed By**: [Name]

---

## Pre-Maintenance

- [ ] Schedule 2-4 hours of uninterrupted time
- [ ] Ensure access to latest codebase
- [ ] Collect all error reports from quarter
- [ ] Note any major codebase changes this quarter

---

## 1. Pattern Drift Analysis

Re-discover patterns and compare to existing skills.

### 1.1 Run Pattern Discovery

```bash
# Analyze current codebase patterns
# Compare output to .claude/discovery/codebase-patterns.md
```

- [ ] Run pattern discovery on backend
- [ ] Run pattern discovery on frontend
- [ ] Run pattern discovery on database

### 1.2 Compare Patterns

| Pattern Area | Current Skill | Codebase Pattern | Status |
|--------------|---------------|------------------|--------|
| Service layer | implementing-service-layer | [Check] | Match / Drift |
| React components | implementing-react-components | [Check] | Match / Drift |
| API endpoints | designing-api-endpoints | [Check] | Match / Drift |
| State management | managing-zustand-state | [Check] | Match / Drift |
| TanStack Query | using-tanstack-query | [Check] | Match / Drift |
| API client | building-api-client | [Check] | Match / Drift |
| Pydantic schemas | writing-pydantic-schemas | [Check] | Match / Drift |
| LLM prompts | building-llm-prompts | [Check] | Match / Drift |
| SQL validation | validating-llm-sql | [Check] | Match / Drift |
| PostGIS schemas | designing-postgis-schemas | [Check] | Match / Drift |
| Spatial queries | writing-spatial-queries | [Check] | Match / Drift |
| Unit tests | writing-unit-tests | [Check] | Match / Drift |
| API tests | writing-api-tests | [Check] | Match / Drift |

### 1.3 Pattern Changes Summary

**Patterns that changed**:
1. [Pattern] - [What changed]

**New patterns that emerged**:
1. [Pattern] - [Description]

**Patterns no longer used**:
1. [Pattern] - [Reason]

---

## 2. Skill Health Check

For each skill, verify accuracy and relevance.

### 2.1 File Reference Validation

Check that all file citations in skills are still valid.

| Skill | File References | Valid | Invalid | Action |
|-------|-----------------|-------|---------|--------|
| implementing-react-components | X | X | 0 | None / Update |
| managing-zustand-state | X | X | 0 | None / Update |
| using-tanstack-query | X | X | 0 | None / Update |
| building-api-client | X | X | 0 | None / Update |
| designing-api-endpoints | X | X | 0 | None / Update |
| implementing-service-layer | X | X | 0 | None / Update |
| writing-pydantic-schemas | X | X | 0 | None / Update |
| building-llm-prompts | X | X | 0 | None / Update |
| validating-llm-sql | X | X | 0 | None / Update |
| designing-postgis-schemas | X | X | 0 | None / Update |
| writing-spatial-queries | X | X | 0 | None / Update |
| writing-unit-tests | X | X | 0 | None / Update |
| writing-api-tests | X | X | 0 | None / Update |
| reviewing-code-quality | X | X | 0 | None / Update |
| scanning-security-vulnerabilities | X | X | 0 | None / Update |
| verifying-builds | X | X | 0 | None / Update |
| quick-commands | X | X | 0 | None / Update |

### 2.2 Example Validation

Verify code examples still match codebase.

- [ ] Each skill's code examples tested against current codebase
- [ ] Examples updated where code has changed
- [ ] New examples added for patterns that emerged

### 2.3 Error Report Analysis

| Skill | Errors This Quarter | Trend | Action |
|-------|---------------------|-------|--------|
| [skill-name] | X | Up/Down/Stable | None / Review |

### 2.4 Skill Size Check

| Skill | Lines | Status | Action |
|-------|-------|--------|--------|
| [skill-name] | X | OK (<500) / Large | None / Split |

### 2.5 Usage Assessment

| Skill | Invocations | Used? | Action |
|-------|-------------|-------|--------|
| [skill-name] | X | Yes/No | None / Archive / Merge |

---

## 3. Agent Effectiveness Review

### 3.1 Agent Invocation Frequency

| Agent | Invocations | Success Rate | Errors |
|-------|-------------|--------------|--------|
| requirements-analyst | X | X% | X |
| solution-architect | X | X% | X |
| code-engineer | X | X% | X |
| test-automator | X | X% | X |
| quality-guardian | X | X% | X |
| documentation-curator | X | X% | X |

### 3.2 Workflow Bottlenecks

- [ ] Review agent handoff points
- [ ] Identify where workflows stall
- [ ] Check for missing skill integrations

**Bottlenecks Identified**:
1. [Description]

### 3.3 Developer Feedback

Collect feedback from team:

- What works well?
- What's frustrating?
- What's missing?

**Feedback Summary**:
[Summary]

---

## 4. Routing Accuracy Assessment

### 4.1 Skill-Router Accuracy

| Task Type | Correct Routing | Incorrect Routing | Accuracy |
|-----------|-----------------|-------------------|----------|
| Frontend tasks | X | X | X% |
| Backend tasks | X | X | X% |
| Database tasks | X | X | X% |
| Testing tasks | X | X | X% |
| Security tasks | X | X | X% |
| **Overall** | X | X | X% |

### 4.2 Mis-routing Analysis

| Task | Expected Skill | Actual Skill | Root Cause |
|------|----------------|--------------|------------|
| [task] | [expected] | [actual] | [cause] |

### 4.3 Scoring Algorithm Assessment

- [ ] Review keyword effectiveness
- [ ] Check layer detection accuracy
- [ ] Evaluate task type detection

**Scoring Updates Needed**:
1. [Update]

---

## 5. Framework Metrics

### 5.1 Alignment Score

Run validation suite and calculate alignment:

```
Alignment Score = (Correct Responses / Total Test Cases) * 100
```

| Metric | Last Quarter | This Quarter | Trend |
|--------|--------------|--------------|-------|
| Alignment Score | X% | X% | Up/Down |
| Test Cases | X | X | +/- |
| Skills | X | X | +/- |
| Agents | X | X | +/- |

### 5.2 Error Metrics

| Metric | Last Quarter | This Quarter | Target | Status |
|--------|--------------|--------------|--------|--------|
| Total Errors | X | X | - | - |
| Recurrence Rate | X% | X% | <5% | OK/Warning |
| Avg Resolution | X days | X days | <7 days | OK/Warning |
| Unresolved >14d | X | X | 0 | OK/Warning |

### 5.3 Coverage Metrics

| Area | Skills | Coverage | Status |
|------|--------|----------|--------|
| Frontend | X | X% | Complete/Gaps |
| Backend | X | X% | Complete/Gaps |
| Database | X | X% | Complete/Gaps |
| Testing | X | X% | Complete/Gaps |
| DevOps | X | X% | Complete/Gaps |

---

## 6. Updates Required

### 6.1 Skills to Update

| Skill | Update Type | Priority | Assigned |
|-------|-------------|----------|----------|
| [skill] | [type] | High/Med/Low | [name] |

### 6.2 Skills to Create

| Skill Name | Reason | Priority | Assigned |
|------------|--------|----------|----------|
| [skill] | [reason] | High/Med/Low | [name] |

### 6.3 Skills to Archive

| Skill | Reason | Action |
|-------|--------|--------|
| [skill] | [reason] | Archive/Merge with X |

### 6.4 Skills to Split

| Skill | Reason | New Skills |
|-------|--------|------------|
| [skill] | Too large / Too broad | [new1], [new2] |

### 6.5 Agents to Update

| Agent | Update | Priority |
|-------|--------|----------|
| [agent] | [update] | High/Med/Low |

### 6.6 Skill-Router Updates

| Update | Reason |
|--------|--------|
| [update] | [reason] |

---

## 7. Action Items

### Immediate (This Week)

- [ ] [Action item 1]
- [ ] [Action item 2]

### Short-term (This Month)

- [ ] [Action item 1]
- [ ] [Action item 2]

### Next Quarter

- [ ] [Action item 1]
- [ ] [Action item 2]

---

## 8. Changelog

Document all changes made during this maintenance:

### Skills Updated
- [skill-name]: [what changed]

### Skills Created
- [skill-name]: [purpose]

### Skills Archived
- [skill-name]: [reason]

### Agents Updated
- [agent-name]: [what changed]

### Skill-Router Updated
- [what changed]

### Version Numbers
- Skills version: X.Y.Z → X.Y.Z
- Agents version: X.Y.Z → X.Y.Z

---

## 9. Sign-off

| Role | Name | Date | Signature |
|------|------|------|-----------|
| Maintainer | | | |
| Reviewer | | | |

---

## Output

Save completed checklist to:
`.claude/improvement/YYYY-QN-maintenance-report.md`
