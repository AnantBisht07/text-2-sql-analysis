"""
LLM Enricher - Uses LLM to generate descriptions for tables and columns.
"""

import json
import os
from typing import Optional

from openai import OpenAI
from agno.utils.log import logger

from .models import TableSchema, EnrichedTable, ColumnInfo
from .config import AutoKnowledgeConfig


class LLMEnricher:
    """Uses LLM to generate human-readable descriptions for schema elements."""
    
    def __init__(self, config: AutoKnowledgeConfig):
        self.config = config
        self.client = OpenAI(
            api_key=os.getenv("OPENROUTER_API_KEY"),
            base_url=config.llm_base_url
        )
    
    def _call_llm(self, prompt: str, max_tokens: int = 2000) -> str:
        """Make a call to the LLM."""
        try:
            response = self.client.chat.completions.create(
                model=self.config.llm_model,
                messages=[
                    {"role": "system", "content": "You are a database documentation expert. Always respond with valid JSON only, no markdown or explanations."},
                    {"role": "user", "content": prompt}
                ],
                max_tokens=max_tokens,
                temperature=0.3
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            logger.error(f"LLM call failed: {e}")
            raise
    
    def _parse_json_response(self, response: str) -> dict:
        """Parse JSON from LLM response, handling markdown code blocks."""
        # Remove markdown code blocks if present
        if response.startswith("```"):
            lines = response.split("\n")
            # Remove first and last line (```json and ```)
            response = "\n".join(lines[1:-1])
        
        return json.loads(response)
    
    def enrich_table(self, table: TableSchema) -> EnrichedTable:
        """Generate descriptions for a table using LLM."""
        logger.info(f"Enriching table: {table.name}")
        
        # Prepare column info for prompt
        columns_info = [
            {"name": c.name, "type": c.type, "is_pk": c.is_primary_key, "is_fk": c.is_foreign_key}
            for c in table.columns
        ]
        
        # Prepare sample data (limit to 3 rows for prompt size)
        sample_preview = table.sample_data[:3] if table.sample_data else []
        
        prompt = f"""Analyze this database table and generate documentation.

Table Name: {table.name}
Row Count: {table.row_count:,}

Columns:
{json.dumps(columns_info, indent=2)}

Sample Data (first 3 rows):
{json.dumps(sample_preview, indent=2, default=str)}

Generate a JSON response with:
1. "table_description": A clear 2-3 sentence business description of what this table stores
2. "column_descriptions": An object mapping column names to their business meaning descriptions
3. "use_cases": An array of 3-5 common query use cases for this table

Response format:
{{
    "table_description": "...",
    "column_descriptions": {{"column1": "...", "column2": "..."}},
    "use_cases": ["Use case 1", "Use case 2", ...]
}}"""
        
        try:
            response = self._call_llm(prompt)
            result = self._parse_json_response(response)
            
            # Update column descriptions
            enriched_columns = []
            for col in table.columns:
                col_desc = result.get("column_descriptions", {}).get(col.name, "")
                enriched_columns.append(ColumnInfo(
                    name=col.name,
                    type=col.type,
                    nullable=col.nullable,
                    is_primary_key=col.is_primary_key,
                    is_foreign_key=col.is_foreign_key,
                    references_table=col.references_table,
                    references_column=col.references_column,
                    description=col_desc
                ))
            
            return EnrichedTable(
                name=table.name,
                description=result.get("table_description", f"Table {table.name}"),
                columns=enriched_columns,
                use_cases=result.get("use_cases", []),
                primary_key=table.primary_key,
                row_count=table.row_count
            )
            
        except Exception as e:
            logger.error(f"Failed to enrich table {table.name}: {e}")
            # Return basic enrichment without LLM
            return EnrichedTable(
                name=table.name,
                description=f"Table containing {table.row_count:,} rows",
                columns=[
                    ColumnInfo(
                        name=c.name,
                        type=c.type,
                        nullable=c.nullable,
                        is_primary_key=c.is_primary_key,
                        is_foreign_key=c.is_foreign_key,
                        references_table=c.references_table,
                        references_column=c.references_column,
                        description=""
                    )
                    for c in table.columns
                ],
                use_cases=[],
                primary_key=table.primary_key,
                row_count=table.row_count
            )
    
    def enrich_all(self, tables: list[TableSchema]) -> list[EnrichedTable]:
        """Enrich all tables with LLM-generated descriptions."""
        enriched = []
        for table in tables:
            try:
                enriched_table = self.enrich_table(table)
                enriched.append(enriched_table)
            except Exception as e:
                logger.error(f"Error enriching table {table.name}: {e}")
        
        logger.info(f"Enriched {len(enriched)} tables")
        return enriched
