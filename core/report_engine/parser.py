"""
Report Engine - YAML Parser
Parses YAML report files into Pydantic models

GENERALIZED: Works with any business domain.
"""

from pathlib import Path
from typing import Union

import yaml
from agno.utils.log import logger

from .models import ComplexityLevel, Insight, Report, ValueType


def parse_report(file_path: Union[str, Path]) -> Report:
    """
    Parse a YAML report file into a Report object.
    
    Args:
        file_path: Path to the YAML report file
        
    Returns:
        Report object with parsed insights
    """
    file_path = Path(file_path)
    
    if not file_path.exists():
        raise FileNotFoundError(f"Report file not found: {file_path}")
    
    logger.info(f"Parsing report from: {file_path}")
    
    with open(file_path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    
    if "report" not in data:
        raise ValueError("Invalid report format: missing 'report' key")
    
    report_data = data["report"]
    
    if "insights" not in data:
        raise ValueError("Invalid report format: missing 'insights' key")
    
    # Parse insights
    insights = []
    for i, insight_data in enumerate(data["insights"]):
        try:
            insight = _parse_insight(insight_data, i)
            insights.append(insight)
        except Exception as e:
            logger.warning(f"Failed to parse insight {i}: {e}")
            continue
    
    logger.info(f"Parsed {len(insights)} insights from report")
    
    return Report(
        title=report_data.get("title", "Unnamed Report"),
        subtitle=report_data.get("subtitle"),
        prepared_for=report_data.get("prepared_for"),
        prepared_by=report_data.get("prepared_by"),
        date=report_data.get("date"),
        insights=insights,
    )


def _parse_insight(data: dict, index: int) -> Insight:
    """Parse a single insight from dictionary data."""
    
    insight_id = data.get("id", f"insight_{index:03d}")
    statement = data.get("statement")
    
    if not statement:
        raise ValueError(f"Insight {insight_id} missing 'statement' field")
    
    expected_value = data.get("expected_value")
    if expected_value is None:
        raise ValueError(f"Insight {insight_id} missing 'expected_value' field")
    
    # Parse value type (generic types only)
    value_type_str = data.get("value_type", "numeric")
    try:
        value_type = ValueType(value_type_str)
    except ValueError:
        logger.warning(f"Unknown value_type '{value_type_str}', defaulting to 'numeric'")
        value_type = ValueType.NUMERIC
    
    # Parse complexity
    complexity_str = data.get("complexity", "medium")
    try:
        complexity = ComplexityLevel(complexity_str)
    except ValueError:
        complexity = ComplexityLevel.MEDIUM
    
    # Tolerance (optional, will use default if not specified)
    tolerance = data.get("tolerance")
    
    return Insight(
        id=insight_id,
        statement=statement,
        expected_value=expected_value,
        value_type=value_type,
        tolerance=tolerance,
        complexity=complexity,
        section=data.get("section"),
    )


def load_report_from_string(yaml_content: str) -> Report:
    """Parse a YAML string into a Report object."""
    data = yaml.safe_load(yaml_content)
    
    if "report" not in data:
        raise ValueError("Invalid report format: missing 'report' key")
    
    report_data = data["report"]
    
    insights = []
    for i, insight_data in enumerate(data.get("insights", [])):
        insights.append(_parse_insight(insight_data, i))
    
    return Report(
        title=report_data.get("title", "Unnamed Report"),
        subtitle=report_data.get("subtitle"),
        prepared_for=report_data.get("prepared_for"),
        prepared_by=report_data.get("prepared_by"),
        date=report_data.get("date"),
        insights=insights,
    )
