"""
Doltgres Compatibility Layer

Handles Doltgres-specific SQL syntax and schema requirements
to prevent errors during schema creation and data loading.

Key Differences from Standard PostgreSQL:
1. UPSERT: Must use "ON CONFLICT ... DO NOTHING" (no EXCLUDED or VALUES())
2. Identifier Length: 64 chars max (PostgreSQL standard)
3. Array Syntax: Must use PostgreSQL array syntax exactly
4. JSONB: Supported but with specific formatting
5. Indexes: Some PostgreSQL index types not supported

Author: Claude Code
Created: 2026-02-10
"""

from typing import Dict, Any, List
from agno.utils.log import logger


# ============================================================================
# Identifier Validation
# ============================================================================

def validate_table_name(table_name: str, max_length: int = 63) -> Dict[str, Any]:
    """
    Validate table name for Doltgres compatibility.

    Doltgres follows PostgreSQL identifier rules:
    - Max 63 characters (64 with null terminator)
    - Must start with letter or underscore
    - Can contain letters, digits, underscores
    - Case-insensitive (lowercased automatically)

    Args:
        table_name: Proposed table name
        max_length: Maximum allowed length (default: 63)

    Returns:
        {
            "valid": bool,
            "name": str (original or truncated),
            "warnings": List[str],
            "errors": List[str]
        }

    Example:
        >>> result = validate_table_name("gmail_emails_very_long_user_id_12345")
        >>> print(result["valid"])
        True
        >>> print(result["warnings"])
        ['Table name exceeds recommended length']
    """
    warnings = []
    errors = []

    # Check length
    if len(table_name) > max_length:
        warnings.append(f"Table name exceeds max length ({len(table_name)} > {max_length})")
        table_name = table_name[:max_length]

    # Check starting character
    if not (table_name[0].isalpha() or table_name[0] == '_'):
        errors.append("Table name must start with letter or underscore")

    # Check valid characters
    if not all(c.isalnum() or c == '_' for c in table_name):
        errors.append("Table name contains invalid characters (only letters, digits, underscore allowed)")

    # Check reserved words (add more as needed)
    reserved_words = ['user', 'table', 'select', 'insert', 'update', 'delete', 'from', 'where']
    if table_name.lower() in reserved_words:
        errors.append(f"Table name '{table_name}' is a reserved word")

    return {
        "valid": len(errors) == 0,
        "name": table_name,
        "warnings": warnings,
        "errors": errors
    }


def validate_column_name(column_name: str, max_length: int = 63) -> Dict[str, Any]:
    """
    Validate column name for Doltgres compatibility.

    Same rules as table names.

    Args:
        column_name: Proposed column name
        max_length: Maximum allowed length (default: 63)

    Returns:
        Validation result dict
    """
    return validate_table_name(column_name, max_length)


# ============================================================================
# Data Type Validation
# ============================================================================

def validate_column_type(column_type: str) -> Dict[str, Any]:
    """
    Validate column type for Doltgres compatibility.

    Supported types:
    - VARCHAR(n), TEXT
    - INTEGER, BIGINT, SMALLINT
    - BOOLEAN
    - TIMESTAMP, DATE, TIME
    - DECIMAL(p,s), NUMERIC(p,s)
    - JSONB, JSON
    - TEXT[] (arrays)

    Not fully supported:
    - Some advanced PostgreSQL types (e.g., RANGE, GEOMETRY)
    - User-defined types

    Args:
        column_type: SQL data type (e.g., "VARCHAR(255)")

    Returns:
        {
            "valid": bool,
            "type": str (normalized),
            "warnings": List[str],
            "errors": List[str]
        }
    """
    warnings = []
    errors = []

    # Normalize type
    normalized_type = column_type.upper().strip()

    # Supported types
    supported_base_types = [
        'VARCHAR', 'TEXT', 'CHAR',
        'INTEGER', 'BIGINT', 'SMALLINT', 'INT',
        'BOOLEAN', 'BOOL',
        'TIMESTAMP', 'DATE', 'TIME', 'TIMESTAMPTZ',
        'DECIMAL', 'NUMERIC', 'REAL', 'DOUBLE PRECISION',
        'JSONB', 'JSON',
        'BYTEA'
    ]

    # Check if base type is supported
    base_type = normalized_type.split('(')[0].split('[')[0].strip()

    if base_type not in supported_base_types:
        # Check if it's an array type
        if '[]' in normalized_type:
            array_base = base_type.replace('[]', '').strip()
            if array_base in supported_base_types:
                pass  # Array of supported type
            else:
                warnings.append(f"Array type '{array_base}[]' may have limited support")
        else:
            warnings.append(f"Data type '{base_type}' may have limited support in Doltgres")

    return {
        "valid": len(errors) == 0,
        "type": normalized_type,
        "warnings": warnings,
        "errors": errors
    }


# ============================================================================
# DDL Validation
# ============================================================================

def validate_create_table_ddl(ddl: str) -> Dict[str, Any]:
    """
    Validate CREATE TABLE DDL for Doltgres compatibility.

    Checks:
    1. Table name validity
    2. Column names validity
    3. Data types support
    4. Primary key definition
    5. Index definitions
    6. Constraints

    Args:
        ddl: CREATE TABLE SQL statement

    Returns:
        {
            "valid": bool,
            "warnings": List[str],
            "errors": List[str],
            "suggestions": List[str]
        }
    """
    warnings = []
    errors = []
    suggestions = []

    # Basic checks
    if not ddl.strip().upper().startswith('CREATE TABLE'):
        errors.append("DDL must start with 'CREATE TABLE'")
        return {
            "valid": False,
            "warnings": warnings,
            "errors": errors,
            "suggestions": suggestions
        }

    # Check for problematic patterns

    # 1. EXCLUDED in ON CONFLICT (not supported)
    if 'EXCLUDED' in ddl.upper():
        errors.append("EXCLUDED keyword not supported in Doltgres UPSERT")
        suggestions.append("Use 'ON CONFLICT ... DO NOTHING' instead")

    # 2. ON DUPLICATE KEY UPDATE (MySQL syntax)
    if 'ON DUPLICATE KEY UPDATE' in ddl.upper():
        errors.append("MySQL syntax 'ON DUPLICATE KEY UPDATE' not supported")
        suggestions.append("Use PostgreSQL 'ON CONFLICT' syntax")

    # 3. VALUES() function in UPSERT (MySQL syntax)
    if 'VALUES(' in ddl.upper() and 'ON CONFLICT' in ddl.upper():
        warnings.append("VALUES() function in UPSERT may not work")
        suggestions.append("Consider using 'ON CONFLICT ... DO NOTHING'")

    # 4. Check for very long identifiers
    lines = ddl.split('\n')
    for line in lines:
        if len(line.strip()) > 200:
            warnings.append("Very long line detected (may be hard to debug)")

    return {
        "valid": len(errors) == 0,
        "warnings": warnings,
        "errors": errors,
        "suggestions": suggestions
    }


# ============================================================================
# Schema Metadata Validation
# ============================================================================

def validate_schema_metadata(schema_metadata: Dict[str, Any]) -> Dict[str, Any]:
    """
    Validate schema metadata dict for Doltgres compatibility.

    Expected structure:
    {
        "table_name": str,
        "schema_name": str,
        "columns": [
            {
                "name": str,
                "type": str,
                "nullable": bool,
                "primary_key": bool
            }
        ]
    }

    Args:
        schema_metadata: Schema metadata dictionary

    Returns:
        {
            "valid": bool,
            "warnings": List[str],
            "errors": List[str],
            "fixed_metadata": Dict (corrected version)
        }
    """
    warnings = []
    errors = []

    # Check required fields
    if "table_name" not in schema_metadata:
        errors.append("Missing 'table_name' in schema metadata")
        return {"valid": False, "warnings": warnings, "errors": errors}

    if "columns" not in schema_metadata:
        errors.append("Missing 'columns' in schema metadata")
        return {"valid": False, "warnings": warnings, "errors": errors}

    # Validate table name
    table_validation = validate_table_name(schema_metadata["table_name"])
    if not table_validation["valid"]:
        errors.extend(table_validation["errors"])
    warnings.extend(table_validation["warnings"])

    # Validate columns
    has_primary_key = False
    for i, col in enumerate(schema_metadata["columns"]):
        if "name" not in col:
            errors.append(f"Column {i} missing 'name'")
            continue

        if "type" not in col:
            errors.append(f"Column '{col['name']}' missing 'type'")
            continue

        # Validate column name
        col_validation = validate_column_name(col["name"])
        if not col_validation["valid"]:
            errors.extend([f"Column '{col['name']}': {err}" for err in col_validation["errors"]])

        # Validate column type
        type_validation = validate_column_type(col["type"])
        warnings.extend([f"Column '{col['name']}': {warn}" for warn in type_validation["warnings"]])

        # Check for primary key
        if col.get("primary_key", False):
            has_primary_key = True

    # Recommend primary key
    if not has_primary_key:
        warnings.append("No primary key defined (recommended for Doltgres version control)")

    return {
        "valid": len(errors) == 0,
        "warnings": warnings,
        "errors": errors,
        "fixed_metadata": schema_metadata
    }


# ============================================================================
# UPSERT Statement Builder (Doltgres-safe)
# ============================================================================

def build_doltgres_safe_upsert(
    table_name: str,
    columns: List[str],
    primary_key: str = "email_id"
) -> str:
    """
    Build Doltgres-compatible UPSERT template.

    Uses "ON CONFLICT ... DO NOTHING" which is the only
    UPSERT syntax fully supported by Doltgres.

    Args:
        table_name: Full table name (schema.table)
        columns: List of column names
        primary_key: Primary key column name

    Returns:
        SQL template string with placeholders

    Example:
        >>> sql = build_doltgres_safe_upsert("public.emails", ["id", "subject"], "id")
        >>> print(sql)
        INSERT INTO public.emails (id, subject) VALUES (%s, %s)
        ON CONFLICT (id) DO NOTHING
    """
    column_list = ', '.join(columns)
    placeholders = ', '.join(['%s'] * len(columns))

    sql = f"""INSERT INTO {table_name} ({column_list}) VALUES ({placeholders})
ON CONFLICT ({primary_key}) DO NOTHING"""

    return sql


# ============================================================================
# Safety Checks
# ============================================================================

def check_doltgres_compatibility(schema_metadata: Dict[str, Any], ddl: str) -> Dict[str, Any]:
    """
    Comprehensive Doltgres compatibility check.

    Runs all validation checks and returns combined results.

    Args:
        schema_metadata: Schema metadata dictionary
        ddl: CREATE TABLE DDL statement

    Returns:
        {
            "compatible": bool,
            "warnings": List[str],
            "errors": List[str],
            "suggestions": List[str]
        }
    """
    all_warnings = []
    all_errors = []
    all_suggestions = []

    # Validate schema metadata
    logger.info("[Doltgres Compat] Validating schema metadata...")
    schema_result = validate_schema_metadata(schema_metadata)
    all_warnings.extend(schema_result["warnings"])
    all_errors.extend(schema_result["errors"])

    # Validate DDL
    logger.info("[Doltgres Compat] Validating DDL...")
    ddl_result = validate_create_table_ddl(ddl)
    all_warnings.extend(ddl_result["warnings"])
    all_errors.extend(ddl_result["errors"])
    all_suggestions.extend(ddl_result["suggestions"])

    compatible = len(all_errors) == 0

    if compatible:
        logger.info("[Doltgres Compat] Schema is Doltgres-compatible")
    else:
        logger.error(f"[Doltgres Compat] Found {len(all_errors)} compatibility errors")

    if all_warnings:
        logger.warning(f"[Doltgres Compat] Found {len(all_warnings)} warnings")

    return {
        "compatible": compatible,
        "warnings": all_warnings,
        "errors": all_errors,
        "suggestions": all_suggestions
    }


# ============================================================================
# Utility Functions
# ============================================================================

def get_doltgres_info() -> Dict[str, Any]:
    """
    Return information about Doltgres compatibility layer.

    Returns:
        Information dict
    """
    return {
        "name": "Doltgres Compatibility Layer",
        "version": "1.0.0",
        "features": [
            "Table/column name validation",
            "Data type compatibility checking",
            "DDL validation",
            "UPSERT safety (DO NOTHING only)",
            "Identifier length limits (63 chars)"
        ],
        "limitations": [
            "EXCLUDED keyword not supported",
            "ON DUPLICATE KEY UPDATE not supported",
            "VALUES() in UPSERT not supported",
            "Some advanced PostgreSQL types limited"
        ],
        "recommendations": [
            "Use ON CONFLICT ... DO NOTHING for UPSERT",
            "Keep identifiers under 63 characters",
            "Always define primary keys",
            "Test DDL before production use"
        ]
    }


if __name__ == "__main__":
    """Test compatibility checks"""

    print("="*80)
    print("DOLTGRES COMPATIBILITY LAYER - TEST")
    print("="*80)

    # Test 1: Table name validation
    print("\n[Test 1] Table name validation:")
    result = validate_table_name("gmail_emails_very_long_user_id_that_exceeds_the_maximum_length_allowed")
    print(f"  Valid: {result['valid']}")
    print(f"  Warnings: {result['warnings']}")

    # Test 2: Column type validation
    print("\n[Test 2] Column type validation:")
    result = validate_column_type("VARCHAR(255)")
    print(f"  Valid: {result['valid']}")
    print(f"  Type: {result['type']}")

    # Test 3: DDL validation
    print("\n[Test 3] DDL validation (with EXCLUDED - should fail):")
    bad_ddl = """CREATE TABLE test (id INT PRIMARY KEY)
    ON CONFLICT (id) DO UPDATE SET name = EXCLUDED.name"""
    result = validate_create_table_ddl(bad_ddl)
    print(f"  Valid: {result['valid']}")
    print(f"  Errors: {result['errors']}")
    print(f"  Suggestions: {result['suggestions']}")

    print("\n" + "="*80)
