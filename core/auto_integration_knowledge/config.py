"""
Configuration for auto integration knowledge generation.

Phase 3: Auto-Integration-Knowledge System
"""

from dataclasses import dataclass, field
from typing import Optional, List


@dataclass
class AutoIntegrationConfig:
    """Configuration for automatic integration knowledge generation."""

    # ComposeIO API settings
    compose_api_url: str = "http://compose-u:8080"
    compose_secret_key: str = ""  # JWT secret for authentication
    user_id: str = "auto-generator"
    email: str = "auto@generator.com"

    # LLM settings for enrichment
    llm_model: str = "deepseek/deepseek-v3.2"
    llm_base_url: str = "https://openrouter.ai/api/v1"

    # Embedding settings
    embedding_model: str = "text-embedding-3-small"

    # Generation settings
    max_examples_per_action: int = 3  # Generate up to 3 example use cases per action
    total_examples: int = 20  # Total examples to generate across all actions

    # Output settings
    output_dir: str = "integrations/auto_generated"
    registry_path: str = "integrations/registry.py"

    # Behavior settings
    regenerate_if_exists: bool = False  # Skip if integration already exists
    populate_kb: bool = True  # Populate knowledge base after generation
    update_registry: bool = True  # Update integrations/registry.py

    # Integrations to process
    integrations_to_generate: Optional[List[str]] = None  # None = all available

    # Integrations to exclude
    exclude_integrations: List[str] = field(default_factory=list)

    def __post_init__(self):
        """Validate configuration."""
        if not self.compose_secret_key:
            import os
            self.compose_secret_key = os.getenv("OA_JWT_SECRET_KEY", "")

        if not self.compose_api_url:
            import os
            self.compose_api_url = os.getenv("MCP_SERVER_URL", "http://compose-u:8080")

        # Clean up API URL
        self.compose_api_url = self.compose_api_url.replace("/sse", "").rstrip("/")
