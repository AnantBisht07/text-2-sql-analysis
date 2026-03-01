"""
Northwind End-to-End Pipeline
Runs the complete automation from data download to report insights.

Usage:
    python -m scripts.run_northwind_pipeline
    python -m scripts.run_northwind_pipeline --reset
    python -m scripts.run_northwind_pipeline --skip-download
"""

import argparse
import json
from pathlib import Path
from datetime import datetime

from agno.utils.log import logger


def run_pipeline(
    reset: bool = False,
    skip_download: bool = False,
    skip_insights: bool = False
) -> dict:
    """
    Run the complete Northwind pipeline.
    
    Steps:
    1. Download Northwind data
    2. Load into northwind schema
    3. Auto-generate knowledge base
    4. Run sample report insights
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
    logger.info("NORTHWIND END-TO-END PIPELINE")
    logger.info("=" * 70)
    
    # =========================================================================
    # STEP 1: Download Northwind Data
    # =========================================================================
    logger.info("\n[STEP 1/5] Downloading Northwind data...")
    
    try:
        from datasets.northwind.download import download_northwind
        
        if not skip_download:
            sql_path = download_northwind()
            results["steps"]["download"] = {"success": True, "path": str(sql_path)}
            logger.info(f"✓ Downloaded to: {sql_path}")
        else:
            logger.info("⏭ Skipping download (--skip-download)")
            results["steps"]["download"] = {"success": True, "skipped": True}
    except Exception as e:
        logger.error(f"✗ Download failed: {e}")
        results["steps"]["download"] = {"success": False, "error": str(e)}
        return results
    
    # =========================================================================
    # STEP 2: Load into PostgreSQL (northwind schema)
    # =========================================================================
    logger.info("\n[STEP 2/5] Loading data into PostgreSQL...")
    
    try:
        from datasets.northwind.loader import load_northwind, get_tables
        
        load_result = load_northwind(reset=reset)
        results["steps"]["load"] = load_result
        
        if load_result["success"]:
            tables = get_tables()
            logger.info(f"✓ Loaded {len(tables)} tables: {tables}")
        else:
            logger.error("✗ Failed to load data")
            return results
    except Exception as e:
        logger.error(f"✗ Load failed: {e}")
        results["steps"]["load"] = {"success": False, "error": str(e)}
        return results
    
    # =========================================================================
    # STEP 3: Auto-Generate Knowledge Base
    # =========================================================================
    logger.info("\n[STEP 3/5] Auto-generating knowledge base...")
    
    try:
        from core.auto_knowledge import AutoKnowledgeGenerator, get_default_config
        
        config = get_default_config(schema="northwind")
        config.output_dir = "datasets/northwind/knowledge"
        config.knowledge_table_name = "northwind_knowledge"
        
        generator = AutoKnowledgeGenerator(config=config)
        kb_result = generator.generate_all(
            database_name="Northwind Trading",
            load_to_pgvector=True,
            clear_existing=reset
        )
        results["steps"]["knowledge"] = kb_result
        
        logger.info(f"✓ Generated knowledge for {kb_result.get('tables_processed', 0)} tables")
        logger.info(f"✓ Created {kb_result.get('queries_generated', 0)} sample queries")
        
        # Auto-register dataset in registry.py
        try:
            from core.auto_knowledge.registry_updater import ensure_dataset_registered
            
            tables = kb_result.get("tables", ["customers", "orders", "order_details", "products"])
            registered = ensure_dataset_registered(
                name="northwind",
                display_name="Northwind Trading",
                description="Classic trading company database with customers, orders, products, employees, and suppliers",
                schema="northwind",
                kb_table="northwind_knowledge",
                semantic_model_module="datasets.northwind.semantic_model",
                tables=tables,
                domain_keywords=["trading", "supplier", "freight", "employee", "discount"]
            )
            if registered:
                logger.info("✓ Auto-registered dataset 'northwind' in datasets/registry.py")
            results["steps"]["registry"] = {"registered": registered}
        except Exception as e:
            logger.warning(f"Could not auto-register dataset: {e}")
        
    except Exception as e:
        logger.error(f"✗ Knowledge generation failed: {e}")
        results["steps"]["knowledge"] = {"success": False, "error": str(e)}
        return results
    
    # =========================================================================
    # STEP 4: Run Sample Report Insights
    # =========================================================================
    if not skip_insights:
        logger.info("\n[STEP 4/5] Running sample report insights...")
        
        try:
            from datasets.northwind.reports import get_northwind_report_path
            from core.report_engine.orchestrator import ReportOrchestrator
            from agents.sql.sql_agent import create_sql_agent_for_schema
            from core.auto_knowledge.knowledge_loader import KnowledgeLoader
            from core.auto_knowledge.config import get_default_config
            from pathlib import Path
            import json
            from agno.knowledge.reader.text_reader import TextReader
            
            # Create schema-aware SQL agent for Northwind
            northwind_agent = create_sql_agent_for_schema(
                schema="northwind",
                domain_description="Northwind Trading Company - customers, orders, products, employees, and suppliers",
                auto_save=True  # Auto-save validated queries
            )
            logger.info("✓ Created Northwind-specific SQL agent")
            
            # Create a save handler that saves to northwind KB
            config = get_default_config(schema="northwind")
            kb_loader = KnowledgeLoader(config)
            
            def northwind_save_handler(name, question, query, summary, notes):
                """Save validated query to northwind knowledge base."""
                from agno.knowledge.reader.text_reader import TextReader
                payload = {
                    "name": name,
                    "question": question,
                    "query": query,
                    "summary": summary,
                    "notes": notes
                }
                try:
                    knowledge = kb_loader._get_knowledge()
                    knowledge.add_content(
                        name=name,
                        text_content=json.dumps(payload, ensure_ascii=False),
                        reader=TextReader(),
                        skip_if_exists=True,
                    )
                    logger.info(f"✓ Saved query '{name}' to northwind KB")
                except Exception as e:
                    logger.error(f"✗ Failed to save query: {e}")
            
            # Get report file path
            report_path = get_northwind_report_path()
            logger.info(f"Report: {report_path}")
            
            # Create orchestrator with schema-specific save handler
            orchestrator = ReportOrchestrator(
                sql_agent=northwind_agent,
                log_dir=Path("logs"),
                save_handler=northwind_save_handler
            )
            
            # Process report using orchestrator (handles save on success, logs on failure)
            processing_report = orchestrator.process_report(report_path)
            
            results["steps"]["insights"] = {
                "total": processing_report.total_insights,
                "successful": processing_report.successful,
                "failed": processing_report.failed,
                "validation_failed": processing_report.validation_failed,
                "success_rate": f"{processing_report.success_rate:.1f}%"
            }
            
            logger.info(f"\n✓ Insights: {processing_report.successful} succeeded, {processing_report.failed} failed")
            
        except Exception as e:
            logger.error(f"✗ Insights failed: {e}")
            import traceback
            traceback.print_exc()
            results["steps"]["insights"] = {"success": False, "error": str(e)}
    else:
        logger.info("\n[STEP 4/6] ⏭ Skipping insights (--skip-insights)")
        results["steps"]["insights"] = {"skipped": True}
    
    # =========================================================================
    # STEP 5: Auto-Discover Business Angles
    # =========================================================================
    if not skip_insights:
        logger.info("\n[STEP 5/6] Discovering business angles...")
        
        try:
            from core.angle_discovery.orchestrator import AngleOrchestrator
            from core.auto_knowledge.config import get_default_config
            
            config = get_default_config(schema="northwind")
            angle_orchestrator = AngleOrchestrator(
                config=config,
                output_dir="datasets/northwind/angle_reports",
                max_angles=4,  # Limit for testing
                questions_per_angle=10
            )
            
            # Run discovery (generates questions with actual answers)
            discovery_result = angle_orchestrator.run_discovery()
            
            results["steps"]["angles"] = {
                "angles_discovered": len(discovery_result.angles_discovered),
                "total_questions": discovery_result.total_questions,
                "reports_generated": discovery_result.reports_generated,
                "discovery_time": f"{discovery_result.discovery_time:.1f}s"
            }
            
            # Run validation through Report Engine (if we have a SQL agent)
            if 'northwind_agent' in dir():
                validation_results = angle_orchestrator.run_validation(northwind_agent)
                results["steps"]["angle_validation"] = validation_results
            
            logger.info(f"✓ Discovered {len(discovery_result.angles_discovered)} angles, {discovery_result.total_questions} questions")
            
        except Exception as e:
            logger.error(f"✗ Angle discovery failed: {e}")
            import traceback
            traceback.print_exc()
            results["steps"]["angles"] = {"success": False, "error": str(e)}
    else:
        logger.info("\n[STEP 5/6] ⏭ Skipping angle discovery (--skip-insights)")
        results["steps"]["angles"] = {"skipped": True}
    
    # =========================================================================
    # STEP 6: Log Results
    # =========================================================================
    logger.info("\n[STEP 6/6] Logging results...")
    
    log_dir = Path("logs")
    log_dir.mkdir(exist_ok=True)
    
    # Save full results
    results["completed_at"] = datetime.now().isoformat()
    results["success"] = True
    
    log_file = log_dir / f"northwind_pipeline_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(log_file, "w") as f:
        json.dump(results, f, indent=2, default=str)
    
    logger.info(f"✓ Results saved to: {log_file}")
    
    # =========================================================================
    # Summary
    # =========================================================================
    logger.info("\n" + "=" * 70)
    logger.info("PIPELINE COMPLETE")
    logger.info("=" * 70)
    logger.info(f"Schema: northwind")
    logger.info(f"Knowledge table: northwind.northwind_knowledge")
    logger.info(f"Log file: {log_file}")
    
    return results


def main():
    parser = argparse.ArgumentParser(
        description="Run Northwind end-to-end pipeline"
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Drop and recreate northwind schema before loading"
    )
    parser.add_argument(
        "--skip-download",
        action="store_true",
        help="Skip download if data already exists"
    )
    parser.add_argument(
        "--skip-insights",
        action="store_true",
        help="Skip running report insights"
    )
    
    args = parser.parse_args()
    
    results = run_pipeline(
        reset=args.reset,
        skip_download=args.skip_download,
        skip_insights=args.skip_insights
    )
    
    if results["success"]:
        print("\n✓ Pipeline completed successfully!")
    else:
        print("\n✗ Pipeline failed. Check logs for details.")
        exit(1)


if __name__ == "__main__":
    main()
