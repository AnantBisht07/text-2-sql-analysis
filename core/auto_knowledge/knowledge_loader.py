"""
Knowledge Loader - Loads generated content into Qdrant knowledge base.
Supports schema-specific knowledge base collections.
"""

import os
from pathlib import Path

from sqlalchemy import create_engine, text
from agno.utils.log import logger
from agno.knowledge.knowledge import Knowledge
from agno.vectordb.qdrant import Qdrant
from agno.knowledge.embedder.openai import OpenAIEmbedder

from .config import AutoKnowledgeConfig


class KnowledgeLoader:
    """Loads generated files into schema-specific Qdrant knowledge base."""

    def __init__(self, config: AutoKnowledgeConfig):
        self.config = config
        self._knowledge = None

    def _get_knowledge(self) -> Knowledge:
        """Get or create Knowledge object for target schema."""
        if self._knowledge is None:
            table_name = self.config.get_knowledge_table_name()

            logger.info(f"Creating knowledge base for schema '{self.config.schema}' in collection '{table_name}'")

            self._knowledge = Knowledge(
                vector_db=Qdrant(
                    url=os.getenv("QDRANT_URL"),
                    api_key=os.getenv("QDRANT_API_KEY"),
                    collection=f"{self.config.schema}_{table_name}",  # Schema-specific collection name
                    embedder=OpenAIEmbedder(
                        id="openai/text-embedding-3-small",  # OpenAI model via OpenRouter
                        base_url="https://openrouter.ai/api/v1",
                        api_key=os.getenv("OPENROUTER_API_KEY")
                    ),
                ),
            )
        return self._knowledge
    
    def create_schema_if_needed(self):
        """Create the target schema if it doesn't exist."""
        if self.config.schema == "ai":
            return  # ai schema always exists
        
        engine = create_engine(self.config.db_url)
        try:
            with engine.connect() as conn:
                conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {self.config.schema}"))
                conn.commit()
                logger.info(f"✓ Schema '{self.config.schema}' ready")
        except Exception as e:
            logger.error(f"Failed to create schema: {e}")
    
    def load_to_knowledge_base(self, knowledge_dir: Path = None) -> bool:
        """Load all files from knowledge directory into schema-specific Qdrant."""
        
        # Ensure schema exists
        self.create_schema_if_needed()
        
        knowledge_dir = knowledge_dir or Path(self.config.output_dir)
        
        if not knowledge_dir.exists():
            logger.error(f"Knowledge directory not found: {knowledge_dir}")
            return False
        
        logger.info(f"Loading knowledge from: {knowledge_dir}")
        logger.info(f"Target table: {self.config.schema}.{self.config.get_knowledge_table_name()}")
        
        try:
            knowledge = self._get_knowledge()
            knowledge.add_content(path=str(knowledge_dir))
            logger.info("✓ Knowledge loaded successfully!")
            return True
        except Exception as e:
            logger.error(f"✗ Failed to load knowledge: {e}")
            return False
    
    def clear_existing_knowledge(self) -> bool:
        """Clear existing knowledge base entries for this schema."""
        try:
            table_name = self.config.get_knowledge_table_name()
            qualified_table = f"{self.config.schema}.{table_name}"
            
            engine = create_engine(self.config.db_url)
            with engine.connect() as conn:
                result = conn.execute(text(f"DELETE FROM {qualified_table}"))
                conn.commit()
                logger.info(f"Cleared {result.rowcount} entries from {qualified_table}")
            return True
        except Exception as e:
            logger.error(f"Failed to clear knowledge base: {e}")
            return False
    
    def get_knowledge_count(self) -> int:
        """Get count of documents in knowledge base."""
        try:
            table_name = self.config.get_knowledge_table_name()
            qualified_table = f"{self.config.schema}.{table_name}"
            
            engine = create_engine(self.config.db_url)
            with engine.connect() as conn:
                result = conn.execute(text(f"SELECT COUNT(*) FROM {qualified_table}"))
                return result.scalar() or 0
        except Exception as e:
            logger.warning(f"Could not get knowledge count: {e}")
            return 0
