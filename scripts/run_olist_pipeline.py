"""
Olist E-Commerce End-to-End Pipeline
Runs the complete automation from data download to report insights.

Usage:
    python -m scripts.run_olist_pipeline
    python -m scripts.run_olist_pipeline --reset
    python -m scripts.run_olist_pipeline --skip-download
"""

import argparse
import json
from pathlib import Path
from datetime import datetime

from agno.utils.log import logger


SCHEMA = "olist_ecommerce"


def run_pipeline(
    reset: bool = False,
    skip_download: bool = False,
    skip_insights: bool = False
) -> dict:
    """
    Run the complete Olist E-Commerce pipeline.
    
    Steps:
    1. Download Olist data
    2. Load into olist_ecommerce schema
    3. Auto-generate knowledge base
    4. Run sample report insights
    5. Run angle discovery
    6. Log results
    
    Returns:
        dict with pipeline results
    """
    results = {
        "started_at": datetime.now().isoformat(),
        "steps": {},
        "success": False
    }
    
    logger.info("=" * 70)
    logger.info("OLIST E-COMMERCE END-TO-END PIPELINE")
    logger.info("=" * 70)
    
    # =========================================================================
    # STEP 1: Download Olist Data
    # =========================================================================
    logger.info("\n[STEP 1/6] Downloading Olist data...")
    
    try:
        from datasets.olist_ecommerce.download_data import download_all_data, DATA_DIR
        
        if not skip_download:
            success, failed = download_all_data()
            results["steps"]["download"] = {
                "success": failed == 0, 
                "files_downloaded": success,
                "path": str(DATA_DIR)
            }
            if failed > 0:
                logger.error(f"✗ {failed} files failed to download")
                return results
            logger.info(f"✓ Downloaded {success} files to: {DATA_DIR}")
        else:
            logger.info("⏭ Skipping download (--skip-download)")
            results["steps"]["download"] = {"success": True, "skipped": True}
    except Exception as e:
        logger.error(f"✗ Download failed: {e}")
        import traceback
        traceback.print_exc()
        results["steps"]["download"] = {"success": False, "error": str(e)}
        return results
    
    # =========================================================================
    # STEP 2: Load into PostgreSQL (olist_ecommerce schema)
    # =========================================================================
    logger.info(f"\n[STEP 2/6] Loading data into PostgreSQL ({SCHEMA} schema)...")
    
    try:
        from sqlalchemy import create_engine, text
        import pandas as pd
        from db.url import get_db_url
        from datasets.olist_ecommerce.download_data import DATA_DIR
        
        engine = create_engine(get_db_url())
        
        with engine.connect() as conn:
            # Create schema if not exists
            if reset:
                conn.execute(text(f"DROP SCHEMA IF EXISTS {SCHEMA} CASCADE"))
                conn.commit()
            conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {SCHEMA}"))
            conn.commit()
        
        logger.info(f"✓ Schema '{SCHEMA}' ready")
        
        # Load CSV files
        FILES_TO_TABLES = {
            "customers.csv": "customers",
            "geolocation.csv": "geolocation",
            "order_items.csv": "order_items",
            "order_payments.csv": "order_payments",
            "order_reviews.csv": "order_reviews",
            "orders.csv": "orders",
            "products.csv": "products",
            "sellers.csv": "sellers",
            "product_category_translation.csv": "product_category_translation",
        }
        
        tables_loaded = 0
        for csv_file, table_name in FILES_TO_TABLES.items():
            file_path = DATA_DIR / csv_file
            if file_path.exists():
                df = pd.read_csv(file_path)
                df.to_sql(table_name, engine, schema=SCHEMA, if_exists="replace", index=False)
                logger.info(f"  ✓ Loaded {len(df):,} rows -> {SCHEMA}.{table_name}")
                tables_loaded += 1
            else:
                logger.warning(f"  ✗ File not found: {csv_file}")
        
        results["steps"]["load"] = {"success": True, "tables_loaded": tables_loaded}
        logger.info(f"✓ Loaded {tables_loaded} tables")
        
    except Exception as e:
        logger.error(f"✗ Load failed: {e}")
        import traceback
        traceback.print_exc()
        results["steps"]["load"] = {"success": False, "error": str(e)}
        return results
    
    # =========================================================================
    # STEP 3: Auto-Generate Knowledge Base
    # =========================================================================
    logger.info("\n[STEP 3/6] Auto-generating knowledge base...")
    
    try:
        from core.auto_knowledge import AutoKnowledgeGenerator, get_default_config
        
        config = get_default_config(schema=SCHEMA)
        config.output_dir = f"datasets/olist_ecommerce/knowledge"
        config.knowledge_table_name = "olist_ecommerce_knowledge"
        
        generator = AutoKnowledgeGenerator(config=config)
        kb_result = generator.generate_all(
            database_name="Olist E-Commerce",
            load_to_pgvector=True,
            clear_existing=reset
        )
        results["steps"]["knowledge"] = kb_result
        
        logger.info(f"✓ Generated knowledge for {kb_result.get('tables_processed', 0)} tables")
        logger.info(f"✓ Created {kb_result.get('queries_generated', 0)} sample queries")
        
        # Auto-register dataset in registry.py
        try:
            from core.auto_knowledge.registry_updater import ensure_dataset_registered
            
            tables = kb_result.get("tables", ["orders", "order_items", "customers", "sellers", "products"])
            registered = ensure_dataset_registered(
                name="olist",
                display_name="Olist Brazilian E-Commerce",
                description="Brazilian e-commerce marketplace data from 2016-2018 with orders, customers, sellers, and reviews",
                schema=SCHEMA,
                kb_table="olist_ecommerce_knowledge",
                semantic_model_module="datasets.olist_ecommerce.semantic_model",
                tables=tables,
                domain_keywords=["brazilian", "seller", "review_score", "delivery", "marketplace"]
            )
            if registered:
                logger.info("✓ Auto-registered dataset 'olist' in datasets/registry.py")
            results["steps"]["registry"] = {"registered": registered}
        except Exception as e:
            logger.warning(f"Could not auto-register dataset: {e}")
        
    except Exception as e:
        logger.error(f"✗ Knowledge generation failed: {e}")
        import traceback
        traceback.print_exc()
        results["steps"]["knowledge"] = {"success": False, "error": str(e)}
        return results
    
    # =========================================================================
    # STEP 4: Run Sample Report Insights
    # =========================================================================
    if not skip_insights:
        logger.info("\n[STEP 4/6] Running sample report insights...")
        
        try:
            from core.report_engine.orchestrator import ReportOrchestrator
            from agents.sql.sql_agent import create_sql_agent_for_schema
            from core.auto_knowledge.knowledge_loader import KnowledgeLoader
            from core.auto_knowledge.config import get_default_config
            from agno.knowledge.reader.text_reader import TextReader
            
            # Create schema-aware SQL agent
            olist_agent = create_sql_agent_for_schema(
                schema=SCHEMA,
                domain_description="Olist Brazilian E-Commerce - orders, customers, sellers, products, reviews",
                auto_save=True
            )
            logger.info("✓ Created Olist-specific SQL agent")
            
            # Create save handler
            config = get_default_config(schema=SCHEMA)
            config.knowledge_table_name = "olist_ecommerce_knowledge"
            kb_loader = KnowledgeLoader(config)
            
            def olist_save_handler(name, question, query, summary, notes):
                """Save validated query to olist knowledge base."""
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
                    logger.info(f"✓ Saved query '{name}' to olist KB")
                except Exception as e:
                    logger.error(f"✗ Failed to save query: {e}")
            
            # Get report file path
            report_path = Path("datasets/olist_ecommerce/reports/sample_report.yaml")
            if not report_path.exists():
                logger.warning(f"Report not found: {report_path}")
                results["steps"]["insights"] = {"skipped": True, "reason": "report not found"}
            else:
                logger.info(f"Report: {report_path}")
                
                orchestrator = ReportOrchestrator(
                    sql_agent=olist_agent,
                    log_dir=Path("logs"),
                    save_handler=olist_save_handler
                )
                
                processing_report = orchestrator.process_report(str(report_path))
                
                results["steps"]["insights"] = {
                    "total": processing_report.total_insights,
                    "successful": processing_report.successful,
                    "failed": processing_report.failed,
                    "validation_failed": processing_report.validation_failed,
                    "success_rate": f"{processing_report.success_rate:.1f}%"
                }
                
                logger.info(f"✓ Insights: {processing_report.successful} succeeded, {processing_report.failed} failed")
            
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
            
            config = get_default_config(schema=SCHEMA)
            config.knowledge_table_name = "olist_ecommerce_knowledge"
            
            angle_orchestrator = AngleOrchestrator(
                config=config,
                output_dir="datasets/olist_ecommerce/angle_reports",
                max_angles=4,
                questions_per_angle=10
            )
            
            discovery_result = angle_orchestrator.run_discovery()
            
            results["steps"]["angles"] = {
                "angles_discovered": len(discovery_result.angles_discovered),
                "total_questions": discovery_result.total_questions,
                "reports_generated": discovery_result.reports_generated,
                "discovery_time": f"{discovery_result.discovery_time:.1f}s"
            }
            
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
    
    results["completed_at"] = datetime.now().isoformat()
    results["success"] = True
    
    log_file = log_dir / f"olist_pipeline_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(log_file, "w") as f:
        json.dump(results, f, indent=2, default=str)
    
    logger.info(f"✓ Results saved to: {log_file}")
    
    # =========================================================================
    # Summary
    # =========================================================================
    logger.info("\n" + "=" * 70)
    logger.info("PIPELINE COMPLETE")
    logger.info("=" * 70)
    logger.info(f"Schema: {SCHEMA}")
    logger.info(f"Knowledge table: {SCHEMA}.{SCHEMA}_knowledge")
    logger.info(f"Log file: {log_file}")
    
    return results


def main():
    parser = argparse.ArgumentParser(
        description="Run Olist E-Commerce end-to-end pipeline"
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Drop and recreate schema before loading"
    )
    parser.add_argument(
        "--skip-download",
        action="store_true",
        help="Skip download if data already exists"
    )
    parser.add_argument(
        "--skip-insights",
        action="store_true",
        help="Skip running report insights and angle discovery"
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
