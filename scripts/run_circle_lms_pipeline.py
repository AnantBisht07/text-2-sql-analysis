"""
Circle LMS End-to-End Pipeline
Runs the complete automation from Circle.so API sync to knowledge base generation.

Following the same pattern as other dataset pipelines:
1. Sync Circle.so data to PostgreSQL
2. Auto-generate knowledge base (introspect schema, LLM enrich, generate queries)
3. Load knowledge to Qdrant
4. [Optional] Run report insights
5. [Optional] Run angle discovery
6. Log results

Usage:
    python -m scripts.run_circle_lms_pipeline
    python -m scripts.run_circle_lms_pipeline --reset
    python -m scripts.run_circle_lms_pipeline --skip-sync
    python -m scripts.run_circle_lms_pipeline --skip-kb-generation

Environment Variables Required:
    CIRCLE_API_TOKEN - Circle.so API token
    CIRCLE_COMMUNITY_URL - Circle.so community URL (e.g., https://your-community.circle.so)
"""

import argparse
import json
from pathlib import Path
from datetime import datetime
import os

# Load environment variables from .env file
from dotenv import load_dotenv
load_dotenv()

from agno.utils.log import logger


SCHEMA = "circle_lms"


def run_pipeline(
    reset: bool = False,
    skip_sync: bool = False,
    skip_kb_generation: bool = False
) -> dict:
    """
    Run the complete Circle LMS pipeline.

    Steps:
    1. Sync Circle.so data to PostgreSQL
    2. Auto-generate knowledge base
    3. Load to PGVector knowledge base
    4. Refresh analytics views
    5. Log results

    Returns:
        dict with pipeline results
    """
    results = {
        "started_at": datetime.now().isoformat(),
        "steps": {},
        "success": False
    }

    logger.info("=" * 70)
    logger.info("CIRCLE LMS END-TO-END PIPELINE")
    logger.info("=" * 70)

    # =========================================================================
    # STEP 0: Validate Configuration
    # =========================================================================
    logger.info("\n[STEP 0/5] Validating Circle.so configuration...")

    api_token = os.getenv("CIRCLE_API_TOKEN")
    community_url = os.getenv("CIRCLE_COMMUNITY_URL")

    if not api_token:
        logger.error("✗ CIRCLE_API_TOKEN environment variable is required")
        logger.error("  Get your token from: https://app.circle.so/settings/api")
        results["steps"]["validation"] = {"success": False, "error": "Missing CIRCLE_API_TOKEN"}
        return results

    if not community_url:
        logger.error("✗ CIRCLE_COMMUNITY_URL environment variable is required")
        logger.error("  Format: https://your-community.circle.so")
        results["steps"]["validation"] = {"success": False, "error": "Missing CIRCLE_COMMUNITY_URL"}
        return results

    logger.info(f"✓ Circle community: {community_url}")
    results["steps"]["validation"] = {"success": True}

    # =========================================================================
    # STEP 1: Sync Circle.so data to PostgreSQL
    # =========================================================================
    if not skip_sync:
        logger.info(f"\n[STEP 1/5] Syncing Circle.so data to PostgreSQL ({SCHEMA} schema)...")

        try:
            from db.url import get_db_url
            from datasets.circle_lms.loader import CircleLMSLoader

            db_url = get_db_url()

            # Initialize loader
            loader = CircleLMSLoader(
                api_token=api_token,
                community_url=community_url,
                db_url=db_url
            )

            # Drop and recreate schema if reset
            if reset:
                logger.info("Resetting schema (drop + create)...")
                loader.drop_schema()

            # Sync all data
            sync_counts = loader.sync_all()

            # Get final counts
            final_counts = loader.get_table_counts()

            logger.info(f"✓ Sync complete: {sync_counts}")
            logger.info(f"✓ Final table counts: {final_counts}")

            results["steps"]["sync"] = {
                "success": True,
                "synced_counts": sync_counts,
                "final_counts": final_counts
            }

        except Exception as e:
            logger.error(f"✗ Circle.so sync failed: {e}")
            import traceback
            traceback.print_exc()
            results["steps"]["sync"] = {"success": False, "error": str(e)}
            return results
    else:
        logger.info("\n[STEP 1/5] ⏭ Skipping Circle.so sync (--skip-sync)")
        results["steps"]["sync"] = {"skipped": True}

    # =========================================================================
    # STEP 2: Auto-Generate Knowledge Base
    # =========================================================================
    if not skip_kb_generation:
        logger.info("\n[STEP 2/5] Auto-generating knowledge base...")

        try:
            from core.auto_knowledge import AutoKnowledgeGenerator, get_default_config
            from db.url import get_db_url

            db_url = get_db_url()
            config = get_default_config(db_url=db_url, schema=SCHEMA)

            # Output to the standard location for auto-generated knowledge
            config.output_dir = f"datasets/{SCHEMA}/auto_knowledge_output"
            config.semantic_model_path = f"datasets/{SCHEMA}/auto_knowledge_output/semantic_model.py"
            config.knowledge_table_name = f"{SCHEMA}_knowledge"

            # Exclude knowledge tables and materialized views from introspection
            config.exclude_tables.extend([
                f"{SCHEMA}_knowledge",
                "course_analytics",  # Materialized view
                "student_analytics"   # Materialized view
            ])

            # Customize for education/LMS domain
            config.domain_description = (
                "Learning Management System (LMS) for online education with student enrollment, "
                "course progress tracking, community engagement, and event management"
            )

            # Create output directory
            Path(config.output_dir).mkdir(parents=True, exist_ok=True)

            # Run auto-generation
            logger.info(f"Generating knowledge for schema: {SCHEMA}")
            generator = AutoKnowledgeGenerator(config)
            kb_result = generator.run()

            if kb_result.get("success"):
                logger.info(f"✓ Knowledge base generated")
                logger.info(f"  Files: {kb_result.get('files_generated', 0)}")
                logger.info(f"  Queries: {kb_result.get('queries_generated', 0)}")
                logger.info(f"  KB Loaded: {kb_result.get('kb_loaded', False)}")

                results["steps"]["knowledge_generation"] = kb_result
            else:
                logger.error(f"✗ Knowledge generation failed: {kb_result.get('error')}")
                results["steps"]["knowledge_generation"] = kb_result

        except Exception as e:
            logger.error(f"✗ Knowledge generation failed: {e}")
            import traceback
            traceback.print_exc()
            results["steps"]["knowledge_generation"] = {"success": False, "error": str(e)}
    else:
        logger.info("\n[STEP 2/5] ⏭ Skipping knowledge base generation (--skip-kb-generation)")
        results["steps"]["knowledge_generation"] = {"skipped": True}

    # =========================================================================
    # STEP 3: Load Sample Queries to Knowledge Base
    # =========================================================================
    logger.info("\n[STEP 3/5] Loading sample queries to knowledge base...")

    try:
        from datasets.circle_lms.semantic_model import CIRCLE_LMS_SEMANTIC_MODEL
        from agno import knowledge
        from agno.vectordb.qdrant import Qdrant
        from agno.knowledge.embedder.openai import OpenAIEmbedder

        # Create knowledge base
        kb = knowledge.Knowledge(
            name=f"{SCHEMA}_knowledge",
            vector_db=Qdrant(
                url=os.getenv("QDRANT_URL"),
                api_key=os.getenv("QDRANT_API_KEY"),
                collection=f"{SCHEMA}_knowledge",
                embedder=OpenAIEmbedder(
                    id="openai/text-embedding-3-small",  # OpenAI model via OpenRouter
                    base_url="https://openrouter.ai/api/v1",
                    api_key=os.getenv("OPENROUTER_API_KEY")
                )
            )
        )

        # Load sample queries from semantic model
        common_queries = CIRCLE_LMS_SEMANTIC_MODEL.get("common_queries", [])

        if common_queries:
            for query_item in common_queries:
                question = query_item["question"]
                sql = query_item["sql"]

                # Add to knowledge base
                kb.add_content(
                    name=f"sample_query_{question[:50]}",
                    text_content=json.dumps({
                        "question": question,
                        "query": sql,
                        "source": "semantic_model_samples"
                    }),
                    skip_if_exists=True
                )

            logger.info(f"✓ Loaded {len(common_queries)} sample queries to KB")
            results["steps"]["sample_queries"] = {"success": True, "count": len(common_queries)}
        else:
            logger.info("No sample queries to load")
            results["steps"]["sample_queries"] = {"success": True, "count": 0}

    except Exception as e:
        logger.warning(f"Sample query loading failed (non-critical): {e}")
        results["steps"]["sample_queries"] = {"success": False, "error": str(e)}

    # =========================================================================
    # STEP 4: Refresh Analytics Views
    # =========================================================================
    logger.info("\n[STEP 4/5] Refreshing materialized views...")

    try:
        from sqlalchemy import create_engine, text
        from db.url import get_db_url

        engine = create_engine(get_db_url())
        with engine.connect() as conn:
            conn.execute(text(f"SELECT {SCHEMA}.refresh_analytics_views()"))
            conn.commit()

        logger.info("✓ Analytics views refreshed")
        results["steps"]["analytics_refresh"] = {"success": True}

    except Exception as e:
        logger.warning(f"Analytics refresh failed (non-critical): {e}")
        results["steps"]["analytics_refresh"] = {"success": False, "error": str(e)}

    # =========================================================================
    # STEP 5: Summary
    # =========================================================================
    logger.info("\n[STEP 5/5] Pipeline Summary")
    logger.info("=" * 70)

    results["success"] = all(
        step.get("success", True) or step.get("skipped", False)
        for step in results["steps"].values()
    )
    results["completed_at"] = datetime.now().isoformat()

    if results["success"]:
        logger.info("✓ Pipeline completed successfully!")
        logger.info(f"\nNext steps:")
        logger.info(f"1. Test with SQL Agent: python -m agents.sql.multi_dataset_agent")
        logger.info(f"2. Switch to Circle LMS: switch_dataset('circle_lms')")
        logger.info(f"3. Try queries: 'How many students?', 'Which courses are most popular?'")
    else:
        logger.error("✗ Pipeline completed with errors")
        logger.error("Check the logs above for details")

    logger.info("=" * 70)

    # Save results to file
    output_file = Path(f"scripts/circle_lms_pipeline_result.json")
    output_file.parent.mkdir(parents=True, exist_ok=True)
    with open(output_file, "w") as f:
        json.dump(results, f, indent=2)
    logger.info(f"\nPipeline results saved to: {output_file}")

    return results


def main():
    """Main entry point for pipeline."""
    parser = argparse.ArgumentParser(
        description="Run Circle LMS end-to-end pipeline"
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Drop and recreate schema (DESTRUCTIVE)"
    )
    parser.add_argument(
        "--skip-sync",
        action="store_true",
        help="Skip Circle.so API sync"
    )
    parser.add_argument(
        "--skip-kb-generation",
        action="store_true",
        help="Skip knowledge base auto-generation"
    )

    args = parser.parse_args()

    # Run pipeline
    results = run_pipeline(
        reset=args.reset,
        skip_sync=args.skip_sync,
        skip_kb_generation=args.skip_kb_generation
    )

    # Exit with appropriate code
    exit(0 if results["success"] else 1)


if __name__ == "__main__":
    main()
