"""
Test suite for Phase 3 Auto-Integration-Knowledge System

Tests all components of the auto-generation pipeline.

Run with: python tests/test_auto_integration_phase3.py
"""

import sys
import os
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def test_config():
    """Test AutoIntegrationConfig."""
    print("\n=== Test 1: Configuration ===")

    from core.auto_integration_knowledge.config import AutoIntegrationConfig

    # Test default config
    config = AutoIntegrationConfig()
    assert config.llm_model == "deepseek/deepseek-v3.2"
    assert config.max_examples_per_action == 3
    assert config.populate_kb == True
    assert config.update_registry == True
    print("[PASS] Default configuration works")

    # Test custom config
    config = AutoIntegrationConfig(
        max_examples_per_action=5,
        populate_kb=False
    )
    assert config.max_examples_per_action == 5
    assert config.populate_kb == False
    print("[PASS] Custom configuration works")


def test_action_schema():
    """Test ActionSchema dataclass."""
    print("\n=== Test 2: Action Schema ===")

    from core.auto_integration_knowledge.action_introspector import ActionSchema

    action = ActionSchema(
        name="GMAIL_FETCH_EMAILS",
        display_name="Fetch Emails",
        description="Search and retrieve emails",
        required_params=[],
        optional_params=["q", "max_results"],
        param_descriptions={"q": "Search query", "max_results": "Max results"},
        param_types={"q": "string", "max_results": "integer"},
        example_values={"q": "in:sent", "max_results": 10}
    )

    assert action.name == "GMAIL_FETCH_EMAILS"
    assert "q" in action.optional_params
    assert action.example_values["max_results"] == 10
    print("[PASS] ActionSchema dataclass works")


def test_integration_schema():
    """Test IntegrationSchema dataclass."""
    print("\n=== Test 3: Integration Schema ===")

    from core.auto_integration_knowledge.action_introspector import (
        ActionSchema,
        IntegrationSchema
    )

    actions = [
        ActionSchema("ACTION1", "Action 1", "Description 1"),
        ActionSchema("ACTION2", "Action 2", "Description 2")
    ]

    integration = IntegrationSchema(
        provider="testprovider",
        display_name="Test Provider",
        description="Test integration",
        actions=actions
    )

    assert integration.provider == "testprovider"
    assert len(integration.actions) == 2
    assert integration.actions[0].name == "ACTION1"
    print("[PASS] IntegrationSchema dataclass works")


def test_action_introspector_parse():
    """Test ActionIntrospector.parse_action_schema."""
    print("\n=== Test 4: Action Introspector Parsing ===")

    from core.auto_integration_knowledge.action_introspector import ActionIntrospector

    # Mock action data from API
    action_data = {
        "name": "GMAIL_SEND_EMAIL",
        "display_name": "Send Email",
        "description": "Send an email via Gmail",
        "parameters": {
            "required": ["to", "subject", "body"],
            "properties": {
                "to": {"type": "string", "description": "Recipient email"},
                "subject": {"type": "string", "description": "Email subject"},
                "body": {"type": "string", "description": "Email body"},
                "cc": {"type": "string", "description": "CC recipients", "example": "user@example.com"}
            }
        }
    }

    introspector = ActionIntrospector("http://test", "secret")
    action = introspector.parse_action_schema(action_data)

    assert action.name == "GMAIL_SEND_EMAIL"
    assert "to" in action.required_params
    assert "cc" in action.optional_params
    assert action.param_descriptions["to"] == "Recipient email"
    assert action.example_values["cc"] == "user@example.com"
    print("[PASS] Action parsing works correctly")


def test_integration_generator_action_config():
    """Test IntegrationGenerator.generate_action_config."""
    print("\n=== Test 5: Integration Generator - Action Config ===")

    from core.auto_integration_knowledge.action_introspector import ActionSchema
    from core.auto_integration_knowledge.integration_generator import IntegrationGenerator

    action = ActionSchema(
        name="GMAIL_FETCH_EMAILS",
        display_name="Fetch Emails",
        description="Search and retrieve emails",
        required_params=[],
        optional_params=["q", "max_results"],
        param_descriptions={"q": "Search query"},
        example_values={"q": "in:sent", "max_results": 5}
    )

    generator = IntegrationGenerator()
    code = generator.generate_action_config(action)

    assert "ActionConfig" in code
    assert "GMAIL_FETCH_EMAILS" in code
    assert "in:sent" in code
    assert "max_results" in code
    print("[PASS] ActionConfig code generation works")
    print(f"[INFO] Generated {len(code)} characters of code")


def test_integration_generator_integration_config():
    """Test IntegrationGenerator.generate_integration_config."""
    print("\n=== Test 6: Integration Generator - Integration Config ===")

    from core.auto_integration_knowledge.action_introspector import ActionSchema, IntegrationSchema
    from core.auto_integration_knowledge.integration_generator import IntegrationGenerator

    actions = [
        ActionSchema("ACTION1", "Action 1", "Description 1"),
        ActionSchema("ACTION2", "Action 2", "Description 2")
    ]

    integration = IntegrationSchema(
        provider="testprovider",
        display_name="Test Provider",
        description="Test integration for testing",
        actions=actions
    )

    workflows = ["Workflow 1", "Workflow 2"]
    keywords = ["test", "provider", "api"]

    generator = IntegrationGenerator()
    code = generator.generate_integration_config(integration, workflows, keywords)

    assert "IntegrationConfig" in code
    assert "testprovider" in code
    assert "Test Provider" in code
    assert "Workflow 1" in code
    assert "test" in code
    print("[PASS] IntegrationConfig code generation works")
    print(f"[INFO] Generated {len(code)} characters of code")


def test_knowledge_populator():
    """Test KnowledgePopulator (mock)."""
    print("\n=== Test 7: Knowledge Populator (Mock) ===")

    from core.auto_integration_knowledge.knowledge_populator import KnowledgePopulator
    from integrations.registry import GMAIL

    populator = KnowledgePopulator(GMAIL)

    # Test initial stats
    assert populator.stats["total_saved"] == 0
    assert populator.stats["total_skipped"] == 0
    assert populator.stats["total_failed"] == 0
    print("[PASS] KnowledgePopulator initialization works")

    # Test stats methods
    stats = populator.get_stats()
    assert "total_saved" in stats
    print("[PASS] KnowledgePopulator stats methods work")


def test_llm_enricher_imports():
    """Test LLMEnricher can be imported."""
    print("\n=== Test 8: LLM Enricher Imports ===")

    from core.auto_integration_knowledge.llm_enricher import LLMEnricher

    enricher = LLMEnricher()
    assert enricher.model == "deepseek/deepseek-v3.2"
    assert enricher.base_url == "https://openrouter.ai/api/v1"
    print("[PASS] LLMEnricher imports and initializes")


def test_auto_generator_imports():
    """Test AutoIntegrationGenerator can be imported."""
    print("\n=== Test 9: Auto-Generator Imports ===")

    from core.auto_integration_knowledge.auto_generator import AutoIntegrationGenerator

    # Test initialization with mock config
    config = Mock()
    config.compose_api_url = "http://test"
    config.compose_secret_key = "secret"
    config.user_id = "test"
    config.email = "test@test.com"
    config.llm_model = "deepseek/deepseek-v3.2"
    config.llm_base_url = "https://openrouter.ai/api/v1"
    config.output_dir = "test_output"

    generator = AutoIntegrationGenerator(config)
    assert generator.config == config
    assert generator.introspector is not None
    assert generator.enricher is not None
    assert generator.generator is not None
    print("[PASS] AutoIntegrationGenerator imports and initializes")


def test_pipeline_script_exists():
    """Test that pipeline script exists."""
    print("\n=== Test 10: Pipeline Script ===")

    script_path = Path(__file__).parent.parent / "scripts" / "run_integration_pipeline.py"
    assert script_path.exists(), f"Pipeline script should exist at {script_path}"
    print(f"[PASS] Pipeline script exists at {script_path}")

    # Check script has main function
    with open(script_path, 'r') as f:
        content = f.read()
        assert "def main():" in content
        assert "argparse" in content
        print("[PASS] Pipeline script has main() and argparse")


def run_all_tests():
    """Run all Phase 3 tests."""
    print("=" * 60)
    print("Phase 3 Auto-Integration-Knowledge Tests")
    print("=" * 60)

    try:
        test_config()
        test_action_schema()
        test_integration_schema()
        test_action_introspector_parse()
        test_integration_generator_action_config()
        test_integration_generator_integration_config()
        test_knowledge_populator()
        test_llm_enricher_imports()
        test_auto_generator_imports()
        test_pipeline_script_exists()

        print("\n" + "=" * 60)
        print("[SUCCESS] ALL PHASE 3 TESTS PASSED!")
        print("=" * 60)
        print("\nPhase 3 components verified:")
        print("- Configuration system")
        print("- Data structures (ActionSchema, IntegrationSchema)")
        print("- Action introspector with parsing")
        print("- Integration code generator")
        print("- Knowledge populator")
        print("- LLM enricher")
        print("- Auto-generator orchestrator")
        print("- Pipeline script")
        print("\nTo test with real ComposeIO API:")
        print("1. Set OA_JWT_SECRET_KEY environment variable")
        print("2. Set OPENROUTER_API_KEY environment variable")
        print("3. Start ComposeIO server or set MCP_SERVER_URL")
        print("4. Run: python -m scripts.run_integration_pipeline gmail")

        return True

    except AssertionError as e:
        print("\n" + "=" * 60)
        print(f"[FAIL] TEST FAILED: {e}")
        print("=" * 60)
        import traceback
        traceback.print_exc()
        return False
    except Exception as e:
        print("\n" + "=" * 60)
        print(f"[ERROR] UNEXPECTED ERROR: {e}")
        print("=" * 60)
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
