"""
Integration Generator - Generates Python code for IntegrationConfig.

Creates registry entries that can be added to integrations/registry.py.

Phase 3: Auto-Integration-Knowledge System
"""

from typing import List
from pathlib import Path
from agno.utils.log import logger

from core.auto_integration_knowledge.action_introspector import IntegrationSchema, ActionSchema


class IntegrationGenerator:
    """Generates Python code for IntegrationConfig objects."""

    def __init__(self, output_dir: str = "integrations/auto_generated"):
        """
        Initialize integration generator.

        Args:
            output_dir: Directory to write generated files
        """
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        logger.info(f"Initialized IntegrationGenerator (output: {output_dir})")

    def generate_action_config(self, action: ActionSchema, indent: str = "        ") -> str:
        """
        Generate Python code for ActionConfig.

        Args:
            action: Action schema
            indent: Indentation string

        Returns:
            Python code string
        """
        # Format param hints
        param_hints_lines = []
        for param, desc in action.param_descriptions.items():
            param_hints_lines.append(f'{indent}    "{param}": "{desc}"')
        param_hints_str = ",\n".join(param_hints_lines) if param_hints_lines else ""

        # Format example params
        example_lines = []
        for param, value in action.example_values.items():
            if isinstance(value, str):
                example_lines.append(f'{indent}    "{param}": "{value}"')
            else:
                example_lines.append(f'{indent}    "{param}": {value}')
        example_str = ",\n".join(example_lines) if example_lines else ""

        # Determine typical response time (estimate based on action type)
        response_time = 2000  # Default 2s
        if "list" in action.name.lower() or "fetch" in action.name.lower():
            response_time = 3000  # Lists/fetches take longer
        elif "read" in action.name.lower() or "get" in action.name.lower():
            response_time = 1500  # Reads are faster

        # Determine categories
        categories = []
        action_lower = action.name.lower()
        if any(word in action_lower for word in ["fetch", "list", "read", "get", "search"]):
            categories.append("read")
        if any(word in action_lower for word in ["send", "create", "update", "write"]):
            categories.append("write")
        if any(word in action_lower for word in ["delete", "remove"]):
            categories.append("delete")
        if "search" in action_lower or "query" in action_lower:
            categories.append("search")

        categories_str = ", ".join([f'"{c}"' for c in categories])

        code = f"""{indent}ActionConfig(
{indent}    name="{action.name}",
{indent}    display_name="{action.display_name}",
{indent}    description="{action.description}",
{indent}    required_params={action.required_params},
{indent}    optional_params={action.optional_params},
{indent}    param_hints={{
{param_hints_str}
{indent}    }},
{indent}    example_params={{
{example_str}
{indent}    }},
{indent}    typical_response_time_ms={response_time},
{indent}    categories=[{categories_str}]
{indent})"""

        return code

    def generate_integration_config(
        self,
        integration: IntegrationSchema,
        common_workflows: List[str],
        domain_keywords: List[str]
    ) -> str:
        """
        Generate Python code for IntegrationConfig.

        Args:
            integration: Integration schema
            common_workflows: List of common workflow descriptions
            domain_keywords: List of domain-specific keywords

        Returns:
            Python code string
        """
        # Generate action configs
        action_codes = []
        for action in integration.actions:
            action_code = self.generate_action_config(action)
            action_codes.append(action_code)

        actions_str = ",\n".join(action_codes)

        # Format workflows
        workflows_str = ",\n        ".join([f'"{w}"' for w in common_workflows])

        # Format keywords
        keywords_str = ",\n        ".join([f'"{k}"' for k in domain_keywords])

        # Determine provider type
        provider_types = {
            "gmail": "email",
            "slack": "messaging",
            "googledocs": "docs",
            "googlesheets": "sheets",
            "googledrive": "storage",
            "calendar": "calendar",
            "notion": "docs",
            "trello": "project_management",
            "asana": "project_management"
        }
        provider_type = provider_types.get(integration.provider.lower(), "api")

        # Generate config code
        config_var_name = integration.provider.upper().replace("-", "_")

        code = f"""
# =============================================================================
# {integration.display_name} Integration (Auto-Generated)
# =============================================================================

{config_var_name} = IntegrationConfig(
    name="{integration.provider}",
    display_name="{integration.display_name}",
    description="{integration.description}",
    provider_type="{provider_type}",
    kb_table="{integration.provider}_integration_knowledge",
    actions=[
{actions_str}
    ],
    common_workflows=[
        {workflows_str}
    ],
    domain_keywords=[
        {keywords_str}
    ],
    timeout_default=60,
    timeout_slow_ops=120,
    requires_oauth=True
)
"""

        return code

    def generate_registry_update(
        self,
        integrations: List[IntegrationSchema],
        common_workflows_map: dict,
        domain_keywords_map: dict
    ) -> str:
        """
        Generate code to update integrations/registry.py.

        Args:
            integrations: List of integration schemas
            common_workflows_map: Map of provider -> workflows
            domain_keywords_map: Map of provider -> keywords

        Returns:
            Python code to append to registry
        """
        logger.info(f"Generating registry updates for {len(integrations)} integrations...")

        # Generate all integration configs
        config_codes = []
        integration_names = []

        for integration in integrations:
            workflows = common_workflows_map.get(integration.provider, [])
            keywords = domain_keywords_map.get(integration.provider, [])

            config_code = self.generate_integration_config(integration, workflows, keywords)
            config_codes.append(config_code)

            integration_names.append(integration.provider.upper().replace("-", "_"))

        # Combine all configs
        all_configs = "\n".join(config_codes)

        # Update INTEGRATIONS dict
        integrations_dict_entries = ",\n    ".join([
            f'"{name.lower()}": {name}'
            for name in integration_names
        ])

        registry_update = f"""
{all_configs}

# =============================================================================
# Updated Integration Registry (Auto-Generated)
# =============================================================================

# Add to existing INTEGRATIONS dict:
INTEGRATIONS.update({{
    {integrations_dict_entries}
}})
"""

        return registry_update

    def write_to_file(self, content: str, filename: str) -> Path:
        """
        Write generated content to file.

        Args:
            content: Python code content
            filename: Output filename

        Returns:
            Path to written file
        """
        output_path = self.output_dir / filename

        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(content)

        logger.info(f"✓ Wrote {len(content)} chars to {output_path}")
        return output_path
