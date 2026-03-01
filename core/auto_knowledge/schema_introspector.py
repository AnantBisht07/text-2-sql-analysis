"""
Schema Introspector - Extracts database schema information using SQLAlchemy.
"""

from typing import Any
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import Engine

from agno.utils.log import logger

from .models import ColumnInfo, TableSchema, ForeignKeyInfo
from .config import AutoKnowledgeConfig


class SchemaIntrospector:
    """Introspects database schema to extract table and column information."""
    
    def __init__(self, config: AutoKnowledgeConfig):
        self.config = config
        self.engine: Engine = create_engine(config.db_url)
        self.inspector = inspect(self.engine)
    
    def get_all_tables(self) -> list[str]:
        """Get list of all table names in the target schema, excluding system tables."""
        # Get tables from specific schema
        all_tables = self.inspector.get_table_names(schema=self.config.schema)
        
        # Filter out system tables
        tables = [
            t for t in all_tables 
            if t not in self.config.exclude_tables
        ]
        
        # Apply table filter if specified
        if self.config.table_filter:
            tables = [t for t in tables if t in self.config.table_filter]
        
        logger.info(f"Found {len(tables)} tables in schema '{self.config.schema}': {tables}")
        return tables
    
    def get_columns(self, table_name: str) -> list[ColumnInfo]:
        """Get column information for a table."""
        columns = []
        
        # Get primary key columns (with schema)
        pk_constraint = self.inspector.get_pk_constraint(table_name, schema=self.config.schema)
        pk_columns = pk_constraint.get("constrained_columns", []) if pk_constraint else []
        
        # Get foreign keys (with schema)
        fks = self.inspector.get_foreign_keys(table_name, schema=self.config.schema)
        fk_columns = {}
        for fk in fks:
            for col in fk.get("constrained_columns", []):
                fk_columns[col] = {
                    "references_table": fk.get("referred_table"),
                    "references_column": fk.get("referred_columns", [None])[0]
                }
        
        # Get all columns (with schema)
        for col in self.inspector.get_columns(table_name, schema=self.config.schema):
            col_name = col["name"]
            is_pk = col_name in pk_columns
            is_fk = col_name in fk_columns
            
            column_info = ColumnInfo(
                name=col_name,
                type=str(col["type"]),
                nullable=col.get("nullable", True),
                is_primary_key=is_pk,
                is_foreign_key=is_fk,
                references_table=fk_columns.get(col_name, {}).get("references_table"),
                references_column=fk_columns.get(col_name, {}).get("references_column"),
                description=""  # Will be filled by LLM
            )
            columns.append(column_info)
        
        return columns
    
    def get_sample_data(self, table_name: str, limit: int = 5) -> list[dict[str, Any]]:
        """Get sample rows from a table for context."""
        try:
            with self.engine.connect() as conn:
                # Use schema-qualified table name
                qualified_table = f"{self.config.schema}.{table_name}"
                result = conn.execute(
                    text(f"SELECT * FROM {qualified_table} LIMIT {limit}")
                )
                columns = result.keys()
                rows = []
                for row in result.fetchall():
                    row_dict = {}
                    for i, col in enumerate(columns):
                        value = row[i]
                        # Convert non-JSON-serializable types to string
                        if hasattr(value, 'isoformat'):
                            value = value.isoformat()
                        elif isinstance(value, bytes):
                            value = value.decode('utf-8', errors='ignore')
                        row_dict[col] = value
                    rows.append(row_dict)
                return rows
        except Exception as e:
            logger.warning(f"Could not get sample data for {table_name}: {e}")
            return []
    
    def get_row_count(self, table_name: str) -> int:
        """Get approximate row count for a table."""
        try:
            with self.engine.connect() as conn:
                qualified_table = f"{self.config.schema}.{table_name}"
                result = conn.execute(
                    text(f"SELECT COUNT(*) FROM {qualified_table}")
                )
                return result.scalar() or 0
        except Exception as e:
            logger.warning(f"Could not get row count for {table_name}: {e}")
            return 0
    
    def get_foreign_keys(self) -> list[ForeignKeyInfo]:
        """Get all foreign key relationships in the database."""
        relationships = []
        
        for table_name in self.get_all_tables():
            fks = self.inspector.get_foreign_keys(table_name, schema=self.config.schema)
            for fk in fks:
                for i, from_col in enumerate(fk.get("constrained_columns", [])):
                    to_cols = fk.get("referred_columns", [])
                    to_col = to_cols[i] if i < len(to_cols) else to_cols[0] if to_cols else ""
                    
                    relationships.append(ForeignKeyInfo(
                        from_table=table_name,
                        from_column=from_col,
                        to_table=fk.get("referred_table", ""),
                        to_column=to_col
                    ))
        
        return relationships
    
    def introspect_table(self, table_name: str) -> TableSchema:
        """Fully introspect a single table."""
        logger.info(f"Introspecting table: {table_name}")
        
        columns = self.get_columns(table_name)
        sample_data = self.get_sample_data(table_name, self.config.max_sample_rows)
        row_count = self.get_row_count(table_name)
        
        pk_constraint = self.inspector.get_pk_constraint(table_name, schema=self.config.schema)
        primary_key = pk_constraint.get("constrained_columns", []) if pk_constraint else []
        
        return TableSchema(
            name=table_name,
            columns=columns,
            primary_key=primary_key,
            row_count=row_count,
            sample_data=sample_data
        )
    
    def introspect_all(self) -> list[TableSchema]:
        """Introspect all tables in the database."""
        tables = []
        for table_name in self.get_all_tables():
            try:
                table_schema = self.introspect_table(table_name)
                tables.append(table_schema)
            except Exception as e:
                logger.error(f"Error introspecting table {table_name}: {e}")
        
        logger.info(f"Introspected {len(tables)} tables successfully")
        return tables
