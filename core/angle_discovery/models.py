"""
Angle Discovery - Data Models

Pydantic models for business angles, questions, and reports.
"""

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional, Union

from pydantic import BaseModel, Field


class ComplexityLevel(str, Enum):
    """Complexity level of queries"""
    SIMPLE = "simple"
    MEDIUM = "medium"
    COMPLEX = "complex"


class ValueType(str, Enum):
    """Type of expected value for validation"""
    NUMERIC = "numeric"
    TEXT = "text"
    LIST = "list"
    DATE = "date"
    PERCENTAGE = "percentage"


class BusinessAngle(BaseModel):
    """
    Represents a business angle/perspective for data analysis.
    
    Examples: Sales, Finance, Operations, HR, Marketing
    """
    id: str
    name: str  # e.g., "Sales Analysis"
    description: str  # What this angle covers
    relevant_tables: List[str]  # Tables used for this angle
    icon: Optional[str] = None  # For UI display
    
    
class AngleQuestion(BaseModel):
    """
    A question within a business angle, with expected answer for validation.
    """
    id: str
    angle_id: str
    statement: str  # The business question
    expected_value: Union[str, int, float, List[Any], Dict[str, Any]]
    value_type: ValueType = ValueType.NUMERIC
    complexity: ComplexityLevel = ComplexityLevel.MEDIUM
    
    # SQL used to get expected_value (for reference)
    answer_sql: Optional[str] = None
    
    # Tolerance for numeric comparisons
    tolerance: Optional[float] = None
    
    def get_tolerance(self) -> float:
        """Get tolerance, using defaults based on value type."""
        if self.tolerance is not None:
            return self.tolerance
        defaults = {
            ValueType.NUMERIC: 0.01,
            ValueType.PERCENTAGE: 0.10,
            ValueType.TEXT: 0.0,
            ValueType.LIST: 0.0,
        }
        return defaults.get(self.value_type, 0.01)


class AngleReport(BaseModel):
    """
    A complete report for a business angle with all questions.
    This matches the Report Engine format for processing.
    """
    title: str
    subtitle: Optional[str] = None
    angle: BusinessAngle
    questions: List[AngleQuestion]
    generated_at: datetime = Field(default_factory=datetime.now)
    
    @property
    def insight_count(self) -> int:
        return len(self.questions)


class AngleDiscoveryResult(BaseModel):
    """
    Result of the angle discovery process.
    """
    schema_name: str
    angles_discovered: List[BusinessAngle]
    total_questions: int = 0
    reports_generated: List[str] = []  # Paths to YAML files
    discovery_time: Optional[float] = None
