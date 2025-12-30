# Continuous Improvement Implementation

Detailed procedures for the continuous improvement workflow.

## Function 1: processErrorReport

Process a single error report and generate remediation plan.

```python
def processErrorReport(error_report_path: str) -> dict:
    """
    Process an error report and generate actionable fixes.

    Steps:
    1. Parse error report structure
    2. Classify error type
    3. Verify ground truth
    4. Generate fix plan
    5. Create test case
    """

    # 1. Parse error report
    report = parse_error_report(error_report_path)

    # 2. Classify error type
    error_type = classify_error(
        expected=report["expected_behavior"],
        actual=report["actual_behavior"],
        evidence=report["evidence"]
    )

    # 3. Ground truth verification
    ground_truth = verify_ground_truth(
        skill=report["skill_invoked"],
        files=report["files_involved"],
        claim=report["expected_behavior"]
    )

    if not ground_truth["verified"]:
        return {
            "status": "blocked",
            "reason": "Ground truth could not be verified",
            "next_steps": ["Manual verification required", "Consult team expert"]
        }

    # 4. Generate fix plan
    fix_plan = generate_fix(
        error_type=error_type,
        ground_truth=ground_truth,
        affected_skill=report["skill_invoked"]
    )

    # 5. Create test case
    test_case = {
        "id": f"TEST-{report['error_id']}",
        "input": report["task_description"],
        "expected": ground_truth["correct_behavior"],
        "validation": f"Verify against {ground_truth['source_file']}"
    }

    return {
        "status": "ready",
        "error_type": error_type,
        "fix_plan": fix_plan,
        "test_case": test_case,
        "ground_truth": ground_truth
    }
```

## Function 2: verifyGroundTruth

Verify claims against actual codebase.

```python
def verify_ground_truth(skill: str, files: list, claim: str) -> dict:
    """
    Verify a claim against actual codebase files.

    CRITICAL: Never assume - always read actual files.
    """
    verification = {
        "verified": False,
        "source_file": None,
        "source_line": None,
        "evidence": None,
        "correct_behavior": None
    }

    # Step 1: Find relevant files
    relevant_files = []
    for file_path in files:
        if file_exists(file_path):
            relevant_files.append(file_path)

    # Step 2: Search for pattern in files
    for file_path in relevant_files:
        content = read_file(file_path)

        # Look for patterns matching the claim
        matches = search_pattern(content, claim)

        if matches:
            verification["verified"] = True
            verification["source_file"] = file_path
            verification["source_line"] = matches[0]["line"]
            verification["evidence"] = matches[0]["context"]
            verification["correct_behavior"] = extract_correct_pattern(matches[0])
            break

    # Step 3: If not found in listed files, search related files
    if not verification["verified"]:
        related = find_related_files(skill, files)
        for file_path in related:
            content = read_file(file_path)
            matches = search_pattern(content, claim)
            if matches:
                verification["verified"] = True
                verification["source_file"] = file_path
                # ... same as above
                break

    return verification


def find_related_files(skill: str, files: list) -> list:
    """Find files related to a skill that might contain ground truth."""

    skill_to_paths = {
        "implementing-react-components": [
            "frontend/src/components/**/*.tsx",
            "frontend/src/app/**/*.tsx"
        ],
        "managing-zustand-state": [
            "frontend/src/stores/*.ts"
        ],
        "using-tanstack-query": [
            "frontend/src/hooks/*.ts"
        ],
        "building-api-client": [
            "frontend/src/lib/api.ts"
        ],
        "designing-api-endpoints": [
            "backend/app/api/routes/*.py"
        ],
        "implementing-service-layer": [
            "backend/app/services/**/*.py"
        ],
        "writing-pydantic-schemas": [
            "backend/app/schemas/*.py"
        ],
        "building-llm-prompts": [
            "backend/app/services/llm/*.py"
        ],
        "validating-llm-sql": [
            "backend/app/services/gis/validators.py"
        ],
        "designing-postgis-schemas": [
            "database/migrations/*.py",
            "backend/app/models/*.py"
        ],
        "writing-spatial-queries": [
            "backend/app/services/gis/query_builder.py"
        ],
        "writing-unit-tests": [
            "backend/tests/unit/**/*.py"
        ],
        "writing-api-tests": [
            "backend/tests/integration/**/*.py"
        ]
    }

    return skill_to_paths.get(skill, [])
```

## Function 3: generateFix

Generate specific fix based on error type.

```python
def generate_fix(error_type: str, ground_truth: dict, affected_skill: str) -> dict:
    """Generate fix plan based on error type."""

    fix_templates = {
        "hallucination": {
            "action": "Add grounding and common mistakes entry",
            "sections_to_update": ["Common Mistakes"],
            "template": """
### Hallucination: {description}
**Wrong**: {incorrect_claim}
**Correct**: {correct_claim}
**Source**: `{source_file}:{source_line}`
"""
        },

        "outdated_pattern": {
            "action": "Update pattern with current implementation",
            "sections_to_update": ["Implementation Guide", "Examples"],
            "template": """
### {pattern_name}
**Current Implementation** (as of {date}):
```{language}
# Source: {source_file}:{source_line}
{correct_code}
```
"""
        },

        "missing_skill": {
            "action": "Create new skill or extend existing",
            "sections_to_update": ["N/A - New file"],
            "template": """
---
name: {skill_name}
description: {description}
---

# {Skill Title}

## Quick Reference
{quick_reference}

## When to Use
{when_to_use}

## Implementation Guide
```{language}
# Source: {source_file}
{example_code}
```
"""
        },

        "wrong_routing": {
            "action": "Update skill-router metadata",
            "sections_to_update": ["skill_metadata in IMPLEMENTATION.md"],
            "template": """
"{skill_name}": {{
    "layer": "{layer}",
    "task_types": {task_types},
    "keywords": {keywords},  # Added: {new_keywords}
    "description": "{description}"
}}
"""
        },

        "incomplete_skill": {
            "action": "Add missing scenario to skill",
            "sections_to_update": ["Depends on gap"],
            "template": """
## {section_name}

### {scenario_name}
{guidance}

**Example**:
```{language}
# Source: {source_file}:{source_line}
{example_code}
```
"""
        },

        "guardrail_gap": {
            "action": "Add validation check",
            "sections_to_update": ["Quality Checklist", "Common Mistakes"],
            "template": """
## Quality Checklist (add)
- [ ] {new_check}

## Common Mistakes (add)
### {mistake_name}
**Wrong**: {wrong_approach}
**Correct**: {correct_approach}
**Why**: {explanation}
"""
        }
    }

    template = fix_templates.get(error_type, fix_templates["incomplete_skill"])

    return {
        "error_type": error_type,
        "affected_skill": affected_skill,
        "action": template["action"],
        "sections_to_update": template["sections_to_update"],
        "template": template["template"],
        "ground_truth": ground_truth
    }
```

## Function 4: runWeeklyReview

Process all errors from the past week.

```python
def run_weekly_review(errors_dir: str = ".claude/improvement/errors/") -> dict:
    """
    Weekly review of all error reports.

    Steps:
    1. Collect all unresolved errors
    2. Classify and prioritize
    3. Identify patterns
    4. Generate batch fix plan
    """

    # 1. Collect errors
    errors = []
    for file in glob(f"{errors_dir}/*.md"):
        report = parse_error_report(file)
        if report["status"] != "Resolved":
            errors.append(report)

    # 2. Classify and prioritize
    prioritized = sorted(errors, key=lambda e: (
        {"Critical": 0, "High": 1, "Medium": 2, "Low": 3}[e["severity"]],
        e["date"]
    ))

    # 3. Identify patterns
    patterns = identify_patterns(errors)

    # 4. Generate batch fix plan
    batch_plan = {
        "total_errors": len(errors),
        "by_severity": count_by_severity(errors),
        "by_type": count_by_type(errors),
        "patterns_detected": patterns,
        "prioritized_fixes": [],
        "systemic_issues": []
    }

    # Check for systemic issues
    for pattern in patterns:
        if pattern["count"] >= 3:
            batch_plan["systemic_issues"].append({
                "pattern": pattern["description"],
                "affected_skills": pattern["skills"],
                "recommendation": "Run pattern discovery on affected area"
            })

    # Generate individual fix plans
    for error in prioritized:
        fix = processErrorReport(error["path"])
        batch_plan["prioritized_fixes"].append({
            "error_id": error["error_id"],
            "severity": error["severity"],
            "fix_plan": fix
        })

    return batch_plan


def identify_patterns(errors: list) -> list:
    """Identify recurring patterns in errors."""

    patterns = []

    # Group by error type
    by_type = {}
    for error in errors:
        error_type = error.get("error_type", "unknown")
        if error_type not in by_type:
            by_type[error_type] = []
        by_type[error_type].append(error)

    for error_type, group in by_type.items():
        if len(group) >= 2:
            patterns.append({
                "type": "recurring_error_type",
                "description": f"Multiple {error_type} errors",
                "count": len(group),
                "skills": list(set(e.get("skill_invoked") for e in group))
            })

    # Group by skill
    by_skill = {}
    for error in errors:
        skill = error.get("skill_invoked", "unknown")
        if skill not in by_skill:
            by_skill[skill] = []
        by_skill[skill].append(error)

    for skill, group in by_skill.items():
        if len(group) >= 2:
            patterns.append({
                "type": "skill_hotspot",
                "description": f"Skill '{skill}' has multiple errors",
                "count": len(group),
                "skills": [skill]
            })

    return patterns
```

## Function 5: runQuarterlyMaintenance

Comprehensive quarterly framework review.

```python
def run_quarterly_maintenance() -> dict:
    """
    Quarterly maintenance cycle.

    Steps:
    1. Pattern drift analysis
    2. Skill health check
    3. Agent effectiveness review
    4. Routing accuracy assessment
    5. Generate maintenance report
    """

    report = {
        "quarter": get_current_quarter(),
        "date": get_current_date(),
        "pattern_drift": {},
        "skill_health": [],
        "agent_effectiveness": {},
        "routing_accuracy": {},
        "recommendations": []
    }

    # 1. Pattern Drift Analysis
    report["pattern_drift"] = analyze_pattern_drift()

    # 2. Skill Health Check
    skills = get_all_skills()
    for skill in skills:
        health = check_skill_health(skill)
        report["skill_health"].append(health)

    # 3. Agent Effectiveness
    agents = get_all_agents()
    for agent in agents:
        report["agent_effectiveness"][agent] = assess_agent(agent)

    # 4. Routing Accuracy
    report["routing_accuracy"] = assess_routing_accuracy()

    # 5. Generate Recommendations
    report["recommendations"] = generate_recommendations(report)

    return report


def check_skill_health(skill_path: str) -> dict:
    """Check health of a single skill."""

    health = {
        "skill": skill_path,
        "status": "healthy",
        "issues": [],
        "metrics": {}
    }

    content = read_file(skill_path)

    # Check 1: File references valid
    file_refs = extract_file_references(content)
    for ref in file_refs:
        if not file_exists(ref):
            health["issues"].append(f"Invalid file reference: {ref}")
            health["status"] = "degraded"

    # Check 2: Code examples current
    code_blocks = extract_code_blocks(content)
    for block in code_blocks:
        if block.get("source"):
            if not verify_code_matches_source(block):
                health["issues"].append(f"Outdated code example: {block['source']}")
                health["status"] = "degraded"

    # Check 3: Error count
    error_count = count_errors_for_skill(skill_path)
    health["metrics"]["error_count"] = error_count
    if error_count > 3:
        health["issues"].append(f"High error count: {error_count}")
        health["status"] = "degraded"

    # Check 4: Last updated
    last_updated = get_last_modified(skill_path)
    days_since_update = days_since(last_updated)
    health["metrics"]["days_since_update"] = days_since_update
    if days_since_update > 90:
        health["issues"].append(f"Not updated in {days_since_update} days")

    # Check 5: Size check
    line_count = count_lines(content)
    health["metrics"]["line_count"] = line_count
    if line_count > 500:
        health["issues"].append(f"Skill too large: {line_count} lines (max 500)")
        health["status"] = "needs_split"

    return health
```

## Validation Test Format

Standard format for regression tests:

```yaml
# .claude/improvement/validation-tests.md

## Test Suite

### TEST-ERR-2024-01-15-001
**Description**: Verify service singleton pattern guidance
**Input**: "Create a new service for managing user preferences"
**Files**: ["backend/app/services/"]
**Expected**:
  - Agent selects: implementing-service-layer
  - Output includes: @lru_cache decorator pattern
  - Output cites: backend/app/services/orchestrator.py
**Validation**: Manual review of generated code
**Status**: Passing
**Added**: 2024-01-20
**Error Ref**: ERR-2024-01-15-001

### TEST-ERR-2024-01-18-002
**Description**: Verify TanStack Query mutation pattern
**Input**: "Create a hook for submitting queries"
**Files**: ["frontend/src/hooks/"]
**Expected**:
  - Agent selects: using-tanstack-query
  - Output includes: useMutation with onSuccess
  - Output cites: frontend/src/hooks/useNLQuery.ts
**Validation**: Code review
**Status**: Passing
**Added**: 2024-01-22
**Error Ref**: ERR-2024-01-18-002
```

## Metrics Dashboard Format

Track improvement metrics:

```markdown
# Framework Health Dashboard

## Weekly Metrics (Week of YYYY-MM-DD)

| Metric | Value | Target | Status |
|--------|-------|--------|--------|
| Errors Reported | X | - | - |
| Errors Resolved | X | - | - |
| Avg Resolution Time | X days | <7 days | OK/Warning |
| Error Recurrence | X% | <5% | OK/Warning |
| Ground Truth Verified | X% | 100% | OK/Warning |
| Tests Added | X | - | - |

## Skill Health Summary

| Skill | Errors | Health | Last Updated |
|-------|--------|--------|--------------|
| implementing-react-components | 0 | Healthy | YYYY-MM-DD |
| designing-api-endpoints | 2 | Degraded | YYYY-MM-DD |
| ... | ... | ... | ... |

## Trend Analysis

- Error trend: Increasing/Stable/Decreasing
- Most common error type: [Type]
- Skills needing attention: [List]
- Routing accuracy: X%
```
