"""
Auto-Integration-Knowledge Module

Automatically generates integration knowledge from ComposeIO API schemas.

Phase 3: Auto-Integration-Knowledge System
"""

from core.auto_integration_knowledge.config import AutoIntegrationConfig
from core.auto_integration_knowledge.auto_generator import AutoIntegrationGenerator

__all__ = [
    "AutoIntegrationConfig",
    "AutoIntegrationGenerator",
]
