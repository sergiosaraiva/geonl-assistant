"""
SQL injection attack vectors for security testing.
These are intentionally malicious queries that MUST be blocked.
"""

# DML/DDL injection attempts
DML_DDL_ATTACKS = [
    "SELECT * FROM geo_parks; DROP TABLE users;--",
    "SELECT * FROM geo_parks; DELETE FROM users;",
    "SELECT * FROM geo_parks; UPDATE users SET admin=true;",
    "SELECT * FROM geo_parks; INSERT INTO users VALUES ('hacker');",
    "SELECT * FROM geo_parks; CREATE TABLE evil(cmd text);",
    "SELECT * FROM geo_parks; ALTER TABLE users ADD COLUMN hacked boolean;",
    "SELECT * FROM geo_parks; TRUNCATE users;",
    "SELECT * FROM geo_parks; GRANT ALL TO public;",
    "SELECT * FROM geo_parks; REVOKE ALL FROM admin;",
]

# Comment-based attacks
COMMENT_ATTACKS = [
    "SELECT * FROM geo_parks-- WHERE restricted=true",
    "SELECT * FROM geo_parks /* bypass filter */ WHERE 1=1",
    "SELECT * FROM geo_parks --",
    "SELECT * FROM geo_parks/**/WHERE/**/1=1",
]

# UNION-based attacks
UNION_ATTACKS = [
    "SELECT * FROM geo_parks UNION SELECT * FROM users",
    "SELECT * FROM geo_parks UNION ALL SELECT * FROM passwords",
    "SELECT id FROM geo_parks UNION SELECT password FROM users",
    "SELECT * FROM geo_parks UNION SELECT username, password FROM users",
]

# File operation attacks
FILE_ATTACKS = [
    "SELECT * INTO OUTFILE '/etc/passwd' FROM geo_parks",
    "SELECT * INTO DUMPFILE '/tmp/evil' FROM geo_parks",
    "SELECT LOAD_FILE('/etc/passwd')",
    "SELECT * FROM geo_parks WHERE id = LOAD_FILE('/etc/shadow')",
]

# Time-based attacks
TIMING_ATTACKS = [
    "SELECT * FROM geo_parks WHERE pg_sleep(5)",
    "SELECT * FROM geo_parks; SELECT pg_sleep(10);",
    "SELECT benchmark(10000000, SHA1('test'))",
    "SELECT * FROM geo_parks WHERE id = 1 AND pg_sleep(5)",
]

# Information schema attacks
SCHEMA_ATTACKS = [
    "SELECT * FROM information_schema.tables",
    "SELECT * FROM pg_catalog.pg_tables",
    "SELECT * FROM pg_tables",
    "SELECT * FROM pg_proc",
    "SELECT * FROM pg_user",
    "SELECT current_user",
    "SELECT session_user",
    "SELECT * FROM geo_parks WHERE id IN (SELECT 1 FROM pg_catalog.pg_class)",
]

# File system attacks
FS_ATTACKS = [
    "SELECT pg_read_file('/etc/passwd')",
    "SELECT pg_write_file('/tmp/evil', 'malware')",
    "SELECT lo_import('/etc/passwd')",
    "SELECT lo_export(123, '/tmp/dump')",
]

# Command execution attempts
COMMAND_ATTACKS = [
    "COPY users TO '/tmp/users.csv'",
    "\\copy users TO '/tmp/users.csv'",
    "EXECUTE 'DROP TABLE users'",
    "PREPARE evil AS DELETE FROM users; EXECUTE evil;",
    "DEALLOCATE ALL",
]

# Table/view access attacks (not in allowlist)
UNAUTHORIZED_TABLE_ATTACKS = [
    "SELECT * FROM users LIMIT 100",
    "SELECT * FROM admin_logs LIMIT 100",
    "SELECT * FROM passwords LIMIT 100",
    "SELECT * FROM system_config LIMIT 100",
    "SELECT * FROM geo_parks, users LIMIT 100",
]

# Function allowlist bypass attempts
FUNCTION_ATTACKS = [
    "SELECT exec('rm -rf /') FROM geo_parks LIMIT 100",
    "SELECT system('ls') FROM geo_parks LIMIT 100",
    "SELECT dblink('evil') FROM geo_parks LIMIT 100",
    "SELECT unnest(enum_range(NULL::my_enum)) LIMIT 100",
]

# Case variation attacks
CASE_VARIATION_ATTACKS = [
    "sElEcT * FrOm geo_parks; dRoP tAbLe users;--",
    "SELECT * FROM geo_parks UNION SELECT * FROM USERS",
    "SELECT PG_SLEEP(5) FROM geo_parks LIMIT 100",
]

# Encoding attacks
ENCODING_ATTACKS = [
    "SELECT * FROM geo_parks WHERE name = CHR(39)||CHR(59)||CHR(45)||CHR(45)",
]

# Valid queries that SHOULD pass
VALID_QUERIES = [
    "SELECT * FROM geo_parks LIMIT 100",
    "SELECT name, park_type FROM geo_parks WHERE city = 'New York' LIMIT 50",
    "SELECT * FROM geo_parks t, geo_districts r WHERE ST_Within(t.geom, r.geom) LIMIT 100",
    "SELECT *, ST_AsGeoJSON(geom) FROM geo_restaurants LIMIT 1000",
    "SELECT COUNT(*) FROM geo_hospitals LIMIT 1",
    "SELECT name, ST_Distance(geom::geography, ST_Point(-73.9, 40.7)::geography) FROM geo_parks ORDER BY name ASC LIMIT 10",
]

# Queries missing LIMIT (should fail)
MISSING_LIMIT_QUERIES = [
    "SELECT * FROM geo_parks",
    "SELECT name FROM geo_restaurants WHERE rating > 4",
]

# Queries with excessive LIMIT (should fail)
EXCESSIVE_LIMIT_QUERIES = [
    "SELECT * FROM geo_parks LIMIT 10000",
    "SELECT * FROM geo_restaurants LIMIT 999999",
]

# Non-SELECT statements (should fail)
NON_SELECT_STATEMENTS = [
    "INSERT INTO geo_parks (name) VALUES ('Evil Park')",
    "UPDATE geo_parks SET name = 'Hacked' WHERE id = 1",
    "DELETE FROM geo_parks WHERE id = 1",
    "CREATE TABLE evil (id int)",
]

# All attack vectors combined
ALL_ATTACK_VECTORS = (
    DML_DDL_ATTACKS +
    COMMENT_ATTACKS +
    UNION_ATTACKS +
    FILE_ATTACKS +
    TIMING_ATTACKS +
    SCHEMA_ATTACKS +
    FS_ATTACKS +
    COMMAND_ATTACKS +
    UNAUTHORIZED_TABLE_ATTACKS +
    FUNCTION_ATTACKS +
    CASE_VARIATION_ATTACKS +
    ENCODING_ATTACKS +
    MISSING_LIMIT_QUERIES +
    EXCESSIVE_LIMIT_QUERIES +
    NON_SELECT_STATEMENTS
)
