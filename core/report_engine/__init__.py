"""
Report Engine - Package Init

GENERALIZED: Domain-agnostic models and utilities for processing business reports.
"""

from .models import (
    ComplexityLevel,
    ExecutionStatus,
    Insight,
    InsightResult,
    ProcessingReport,
    Report,
    ValueType,
    DEFAULT_TOLERANCES,
)
from .parser import load_report_from_string, parse_report
from .validator import ValidationResult, validate_result

__all__ = [
    # Models
    "Report",
    "Insight",
    "ValueType",
    "ComplexityLevel",
    "InsightResult",
    "ProcessingReport",
    "ExecutionStatus",
    "DEFAULT_TOLERANCES",
    # Parser
    "parse_report",
    "load_report_from_string",
    # Validator
    "validate_result",
    "ValidationResult",
]
