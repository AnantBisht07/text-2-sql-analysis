"""
Report Engine - Validator
Validates SQL query results against expected values

GENERALIZED: Domain-agnostic validation that works with any business data.
Uses generic value types: numeric, percentage, text, date, comparison, list.
"""

from typing import Any, Dict, List, Optional, Union

from agno.utils.log import logger

from .models import Insight, ValueType


class ValidationResult:
    """Result of a validation check"""
    
    def __init__(self, is_valid: bool, message: str, details: Optional[Dict] = None):
        self.is_valid = is_valid
        self.message = message
        self.details = details or {}
    
    def __bool__(self):
        return self.is_valid
    
    def __repr__(self):
        status = "✓" if self.is_valid else "✗"
        return f"ValidationResult({status} {self.message})"


def validate_result(actual: Any, insight: Insight) -> ValidationResult:
    """
    Validate actual query result against insight's expected value.
    
    Args:
        actual: The actual result from SQL query execution
        insight: The Insight object with expected value and type
        
    Returns:
        ValidationResult indicating success/failure with message
    """
    expected = insight.expected_value
    value_type = insight.value_type
    tolerance = insight.get_tolerance()
    
    # Route to appropriate validator based on type
    if value_type == ValueType.NUMERIC:
        return _validate_numeric(actual, expected, tolerance)
    
    elif value_type == ValueType.PERCENTAGE:
        return _validate_numeric(actual, expected, tolerance)
    
    elif value_type == ValueType.TEXT:
        return _validate_text(actual, expected)
    
    elif value_type == ValueType.DATE:
        return _validate_text(actual, expected)  # Treat as text match
    
    elif value_type == ValueType.COMPARISON:
        return _validate_comparison(actual, expected, tolerance)
    
    elif value_type == ValueType.LIST:
        return _validate_list(actual, expected)
    
    return ValidationResult(False, f"Unknown value type: {value_type}")


def _extract_single_value(actual: Any) -> Any:
    """Extract a single value from query result."""
    
    if actual is None:
        return None
    
    # Already simple type
    if isinstance(actual, (int, float, str)):
        return actual
    
    # Extract from list/tuple
    if isinstance(actual, (list, tuple)):
        if len(actual) == 0:
            return None
        first_row = actual[0]
        
        if isinstance(first_row, dict):
            values = list(first_row.values())
            return values[0] if values else None
        
        if isinstance(first_row, (list, tuple)):
            return first_row[0] if first_row else None
        
        return first_row
    
    # Extract from dict
    if isinstance(actual, dict):
        values = list(actual.values())
        return values[0] if values else None
    
    return actual


def _validate_numeric(
    actual: Any,
    expected: Union[int, float],
    tolerance: float,
) -> ValidationResult:
    """Validate numeric values with tolerance."""
    
    # Extract single value if needed
    actual = _extract_single_value(actual)
    
    if actual is None:
        return ValidationResult(False, f"Actual is None, expected {expected}")
    
    # Convert to number
    try:
        actual_num = float(actual)
    except (TypeError, ValueError):
        return ValidationResult(
            False, 
            f"Cannot convert '{actual}' to number, expected {expected}"
        )
    
    expected_num = float(expected)
    
    # Handle zero
    if expected_num == 0:
        if actual_num == 0:
            return ValidationResult(True, "Both values are 0")
        return ValidationResult(False, f"Expected 0, got {actual_num}")
    
    # Calculate relative difference
    relative_diff = abs(actual_num - expected_num) / abs(expected_num)
    
    if relative_diff <= tolerance:
        return ValidationResult(
            True, 
            f"Numeric match: actual={actual_num:.2f}, expected={expected_num:.2f}, diff={relative_diff*100:.2f}%"
        )
    
    return ValidationResult(
        False,
        f"Numeric mismatch: actual={actual_num:.2f}, expected={expected_num:.2f}, diff={relative_diff*100:.2f}% > {tolerance*100}%"
    )


def _validate_text(actual: Any, expected: str) -> ValidationResult:
    """Validate text/string values (case-insensitive)."""
    
    actual = _extract_single_value(actual)
    
    if actual is None:
        return ValidationResult(False, f"Actual is None, expected '{expected}'")
    
    actual_clean = str(actual).strip().lower()
    expected_clean = str(expected).strip().lower()
    
    # Exact match
    if actual_clean == expected_clean:
        return ValidationResult(True, f"Text match: '{actual}'")
    
    # Partial match
    if expected_clean in actual_clean or actual_clean in expected_clean:
        return ValidationResult(
            True, 
            f"Partial text match: '{actual}' ~ '{expected}'"
        )
    
    return ValidationResult(False, f"Text mismatch: '{actual}' != '{expected}'")


def _validate_comparison(
    actual: Any,
    expected: Dict[str, Any],
    tolerance: float,
) -> ValidationResult:
    """Validate comparison (dict of named values)."""
    
    if not isinstance(expected, dict):
        return ValidationResult(False, "Expected must be a dict for comparison type")
    
    # Extract values from actual result
    actual_dict = {}
    
    if isinstance(actual, list):
        for row in actual:
            if isinstance(row, dict) and len(row) >= 2:
                keys = list(row.keys())
                key_val = str(row[keys[0]]).lower().replace("_", " ")
                actual_dict[key_val] = row[keys[1]]
    elif isinstance(actual, dict):
        actual_dict = {str(k).lower(): v for k, v in actual.items()}
    else:
        return ValidationResult(False, f"Cannot extract comparison from {type(actual)}")
    
    # Validate each expected value
    mismatches = []
    matches = []
    
    for key, expected_val in expected.items():
        key_lower = key.lower().replace("_", " ")
        
        # Find matching key
        matched_key = None
        for actual_key in actual_dict.keys():
            if key_lower in actual_key or actual_key in key_lower:
                matched_key = actual_key
                break
        
        if matched_key is None:
            mismatches.append(f"'{key}' not found")
            continue
        
        actual_val = actual_dict[matched_key]
        
        # Compare
        if isinstance(expected_val, (int, float)):
            try:
                actual_num = float(actual_val)
                if expected_val != 0:
                    diff = abs(actual_num - expected_val) / abs(expected_val)
                    if diff > tolerance:
                        mismatches.append(f"'{key}': {actual_num} != {expected_val}")
                    else:
                        matches.append(f"'{key}': ✓")
                elif actual_num != 0:
                    mismatches.append(f"'{key}': {actual_num} != 0")
            except:
                mismatches.append(f"'{key}': cannot compare")
        else:
            if str(actual_val).lower() != str(expected_val).lower():
                mismatches.append(f"'{key}': {actual_val} != {expected_val}")
            else:
                matches.append(f"'{key}': ✓")
    
    if mismatches:
        return ValidationResult(False, f"Comparison failed: {'; '.join(mismatches)}")
    
    return ValidationResult(True, f"Comparison passed: {len(matches)} values match")


def _validate_list(actual: Any, expected: List[Any]) -> ValidationResult:
    """Validate ordered list (for rankings)."""
    
    if not isinstance(expected, list):
        return ValidationResult(False, "Expected must be a list")
    
    # Extract list from actual
    actual_list = []
    
    if isinstance(actual, list):
        for row in actual:
            if isinstance(row, dict):
                # Take first value as the ranking item
                values = list(row.values())
                if values:
                    actual_list.append(str(values[0]).lower())
            else:
                actual_list.append(str(row).lower())
    else:
        return ValidationResult(False, f"Cannot extract list from {type(actual)}")
    
    # Normalize expected
    expected_list = [str(e).lower() for e in expected]
    
    # Check length
    if len(actual_list) < len(expected_list):
        return ValidationResult(
            False, 
            f"Insufficient items: got {len(actual_list)}, expected {len(expected_list)}"
        )
    
    # Check order
    for i, expected_item in enumerate(expected_list):
        if i >= len(actual_list):
            return ValidationResult(False, f"Missing item at position {i+1}")
        
        actual_item = actual_list[i]
        
        # Flexible matching
        if expected_item not in actual_item and actual_item not in expected_item:
            return ValidationResult(
                False, 
                f"Position {i+1}: expected '{expected_item}', got '{actual_item}'"
            )
    
    return ValidationResult(True, f"List matches: {len(expected_list)} items in order")
