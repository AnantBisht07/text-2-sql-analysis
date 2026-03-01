"""
Meta Ads End-to-End Pipeline
Runs the complete automation from data loading to knowledge base generation.

Following the same pattern as run_olist_pipeline.py:
1. Load data into PostgreSQL
2. Auto-generate knowledge base (introspect schema, LLM enrich, generate queries)
3. Load knowledge to PGVector
4. [Optional] Run report insights
5. [Optional] Run angle discovery
6. Log results

Usage:
    python -m scripts.run_meta_ads_pipeline
    python -m scripts.run_meta_ads_pipeline --reset
    python -m scripts.run_meta_ads_pipeline --skip-sync
    python -m scripts.run_meta_ads_pipeline --skip-insights
"""

import argparse
import json
from pathlib import Path
from datetime import datetime

from agno.utils.log import logger


SCHEMA = "meta_ads"


def run_pipeline(
    reset: bool = False,
    skip_sync: bool = False,
    skip_insights: bool = False,
    days: int = 180
) -> dict:
    """
    Run the complete Meta Ads pipeline.
    
    Steps:
    1. Load data into PostgreSQL (from JSON cache or API)
    2. Auto-generate knowledge base
    3. Load to PGVector knowledge base
    4. Run sample report insights (optional)
    5. Run angle discovery (optional)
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
    logger.info("META ADS END-TO-END PIPELINE")
    logger.info("=" * 70)
    
    # =========================================================================
    # STEP 1: Load data into PostgreSQL
    # =========================================================================
    if not skip_sync:
        logger.info(f"\n[STEP 1/6] Loading Meta Ads data into PostgreSQL ({SCHEMA} schema)...")
        
        try:
            from db.url import get_db_url
            from datasets.meta_ads.loader import create_schema, get_table_counts
            
            db_url = get_db_url()
            
            # Create schema
            create_schema(db_url)
            logger.info(f"✓ Schema '{SCHEMA}' ready")
            
            # Check if data already exists
            counts = get_table_counts(db_url)
            total_records = sum(counts.values())
            
            if total_records > 0 and not reset:
                logger.info(f"✓ Data already loaded: {counts}")
                results["steps"]["load"] = {"success": True, "existing": True, "counts": counts}
            else:
                # Load from JSON cache or API
                json_data_dir = Path("scripts/meta_ads/data")
                
                if json_data_dir.exists() and any(json_data_dir.glob("*.json")):
                    # Load from JSON cache
                    logger.info("Loading from cached JSON files...")
                    from scripts.meta_ads.load_from_json import load_campaigns, load_adsets, load_ads, load_insights
                    
                    campaigns = load_campaigns()
                    adsets = load_adsets()
                    ads = load_ads()
                    insights = load_insights()
                    
                    results["steps"]["load"] = {
                        "success": True, 
                        "source": "json_cache",
                        "campaigns": campaigns,
                        "adsets": adsets,
                        "ads": ads,
                        "insights": insights
                    }
                    logger.info(f"✓ Loaded from JSON cache")
                else:
                    # Sync from API
                    logger.info("Syncing from Meta Ads API...")
                    from scripts.meta_ads.sync_to_postgres import sync_all
                    
                    sync_result = sync_all(days=days, dry_run=False)
                    results["steps"]["load"] = sync_result
                    
                    if sync_result.get("success"):
                        logger.info(f"✓ Synced from API")
                    else:
                        logger.error("✗ API sync failed")
                        return results
                
        except Exception as e:
            logger.error(f"✗ Data loading failed: {e}")
            import traceback
            traceback.print_exc()
            results["steps"]["load"] = {"success": False, "error": str(e)}
            return results
    else:
        logger.info("\n[STEP 1/6] ⏭ Skipping data load (--skip-sync)")
        results["steps"]["load"] = {"skipped": True}
    
    # =========================================================================
    # STEP 2: Auto-Generate Knowledge Base
    # =========================================================================
    logger.info("\n[STEP 2/6] Auto-generating knowledge base...")
    
    try:
        from core.auto_knowledge import AutoKnowledgeGenerator, get_default_config
        from db.url import get_db_url
        
        db_url = get_db_url()
        config = get_default_config(db_url=db_url, schema=SCHEMA)
        # Output to the standard location for auto-generated knowledge
        config.output_dir = f"agents/sql/auto_knowledge/{SCHEMA}_output"
        config.semantic_model_path = f"agents/sql/auto_knowledge/{SCHEMA}_output/semantic_model.py"
        config.knowledge_table_name = f"{SCHEMA}_knowledge"
        
        # Exclude knowledge tables from introspection
        config.exclude_tables.extend([
            f"{SCHEMA}_knowledge",
        ])
        
        generator = AutoKnowledgeGenerator(config=config)
        kb_result = generator.generate_all(
            database_name="Meta Ads Campaign Data",
            load_to_pgvector=True,
            clear_existing=reset
        )
        results["steps"]["knowledge"] = kb_result
        
        logger.info(f"✓ Generated knowledge for {kb_result.get('tables_processed', 0)} tables")
        logger.info(f"✓ Created {kb_result.get('queries_generated', 0)} sample queries")
        logger.info(f"✓ Loaded to KB: {kb_result.get('loaded_to_kb', False)}")
        
        # Auto-register dataset in registry.py
        try:
            from core.auto_knowledge.registry_updater import ensure_dataset_registered
            
            tables = kb_result.get("tables", ["campaigns", "adsets", "ads", "insights_daily"])
            registered = ensure_dataset_registered(
                name=SCHEMA,
                display_name="Meta Ads (Facebook/Instagram)",
                description="Meta advertising data - campaigns, ad sets, ads, and daily performance insights",
                schema=SCHEMA,
                kb_table=f"{SCHEMA}_knowledge",
                semantic_model_module=f"agents.sql.auto_knowledge.{SCHEMA}_output.semantic_model",
                tables=tables,
                domain_keywords=["advertising", "campaign", "ad", "impressions", "clicks", "spend", "ctr", "cpc"]
            )
            if registered:
                logger.info(f"✓ Auto-registered dataset '{SCHEMA}' in datasets/registry.py")
            else:
                logger.info(f"Dataset '{SCHEMA}' already registered")
            results["steps"]["registry"] = {"registered": registered}
        except Exception as e:
            logger.warning(f"Could not auto-register dataset: {e}")
            results["steps"]["registry"] = {"error": str(e)}
        
    except Exception as e:
        logger.error(f"✗ Knowledge generation failed: {e}")
        import traceback
        traceback.print_exc()
        results["steps"]["knowledge"] = {"success": False, "error": str(e)}
        # Continue even if knowledge generation fails
    
    # =========================================================================
    # STEP 3: Run Sample Report Insights (Optional)
    # =========================================================================
    if not skip_insights:
        logger.info("\n[STEP 3/6] Running sample report insights...")
        
        # Check if a report file exists for Meta Ads
        report_path = Path(f"datasets/{SCHEMA}/reports/sample_report.yaml")
        if report_path.exists():
            try:
                from core.report_engine.orchestrator import ReportOrchestrator
                from agents.sql.sql_agent import create_sql_agent_for_schema
                from core.auto_knowledge.knowledge_loader import KnowledgeLoader
                from core.auto_knowledge.config import get_default_config
                from agno.knowledge.reader.text_reader import TextReader
                
                # Create schema-aware SQL agent
                meta_ads_agent = create_sql_agent_for_schema(
                    schema=SCHEMA,
                    domain_description="Meta Ads campaign data - campaigns, ad sets, ads, and performance insights",
                    auto_save=True
                )
                logger.info("✓ Created Meta Ads SQL agent")
                
                # Create save handler
                config = get_default_config(schema=SCHEMA)
                config.knowledge_table_name = f"{SCHEMA}_knowledge"
                kb_loader = KnowledgeLoader(config)
                
                def save_handler(name, question, query, summary, notes):
                    """Save validated query to meta_ads knowledge base."""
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
                        logger.info(f"✓ Saved query '{name}' to {SCHEMA} KB")
                    except Exception as e:
                        logger.error(f"✗ Failed to save query: {e}")
                
                orchestrator = ReportOrchestrator(
                    sql_agent=meta_ads_agent,
                    log_dir=Path("logs"),
                    save_handler=save_handler
                )
                
                processing_report = orchestrator.process_report(str(report_path))
                
                results["steps"]["insights"] = {
                    "total": processing_report.total_insights,
                    "successful": processing_report.successful,
                    "failed": processing_report.failed,
                    "success_rate": f"{processing_report.success_rate:.1f}%"
                }
                
                logger.info(f"✓ Insights: {processing_report.successful} succeeded, {processing_report.failed} failed")
                
            except Exception as e:
                logger.error(f"✗ Insights failed: {e}")
                import traceback
                traceback.print_exc()
                results["steps"]["insights"] = {"success": False, "error": str(e)}
        else:
            logger.info(f"⏭ No report file found at {report_path}")
            results["steps"]["insights"] = {"skipped": True, "reason": "no report file"}
    else:
        logger.info("\n[STEP 3/6] ⏭ Skipping insights (--skip-insights)")
        results["steps"]["insights"] = {"skipped": True}
    
    # =========================================================================
    # STEP 4: Auto-Discover Business Angles (Optional)
    # =========================================================================
    if not skip_insights:
        logger.info("\n[STEP 4/6] Discovering business angles...")
        
        try:
            from core.angle_discovery.orchestrator import AngleOrchestrator
            from core.auto_knowledge.config import get_default_config
            
            config = get_default_config(schema=SCHEMA)
            config.knowledge_table_name = f"{SCHEMA}_knowledge"
            
            angle_orchestrator = AngleOrchestrator(
                config=config,
                output_dir=f"datasets/{SCHEMA}/angle_reports",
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
        logger.info("\n[STEP 4/6] ⏭ Skipping angle discovery (--skip-insights)")
        results["steps"]["angles"] = {"skipped": True}
    
    # =========================================================================
    # STEP 5: Verify Knowledge Base
    # =========================================================================
    logger.info("\n[STEP 5/6] Verifying knowledge base...")
    
    try:
        from core.auto_knowledge.knowledge_loader import KnowledgeLoader
        from core.auto_knowledge.config import get_default_config
        
        config = get_default_config(schema=SCHEMA)
        config.knowledge_table_name = f"{SCHEMA}_knowledge"
        loader = KnowledgeLoader(config)
        
        kb_count = loader.get_knowledge_count()
        results["steps"]["verification"] = {"kb_entries": kb_count}
        logger.info(f"✓ Knowledge base has {kb_count} entries")
        
    except Exception as e:
        logger.warning(f"Could not verify KB: {e}")
        results["steps"]["verification"] = {"error": str(e)}
    
    # =========================================================================
    # STEP 6: Log Results
    # =========================================================================
    logger.info("\n[STEP 6/6] Logging results...")
    
    log_dir = Path("logs")
    log_dir.mkdir(exist_ok=True)
    
    results["completed_at"] = datetime.now().isoformat()
    results["success"] = True
    
    log_file = log_dir / f"meta_ads_pipeline_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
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
    logger.info(f"Knowledge files: agents/sql/auto_knowledge/{SCHEMA}_output/")
    logger.info(f"Log file: {log_file}")
    
    # Show table counts
    try:
        from datasets.meta_ads.loader import get_table_counts
        counts = get_table_counts()
        logger.info(f"\nTable counts:")
        for table, count in counts.items():
            logger.info(f"  {table}: {count}")
    except:
        pass
    
    return results


def main():
    parser = argparse.ArgumentParser(
        description="Run Meta Ads end-to-end pipeline"
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Drop and recreate meta_ads schema before loading"
    )
    parser.add_argument(
        "--skip-sync",
        action="store_true",
        help="Skip data sync if data already exists"
    )
    parser.add_argument(
        "--skip-insights",
        action="store_true",
        help="Skip running report insights and angle discovery"
    )
    parser.add_argument(
        "--days",
        type=int,
        default=180,
        help="Number of days of insights to fetch (default: 180)"
    )
    
    args = parser.parse_args()
    
    results = run_pipeline(
        reset=args.reset,
        skip_sync=args.skip_sync,
        skip_insights=args.skip_insights,
        days=args.days
    )
    
    if results["success"]:
        print("\n✓ Pipeline completed successfully!")
    else:
        print("\n✗ Pipeline failed. Check logs for details.")
        exit(1)


if __name__ == "__main__":
    main()
