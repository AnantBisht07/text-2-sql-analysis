"""
Angle Discoverer

Uses LLM to discover applicable business angles from database schema.
"""

import json
import logging
import os
from typing import List, Optional

from openai import OpenAI
from sqlalchemy import create_engine, text

from core.auto_knowledge.config import AutoKnowledgeConfig, get_default_config
from core.angle_discovery.models import BusinessAngle

logger = logging.getLogger(__name__)


# Predefined angle categories that LLM can map to
STANDARD_ANGLES = [
    ("sales", "Sales Analysis", "Revenue, orders, products, pricing, discounts"),
    ("finance", "Finance Analysis", "Costs, margins, profitability, budgets"),
    ("customers", "Customer Analysis", "Segments, behavior, retention, demographics"),
    ("operations", "Operations Analysis", "Shipping, inventory, fulfillment, logistics"),
    ("employees", "Employee Analysis", "Performance, workload, territories, hierarchy"),
    ("suppliers", "Supplier Analysis", "Vendors, procurement, supply chain"),
    ("marketing", "Marketing Analysis", "Campaigns, conversions, channels"),
    ("products", "Product Analysis", "Categories, performance, lifecycle"),
]


class AngleDiscoverer:
    """
    Discovers applicable business angles from database schema.
    
    Uses LLM to analyze tables/columns and determine which
    business perspectives are relevant for the data.
    """
    
    def __init__(self, config: Optional[AutoKnowledgeConfig] = None):
        self.config = config or get_default_config()
        self.engine = create_engine(self.config.db_url)
        self.client = OpenAI(
            api_key=os.getenv("OPENROUTER_API_KEY"),
            base_url=self.config.llm_base_url
        )
    
    def _call_llm(self, prompt: str, max_tokens: int = 2000) -> str:
        """Make a call to the LLM."""
        try:
            response = self.client.chat.completions.create(
                model=self.config.llm_model,
                messages=[
                    {"role": "system", "content": "You are a database analyst. Always respond with valid JSON only."},
                    {"role": "user", "content": prompt}
                ],
                max_tokens=max_tokens,
                temperature=0.3
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            logger.error(f"LLM call failed: {e}")
            raise
    
    def get_schema_summary(self) -> dict:
        """Get a summary of tables and columns in the schema."""
        schema = self.config.schema
        tables = {}
        
        with self.engine.connect() as conn:
            # Get all tables
            result = conn.execute(text(f"""
                SELECT table_name 
                FROM information_schema.tables 
                WHERE table_schema = '{schema}'
                AND table_type = 'BASE TABLE'
            """))
            table_names = [row[0] for row in result]
            
            # Get columns for each table
            for table in table_names:
                col_result = conn.execute(text(f"""
                    SELECT column_name, data_type
                    FROM information_schema.columns
                    WHERE table_schema = '{schema}'
                    AND table_name = '{table}'
                """))
                tables[table] = [{"name": row[0], "type": row[1]} for row in col_result]
        
        return tables
    
    def discover_angles(self, max_angles: int = 6) -> List[BusinessAngle]:
        """
        Discover applicable business angles for the schema.
        """
        schema_summary = self.get_schema_summary()
        
        # Build prompt
        tables_str = "\n".join([
            f"- {table}: {', '.join([c['name'] for c in cols])}"
            for table, cols in schema_summary.items()
        ])
        
        angles_str = "\n".join([
            f"- {name} ({id}): {desc}"
            for id, name, desc in STANDARD_ANGLES
        ])
        
        prompt = f"""Analyze this database schema and identify which business angles are applicable.

DATABASE TABLES:
{tables_str}

AVAILABLE ANGLES:
{angles_str}

Based on the tables available, select up to {max_angles} angles that can be analyzed.
ONLY select an angle if the required data exists in the tables.

Return a JSON array:
[
  {{
    "id": "sales",
    "name": "Sales Analysis",
    "description": "Revenue, orders, and product performance analysis",
    "relevant_tables": ["orders", "order_details", "products"]
  }}
]

Return ONLY the JSON array, no other text.
"""
        
        # Call LLM
        response = self._call_llm(prompt)
        
        try:
            # Extract JSON from response
            content = response
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0]
            elif "```" in content:
                content = content.split("```")[1].split("```")[0]
            
            angles_data = json.loads(content.strip())
            
            # Convert to BusinessAngle objects
            angles = []
            for data in angles_data[:max_angles]:
                angle = BusinessAngle(
                    id=data["id"],
                    name=data["name"],
                    description=data.get("description", ""),
                    relevant_tables=data.get("relevant_tables", [])
                )
                angles.append(angle)
                logger.info(f"Discovered angle: {angle.name} (tables: {angle.relevant_tables})")
            
            return angles
            
        except Exception as e:
            logger.error(f"Failed to parse angles: {e}")
            return []


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    
    config = get_default_config(schema="northwind")
    discoverer = AngleDiscoverer(config)
    
    print("Discovering angles...")
    angles = discoverer.discover_angles()
    
    print(f"\nDiscovered {len(angles)} angles:")
    for angle in angles:
        print(f"  - {angle.name}: {angle.description}")
