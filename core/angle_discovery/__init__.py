"""
Angle Discovery Module

Auto-discovers business angles from database schema and generates
questions with expected answers for validation.
"""

from core.angle_discovery.models import (
    BusinessAngle,
    AngleQuestion,
    AngleReport,
)
from core.angle_discovery.discoverer import AngleDiscoverer
from core.angle_discovery.question_generator import QuestionGenerator
from core.angle_discovery.orchestrator import AngleOrchestrator


__all__ = [
    "BusinessAngle",
    "AngleQuestion", 
    "AngleReport",
    "AngleDiscoverer",
    "QuestionGenerator",
    "AngleOrchestrator",
]
