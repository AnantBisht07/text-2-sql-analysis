"""
Knowledge Populator - Auto-populates integration KB with generated examples.

Takes LLM-generated use cases and saves them to the integration KB.

Phase 3: Auto-Integration-Knowledge System
"""

from typing import List, Dict, Any
from agno.utils.log import logger

from integrations.kb_manager import IntegrationKBManager
from integrations.registry import IntegrationConfig


class KnowledgePopulator:
    """Populates integration knowledge base with auto-generated examples."""

    def __init__(self, integration: IntegrationConfig):
        """
        Initialize knowledge populator.

        Args:
            integration: Integration configuration
        """
        self.integration = integration
        self.kb_manager = IntegrationKBManager(integration)
        self.stats = {
            "total_saved": 0,
            "total_skipped": 0,
            "total_failed": 0
        }

        logger.info(f"Initialized KnowledgePopulator for {integration.name}")

    def populate_use_case(self, use_case: Dict[str, Any]) -> bool:
        """
        Populate a single use case into KB.

        Args:
            use_case: Use case dictionary with:
                - action: Action name
                - use_case: Natural language description
                - params: Parameter dictionary
                - categories: List of categories (optional)
                - notes: Additional notes (optional)

        Returns:
            True if saved successfully
        """
        try:
            action = use_case.get("action")
            use_case_text = use_case.get("use_case")
            params = use_case.get("params", {})
            categories = use_case.get("categories", [])
            notes = use_case.get("notes", "")

            if not action or not use_case_text:
                logger.warning(f"Invalid use case (missing action or use_case): {use_case}")
                self.stats["total_skipped"] += 1
                return False

            # Save to KB
            success = self.kb_manager.save_action(
                action=action,
                use_case=use_case_text,
                params=params,
                result_summary=use_case.get("result_summary", ""),
                response_time_ms=use_case.get("response_time_ms"),
                categories=categories,
                notes=notes,
                user_id="auto-generator"
            )

            if success:
                self.stats["total_saved"] += 1
                logger.info(f"✓ Saved: {action} - {use_case_text[:50]}...")
            else:
                self.stats["total_failed"] += 1
                logger.warning(f"✗ Failed to save: {action} - {use_case_text[:50]}...")

            return success

        except Exception as e:
            logger.error(f"Failed to populate use case: {e}")
            self.stats["total_failed"] += 1
            return False

    def populate_use_cases(self, use_cases: List[Dict[str, Any]]) -> Dict[str, int]:
        """
        Populate multiple use cases.

        Args:
            use_cases: List of use case dictionaries

        Returns:
            Statistics dictionary
        """
        logger.info(f"Populating {len(use_cases)} use cases for {self.integration.name}...")

        for i, use_case in enumerate(use_cases, 1):
            logger.info(f"[{i}/{len(use_cases)}] Processing use case...")
            self.populate_use_case(use_case)

        logger.info(f"✓ Populated {self.stats['total_saved']}/{len(use_cases)} use cases")
        return self.stats

    def populate_action_examples(
        self,
        action_name: str,
        use_cases: List[Dict[str, Any]]
    ) -> int:
        """
        Populate examples for a specific action.

        Args:
            action_name: Action name to populate
            use_cases: Use cases for this action

        Returns:
            Number of use cases saved
        """
        logger.info(f"Populating {len(use_cases)} examples for {action_name}...")

        saved = 0
        for use_case in use_cases:
            # Ensure action name is set
            use_case["action"] = action_name

            if self.populate_use_case(use_case):
                saved += 1

        logger.info(f"✓ Saved {saved}/{len(use_cases)} examples for {action_name}")
        return saved

    def populate_integration(
        self,
        use_cases_by_action: Dict[str, List[Dict[str, Any]]]
    ) -> Dict[str, int]:
        """
        Populate entire integration KB.

        Args:
            use_cases_by_action: Dictionary mapping action name to use cases

        Returns:
            Statistics dictionary
        """
        logger.info(f"Populating integration KB for {self.integration.name}...")

        total_use_cases = sum(len(cases) for cases in use_cases_by_action.values())
        logger.info(f"Total use cases to populate: {total_use_cases}")

        for action_name, use_cases in use_cases_by_action.items():
            self.populate_action_examples(action_name, use_cases)

        logger.info(
            f"✓ Populated {self.integration.name} KB: "
            f"{self.stats['total_saved']} saved, "
            f"{self.stats['total_skipped']} skipped, "
            f"{self.stats['total_failed']} failed"
        )

        return self.stats

    def get_stats(self) -> Dict[str, int]:
        """Get population statistics."""
        return self.stats

    def reset_stats(self):
        """Reset population statistics."""
        self.stats = {
            "total_saved": 0,
            "total_skipped": 0,
            "total_failed": 0
        }
