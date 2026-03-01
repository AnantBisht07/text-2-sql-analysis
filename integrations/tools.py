"""
Integration Knowledge Base Tools

Tools for MCP agents to search and save integration knowledge.

Phase 2: Integration KB System
"""

import json
from typing import Optional, Dict, Any
from agno.utils.log import logger

from integrations.registry import INTEGRATIONS, IntegrationConfig
from integrations.kb_manager import IntegrationKBManager


# Module-level state for active integration
_active_integration: Optional[str] = None
_kb_managers: Dict[str, IntegrationKBManager] = {}


def set_active_integration(integration_name: str):
    """Set the currently active integration."""
    global _active_integration
    if integration_name in INTEGRATIONS:
        _active_integration = integration_name
        logger.info(f"Active integration set to: {integration_name}")
    else:
        raise ValueError(f"Unknown integration: {integration_name}")


def get_active_integration() -> Optional[IntegrationConfig]:
    """Get the currently active integration config."""
    if _active_integration:
        return INTEGRATIONS[_active_integration]
    return None


def get_kb_manager(integration_name: Optional[str] = None) -> IntegrationKBManager:
    """Get or create KB manager for integration."""
    global _kb_managers

    # Use provided integration or active integration
    int_name = integration_name or _active_integration

    if not int_name:
        raise ValueError("No active integration set")

    # Get or create KB manager
    if int_name not in _kb_managers:
        integration = INTEGRATIONS[int_name]
        _kb_managers[int_name] = IntegrationKBManager(integration)
        logger.info(f"Created KB manager for: {int_name}")

    return _kb_managers[int_name]


# =============================================================================
# Agent Tools
# =============================================================================

def search_integration_knowledge(query: str, limit: int = 5) -> str:
    """
    Search the integration knowledge base for relevant examples.

    This tool searches the knowledge base of the currently active integration
    (e.g., Gmail, Slack) for examples of successful actions that match the query.

    Args:
        query: Natural language search query describing what you want to do
        limit: Maximum number of examples to return (default: 5)

    Returns:
        JSON string with relevant knowledge base entries

    Example:
        search_integration_knowledge("fetch latest sent email")
        # Returns examples of GMAIL_FETCH_EMAILS with in:sent filter
    """
    try:
        if not _active_integration:
            return json.dumps({
                "error": "No active integration set",
                "help": "Use switch_integration() first"
            }, indent=2)

        kb_manager = get_kb_manager()
        results = kb_manager.search(query, limit=limit)

        if not results:
            return json.dumps({
                "message": f"No knowledge found for query: {query}",
                "suggestion": "Try a different query or create a new example"
            }, indent=2)

        # Format results for agent
        formatted_results = []
        for i, result in enumerate(results, 1):
            formatted_results.append({
                "rank": i,
                "action": result["action"],
                "use_case": result["use_case"],
                "params": result["params"],
                "result_summary": result["result_summary"],
                "success_count": result["success_count"],
                "avg_response_time_ms": result["avg_response_time_ms"],
                "categories": result["categories"],
                "notes": result["notes"],
                "similarity_score": round(result["similarity_score"], 3)
            })

        return json.dumps({
            "integration": _active_integration,
            "query": query,
            "results_count": len(formatted_results),
            "results": formatted_results
        }, indent=2)

    except Exception as e:
        logger.error(f"Failed to search integration knowledge: {e}")
        return json.dumps({
            "error": str(e)
        }, indent=2)


def save_successful_action(
    action: str,
    use_case: str,
    params: str,
    result_summary: str = "",
    response_time_ms: Optional[int] = None,
    categories: Optional[str] = None,
    notes: Optional[str] = None
) -> str:
    """
    Save a successful integration action to the knowledge base for future learning.

    Use this tool after successfully executing an action to teach the system
    how to handle similar requests in the future.

    Args:
        action: The action name (e.g., 'GMAIL_FETCH_EMAILS')
        use_case: Natural language description of what this does (e.g., 'fetch latest sent email')
        params: JSON string of parameters that worked (e.g., '{"q": "in:sent", "max_results": 1}')
        result_summary: Brief description of what was returned
        response_time_ms: How long the action took (optional)
        categories: Comma-separated categories (e.g., 'read,search,sent')
        notes: Additional notes or tips

    Returns:
        Confirmation message

    Example:
        save_successful_action(
            action='GMAIL_FETCH_EMAILS',
            use_case='fetch latest sent email',
            params='{"q": "in:sent", "max_results": 1}',
            result_summary='Returns most recent sent email',
            categories='read,sent'
        )
    """
    try:
        if not _active_integration:
            return json.dumps({
                "error": "No active integration set",
                "help": "Use switch_integration() first"
            }, indent=2)

        # Parse params
        try:
            params_dict = json.loads(params)
        except json.JSONDecodeError:
            return json.dumps({
                "error": "Invalid params JSON",
                "help": "params must be a valid JSON string"
            }, indent=2)

        # Parse categories
        categories_list = None
        if categories:
            categories_list = [c.strip() for c in categories.split(',')]

        kb_manager = get_kb_manager()
        success = kb_manager.save_action(
            action=action,
            use_case=use_case,
            params=params_dict,
            result_summary=result_summary or None,
            response_time_ms=response_time_ms,
            categories=categories_list,
            notes=notes
        )

        if success:
            return json.dumps({
                "status": "success",
                "message": f"Saved successful action to {_active_integration} knowledge base",
                "action": action,
                "use_case": use_case
            }, indent=2)
        else:
            return json.dumps({
                "status": "failed",
                "message": "Failed to save action (check logs)"
            }, indent=2)

    except Exception as e:
        logger.error(f"Failed to save successful action: {e}")
        return json.dumps({
            "error": str(e)
        }, indent=2)


def list_available_integrations() -> str:
    """
    List all available integrations and their details.

    Returns:
        JSON string with all available integrations
    """
    try:
        integrations_list = []
        for name, config in INTEGRATIONS.items():
            integrations_list.append({
                "name": name,
                "display_name": config.display_name,
                "description": config.description,
                "type": config.provider_type,
                "actions_count": len(config.actions),
                "requires_oauth": config.requires_oauth,
                "is_active": name == _active_integration
            })

        return json.dumps({
            "integrations": integrations_list,
            "active_integration": _active_integration,
            "total_count": len(integrations_list)
        }, indent=2)

    except Exception as e:
        logger.error(f"Failed to list integrations: {e}")
        return json.dumps({"error": str(e)}, indent=2)


def switch_integration(integration_name: str) -> str:
    """
    Switch to a different integration (Gmail, Slack, Google Docs, etc.).

    Args:
        integration_name: Name of the integration to switch to

    Returns:
        Confirmation message with new integration details
    """
    try:
        if integration_name not in INTEGRATIONS:
            available = ", ".join(INTEGRATIONS.keys())
            return json.dumps({
                "error": f"Unknown integration: {integration_name}",
                "available_integrations": available
            }, indent=2)

        old_integration = _active_integration
        set_active_integration(integration_name)
        integration = INTEGRATIONS[integration_name]

        return json.dumps({
            "status": "switched",
            "previous_integration": old_integration,
            "current_integration": integration_name,
            "display_name": integration.display_name,
            "description": integration.description,
            "actions_count": len(integration.actions),
            "available_actions": [a.name for a in integration.actions[:5]]
        }, indent=2)

    except Exception as e:
        logger.error(f"Failed to switch integration: {e}")
        return json.dumps({"error": str(e)}, indent=2)


def get_current_integration() -> str:
    """
    Get the currently active integration details.

    Returns:
        JSON string with current integration details
    """
    try:
        if not _active_integration:
            return json.dumps({
                "message": "No active integration",
                "help": "Use switch_integration() to set one"
            }, indent=2)

        integration = INTEGRATIONS[_active_integration]

        return json.dumps({
            "name": _active_integration,
            "display_name": integration.display_name,
            "description": integration.description,
            "type": integration.provider_type,
            "kb_table": integration.kb_table,
            "actions": [
                {
                    "name": a.name,
                    "description": a.description,
                    "required_params": a.required_params,
                    "optional_params": a.optional_params
                }
                for a in integration.actions
            ],
            "common_workflows": integration.common_workflows
        }, indent=2)

    except Exception as e:
        logger.error(f"Failed to get current integration: {e}")
        return json.dumps({"error": str(e)}, indent=2)


def get_popular_integration_actions(limit: int = 10) -> str:
    """
    Get the most popular (frequently used) actions for the current integration.

    Args:
        limit: Maximum number of actions to return

    Returns:
        JSON string with popular actions ranked by success count
    """
    try:
        if not _active_integration:
            return json.dumps({
                "error": "No active integration set"
            }, indent=2)

        kb_manager = get_kb_manager()
        popular = kb_manager.get_popular_actions(limit=limit)

        return json.dumps({
            "integration": _active_integration,
            "popular_actions": popular,
            "count": len(popular)
        }, indent=2)

    except Exception as e:
        logger.error(f"Failed to get popular actions: {e}")
        return json.dumps({"error": str(e)}, indent=2)
