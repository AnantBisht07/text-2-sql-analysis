"""
Integration Pipeline Script

Auto-generate integration knowledge from ComposeIO API.

Usage:
    # Generate specific integration
    python -m scripts.run_integration_pipeline gmail

    # Generate all connected integrations
    python -m scripts.run_integration_pipeline --all

    # With options
    python -m scripts.run_integration_pipeline gmail --populate-kb --update-registry

    # Skip KB population
    python -m scripts.run_integration_pipeline gmail --no-kb

Phase 3: Auto-Integration-Knowledge System
"""

import sys
import argparse
from agno.utils.log import logger

from core.auto_integration_knowledge.config import AutoIntegrationConfig
from core.auto_integration_knowledge.auto_generator import AutoIntegrationGenerator


def main():
    """Main entry point for integration pipeline."""
    parser = argparse.ArgumentParser(
        description="Auto-generate integration knowledge from ComposeIO API",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Generate Gmail integration
  python -m scripts.run_integration_pipeline gmail

  # Generate all connected integrations
  python -m scripts.run_integration_pipeline --all

  # Generate with KB population
  python -m scripts.run_integration_pipeline gmail --populate-kb

  # Generate without KB population
  python -m scripts.run_integration_pipeline gmail --no-kb

  # Generate and update registry
  python -m scripts.run_integration_pipeline --all --update-registry
        """
    )

    parser.add_argument(
        "provider",
        nargs="?",
        help="Provider name to generate (e.g., 'gmail', 'slack'). Omit if using --all."
    )

    parser.add_argument(
        "--all",
        action="store_true",
        help="Generate all connected integrations"
    )

    parser.add_argument(
        "--populate-kb",
        action="store_true",
        default=True,
        help="Populate knowledge base with generated examples (default: True)"
    )

    parser.add_argument(
        "--no-kb",
        action="store_true",
        help="Skip knowledge base population"
    )

    parser.add_argument(
        "--update-registry",
        action="store_true",
        help="Generate code to update integrations/registry.py"
    )

    parser.add_argument(
        "--regenerate",
        action="store_true",
        help="Regenerate even if integration already exists"
    )

    parser.add_argument(
        "--examples",
        type=int,
        default=3,
        help="Number of example use cases per action (default: 3)"
    )

    parser.add_argument(
        "--output-dir",
        default="integrations/auto_generated",
        help="Output directory for generated files (default: integrations/auto_generated)"
    )

    parser.add_argument(
        "--api-url",
        default=None,
        help="ComposeIO API URL (default: from env or http://compose-u:8080)"
    )

    parser.add_argument(
        "--exclude",
        nargs="+",
        default=[],
        help="Integrations to exclude from generation"
    )

    args = parser.parse_args()

    # Validate arguments
    if not args.all and not args.provider:
        parser.error("Must specify either a provider name or --all")

    if args.all and args.provider:
        parser.error("Cannot specify both a provider name and --all")

    # Create configuration
    config = AutoIntegrationConfig(
        populate_kb=args.populate_kb and not args.no_kb,
        update_registry=args.update_registry,
        regenerate_if_exists=args.regenerate,
        max_examples_per_action=args.examples,
        output_dir=args.output_dir,
        exclude_integrations=args.exclude
    )

    if args.api_url:
        config.compose_api_url = args.api_url

    # Validate API configuration
    if not config.compose_secret_key:
        logger.error("OA_JWT_SECRET_KEY environment variable not set")
        logger.error("Please set: export OA_JWT_SECRET_KEY=your_secret_key")
        return 1

    # Print configuration
    logger.info("=" * 60)
    logger.info("Integration Pipeline Configuration")
    logger.info("=" * 60)
    logger.info(f"API URL: {config.compose_api_url}")
    logger.info(f"Populate KB: {config.populate_kb}")
    logger.info(f"Update Registry: {config.update_registry}")
    logger.info(f"Examples per action: {config.max_examples_per_action}")
    logger.info(f"Output directory: {config.output_dir}")
    logger.info(f"Excluded: {', '.join(config.exclude_integrations) if config.exclude_integrations else 'None'}")
    logger.info("=" * 60 + "\n")

    # Create generator
    try:
        generator = AutoIntegrationGenerator(config)
    except Exception as e:
        logger.error(f"Failed to initialize generator: {e}")
        return 1

    # Run generation
    try:
        if args.all:
            # Generate all integrations
            results = generator.generate_all()
        else:
            # Generate specific integration
            result = generator.generate_integration(args.provider)

            if not result or not result.get("success"):
                logger.error(f"Failed to generate {args.provider}")
                return 1

            results = {
                "total": 1,
                "successful": 1 if result.get("success") else 0,
                "failed": 0 if result.get("success") else 1,
                "results": {args.provider: result}
            }

        # Print summary
        logger.info("\n" + "=" * 60)
        logger.info("Pipeline Complete!")
        logger.info("=" * 60)
        logger.info(f"Total: {results['total']}")
        logger.info(f"✓ Successful: {results['successful']}")
        logger.info(f"✗ Failed: {results['failed']}")

        if results['successful'] > 0:
            logger.info("\nGenerated files:")
            for provider, result in results['results'].items():
                if result.get("success"):
                    logger.info(f"  - {result['output_path']}")

            logger.info(f"\nNext steps:")
            logger.info(f"1. Review generated files in {config.output_dir}")
            if config.update_registry:
                logger.info(f"2. Copy code from registry_update.py to integrations/registry.py")
            if config.populate_kb:
                logger.info(f"3. Knowledge base has been populated")
            else:
                logger.info(f"3. Run with --populate-kb to populate knowledge base")

        logger.info("=" * 60)

        return 0 if results['failed'] == 0 else 1

    except KeyboardInterrupt:
        logger.warning("\nInterrupted by user")
        return 1
    except Exception as e:
        logger.error(f"Pipeline failed: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
