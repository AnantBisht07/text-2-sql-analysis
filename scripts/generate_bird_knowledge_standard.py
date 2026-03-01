"""
Generate standardized knowledge for BIRD California Schools dataset.
Aligns BIRD metadata with the Olist/Northwind standard.
"""

import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from core.auto_knowledge import AutoKnowledgeGenerator, get_default_config
from db.url import get_db_url
from agno.utils.log import logger

def generate_standard_bird_knowledge():
    schema = "bird_california_schools"
    logger.info(f"Generating standardized knowledge for schema: {schema}")
    
    # Configure the generator
    config = get_default_config(get_db_url())
    config.schema = schema
    config.output_dir = "datasets/bird_mini_dev/knowledge"
    config.semantic_model_path = "datasets/bird_mini_dev/california_schools_semantic_model.py"
    config.knowledge_table_name = "bird_california_schools_knowledge"
    config.total_queries = 20  # standard number of sample queries
    
    # Initialize and run generator
    generator = AutoKnowledgeGenerator(config=config)
    results = generator.generate_all(
        database_name="BIRD California Schools",
        load_to_pgvector=True,
        clear_existing=True
    )
    
    logger.info("=" * 60)
    logger.info("STANDARDIZATION COMPLETE")
    logger.info(f"Tables processed: {results['tables_processed']}")
    logger.info(f"Queries generated: {results['queries_generated']}")
    logger.info(f"Files saved to: {config.output_dir}")
    logger.info("=" * 60)

if __name__ == "__main__":
    generate_standard_bird_knowledge()
