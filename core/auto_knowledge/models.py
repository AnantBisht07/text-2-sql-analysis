"""
Pydantic models for auto knowledge generation.
These models define the structure of extracted schema and generated content.
"""

from dataclasses import dataclass, field
from typing import Any, Optional
from pydantic import BaseModel


class ColumnInfo(BaseModel):
    """Information about a database column."""
    name: str
    type: str
    nullable: bool = True
    is_primary_key: bool = False
    is_foreign_key: bool = False
    references_table: Optional[str] = None
    references_column: Optional[str] = None
    description: str = ""  # LLM-generated


class TableSchema(BaseModel):
    """Raw schema information extracted from database."""
    name: str
    columns: list[ColumnInfo]
    primary_key: list[str] = []
    row_count: int = 0
    sample_data: list[dict[str, Any]] = []


class ForeignKeyInfo(BaseModel):
    """Foreign key relationship information."""
    from_table: str
    from_column: str
    to_table: str
    to_column: str


class EnrichedTable(BaseModel):
    """Table with LLM-generated descriptions."""
    name: str
    description: str  # LLM-generated
    columns: list[ColumnInfo]
    use_cases: list[str] = []  # LLM-generated
    primary_key: list[str] = []
    row_count: int = 0


class GeneratedQuery(BaseModel):
    """A generated and validated SQL query."""
    description: str
    query: str
    tables_used: list[str] = []
    validated: bool = False


class Relationship(BaseModel):
    """Table relationship for semantic model."""
    from_table: str
    to_table: str
    join_key: str
    relationship: str  # "one-to-one", "one-to-many", "many-to-one", "many-to-many"
    description: str


class SemanticModel(BaseModel):
    """The semantic model structure matching existing format."""
    database: str = ""
    description: str = ""
    tables: list[dict[str, Any]] = []  # Matches existing format
    relationships: list[dict[str, Any]] = []  # Matches existing format


class KnowledgeDocument(BaseModel):
    """A document to be stored in the knowledge base."""
    name: str
    content: str  # JSON string
    doc_type: str  # "table_schema" or "sample_queries"
