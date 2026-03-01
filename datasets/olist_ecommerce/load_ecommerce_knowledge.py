"""
Olist E-Commerce Knowledge Base Loader
Loads knowledge files into PgVector for the SQL Agent
"""

from pathlib import Path

from agno.utils.log import logger

# Import from your SQL agent (adjust path as needed)
from agents.sql.sql_agent import sql_agent_knowledge

# Path to knowledge folder
KNOWLEDGE_DIR = Path(__file__).parent / "knowledge"


def load_ecommerce_knowledge():
    """Load Olist e-commerce knowledge into the knowledge base."""
    
    logger.info("=" * 60)
    logger.info("Olist E-Commerce Knowledge Loader")
    logger.info("=" * 60)
    
    if not KNOWLEDGE_DIR.exists():
        logger.error(f"Knowledge directory not found: {KNOWLEDGE_DIR}")
        return
    
    logger.info(f"Loading knowledge from: {KNOWLEDGE_DIR}")
    
    try:
        sql_agent_knowledge.add_content(path=str(KNOWLEDGE_DIR))
        logger.info("✓ Knowledge loaded successfully!")
    except Exception as e:
        logger.error(f"✗ Failed to load knowledge: {e}")


if __name__ == "__main__":
    load_ecommerce_knowledge()
