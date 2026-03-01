"""
Query Generator - Uses LLM to generate sample SQL queries for the knowledge base.

This version:
1. Reads actual column names from the database (no hallucination)
2. Gets sample data to understand the data patterns
3. Uses schema prefix for all table references
4. Includes few-shot examples from existing knowledge
5. Validates queries before saving
"""

import json
import os
from pathlib import Path
from typing import Optional

from openai import OpenAI
from sqlalchemy import create_engine, text
from agno.utils.log import logger

from .models import EnrichedTable, GeneratedQuery, ForeignKeyInfo
from .config import AutoKnowledgeConfig


# Few-shot examples of good queries (from e-commerce)
FEW_SHOT_EXAMPLES = '''
EXAMPLE 1 - Simple aggregation with JOIN:
-- <query description>
-- What is the total revenue by product category?
-- Joins: order_items -> products -> product_category_translation
-- </query description>
-- <query>
SELECT
    COALESCE(pct.product_category_name_english, 'Unknown') AS category_english,
    COUNT(DISTINCT oi.order_id) AS total_orders,
    SUM(oi.price) AS total_revenue
FROM {schema}.order_items oi
JOIN {schema}.products p ON oi.product_id = p.product_id
LEFT JOIN {schema}.product_category_translation pct ON p.product_category_name = pct.product_category_name
GROUP BY pct.product_category_name_english
ORDER BY total_revenue DESC
LIMIT 20
-- </query>

EXAMPLE 2 - Complex CTE with analysis:
-- <query description>
-- Monthly revenue trend for 2017
-- Joins: orders -> order_items
-- </query description>
-- <query>
SELECT
    DATE_TRUNC('month', o.order_purchase_timestamp) AS month,
    COUNT(DISTINCT o.order_id) AS total_orders,
    SUM(oi.price + oi.freight_value) AS total_revenue,
    ROUND(AVG(oi.price + oi.freight_value)::numeric, 2) AS avg_order_value
FROM {schema}.orders o
JOIN {schema}.order_items oi ON o.order_id = oi.order_id
WHERE EXTRACT(YEAR FROM o.order_purchase_timestamp) = 2017
GROUP BY DATE_TRUNC('month', o.order_purchase_timestamp)
ORDER BY month
-- </query>

EXAMPLE 3 - Aggregation with HAVING filter:
-- <query description>
-- Top sellers by review score with at least 10 orders
-- Joins: sellers -> order_items -> orders -> order_reviews
-- </query description>
-- <query>
SELECT
    s.seller_id,
    COUNT(DISTINCT o.order_id) AS total_orders,
    ROUND(AVG(r.review_score)::numeric, 2) AS avg_review_score
FROM {schema}.sellers s
JOIN {schema}.order_items oi ON s.seller_id = oi.seller_id
JOIN {schema}.orders o ON oi.order_id = o.order_id
JOIN {schema}.order_reviews r ON o.order_id = r.order_id
GROUP BY s.seller_id
HAVING COUNT(DISTINCT o.order_id) >= 10
ORDER BY avg_review_score DESC
LIMIT 20
-- </query>
'''


class QueryGenerator:
    """Generates and validates sample SQL queries using LLM with real data access."""
    
    def __init__(self, config: AutoKnowledgeConfig):
        self.config = config
        self.client = OpenAI(
            api_key=os.getenv("OPENROUTER_API_KEY"),
            base_url=config.llm_base_url
        )
        self.engine = create_engine(config.db_url)
        self.schema = config.schema
    
    def _call_llm(self, system_prompt: str, user_prompt: str, max_tokens: int = 4000) -> str:
        """Make a call to the LLM with detailed system and user prompts."""
        try:
            response = self.client.chat.completions.create(
                model=self.config.llm_model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                max_tokens=max_tokens,
                temperature=0.2  # Lower temperature for more consistent output
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            logger.error(f"LLM call failed: {e}")
            raise
    
    def _get_actual_columns(self, table_name: str) -> list[dict]:
        """Get actual column names and types from the database."""
        with self.engine.connect() as conn:
            result = conn.execute(text(f"""
                SELECT column_name, data_type, is_nullable
                FROM information_schema.columns
                WHERE table_schema = '{self.schema}'
                AND table_name = '{table_name}'
                ORDER BY ordinal_position
            """))
            return [{"name": row[0], "type": row[1], "nullable": row[2]} for row in result]
    
    def _get_sample_data(self, table_name: str, limit: int = 3) -> list[dict]:
        """Get sample data from a table to understand data patterns."""
        try:
            with self.engine.connect() as conn:
                result = conn.execute(text(f"""
                    SELECT * FROM {self.schema}.{table_name} LIMIT {limit}
                """))
                columns = result.keys()
                return [dict(zip(columns, row)) for row in result]
        except Exception as e:
            logger.warning(f"Could not get sample data from {table_name}: {e}")
            return []
    
    def _parse_json_response(self, response: str) -> dict:
        """Parse JSON from LLM response, handling markdown code blocks."""
        if "```json" in response:
            response = response.split("```json")[1].split("```")[0]
        elif "```" in response:
            response = response.split("```")[1].split("```")[0]
        return json.loads(response.strip())
    
    def validate_query(self, query: str) -> tuple[bool, str]:
        """Validate a SQL query by running EXPLAIN. Returns (success, error_message)."""
        if not self.config.validate_queries:
            return True, ""
        
        try:
            with self.engine.connect() as conn:
                conn.execute(text(f"EXPLAIN {query}"))
                return True, ""
        except Exception as e:
            return False, str(e)
    
    def generate_queries(
        self, 
        tables: list[EnrichedTable],
        relationships: list[ForeignKeyInfo]
    ) -> list[GeneratedQuery]:
        """Generate sample SQL queries based on actual table schemas."""
        logger.info("Generating sample SQL queries with real data access...")
        
        # Build EXACT schema information from database
        schema_info = []
        for table in tables:
            actual_cols = self._get_actual_columns(table.name)
            sample_data = self._get_sample_data(table.name, limit=2)
            
            table_info = {
                "table": f"{self.schema}.{table.name}",
                "description": table.description,
                "columns": actual_cols,
                "sample_data": sample_data[:2] if sample_data else [],
                "row_count": table.row_count
            }
            schema_info.append(table_info)
        
        # Build relationships with schema prefix
        rel_info = []
        for r in relationships:
            rel_info.append({
                "from": f"{self.schema}.{r.from_table}.{r.from_column}",
                "to": f"{self.schema}.{r.to_table}.{r.to_column}",
                "description": f"{r.from_table} references {r.to_table}"
            })
        
        # Create detailed system prompt
        system_prompt = f"""You are a PostgreSQL expert generating SQL queries for a knowledge base.

CRITICAL RULES:
1. ALWAYS use schema prefix: {self.schema}.table_name
2. ONLY use column names that exist in the provided schema
3. DO NOT make up or guess column names
4. All queries must be valid PostgreSQL syntax
5. Use JOINs based on the provided foreign key relationships
6. Include LIMIT for queries that could return many rows

You will receive:
- Exact table schemas with column names and types
- Sample data to understand the data patterns
- Foreign key relationships for JOINs

Generate queries that:
- Answer real business questions
- Use proper aggregations (COUNT, SUM, AVG)
- Include JOINs where appropriate
- Have clear descriptions

Response format must be valid JSON:
{{
    "queries": [
        {{"description": "...", "query": "SELECT ...", "tables_used": ["table1", "table2"]}}
    ]
}}"""

        # Create detailed user prompt with real data
        user_prompt = f"""Generate {self.config.total_queries} useful SQL queries for this database.

SCHEMA: {self.schema}

TABLES WITH EXACT COLUMNS:
{json.dumps(schema_info, indent=2, default=str)}

FOREIGN KEY RELATIONSHIPS:
{json.dumps(rel_info, indent=2)}

IMPORTANT: 
- Every table reference MUST be: {self.schema}.table_name
- Every column name MUST match exactly as shown above
- Look at the sample_data to understand the actual values

{FEW_SHOT_EXAMPLES.format(schema=self.schema)}

Now generate {self.config.total_queries} queries for the {self.schema} schema.
Make them varied: aggregations, JOINs, GROUP BY, filtering, ranking.

Respond with ONLY the JSON object, no other text."""

        try:
            response = self._call_llm(system_prompt, user_prompt)
            result = self._parse_json_response(response)
            
            generated_queries = []
            failed_queries = []
            
            for q in result.get("queries", []):
                query_text = q.get("query", "")
                
                # Ensure schema prefix is present
                if self.schema != "ai" and f"{self.schema}." not in query_text:
                    # Try to fix by adding schema prefix to table names
                    for table in tables:
                        query_text = query_text.replace(
                            f"FROM {table.name}", 
                            f"FROM {self.schema}.{table.name}"
                        )
                        query_text = query_text.replace(
                            f"JOIN {table.name}", 
                            f"JOIN {self.schema}.{table.name}"
                        )
                
                query = GeneratedQuery(
                    description=q.get("description", ""),
                    query=query_text,
                    tables_used=q.get("tables_used", []),
                    validated=False
                )
                
                # Validate
                success, error = self.validate_query(query.query)
                if success:
                    query.validated = True
                    generated_queries.append(query)
                    logger.info(f"✓ Validated: {query.description[:50]}...")
                else:
                    failed_queries.append((query, error))
                    logger.warning(f"✗ Invalid: {query.description[:40]}... - {error[:50]}")
            
            logger.info(f"Generated {len(generated_queries)} valid queries, {len(failed_queries)} failed")
            return generated_queries
            
        except Exception as e:
            logger.error(f"Failed to generate queries: {e}")
            return []
    
    def format_queries_for_knowledge_base(self, queries: list[GeneratedQuery]) -> str:
        """Format queries in the knowledge base SQL file format."""
        lines = [
            "-- ============================================================================",
            f"-- Auto-Generated SQL Queries for {self.schema} schema",
            "-- Generated by Auto Knowledge Generator",
            "-- ============================================================================",
            ""
        ]
        
        for query in queries:
            if query.validated:
                lines.append(f"-- <query description>")
                lines.append(f"-- {query.description}")
                lines.append(f"-- Tables: {', '.join(query.tables_used)}")
                lines.append(f"-- </query description>")
                lines.append(f"-- <query>")
                lines.append(query.query)
                lines.append(f"-- </query>")
                lines.append("")
        
        return "\n".join(lines)
