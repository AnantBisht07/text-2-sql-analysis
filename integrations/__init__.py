"""
Integrations Package

This package contains integration configurations, knowledge base management,
and tools for interacting with external services via MCP (Model Context Protocol).

Phase 2: Integration Knowledge Base System
"""

from integrations.registry import (
    IntegrationConfig,
    ActionConfig,
    GMAIL,
    SLACK,
    GOOGLE_DOCS,
    INTEGRATIONS,
    DEFAULT_INTEGRATION,
)

from integrations.tools import (
    search_integration_knowledge,
    save_successful_action,
    list_available_integrations,
    switch_integration,
    get_current_integration,
    get_popular_integration_actions,
    set_active_integration,
    get_active_integration,
)

from integrations.kb_manager import IntegrationKBManager

__all__ = [
    # Registry
    "IntegrationConfig",
    "ActionConfig",
    "GMAIL",
    "SLACK",
    "GOOGLE_DOCS",
    "INTEGRATIONS",
    "DEFAULT_INTEGRATION",
    # Tools
    "search_integration_knowledge",
    "save_successful_action",
    "list_available_integrations",
    "switch_integration",
    "get_current_integration",
    "get_popular_integration_actions",
    "set_active_integration",
    "get_active_integration",
    # Manager
    "IntegrationKBManager",
]
