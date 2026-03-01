"""
Schema Refiner - Iterative Schema Improvement

This module analyzes schema judge feedback and refines database schemas:
1. Feedback analysis to identify schema issues
2. Type adjustment based on validation errors
3. Column name improvements
4. Schema regeneration with corrections

Phase 2: INJECTION Flow Enhancement - Schema Refinement
"""

import os
import sys
from typing import Dict, Any, List
from pathlib import Path
from dotenv import load_dotenv
from agno.utils.log import logger
import pandas as pd

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

# Load environment variables
load_dotenv(project_root / '.env')


# ============================================================================
# Feedback Analysis
# ============================================================================

def analyze_schema_feedback(
    feedback: str,
    issues: List[str]
) -> Dict[str, Any]:
    """
    Analyze schema judge feedback to identify specific problems.

    Args:
        feedback: Judge's evaluation feedback
        issues: List of identified issues

    Returns:
        Dict with categorized problems:
        {
            "category": "type_accuracy" | "column_naming" | "data_fit" | "completeness",
            "type_issues": List[str],
            "naming_issues": List[str],
            "completeness_issues": List[str],
            "suggestions": List[str]
        }
    """
    logger.info("[Schema Refiner] Analyzing feedback...")

    # Categorize issues
    type_issues = []
    naming_issues = []
    completeness_issues = []

    for issue in issues:
        issue_lower = issue.lower()

        # Type-related issues
        if any(keyword in issue_lower for keyword in [
            "varchar", "integer", "numeric", "boolean", "timestamp",
            "too small", "too large", "decimal", "type"
        ]):
            type_issues.append(issue)

        # Naming-related issues
        elif any(keyword in issue_lower for keyword in [
            "generic name", "col_", "name too short", "lost semantic",
            "lost context"
        ]):
            naming_issues.append(issue)

        # Completeness issues
        elif any(keyword in issue_lower for keyword in [
            "missing column", "extra column", "not found"
        ]):
            completeness_issues.append(issue)

        else:
            # Default to type issues
            type_issues.append(issue)

    # Determine primary category
    if type_issues:
        category = "type_accuracy"
    elif naming_issues:
        category = "column_naming"
    elif completeness_issues:
        category = "completeness"
    else:
        category = "unknown"

    # Generate suggestions
    suggestions = []
    if type_issues:
        suggestions.append("Adjust SQL data types based on actual data ranges")
        suggestions.append("Review VARCHAR lengths and numeric type choices")
    if naming_issues:
        suggestions.append("Preserve original column semantic meaning")
        suggestions.append("Avoid generic names like col_1, col_2")
    if completeness_issues:
        suggestions.append("Ensure all CSV columns are included")
        suggestions.append("Remove any extra columns not in CSV")

    logger.info(f"[Schema Refiner] Primary category: {category}")
    logger.info(f"[Schema Refiner] Type issues: {len(type_issues)}, Naming: {len(naming_issues)}, Completeness: {len(completeness_issues)}")

    return {
        "category": category,
        "type_issues": type_issues,
        "naming_issues": naming_issues,
        "completeness_issues": completeness_issues,
        "suggestions": suggestions
    }


# ============================================================================
# Type Refinement
# ============================================================================

def refine_column_type(
    col: Dict[str, Any],
    csv_data: pd.DataFrame,
    issue: str
) -> str:
    """
    Refine a column's SQL type based on validation issue.

    Args:
        col: Column metadata
        csv_data: CSV data
        issue: Validation issue for this column

    Returns:
        Refined SQL type
    """
    original_name = col["original_name"]
    current_type = col["type"]

    if original_name not in csv_data.columns:
        return current_type

    actual_data = csv_data[original_name].dropna()

    if len(actual_data) == 0:
        return current_type

    issue_lower = issue.lower()

    # VARCHAR too small
    if "varchar" in issue_lower and "too small" in issue_lower:
        actual_max_length = actual_data.astype(str).str.len().max()
        # Add 20% buffer
        new_length = int(actual_max_length * 1.2)
        # Round up to nearest 50
        new_length = ((new_length // 50) + 1) * 50
        # Cap at 1000
        new_length = min(1000, max(50, new_length))

        logger.info(f"[Schema Refiner] {col['name']}: VARCHAR({col['type'].split('(')[1].split(')')[0]}) → VARCHAR({new_length})")
        return f"VARCHAR({new_length})"

    # VARCHAR too large
    elif "varchar" in issue_lower and "too large" in issue_lower:
        actual_max_length = actual_data.astype(str).str.len().max()
        # Add 10% buffer (smaller than for "too small")
        new_length = int(actual_max_length * 1.1)
        # Round up to nearest 25
        new_length = ((new_length // 25) + 1) * 25
        new_length = max(50, new_length)

        logger.info(f"[Schema Refiner] {col['name']}: Reducing VARCHAR size to {new_length}")
        return f"VARCHAR({new_length})"

    # INTEGER but has decimals
    elif "integer" in issue_lower and "decimal" in issue_lower:
        logger.info(f"[Schema Refiner] {col['name']}: INTEGER → NUMERIC (has decimals)")
        return "NUMERIC"

    # BOOLEAN but has too many values
    elif "boolean" in issue_lower and "unique values" in issue_lower:
        # Check if it's actually numeric
        try:
            pd.to_numeric(actual_data, errors='coerce').dropna()
            logger.info(f"[Schema Refiner] {col['name']}: BOOLEAN → INTEGER (numeric values)")
            return "INTEGER"
        except:
            # Default to VARCHAR
            max_length = actual_data.astype(str).str.len().max()
            varchar_length = min(100, max(50, ((max_length // 25) + 1) * 25))
            logger.info(f"[Schema Refiner] {col['name']}: BOOLEAN → VARCHAR({varchar_length})")
            return f"VARCHAR({varchar_length})"

    return current_type


# ============================================================================
# Column Name Refinement
# ============================================================================

def refine_column_name(col: Dict[str, Any]) -> str:
    """
    Refine a column name to preserve semantic meaning.

    Args:
        col: Column metadata

    Returns:
        Refined column name
    """
    import re

    current_name = col["name"]
    original_name = col["original_name"]

    # If current name is generic (col_1, col_2), use original with better normalization
    if current_name.startswith("col_") and current_name[4:].isdigit():
        # Better normalization that preserves meaning
        refined = original_name.lower()

        # Replace special chars with underscores (but keep some context)
        refined = re.sub(r'[^\w\s]', '_', refined)
        refined = re.sub(r'\s+', '_', refined)
        refined = re.sub(r'_+', '_', refined)
        refined = refined.strip('_')

        # If still starts with digit, prefix with meaningful prefix
        if refined[0].isdigit():
            # Try to extract a meaningful prefix from original name
            words = re.findall(r'[A-Za-z]+', original_name)
            if words:
                prefix = words[0].lower()[:4]
                refined = f"{prefix}_{refined}"
            else:
                refined = f"field_{refined}"

        logger.info(f"[Schema Refiner] Column name: {current_name} → {refined} (from '{original_name}')")
        return refined

    return current_name


# ============================================================================
# Schema Refinement
# ============================================================================

async def refine_schema(
    file_path: str,
    previous_schema: Dict[str, Any],
    feedback: str,
    issues: List[str],
    attempt_num: int
) -> Dict[str, Any]:
    """
    Refine schema based on judge feedback.

    Args:
        file_path: Path to CSV file
        previous_schema: Schema that failed evaluation
        feedback: Judge's feedback
        issues: List of validation issues
        attempt_num: Current attempt number

    Returns:
        Refined schema metadata
    """
    logger.info(f"[Schema Refiner] Refining schema for attempt {attempt_num}...")

    try:
        # Load CSV data
        csv_data = pd.read_csv(file_path)

        # Analyze feedback
        analysis = analyze_schema_feedback(feedback, issues)

        logger.info(f"[Schema Refiner] Found {len(analysis['type_issues'])} type issues, "
                   f"{len(analysis['naming_issues'])} naming issues")

        # Create refined schema starting from previous
        refined_schema = previous_schema.copy()
        refined_columns = []

        for col in previous_schema["columns"]:
            col_name = col["name"]

            # Find issues for this column
            col_issues = [issue for issue in issues if col_name in issue or col["original_name"] in issue]

            # Refine type if needed
            if col_issues and any(issue in analysis['type_issues'] for issue in col_issues):
                refined_type = refine_column_type(col, csv_data, col_issues[0])
                col = {**col, "type": refined_type}

            # Refine name if needed
            if col_issues and any(issue in analysis['naming_issues'] for issue in col_issues):
                refined_name = refine_column_name(col)
                col = {**col, "name": refined_name}

            refined_columns.append(col)

        refined_schema["columns"] = refined_columns

        logger.info("[Schema Refiner] Schema refinement complete")

        return refined_schema

    except Exception as e:
        logger.error(f"[Schema Refiner] Refinement failed: {e}", exc_info=True)

        # Return previous schema if refinement fails
        logger.warning("[Schema Refiner] Returning previous schema due to error")
        return previous_schema


# ============================================================================
# Test Function
# ============================================================================

async def test_schema_refiner():
    """Test the schema refiner"""
    import tempfile

    print("\n" + "="*80)
    print("TESTING SCHEMA REFINER")
    print("="*80)

    # Create test CSV
    test_data = {
        "Customer ID": [1, 2, 3],
        "Email Address": [
            "alice@verylongemailaddress.com",
            "bob@anotherverylongemailaddress.com",
            "charlie@yetanotherverylongemail.com"
        ],
        "Revenue": [100.50, 200.75, 150.25]
    }

    df = pd.DataFrame(test_data)

    with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, newline='') as f:
        df.to_csv(f.name, index=False)
        temp_file = f.name

    # Bad schema with issues
    bad_schema = {
        "table_name": "customers",
        "schema_name": "public",
        "columns": [
            {"name": "col_1", "type": "INTEGER", "original_name": "Customer ID"},
            {"name": "email_address", "type": "VARCHAR(20)", "original_name": "Email Address"},  # Too small!
            {"name": "revenue", "type": "INTEGER", "original_name": "Revenue"}  # Should be NUMERIC!
        ]
    }

    issues = [
        "Column 'email_address': VARCHAR(20) too small, data has max length 35",
        "Column 'revenue': Type is INTEGER but data contains decimal values",
        "Column 'col_1': Generic name, lost semantic meaning from 'Customer ID'"
    ]

    feedback = "Schema has type accuracy and naming issues. VARCHAR too small, wrong numeric type, and generic column names."

    print("\nBad Schema (Before Refinement):")
    for col in bad_schema['columns']:
        print(f"  - {col['name']}: {col['type']} (from '{col['original_name']}')")

    print(f"\nIssues Found ({len(issues)}):")
    for issue in issues:
        print(f"  - {issue}")

    try:
        # Refine schema
        refined_schema = await refine_schema(
            file_path=temp_file,
            previous_schema=bad_schema,
            feedback=feedback,
            issues=issues,
            attempt_num=2
        )

        print("\nRefined Schema (After Refinement):")
        for col in refined_schema['columns']:
            print(f"  - {col['name']}: {col['type']} (from '{col['original_name']}')")

        # Check improvements
        improvements = 0
        if "VARCHAR(20)" not in str(refined_schema):
            print("\n[OK] VARCHAR length increased")
            improvements += 1
        if "NUMERIC" in str(refined_schema):
            print("[OK] INTEGER changed to NUMERIC for decimals")
            improvements += 1
        if "col_1" not in str(refined_schema):
            print("[OK] Generic column name improved")
            improvements += 1

        print(f"\nTotal Improvements: {improvements}/3")

    except Exception as e:
        print(f"\n[FAIL] Error: {e}")
        import traceback
        traceback.print_exc()

    finally:
        Path(temp_file).unlink()

    print("\n" + "="*80 + "\n")


if __name__ == "__main__":
    """Test the schema refiner"""
    import asyncio

    asyncio.run(test_schema_refiner())
