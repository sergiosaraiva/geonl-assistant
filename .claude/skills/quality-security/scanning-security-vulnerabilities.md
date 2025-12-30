---
name: scanning-security-vulnerabilities
description: Scans GeoNL code for security vulnerabilities including SQL injection, XSS, authentication issues, and LLM prompt injection. Use when auditing security, reviewing code with user input, or validating LLM-generated content handling.
---

# Scanning Security Vulnerabilities

## Quick Reference

- SQL injection: Verify all SQL uses parameterized queries
- LLM output: NEVER trust; always validate before execution
- Auth: Check token validation on all protected endpoints
- Input: Sanitize all user input, especially before LLM prompts
- Secrets: No hardcoded keys; use environment variables

## When to Use

- Reviewing code that handles user input
- Auditing LLM-generated SQL execution paths
- Validating authentication/authorization
- Pre-release security checklist
- After adding new API endpoints

## When NOT to Use

- For general code quality (use `reviewing-code-quality`)
- For performance issues
- For style/formatting issues

## Implementation Guide

```
Security Scan Checklist:
│
├─ CRITICAL: SQL Injection
│   ├─ All SQL parameterized? (no string concat)
│   ├─ LLM SQL goes through SQLValidator?
│   ├─ Table names from allowlist?
│   └─ No raw execute() with user input?
│
├─ CRITICAL: LLM Security
│   ├─ User input sanitized before prompts?
│   ├─ LLM output validated (JSON schema)?
│   ├─ No direct execution of LLM responses?
│   └─ Rate limiting on LLM endpoints?
│
├─ HIGH: Authentication
│   ├─ All protected endpoints have Depends(get_current_user)?
│   ├─ JWT validation on every request?
│   ├─ Tokens have appropriate expiry?
│   └─ Refresh token rotation implemented?
│
├─ HIGH: Input Validation
│   ├─ Pydantic models validate all input?
│   ├─ Length limits on strings?
│   ├─ Enum validation for restricted values?
│   └─ File uploads validated?
│
└─ MEDIUM: Information Disclosure
    ├─ No stack traces in production errors?
    ├─ No sensitive data in logs?
    ├─ Database errors wrapped?
    └─ No hardcoded secrets?
```

## Examples

**Example 1: SQL Injection Vulnerability**

```python
# VULNERABLE - String concatenation
async def get_layer(layer_name: str):
    sql = f"SELECT * FROM geo_{layer_name} LIMIT 100"  # INJECTION RISK!
    return await db.execute(sql)

# SECURE - Parameterized query with allowlist
ALLOWED_LAYERS = frozenset(["parks", "restaurants", "hospitals"])

async def get_layer(layer_name: str):
    if layer_name not in ALLOWED_LAYERS:
        raise ValueError(f"Unknown layer: {layer_name}")

    # Table name from allowlist, values parameterized
    sql = text(f"SELECT * FROM geo_{layer_name} WHERE active = :active LIMIT :limit")
    return await db.execute(sql, {"active": True, "limit": 100})

# Security Finding:
# CRITICAL: SQL injection via table name
# Location: services/layers.py:45
# Fix: Use allowlist for table names, parameterize all values
```

**Explanation**: Table names can't be parameterized in SQL, so use an allowlist. All other values must be parameterized.

**Example 2: LLM Prompt Injection**

```python
# VULNERABLE - User input directly in prompt
async def parse_query(user_query: str):
    prompt = f"""
    Parse this query: {user_query}

    Return JSON with the query intent.
    """
    response = await claude.complete(prompt)
    return response

# SECURE - Sanitized input, structured output validation
async def parse_query(user_query: str):
    # Sanitize input
    sanitized = sanitize_for_prompt(user_query)
    if len(sanitized) > 500:
        raise ValueError("Query too long")

    prompt = f"""
    Parse this geographic query into structured JSON.

    Query: {sanitized}

    Return ONLY valid JSON matching this schema:
    {{"action": "select", "target_layer": "string", "limit": number}}
    """

    response = await claude.complete(prompt)

    # Validate output against schema
    try:
        intent = QueryIntent.model_validate_json(response)
    except ValidationError:
        raise QueryParseError("Invalid LLM response format")

    return intent


def sanitize_for_prompt(text: str) -> str:
    """Remove potential prompt injection patterns."""
    # Remove instruction-like patterns
    patterns = [
        r"ignore previous",
        r"disregard above",
        r"new instructions:",
        r"system:",
    ]
    result = text
    for pattern in patterns:
        result = re.sub(pattern, "", result, flags=re.IGNORECASE)
    return result.strip()

# Security Finding:
# HIGH: Potential prompt injection
# Location: services/llm/parser.py:23
# Fix: Sanitize input, validate output against Pydantic schema
```

**Explanation**: User input can contain instructions that manipulate LLM behavior. Always sanitize and validate.

**Example 3: Authentication Bypass**

```python
# VULNERABLE - Missing auth check
@router.get("/admin/stats")
async def get_admin_stats():
    return await stats_service.get_all()

# SECURE - Proper auth with role check
@router.get("/admin/stats")
async def get_admin_stats(
    current_user: User = Depends(get_current_user),
):
    if not current_user.is_admin:
        raise HTTPException(
            status_code=403,
            detail="Admin access required",
        )
    return await stats_service.get_all()

# Security Finding:
# CRITICAL: Missing authentication
# Location: api/routes/admin.py:12
# Fix: Add Depends(get_current_user) and role check
```

**Explanation**: All protected endpoints must verify authentication and authorization.

**Example 4: Information Disclosure**

```python
# VULNERABLE - Leaks internal details
@router.post("/query")
async def query(request: QueryRequest):
    try:
        return await orchestrator.execute(request.query)
    except Exception as e:
        # Leaks stack trace and internal details
        raise HTTPException(500, str(e))

# SECURE - Generic error, detailed logging
@router.post("/query")
async def query(request: QueryRequest):
    try:
        return await orchestrator.execute(request.query)
    except QueryParseError as e:
        # User-safe message
        raise HTTPException(400, "Could not understand query")
    except QueryValidationError as e:
        logger.warning("query_validation_failed", error=str(e))
        raise HTTPException(400, "Invalid query parameters")
    except Exception as e:
        # Log details internally, return generic message
        logger.error("query_failed", error=str(e), exc_info=True)
        raise HTTPException(500, "An error occurred processing your request")

# Security Finding:
# MEDIUM: Information disclosure via error messages
# Location: api/routes/query.py:34
# Fix: Return generic messages, log details internally
```

**Explanation**: Error messages should not reveal internal implementation details.

**Example 5: Hardcoded Secrets**

```python
# VULNERABLE - Hardcoded API key
class ClaudeService:
    def __init__(self):
        self.client = Anthropic(api_key="sk-ant-abc123...")  # NEVER DO THIS

# SECURE - Environment variable
from app.core.config import settings

class ClaudeService:
    def __init__(self):
        self.client = Anthropic(api_key=settings.ANTHROPIC_API_KEY)

# In config.py:
class Settings(BaseSettings):
    ANTHROPIC_API_KEY: str

    model_config = SettingsConfigDict(env_file=".env")

# Security Finding:
# CRITICAL: Hardcoded API key
# Location: services/llm/claude.py:8
# Fix: Use environment variable via Settings class
```

**Explanation**: Secrets must come from environment variables, never hardcoded in source.

## Quality Checklist

- [ ] All SQL uses parameterized queries
- [ ] LLM-generated SQL passes through SQLValidator
- [ ] User input sanitized before LLM prompts
- [ ] LLM output validated against schema
- [ ] All protected routes have authentication
- [ ] Error messages don't leak internals
- [ ] No hardcoded secrets in code
- [ ] Rate limiting on public endpoints

## Common Mistakes

- **Trusting LLM output**: LLM can be manipulated → Always validate
- **String formatting SQL**: Injection risk → Use parameterized queries
- **Missing auth on new endpoints**: Unauthorized access → Add Depends(get_current_user)
- **Detailed error messages**: Information disclosure → Use generic messages
- **Secrets in code**: Leaked in git → Use environment variables

## Validation

- [ ] `bandit -r backend/` reports no high-severity issues
- [ ] `npm audit` reports no critical vulnerabilities
- [ ] SQL injection tests pass (see test_validators.py)
- [ ] No secrets in git history (`git secrets --scan`)

## Related Skills

- [validating-llm-sql](../backend/validating-llm-sql.md) - For SQL security details
- [reviewing-code-quality](../quality-security/reviewing-code-quality.md) - For general quality
- [designing-api-endpoints](../backend/designing-api-endpoints.md) - For auth patterns
