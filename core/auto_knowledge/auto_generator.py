"""
Auto Knowledge Generator - Main orchestrator for automatic knowledge generation.

Usage:
    # From Python
    from agents.sql.auto_knowledge import AutoKnowledgeGenerator
    generator = AutoKnowledgeGenerator(db_url="postgresql://ai:ai@pgvector:5432/ai")
    generator.generate_all()
    
    # From command line
    python -m agents.sql.auto_knowledge.auto_generator --db-url postgresql://ai:ai@pgvector:5432/ai
"""

import argparse
from pathlib import Path

from agno.utils.log import logger

from .config import AutoKnowledgeConfig, get_default_config
from .schema_introspector import SchemaIntrospector
from .llm_enricher import LLMEnricher
from .query_generator import QueryGenerator
from .generators import JSONSchemaGenerator, SemanticModelGenerator, QueryFileGenerator
from .knowledge_loader import KnowledgeLoader


class AutoKnowledgeGenerator:
    """
    Main orchestrator for automatic knowledge base generation.
    
    Pipeline:
    1. Introspect database schema
    2. Enrich with LLM-generated descriptions
    3. Generate sample SQL queries
    4. Output JSON files, semantic model, and query files
    5. Load into pgvector knowledge base
    """
    
    def __init__(self, db_url: str = None, config: AutoKnowledgeConfig = None):
        """
        Initialize the auto knowledge generator.
        
        Args:
            db_url: PostgreSQL connection URL. If not provided, uses config.
            config: Custom configuration. If not provided, uses defaults.
        """
        if config:
            self.config = config
            if db_url:
                self.config.db_url = db_url
        else:
            self.config = get_default_config(db_url or "")
        
        if not self.config.db_url:
            raise ValueError("db_url is required")
    
    def generate_all(
        self,
        database_name: str = "Auto-Generated Database",
        load_to_pgvector: bool = True,
        clear_existing: bool = False
    ) -> dict:
        """
        Run the full knowledge generation pipeline.
        
        Args:
            database_name: Name for the database in semantic model
            load_to_pgvector: Whether to load results into knowledge base
            clear_existing: Whether to clear existing knowledge first
            
        Returns:
            dict with generation results and paths
        """
        logger.info("=" * 60)
        logger.info("Auto Knowledge Generator - Starting")
        logger.info(f"Schema: {self.config.schema}")
        logger.info(f"KB Table: {self.config.get_knowledge_table_name()}")
        logger.info("=" * 60)
        
        results = {
            "tables_processed": 0,
            "queries_generated": 0,
            "files_created": [],
            "loaded_to_kb": False
        }
        
        try:
            # Step 1: Introspect schema
            logger.info("\n[1/5] Introspecting database schema...")
            introspector = SchemaIntrospector(self.config)
            raw_tables = introspector.introspect_all()
            relationships = introspector.get_foreign_keys()
            
            if not raw_tables:
                logger.warning("No tables found to process")
                return results
            
            results["tables_processed"] = len(raw_tables)
            logger.info(f"Found {len(raw_tables)} tables, {len(relationships)} relationships")
            
            # Step 2: Enrich with LLM
            logger.info("\n[2/5] Enriching with LLM descriptions...")
            enricher = LLMEnricher(self.config)
            enriched_tables = enricher.enrich_all(raw_tables)
            
            # Step 3: Generate queries
            logger.info("\n[3/5] Generating sample SQL queries...")
            query_gen = QueryGenerator(self.config)
            queries = query_gen.generate_queries(enriched_tables, relationships)
            results["queries_generated"] = len(queries)
            
            # Step 4: Generate output files
            logger.info("\n[4/5] Generating output files...")
            
            # JSON schemas
            json_gen = JSONSchemaGenerator(self.config)
            json_paths = json_gen.save_all_tables(enriched_tables)
            results["files_created"].extend([str(p) for p in json_paths])
            
            # Semantic model
            sm_gen = SemanticModelGenerator(self.config)
            sm_path = sm_gen.save_semantic_model(
                enriched_tables, 
                relationships, 
                database_name
            )
            results["files_created"].append(str(sm_path))
            
            # Query file
            query_file_gen = QueryFileGenerator(self.config)
            query_path = query_file_gen.save_queries(queries)
            results["files_created"].append(str(query_path))
            
            # Step 5: Load to knowledge base
            if load_to_pgvector:
                logger.info("\n[5/5] Loading to pgvector knowledge base...")
                loader = KnowledgeLoader(self.config)
                
                if clear_existing:
                    loader.clear_existing_knowledge()
                
                results["loaded_to_kb"] = loader.load_to_knowledge_base()
            
            logger.info("\n" + "=" * 60)
            logger.info("Auto Knowledge Generator - Complete")
            logger.info("=" * 60)
            logger.info(f"Tables processed: {results['tables_processed']}")
            logger.info(f"Queries generated: {results['queries_generated']}")
            logger.info(f"Files created: {len(results['files_created'])}")
            logger.info(f"Loaded to KB: {results['loaded_to_kb']}")
            
            return results
            
        except Exception as e:
            logger.error(f"Generation failed: {e}")
            raise
    
    def introspect_only(self) -> list:
        """Only run schema introspection (for debugging)."""
        introspector = SchemaIntrospector(self.config)
        return introspector.introspect_all()
    
    def enrich_only(self, tables: list) -> list:
        """Only run LLM enrichment (for debugging)."""
        enricher = LLMEnricher(self.config)
        return enricher.enrich_all(tables)


def main():
    """CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Auto Knowledge Generator - Generate knowledge base from database schema"
    )
    parser.add_argument(
        "--db-url",
        default="postgresql://ai:ai@pgvector:5432/ai",
        help="PostgreSQL connection URL"
    )
    parser.add_argument(
        "--database-name",
        default="Auto-Generated Database",
        help="Name for the database in semantic model"
    )
    parser.add_argument(
        "--output-dir",
        default="agents/sql/knowledge",
        help="Output directory for generated files"
    )
    parser.add_argument(
        "--no-load",
        action="store_true",
        help="Don't load to pgvector, just generate files"
    )
    parser.add_argument(
        "--clear-existing",
        action="store_true",
        help="Clear existing knowledge base before loading"
    )
    
    args = parser.parse_args()
    
    config = get_default_config(args.db_url)
    config.output_dir = args.output_dir
    
    generator = AutoKnowledgeGenerator(config=config)
    results = generator.generate_all(
        database_name=args.database_name,
        load_to_pgvector=not args.no_load,
        clear_existing=args.clear_existing
    )
    
    print(f"\nResults: {results}")


if __name__ == "__main__":
    main()
