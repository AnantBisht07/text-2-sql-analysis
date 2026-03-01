"""
Configuration for auto knowledge generation.
"""

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class AutoKnowledgeConfig:
    """Configuration for automatic knowledge generation."""
    
    # Database connection
    db_url: str = ""
    
    # Schema settings (NEW)
    schema: str = "ai"  # Target schema to introspect
    knowledge_table_name: str = ""  # KB table name (auto-generated if empty)
    
    # LLM settings
    llm_model: str = "deepseek/deepseek-chat"
    llm_base_url: str = "https://openrouter.ai/api/v1"
    
    # Embedding settings
    embedding_model: str = "text-embedding-3-small"
    
    # Introspection settings
    max_sample_rows: int = 5
    include_system_tables: bool = False
    table_filter: Optional[list[str]] = None  # Only process these tables if set
    
    # Generation settings
    max_queries_per_table: int = 3
    total_queries: int = 15
    
    # Output settings
    output_dir: str = "agents/sql/knowledge"
    semantic_model_path: str = "ecommerce/semantic_model.py"
    
    # Behavior settings
    regenerate_if_exists: bool = False
    validate_queries: bool = True
    
    # Tables to exclude (system tables, etc.)
    exclude_tables: list[str] = field(default_factory=lambda: [
        "agno_sessions",
        "agno_memories", 
        "agno_metrics",
        "agno_eval_runs",
        "agno_schema_versions",
        "agno_knowledge",
        "agno_docs",
        "agno_traces",
        "agno_spans",
        "sql_agent_knowledge",
        "deep_knowledge",
        "research_snapshots",
    ])
    
    def get_knowledge_table_name(self) -> str:
        """Get the knowledge base table name for this schema."""
        if self.knowledge_table_name:
            return self.knowledge_table_name
        # Default: schema_knowledge (e.g., northwind_knowledge)
        if self.schema == "ai":
            return "sql_agent_knowledge"
        return f"{self.schema}_knowledge"


def get_default_config(db_url: str = "", schema: str = "ai") -> AutoKnowledgeConfig:
    """Get default configuration with optional overrides."""
    if not db_url:
        # Use the same format as db/url.py
        db_url = "postgresql+psycopg://ai:ai@pgvector:5432/ai"
    return AutoKnowledgeConfig(db_url=db_url, schema=schema)

