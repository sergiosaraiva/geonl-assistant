# SQL Validation Prompt

## Purpose
Validate LLM-generated SQL queries before execution to prevent SQL injection and ensure correctness.

## Validation Rules

### MUST Block (Security)
- DROP, DELETE, TRUNCATE, ALTER, CREATE, INSERT, UPDATE statements
- Multiple statements (semicolon-separated)
- Comments (-- or /* */)
- UNION with different table
- Subqueries accessing system tables
- pg_* system catalog access
- COPY, EXECUTE, DO statements
- Any command that modifies data

### MUST Verify (Correctness)
- All table names exist in allowed_tables list
- All column names exist in respective tables
- Geometry columns are properly cast
- SRID transformations are valid
- Spatial functions have correct argument counts
- Distance values are reasonable (not negative, not astronomically large)

### Allowed Patterns
```sql
-- Basic select
SELECT columns FROM geo_table WHERE conditions

-- Spatial predicates
ST_Within(a.geom, b.geom)
ST_DWithin(a.geom::geography, b.geom::geography, distance)
ST_Intersects(a.geom, b.geom)
ST_Contains(a.geom, b.geom)
ST_Distance(a.geom::geography, b.geom::geography)

-- Spatial functions
ST_Area(geom::geography)
ST_Length(geom::geography)
ST_Centroid(geom)
ST_Buffer(geom::geography, distance)
ST_Transform(geom, srid)
ST_AsGeoJSON(geom)

-- Aggregations
COUNT(*), SUM(col), AVG(col), MIN(col), MAX(col)
GROUP BY col
ORDER BY col ASC/DESC
LIMIT n
```

## Validation Function Pseudocode

```python
def validate_sql(sql: str, allowed_tables: list[str], table_schemas: dict) -> ValidationResult:
    # 1. Check for forbidden keywords
    forbidden = ['DROP', 'DELETE', 'TRUNCATE', 'ALTER', 'CREATE',
                 'INSERT', 'UPDATE', 'COPY', 'EXECUTE', 'DO']
    sql_upper = sql.upper()
    for keyword in forbidden:
        if keyword in sql_upper:
            return ValidationResult(valid=False, error=f"Forbidden keyword: {keyword}")

    # 2. Check for multiple statements
    if sql.count(';') > 1:
        return ValidationResult(valid=False, error="Multiple statements not allowed")

    # 3. Check for comments
    if '--' in sql or '/*' in sql:
        return ValidationResult(valid=False, error="Comments not allowed")

    # 4. Parse and validate table names
    # Use sqlparse or similar to extract table names
    tables_used = extract_table_names(sql)
    for table in tables_used:
        if table not in allowed_tables:
            return ValidationResult(valid=False, error=f"Unknown table: {table}")

    # 5. Validate column names
    columns_used = extract_column_references(sql)
    for table, column in columns_used:
        if column not in table_schemas[table]:
            return ValidationResult(valid=False, error=f"Unknown column: {table}.{column}")

    # 6. Check spatial function usage
    spatial_functions = extract_spatial_functions(sql)
    for func, args in spatial_functions:
        if not validate_spatial_function(func, args):
            return ValidationResult(valid=False, error=f"Invalid spatial function: {func}")

    # 7. Check for reasonable limits
    if 'LIMIT' not in sql_upper:
        # Add default limit to prevent huge result sets
        sql = sql.rstrip(';') + ' LIMIT 10000'

    return ValidationResult(valid=True, sanitized_sql=sql)
```

## Example Validation Results

### Valid Query
```sql
SELECT r.name, r.cuisine, ST_AsGeoJSON(r.geom) as geometry
FROM geo_restaurants r, geo_parks p
WHERE p.name = 'Central Park'
AND ST_DWithin(r.geom::geography, p.geom::geography, 500)
LIMIT 100
```
Result: VALID

### Invalid Query - SQL Injection Attempt
```sql
SELECT * FROM geo_restaurants; DROP TABLE geo_restaurants; --
```
Result: INVALID - Multiple statements not allowed

### Invalid Query - Unknown Table
```sql
SELECT * FROM user_passwords WHERE username = 'admin'
```
Result: INVALID - Unknown table: user_passwords

### Invalid Query - Missing Limit
```sql
SELECT * FROM geo_restaurants
```
Result: MODIFIED - Added LIMIT 10000

## Response Format

```json
{
  "valid": true | false,
  "error": "Error message if invalid",
  "warnings": ["List of warnings"],
  "sanitized_sql": "Cleaned/modified SQL if valid",
  "estimated_complexity": "low" | "medium" | "high",
  "tables_accessed": ["list", "of", "tables"],
  "spatial_operations": ["list", "of", "operations"]
}
```
