"""
LLM Enricher - Enhances integration schemas with AI-generated descriptions and examples.

Uses LLM to generate:
- Better integration descriptions
- Use case examples
- Parameter hints
- Common workflows

Phase 3: Auto-Integration-Knowledge System
"""

import json
from typing import List, Dict, Any
from agno.utils.log import logger

from core.auto_integration_knowledge.action_introspector import IntegrationSchema, ActionSchema


class LLMEnricher:
    """Enriches integration schemas using LLM."""

    def __init__(self, model: str = "deepseek/deepseek-v3.2", base_url: str = "https://openrouter.ai/api/v1"):
        """
        Initialize LLM enricher.

        Args:
            model: LLM model to use
            base_url: API base URL
        """
        self.model = model
        self.base_url = base_url
        self._client = None

        logger.info(f"Initialized LLMEnricher with model: {model}")

    def _get_client(self):
        """Lazy load OpenAI client."""
        if self._client is None:
            import os
            from openai import OpenAI

            api_key = os.getenv("OPENROUTER_API_KEY")
            if not api_key:
                raise ValueError("OPENROUTER_API_KEY not set")

            self._client = OpenAI(
                base_url=self.base_url,
                api_key=api_key
            )
            logger.info("Initialized OpenAI client")

        return self._client

    def enrich_integration_description(self, integration: IntegrationSchema) -> str:
        """
        Generate a rich description for the integration.

        Args:
            integration: Integration schema

        Returns:
            Enhanced description
        """
        logger.info(f"Enriching description for {integration.provider}...")

        prompt = f"""Generate a concise, informative description for this integration.

Provider: {integration.provider}
Actions available: {', '.join([a.name for a in integration.actions[:5]])}

Requirements:
- One sentence describing what this integration does
- Mention key capabilities
- Professional tone
- 20-40 words

Example for Gmail: "Google Gmail email service - send, receive, search, and manage emails with full inbox access"

Generate description:"""

        try:
            client = self._get_client()
            response = client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=100,
                temperature=0.7
            )

            description = response.choices[0].message.content.strip()
            logger.info(f"✓ Generated description: {description[:60]}...")
            return description

        except Exception as e:
            logger.error(f"Failed to enrich description: {e}")
            return integration.description

    def generate_use_cases(
        self,
        action: ActionSchema,
        provider: str,
        count: int = 3
    ) -> List[Dict[str, Any]]:
        """
        Generate example use cases for an action.

        Args:
            action: Action schema
            provider: Provider name
            count: Number of use cases to generate

        Returns:
            List of use case dictionaries with 'use_case', 'params', 'categories'
        """
        logger.info(f"Generating {count} use cases for {action.name}...")

        prompt = f"""Generate {count} realistic use case examples for this API action.

Provider: {provider}
Action: {action.name}
Description: {action.description}
Required params: {action.required_params}
Optional params: {action.optional_params}
Parameter descriptions: {json.dumps(action.param_descriptions, indent=2)}

For each use case, provide:
1. A natural language description (e.g., "fetch latest sent email")
2. Concrete parameter values that would work
3. Categories (e.g., ["read", "search", "sent"])

Return valid JSON array:
[
  {{
    "use_case": "fetch latest sent email",
    "params": {{"q": "in:sent", "max_results": 1}},
    "categories": ["read", "sent"],
    "notes": "Use 'in:sent' to filter sent emails only"
  }},
  ...
]

Generate {count} diverse, practical examples:"""

        try:
            client = self._get_client()
            response = client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=800,
                temperature=0.8
            )

            content = response.choices[0].message.content.strip()

            # Extract JSON from response
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0].strip()
            elif "```" in content:
                content = content.split("```")[1].split("```")[0].strip()

            use_cases = json.loads(content)

            logger.info(f"✓ Generated {len(use_cases)} use cases for {action.name}")
            return use_cases

        except Exception as e:
            logger.error(f"Failed to generate use cases for {action.name}: {e}")
            # Return default use case
            return [{
                "use_case": f"use {action.name}",
                "params": action.example_values or {},
                "categories": ["general"],
                "notes": action.description
            }]

    def generate_common_workflows(
        self,
        integration: IntegrationSchema,
        count: int = 5
    ) -> List[str]:
        """
        Generate common workflow descriptions for an integration.

        Args:
            integration: Integration schema
            count: Number of workflows to generate

        Returns:
            List of workflow descriptions
        """
        logger.info(f"Generating {count} common workflows for {integration.provider}...")

        actions_summary = "\n".join([
            f"- {a.name}: {a.description}"
            for a in integration.actions[:10]
        ])

        prompt = f"""Generate {count} common workflow descriptions for this integration.

Provider: {integration.provider}
Available actions:
{actions_summary}

Generate {count} short, actionable workflow descriptions (3-6 words each).

Examples for Gmail:
- "Fetch unread emails"
- "Search emails from specific sender"
- "Send email to recipient"

Return as JSON array of strings:
["workflow 1", "workflow 2", ...]

Generate workflows:"""

        try:
            client = self._get_client()
            response = client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=300,
                temperature=0.7
            )

            content = response.choices[0].message.content.strip()

            # Extract JSON
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0].strip()
            elif "```" in content:
                content = content.split("```")[1].split("```")[0].strip()

            workflows = json.loads(content)

            logger.info(f"✓ Generated {len(workflows)} workflows")
            return workflows[:count]

        except Exception as e:
            logger.error(f"Failed to generate workflows: {e}")
            return [f"Use {integration.provider} API"]

    def enrich_integration(self, integration: IntegrationSchema) -> IntegrationSchema:
        """
        Fully enrich an integration with LLM-generated content.

        Args:
            integration: Integration schema to enrich

        Returns:
            Enriched integration schema
        """
        logger.info(f"Fully enriching integration: {integration.provider}")

        # Enrich description
        integration.description = self.enrich_integration_description(integration)

        logger.info(f"✓ Enriched {integration.provider}")
        return integration
