"""
Action Introspector - Fetches action schemas from ComposeIO API

Discovers available integrations and their action schemas automatically.

Phase 3: Auto-Integration-Knowledge System
"""

import json
import requests
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field
from agno.utils.log import logger

from utils.auth import generate_service_token


@dataclass
class ActionSchema:
    """Schema for a single action."""
    name: str                               # e.g., "GMAIL_FETCH_EMAILS"
    display_name: str                       # e.g., "Fetch Emails"
    description: str                        # What this action does
    required_params: List[str] = field(default_factory=list)
    optional_params: List[str] = field(default_factory=list)
    param_descriptions: Dict[str, str] = field(default_factory=dict)
    param_types: Dict[str, str] = field(default_factory=dict)
    example_values: Dict[str, Any] = field(default_factory=dict)


@dataclass
class IntegrationSchema:
    """Schema for a complete integration."""
    provider: str                           # e.g., "gmail"
    display_name: str                       # e.g., "Gmail"
    description: str                        # Provider description
    actions: List[ActionSchema] = field(default_factory=list)
    connection_status: str = "unknown"      # "active", "not_connected", "pending"


class ActionIntrospector:
    """Introspects ComposeIO API to discover available integrations and actions."""

    def __init__(
        self,
        api_url: str,
        secret_key: str,
        user_id: str = "auto-generator",
        email: str = "auto@generator.com"
    ):
        """
        Initialize action introspector.

        Args:
            api_url: ComposeIO API base URL
            secret_key: JWT secret key for authentication
            user_id: User ID for JWT token
            email: Email for JWT token
        """
        self.api_url = api_url.replace("/sse", "").rstrip("/")
        self.secret_key = secret_key
        self.user_id = user_id
        self.email = email

        logger.info(f"Initialized ActionIntrospector for {self.api_url}")

    def _get_headers(self) -> Dict[str, str]:
        """Generate headers with JWT token."""
        token = generate_service_token(self.secret_key, self.user_id, self.email)
        return {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }

    def _make_request(self, method: str, endpoint: str, **kwargs) -> requests.Response:
        """Make authenticated request to ComposeIO API."""
        url = f"{self.api_url}{endpoint}"
        headers = self._get_headers()

        try:
            if method.upper() == "GET":
                response = requests.get(url, headers=headers, timeout=30, **kwargs)
            else:
                response = requests.post(url, headers=headers, timeout=30, **kwargs)

            return response

        except Exception as e:
            logger.error(f"Request failed to {url}: {e}")
            raise

    def list_connected_integrations(self) -> List[str]:
        """
        List all connected integrations for the user.

        Returns:
            List of provider names (e.g., ['gmail', 'slack'])
        """
        try:
            response = self._make_request("GET", "/integrations/connected")

            if response.status_code == 200:
                data = response.json()
                # Assuming response format: {"integrations": ["gmail", "slack"]}
                integrations = data.get("integrations", [])
                logger.info(f"Found {len(integrations)} connected integrations")
                return integrations
            else:
                logger.warning(f"Failed to list integrations: {response.status_code}")
                return []

        except Exception as e:
            logger.error(f"Failed to list connected integrations: {e}")
            return []

    def get_integration_actions(self, provider: str) -> List[Dict[str, Any]]:
        """
        Get all available actions for a provider.

        Args:
            provider: Provider name (e.g., 'gmail')

        Returns:
            List of action schemas
        """
        try:
            response = self._make_request("GET", f"/tools/{provider}/actions")

            if response.status_code == 200:
                data = response.json()
                # Assuming response format: {"actions": [...]}
                actions = data.get("actions", [])
                logger.info(f"Found {len(actions)} actions for {provider}")
                return actions
            else:
                logger.warning(f"Failed to get actions for {provider}: {response.status_code}")
                return []

        except Exception as e:
            logger.error(f"Failed to get actions for {provider}: {e}")
            return []

    def parse_action_schema(self, action_data: Dict[str, Any]) -> ActionSchema:
        """
        Parse action data from API into ActionSchema.

        Args:
            action_data: Raw action data from API

        Returns:
            Parsed ActionSchema
        """
        # Extract basic info
        name = action_data.get("name", "")
        display_name = action_data.get("display_name", name)
        description = action_data.get("description", "")

        # Extract parameters
        params = action_data.get("parameters", {})
        required_params = params.get("required", [])
        optional_params = []

        # Get param descriptions and types from properties
        properties = params.get("properties", {})
        param_descriptions = {}
        param_types = {}
        example_values = {}

        for param_name, param_info in properties.items():
            if param_name not in required_params:
                optional_params.append(param_name)

            param_descriptions[param_name] = param_info.get("description", "")
            param_types[param_name] = param_info.get("type", "string")

            # Try to extract example
            if "example" in param_info:
                example_values[param_name] = param_info["example"]
            elif "default" in param_info:
                example_values[param_name] = param_info["default"]

        return ActionSchema(
            name=name,
            display_name=display_name,
            description=description,
            required_params=required_params,
            optional_params=optional_params,
            param_descriptions=param_descriptions,
            param_types=param_types,
            example_values=example_values
        )

    def introspect_integration(self, provider: str) -> Optional[IntegrationSchema]:
        """
        Fully introspect an integration.

        Args:
            provider: Provider name (e.g., 'gmail')

        Returns:
            IntegrationSchema or None if failed
        """
        logger.info(f"Introspecting integration: {provider}")

        try:
            # Get actions for provider
            actions_data = self.get_integration_actions(provider)

            if not actions_data:
                logger.warning(f"No actions found for {provider}")
                return None

            # Parse action schemas
            actions = []
            for action_data in actions_data:
                try:
                    action_schema = self.parse_action_schema(action_data)
                    actions.append(action_schema)
                except Exception as e:
                    logger.error(f"Failed to parse action {action_data.get('name', '?')}: {e}")
                    continue

            # Create integration schema
            integration = IntegrationSchema(
                provider=provider,
                display_name=provider.title(),  # Will be enriched by LLM
                description=f"{provider.title()} integration",  # Will be enriched by LLM
                actions=actions,
                connection_status="active"  # Assume active if we can query it
            )

            logger.info(f"✓ Introspected {provider}: {len(actions)} actions")
            return integration

        except Exception as e:
            logger.error(f"Failed to introspect {provider}: {e}")
            return None

    def introspect_all(self, providers: Optional[List[str]] = None) -> List[IntegrationSchema]:
        """
        Introspect all integrations.

        Args:
            providers: Specific providers to introspect, or None for all connected

        Returns:
            List of IntegrationSchema objects
        """
        logger.info("Starting full introspection...")

        # Get providers to introspect
        if providers is None:
            providers = self.list_connected_integrations()

        if not providers:
            logger.warning("No integrations to introspect")
            return []

        logger.info(f"Introspecting {len(providers)} integrations: {', '.join(providers)}")

        # Introspect each provider
        integrations = []
        for provider in providers:
            integration = self.introspect_integration(provider)
            if integration:
                integrations.append(integration)

        logger.info(f"✓ Introspected {len(integrations)} integrations")
        return integrations
