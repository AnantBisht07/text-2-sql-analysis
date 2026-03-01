"""
Auto-Integration Generator - Main orchestrator for auto-generating integration knowledge.

Coordinates all components to generate complete integration configurations.

Phase 3: Auto-Integration-Knowledge System
"""

from typing import List, Dict, Any, Optional
from pathlib import Path
from agno.utils.log import logger

from core.auto_integration_knowledge.config import AutoIntegrationConfig
from core.auto_integration_knowledge.action_introspector import (
    ActionIntrospector,
    IntegrationSchema
)
from core.auto_integration_knowledge.llm_enricher import LLMEnricher
from core.auto_integration_knowledge.integration_generator import IntegrationGenerator
from core.auto_integration_knowledge.knowledge_populator import KnowledgePopulator
from integrations.registry import IntegrationConfig, ActionConfig


class AutoIntegrationGenerator:
    """Main orchestrator for auto-generating integration knowledge."""

    def __init__(self, config: Optional[AutoIntegrationConfig] = None):
        """
        Initialize auto-integration generator.

        Args:
            config: Configuration object (creates default if None)
        """
        self.config = config or AutoIntegrationConfig()

        # Initialize components
        self.introspector = ActionIntrospector(
            api_url=self.config.compose_api_url,
            secret_key=self.config.compose_secret_key,
            user_id=self.config.user_id,
            email=self.config.email
        )

        self.enricher = LLMEnricher(
            model=self.config.llm_model,
            base_url=self.config.llm_base_url
        )

        self.generator = IntegrationGenerator(
            output_dir=self.config.output_dir
        )

        logger.info("Initialized AutoIntegrationGenerator")

    def generate_integration(self, provider: str) -> Optional[Dict[str, Any]]:
        """
        Generate complete integration configuration.

        Args:
            provider: Provider name (e.g., 'gmail')

        Returns:
            Dictionary with generation results
        """
        logger.info(f"=" * 60)
        logger.info(f"Generating integration: {provider}")
        logger.info(f"=" * 60)

        try:
            # Step 1: Introspect
            logger.info(f"[1/6] Introspecting {provider} from ComposeIO API...")
            schema = self.introspector.introspect_integration(provider)

            if not schema:
                logger.error(f"Failed to introspect {provider}")
                return None

            logger.info(f"✓ Found {len(schema.actions)} actions")

            # Step 2: Enrich with LLM
            logger.info(f"[2/6] Enriching with LLM ({self.config.llm_model})...")
            enriched_schema = self.enricher.enrich_integration(schema)
            logger.info(f"✓ Enriched description: {enriched_schema.description[:60]}...")

            # Step 3: Generate common workflows
            logger.info(f"[3/6] Generating common workflows...")
            workflows = self.enricher.generate_common_workflows(enriched_schema, count=5)
            logger.info(f"✓ Generated {len(workflows)} workflows")

            # Step 4: Generate use cases for each action
            logger.info(f"[4/6] Generating use cases ({self.config.max_examples_per_action} per action)...")
            use_cases_by_action = {}
            total_use_cases = 0

            for action in enriched_schema.actions:
                use_cases = self.enricher.generate_use_cases(
                    action,
                    provider,
                    count=self.config.max_examples_per_action
                )
                use_cases_by_action[action.name] = use_cases
                total_use_cases += len(use_cases)

            logger.info(f"✓ Generated {total_use_cases} total use cases")

            # Step 5: Generate domain keywords (extract from actions and workflows)
            domain_keywords = self._extract_domain_keywords(enriched_schema, workflows)

            # Step 6: Generate Python code
            logger.info(f"[5/6] Generating Python IntegrationConfig code...")
            config_code = self.generator.generate_integration_config(
                enriched_schema,
                workflows,
                domain_keywords
            )

            # Write to file
            output_file = f"{provider}_config.py"
            output_path = self.generator.write_to_file(config_code, output_file)
            logger.info(f"✓ Generated code: {output_path}")

            # Step 7: Populate KB (if enabled)
            kb_stats = None
            if self.config.populate_kb:
                logger.info(f"[6/6] Populating knowledge base...")
                kb_stats = self._populate_kb(enriched_schema, use_cases_by_action)
                logger.info(f"✓ Populated KB: {kb_stats['total_saved']} entries")
            else:
                logger.info(f"[6/6] Skipping KB population (disabled in config)")

            # Success summary
            logger.info(f"=" * 60)
            logger.info(f"✓ Generated {provider} integration!")
            logger.info(f"  - {len(enriched_schema.actions)} actions configured")
            logger.info(f"  - {total_use_cases} use cases generated")
            if kb_stats:
                logger.info(f"  - {kb_stats['total_saved']} entries in KB")
            logger.info(f"  - Code: {output_path}")
            logger.info(f"=" * 60)

            return {
                "provider": provider,
                "schema": enriched_schema,
                "workflows": workflows,
                "use_cases": use_cases_by_action,
                "domain_keywords": domain_keywords,
                "output_path": str(output_path),
                "kb_stats": kb_stats,
                "success": True
            }

        except Exception as e:
            logger.error(f"Failed to generate {provider}: {e}")
            import traceback
            traceback.print_exc()
            return {
                "provider": provider,
                "success": False,
                "error": str(e)
            }

    def generate_all(self, providers: Optional[List[str]] = None) -> Dict[str, Any]:
        """
        Generate all integrations.

        Args:
            providers: Specific providers to generate, or None for all connected

        Returns:
            Dictionary with results for all integrations
        """
        logger.info("=" * 60)
        logger.info("Auto-Integration-Knowledge Generator")
        logger.info("=" * 60)

        # Determine which providers to generate
        if providers is None:
            providers = self.introspector.list_connected_integrations()

        if not providers:
            logger.warning("No integrations found")
            return {"success": False, "error": "No integrations found"}

        # Filter by config
        if self.config.integrations_to_generate:
            providers = [p for p in providers if p in self.config.integrations_to_generate]

        providers = [p for p in providers if p not in self.config.exclude_integrations]

        logger.info(f"Generating {len(providers)} integrations: {', '.join(providers)}")

        # Generate each integration
        results = {}
        successful = 0
        failed = 0

        for i, provider in enumerate(providers, 1):
            logger.info(f"\n[{i}/{len(providers)}] Processing {provider}...")

            result = self.generate_integration(provider)
            results[provider] = result

            if result and result.get("success"):
                successful += 1
            else:
                failed += 1

        # Summary
        logger.info("\n" + "=" * 60)
        logger.info("Generation Complete!")
        logger.info(f"✓ Successful: {successful}")
        logger.info(f"✗ Failed: {failed}")
        logger.info("=" * 60)

        # Generate registry update if requested
        if self.config.update_registry and successful > 0:
            logger.info("\nGenerating registry update...")
            self._generate_registry_update(results)

        return {
            "total": len(providers),
            "successful": successful,
            "failed": failed,
            "results": results
        }

    def _extract_domain_keywords(
        self,
        schema: IntegrationSchema,
        workflows: List[str]
    ) -> List[str]:
        """Extract domain-specific keywords from schema and workflows."""
        keywords = set()

        # Add provider name variations
        keywords.add(schema.provider)
        keywords.add(schema.display_name.lower())

        # Extract from action names and descriptions
        for action in schema.actions:
            # Extract words from action name (e.g., GMAIL_SEND_EMAIL → send, email)
            action_words = action.name.lower().replace(f"{schema.provider}_", "").split("_")
            keywords.update(action_words)

            # Extract key words from description
            desc_words = action.description.lower().split()
            keywords.update([w for w in desc_words if len(w) > 3])

        # Extract from workflows
        for workflow in workflows:
            workflow_words = workflow.lower().split()
            keywords.update([w for w in workflow_words if len(w) > 3])

        # Filter and clean
        stop_words = {"the", "and", "with", "from", "this", "that", "have", "will", "your"}
        keywords = {k for k in keywords if k not in stop_words and len(k) > 2}

        return sorted(list(keywords))[:15]  # Limit to top 15

    def _populate_kb(
        self,
        schema: IntegrationSchema,
        use_cases_by_action: Dict[str, List[Dict[str, Any]]]
    ) -> Dict[str, int]:
        """Populate knowledge base with use cases."""
        from integrations.registry import INTEGRATIONS

        # Check if integration already exists in registry
        if schema.provider not in INTEGRATIONS:
            logger.warning(f"{schema.provider} not in registry, creating temporary config...")
            # Create temporary config for KB population
            # This would need to be done manually or we need to create the config first
            logger.warning("KB population requires integration to be in registry first")
            return {"total_saved": 0, "total_skipped": 0, "total_failed": 0}

        integration_config = INTEGRATIONS[schema.provider]
        populator = KnowledgePopulator(integration_config)

        stats = populator.populate_integration(use_cases_by_action)
        return stats

    def _generate_registry_update(self, results: Dict[str, Any]):
        """Generate code to update integrations/registry.py."""
        logger.info("Generating registry update code...")

        successful_integrations = []
        workflows_map = {}
        keywords_map = {}

        for provider, result in results.items():
            if result.get("success"):
                successful_integrations.append(result["schema"])
                workflows_map[provider] = result["workflows"]
                keywords_map[provider] = result["domain_keywords"]

        if not successful_integrations:
            logger.warning("No successful integrations to add to registry")
            return

        registry_code = self.generator.generate_registry_update(
            successful_integrations,
            workflows_map,
            keywords_map
        )

        # Write to file
        output_path = self.generator.write_to_file(
            registry_code,
            "registry_update.py"
        )

        logger.info(f"✓ Registry update code: {output_path}")
        logger.info("To use: Copy content from registry_update.py to integrations/registry.py")
