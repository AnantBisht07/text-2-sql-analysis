"""
Report Engine - Pydantic Models
Defines data structures for Report, Insight, and execution results

GENERALIZED: Domain-agnostic models that work with any database and business domain.
No hardcoded currencies, units, or domain-specific logic.
"""

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional, Union

from pydantic import BaseModel, Field


class ValueType(str, Enum):
    """
    Generic value types for validation.
    These are domain-agnostic and work with any business data.
    """
    NUMERIC = "numeric"          # Any number: counts, amounts, revenue, averages
    PERCENTAGE = "percentage"    # Percentage values (0-100 or 0-1)
    TEXT = "text"                # Any string/text value
    DATE = "date"                # Date or datetime values
    COMPARISON = "comparison"    # Dict of named values to compare
    LIST = "list"                # Ordered list of values (for rankings)


# Default tolerances for each value type
DEFAULT_TOLERANCES = {
    ValueType.NUMERIC: 0.01,      # 1% for general numbers
    ValueType.PERCENTAGE: 0.10,   # 10% for percentages (often have variance)
    ValueType.TEXT: 0.0,          # Exact match (tolerance not applicable)
    ValueType.DATE: 0.0,          # Exact match
    ValueType.COMPARISON: 0.05,   # 5% for each value in comparison
    ValueType.LIST: 0.0,          # Exact order match
}


class ComplexityLevel(str, Enum):
    """Complexity level of the insight (for testing/categorization)"""
    SIMPLE = "simple"
    MEDIUM = "medium"
    COMPLEX = "complex"


class Insight(BaseModel):
    """
    A single insight from a business report.
    Generalized to work with any domain/data source.
    """
    id: str
    statement: str  # Natural business language statement
    expected_value: Union[str, int, float, List[Any], Dict[str, Any]]
    value_type: ValueType = ValueType.NUMERIC
    tolerance: Optional[float] = None  # If None, uses default for value_type
    complexity: ComplexityLevel = ComplexityLevel.MEDIUM
    section: Optional[str] = None  # Optional grouping (e.g., "Revenue", "Operations")
    
    def get_tolerance(self) -> float:
        """Get tolerance, using default if not specified."""
        if self.tolerance is not None:
            return self.tolerance
        return DEFAULT_TOLERANCES.get(self.value_type, 0.01)


class Report(BaseModel):
    """
    A complete business report with multiple insights.
    Generalized structure that works for any domain.
    """
    title: str
    subtitle: Optional[str] = None
    prepared_for: Optional[str] = None
    prepared_by: Optional[str] = None
    date: Optional[str] = None
    insights: List[Insight]


class ExecutionStatus(str, Enum):
    """Status of insight processing"""
    PENDING = "pending"
    PROCESSING = "processing"
    SUCCESS = "success"
    FAILED = "failed"
    VALIDATION_FAILED = "validation_failed"
    SKIPPED = "skipped"


class InsightResult(BaseModel):
    """Result of processing a single insight"""
    insight_id: str
    statement: str
    status: ExecutionStatus = ExecutionStatus.PENDING
    
    # Generated SQL
    generated_sql: Optional[str] = None
    
    # Execution results
    actual_result: Optional[Any] = None
    expected_value: Optional[Any] = None
    
    # Validation
    is_valid: bool = False
    validation_message: Optional[str] = None
    
    # Timing
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    duration_seconds: Optional[float] = None
    
    # Error details
    error_message: Optional[str] = None
    error_type: Optional[str] = None
    retry_count: int = 0
    
    # KB save status
    saved_to_kb: bool = False


class ProcessingReport(BaseModel):
    """Summary of the entire processing run"""
    report_name: str
    started_at: datetime
    completed_at: Optional[datetime] = None
    
    total_insights: int = 0
    successful: int = 0
    failed: int = 0
    validation_failed: int = 0
    skipped: int = 0
    
    results: List[InsightResult] = []
    
    @property
    def success_rate(self) -> float:
        if self.total_insights == 0:
            return 0.0
        return self.successful / self.total_insights * 100
    
    def add_result(self, result: InsightResult):
        """Add an insight result and update counters"""
        self.results.append(result)
        if result.status == ExecutionStatus.SUCCESS:
            self.successful += 1
        elif result.status == ExecutionStatus.FAILED:
            self.failed += 1
        elif result.status == ExecutionStatus.VALIDATION_FAILED:
            self.validation_failed += 1
        elif result.status == ExecutionStatus.SKIPPED:
            self.skipped += 1
