"""
Dataset Router - Smart routing to appropriate tables/schemas

Analyzes user queries and routes to the best matching dataset in Doltgres.
Simple pattern matching approach - no LLM needed for basic routing.
"""

import os
import sys
import re
from typing import Dict, List, Optional, Any
from pathlib import Path
from agno.utils.log import logger
import psycopg

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))


# ============================================================================
# Database Connection
# ============================================================================

def get_db_connection():
    """Get connection to Doltgres"""
    return psycopg.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", 5433)),
        user=os.getenv("DB_USER", "postgres"),
        password=os.getenv("DB_PASSWORD", "password"),
        dbname=os.getenv("DB_NAME", "postgres")
    )


# ============================================================================
# Table Discovery
# ============================================================================

def get_available_tables() -> Dict[str, List[str]]:
    """
    Get all available tables grouped by schema.

    Returns:
        Dict[schema_name -> [table_names]]
    """
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT schemaname, tablename
        FROM pg_tables
        WHERE schemaname NOT IN ('pg_catalog', 'information_schema')
        AND tablename NOT LIKE 'dolt_%'
        AND tablename NOT LIKE 'agno_%'
        ORDER BY schemaname, tablename
    """)

    tables_by_schema = {}
    for schema, table in cursor.fetchall():
        if schema not in tables_by_schema:
            tables_by_schema[schema] = []
        tables_by_schema[schema].append(table)

    cursor.close()
    conn.close()

    return tables_by_schema


def get_table_columns(schema: str, table: str) -> List[Dict[str, str]]:
    """Get columns for a specific table"""
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT column_name, data_type
        FROM information_schema.columns
        WHERE table_schema = %s AND table_name = %s
        ORDER BY ordinal_position
    """, (schema, table))

    columns = [{"name": row[0], "type": row[1]} for row in cursor.fetchall()]

    cursor.close()
    conn.close()

    return columns


# ============================================================================
# Entity Extraction
# ============================================================================

def extract_entities(query: str) -> Dict[str, Any]:
    """
    Extract key entities from user query using pattern matching.

    Returns:
        {
            "keywords": [...],
            "entities": {...},
            "query_lower": "..."
        }
    """
    query_lower = query.lower()

    # Common business entities
    entities = {
        "customers": ["customer", "client", "user", "buyer", "shopper"],
        "orders": ["order", "purchase", "transaction", "sale"],
        "products": ["product", "item", "goods", "merchandise", "sku"],
        "employees": ["employee", "staff", "worker", "personnel"],
        "campaigns": ["campaign", "ad", "advertisement", "marketing"],
        "revenue": ["revenue", "sales", "income", "earnings", "profit"],
        "analytics": ["metric", "performance", "analytics", "insight", "kpi"],
    }

    found_entities = {}
    for entity_type, keywords in entities.items():
        for keyword in keywords:
            if keyword in query_lower:
                found_entities[entity_type] = True
                break

    # Extract all significant words (>3 chars)
    words = re.findall(r'\b\w{4,}\b', query_lower)

    return {
        "keywords": words,
        "entities": found_entities,
        "query_lower": query_lower
    }


# ============================================================================
# Smart Routing Logic
# ============================================================================

def score_table_match(
    table: str,
    schema: str,
    columns: List[Dict],
    entities: Dict[str, Any],
    query_lower: str
) -> float:
    """
    Score how well a table matches the user query.

    Returns score 0.0 - 1.0
    """
    score = 0.0

    # Table name matching
    table_lower = table.lower()

    # Direct table name mention in query
    if table_lower in query_lower:
        score += 0.5

    # Entity matching
    for entity in entities["entities"].keys():
        if entity in table_lower:
            score += 0.3

    # Column name matching
    col_names = [c["name"].lower() for c in columns]
    col_names_str = " ".join(col_names)

    for keyword in entities["keywords"]:
        if keyword in col_names_str:
            score += 0.1

    # Schema preference
    if schema == "public":
        score += 0.05  # Slight preference for public schema
    elif schema in ["northwind", "marketing", "meta_ads"]:
        score += 0.1  # Preference for business schemas

    # Penalize test tables
    if "test_" in table_lower:
        score -= 0.2

    return min(score, 1.0)


def route_to_dataset(query: str) -> Dict[str, Any]:
    """
    Route user query to best matching dataset.

    Args:
        query: User's natural language query

    Returns:
        {
            "schema": str,
            "table": str,
            "confidence": float,
            "columns": [...],
            "alternatives": [...]
        }
    """
    logger.info(f"[Dataset Router] Routing query: {query[:60]}...")

    # Extract entities
    entities = extract_entities(query)
    logger.info(f"[Dataset Router] Entities: {list(entities['entities'].keys())}")

    # Get all available tables
    tables_by_schema = get_available_tables()

    # Score each table
    scored_tables = []
    for schema, tables in tables_by_schema.items():
        for table in tables:
            columns = get_table_columns(schema, table)
            score = score_table_match(table, schema, columns, entities, entities["query_lower"])

            if score > 0:
                scored_tables.append({
                    "schema": schema,
                    "table": table,
                    "score": score,
                    "columns": columns
                })

    # Sort by score
    scored_tables.sort(key=lambda x: x["score"], reverse=True)

    if not scored_tables:
        logger.warning("[Dataset Router] No matching tables found")
        return {
            "schema": "public",
            "table": None,
            "confidence": 0.0,
            "columns": [],
            "alternatives": []
        }

    # Best match
    best = scored_tables[0]
    alternatives = scored_tables[1:4] if len(scored_tables) > 1 else []

    logger.info(f"[Dataset Router] Best match: {best['schema']}.{best['table']} (score: {best['score']:.2f})")
    if alternatives:
        alt_names = [f"{a['schema']}.{a['table']}" for a in alternatives]
        logger.info(f"[Dataset Router] Alternatives: {', '.join(alt_names)}")

    return {
        "schema": best["schema"],
        "table": best["table"],
        "confidence": best["score"],
        "columns": best["columns"],
        "alternatives": alternatives,
        "full_table_name": f"{best['schema']}.{best['table']}"
    }


# ============================================================================
# Testing
# ============================================================================

async def test_router():
    """Test dataset router with sample queries"""

    test_queries = [
        "Show me all customers from USA",
        "What are my top selling products?",
        "Show me recent orders",
        "List all employees in the sales department",
        "What's the performance of my ad campaigns?",
        "Show me customer demographics",
        "What products are out of stock?",
    ]

    print("=" * 80)
    print("TESTING DATASET ROUTER")
    print("=" * 80)

    for query in test_queries:
        print(f"\n📝 Query: {query}")

        result = route_to_dataset(query)

        if result["table"]:
            print(f"   ✅ Routed to: {result['schema']}.{result['table']}")
            print(f"   Confidence: {result['confidence']:.2f}")
            print(f"   Columns: {', '.join([c['name'] for c in result['columns'][:5]])}")

            if result['alternatives']:
                alt_names = [f"{a['schema']}.{a['table']}" for a in result['alternatives'][:2]]
                print(f"   Alternatives: {', '.join(alt_names)}")
        else:
            print("   ❌ No match found")

    print("\n" + "=" * 80)


if __name__ == "__main__":
    import asyncio
    asyncio.run(test_router())
