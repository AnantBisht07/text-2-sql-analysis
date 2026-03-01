"""
SQL Query Knowledge Base Manager

Handles operations on the SQL query knowledge base:
- Saving successful evaluated queries
- Searching for similar queries
- Tracking query success rates
- Learning from past queries for RAG enhancement

Phase 3 Step 5: Knowledge Base Integration
"""

import os
import sys
import json
import psycopg2
from typing import Dict, Any, Optional, List
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv
from agno.utils.log import logger

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

# Load environment variables
load_dotenv(project_root / '.env')


# ============================================================================
# Database Setup
# ============================================================================

def get_db_connection():
    """
    Get database connection from environment variables.

    Returns:
        psycopg2 connection object
    """
    return psycopg2.connect(
        host=os.getenv('DB_HOST', 'localhost'),
        port=int(os.getenv('DB_PORT', 5433)),
        database=os.getenv('DB_DATABASE', 'postgres'),
        user=os.getenv('DB_USER', 'postgres'),
        password=os.getenv('DB_PASS', 'password')
    )


async def ensure_kb_table_exists():
    """
    Create query_knowledge table if it doesn't exist.

    Schema:
        - id: Primary key
        - user_query: Natural language query from user
        - generated_sql: Generated SQL query
        - result_summary: Summary of query results
        - confidence_score: Evaluation score (1-10)
        - success: Whether query passed evaluation
        - attempt_count: Number of attempts needed
        - user_id: User who ran the query
        - session_id: Session ID
        - created_at: Timestamp
        - metadata: Additional JSON metadata

    Returns:
        True if table exists or was created successfully
    """
    logger.info("[KB Manager] Ensuring query_knowledge table exists...")

    conn = None
    cursor = None

    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        # Create table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS ai.query_knowledge (
                id SERIAL PRIMARY KEY,
                user_query TEXT NOT NULL,
                generated_sql TEXT NOT NULL,
                result_summary TEXT,
                confidence_score NUMERIC CHECK (confidence_score >= 1 AND confidence_score <= 10),
                success BOOLEAN DEFAULT true,
                attempt_count INTEGER DEFAULT 1,
                user_id VARCHAR(100),
                session_id VARCHAR(100),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                metadata JSONB
            )
        """)

        # Create indexes
        # Note: Using simple text index instead of GIN/to_tsvector for Doltgres compatibility
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_kb_user_query
            ON ai.query_knowledge(user_query)
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_kb_confidence
            ON ai.query_knowledge(confidence_score DESC)
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_kb_created_at
            ON ai.query_knowledge(created_at DESC)
        """)

        conn.commit()
        cursor.close()
        conn.close()

        logger.info("[KB Manager] query_knowledge table ready")
        return True

    except Exception as e:
        logger.error(f"[KB Manager] Failed to create table: {e}", exc_info=True)

        if conn:
            conn.rollback()
        if cursor:
            cursor.close()
        if conn:
            conn.close()

        return False


# ============================================================================
# Save Query to KB
# ============================================================================

async def save_query_to_kb(
    user_query: str,
    generated_sql: str,
    result_summary: str,
    confidence_score: float,
    success: bool,
    attempt_count: int = 1,
    user_id: Optional[str] = None,
    session_id: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None
) -> bool:
    """
    Save a query to the knowledge base.

    Args:
        user_query: Original natural language query
        generated_sql: Generated SQL query
        result_summary: Summary of results
        confidence_score: Evaluation score (1-10)
        success: Whether query passed evaluation
        attempt_count: Number of attempts needed
        user_id: User ID
        session_id: Session ID
        metadata: Additional metadata (JSON)

    Returns:
        True if saved successfully

    Example:
        >>> await save_query_to_kb(
        ...     user_query="Show me all customers",
        ...     generated_sql="SELECT * FROM customers",
        ...     result_summary="10 rows returned",
        ...     confidence_score=8.5,
        ...     success=True
        ... )
        True
    """
    logger.info(f"[KB Manager] Saving query to KB (score: {confidence_score}/10, success: {success})")

    conn = None
    cursor = None

    try:
        # Ensure table exists
        await ensure_kb_table_exists()

        conn = get_db_connection()
        cursor = conn.cursor()

        # Insert query
        cursor.execute("""
            INSERT INTO ai.query_knowledge (
                user_query,
                generated_sql,
                result_summary,
                confidence_score,
                success,
                attempt_count,
                user_id,
                session_id,
                metadata,
                created_at
            ) VALUES (
                %s, %s, %s, %s, %s, %s, %s, %s, %s, NOW()
            )
        """, (
            user_query,
            generated_sql,
            result_summary,
            confidence_score,
            success,
            attempt_count,
            user_id,
            session_id,
            json.dumps(metadata) if metadata else None
        ))

        conn.commit()
        cursor.close()
        conn.close()

        logger.info("[KB Manager] Query saved successfully")
        return True

    except Exception as e:
        logger.error(f"[KB Manager] Failed to save query: {e}", exc_info=True)

        if conn:
            conn.rollback()
        if cursor:
            cursor.close()
        if conn:
            conn.close()

        return False


# ============================================================================
# Search KB
# ============================================================================

async def search_knowledge_base(
    query: str,
    limit: int = 5,
    filters: Optional[Dict[str, Any]] = None
) -> List[Dict[str, Any]]:
    """
    Search knowledge base for similar queries.

    Uses PostgreSQL full-text search to find relevant queries.

    Args:
        query: Search query (natural language)
        limit: Maximum number of results
        filters: Optional filters (e.g., {"success": True})

    Returns:
        List of similar queries:
        [
            {
                "query": str,
                "sql": str,
                "score": float,
                "metadata": dict
            }
        ]

    Example:
        >>> results = await search_knowledge_base("customers", limit=3)
        >>> for result in results:
        ...     print(result['sql'])
    """
    logger.info(f"[KB Manager] Searching KB for: '{query}'")

    conn = None
    cursor = None

    try:
        await ensure_kb_table_exists()

        conn = get_db_connection()
        cursor = conn.cursor()

        # Build filters
        where_clauses = []
        params = [query, limit]

        if filters:
            if "success" in filters:
                where_clauses.append("success = %s")
                params.insert(-1, filters["success"])

        where_sql = ""
        if where_clauses:
            where_sql = " AND " + " AND ".join(where_clauses)

        # Search using simple LIKE with LOWER() for Doltgres compatibility
        # Note: Using LIKE with LOWER() instead of full-text search (to_tsvector) for Doltgres
        search_pattern = f"%{query.lower()}%"
        search_params = [search_pattern] + params[1:]

        cursor.execute(f"""
            SELECT
                id,
                user_query,
                generated_sql,
                result_summary,
                confidence_score,
                success,
                attempt_count,
                created_at,
                metadata::TEXT as metadata_text
            FROM ai.query_knowledge
            WHERE LOWER(user_query) LIKE %s
            {where_sql}
            ORDER BY confidence_score DESC, created_at DESC
            LIMIT %s
        """, search_params)

        rows = cursor.fetchall()

        results = []
        for row in rows:
            # Parse metadata from TEXT back to dict (Doltgres JSONB compatibility)
            metadata_text = row[8]
            try:
                metadata = json.loads(metadata_text) if metadata_text else {}
            except (json.JSONDecodeError, TypeError):
                metadata = {}

            results.append({
                "id": row[0],
                "query": row[1],
                "sql": row[2],
                "result_summary": row[3],
                "score": float(row[4]) if row[4] else 0.0,
                "success": row[5],
                "attempt_count": row[6],
                "created_at": row[7].isoformat() if row[7] else None,
                "metadata": metadata
            })

        cursor.close()
        conn.close()

        logger.info(f"[KB Manager] Found {len(results)} similar queries")
        return results

    except Exception as e:
        logger.error(f"[KB Manager] KB search failed: {e}", exc_info=True)

        if cursor:
            cursor.close()
        if conn:
            conn.close()

        return []


# ============================================================================
# KB Statistics
# ============================================================================

async def get_kb_stats() -> Dict[str, Any]:
    """
    Get knowledge base statistics.

    Returns:
        Dict with stats:
        {
            "total_queries": int,
            "successful_queries": int,
            "avg_confidence_score": float,
            "avg_attempts": float,
            "recent_queries": List[Dict]
        }

    Example:
        >>> stats = await get_kb_stats()
        >>> print(f"Total queries: {stats['total_queries']}")
    """
    logger.info("[KB Manager] Getting KB statistics...")

    conn = None
    cursor = None

    try:
        await ensure_kb_table_exists()

        conn = get_db_connection()
        cursor = conn.cursor()

        # Get aggregate stats
        # Note: Using CASE WHEN instead of FILTER for Doltgres compatibility
        cursor.execute("""
            SELECT
                COUNT(*) as total,
                SUM(CASE WHEN success = true THEN 1 ELSE 0 END) as successful,
                AVG(confidence_score) as avg_score,
                AVG(attempt_count) as avg_attempts
            FROM ai.query_knowledge
        """)

        row = cursor.fetchone()

        stats = {
            "total_queries": row[0] if row else 0,
            "successful_queries": row[1] if row else 0,
            "avg_confidence_score": float(row[2]) if row and row[2] else 0.0,
            "avg_attempts": float(row[3]) if row and row[3] else 0.0
        }

        # Get recent queries
        cursor.execute("""
            SELECT
                user_query,
                generated_sql,
                confidence_score,
                success,
                created_at
            FROM ai.query_knowledge
            ORDER BY created_at DESC
            LIMIT 10
        """)

        rows = cursor.fetchall()

        stats["recent_queries"] = []
        for row in rows:
            stats["recent_queries"].append({
                "query": row[0],
                "sql": row[1][:100] + "..." if len(row[1]) > 100 else row[1],
                "score": float(row[2]) if row[2] else 0.0,
                "success": row[3],
                "created_at": row[4].isoformat() if row[4] else None
            })

        cursor.close()
        conn.close()

        logger.info(f"[KB Manager] Stats: {stats['total_queries']} total, {stats['successful_queries']} successful")
        return stats

    except Exception as e:
        logger.error(f"[KB Manager] Failed to get stats: {e}", exc_info=True)

        if cursor:
            cursor.close()
        if conn:
            conn.close()

        return {
            "total_queries": 0,
            "successful_queries": 0,
            "avg_confidence_score": 0.0,
            "avg_attempts": 0.0,
            "recent_queries": []
        }


# ============================================================================
# Test Function
# ============================================================================

async def test_kb_manager():
    """Test KB manager functionality"""
    print("\n" + "="*80)
    print("TESTING SQL QUERY KB MANAGER")
    print("="*80)

    # Test 1: Ensure table exists
    print("\n[Test 1] Creating KB table...")
    result = await ensure_kb_table_exists()
    print(f"  {'[OK]' if result else '[FAIL]'} Table creation/verification")

    # Test 2: Save a query
    print("\n[Test 2] Saving test query...")
    saved = await save_query_to_kb(
        user_query="Show me all customers from USA",
        generated_sql="SELECT * FROM customers WHERE country = 'USA'",
        result_summary="10 rows returned",
        confidence_score=8.5,
        success=True,
        attempt_count=1,
        metadata={"test": True}
    )
    print(f"  {'[OK]' if saved else '[FAIL]'} Query saved")

    # Test 3: Search KB
    print("\n[Test 3] Searching KB...")
    results = await search_knowledge_base("customers", limit=5)
    print(f"  [OK] Found {len(results)} results")
    if results:
        print(f"  Top result: {results[0]['query'][:50]}...")
        print(f"  SQL: {results[0]['sql'][:50]}...")

    # Test 4: Get stats
    print("\n[Test 4] Getting KB stats...")
    stats = await get_kb_stats()
    print(f"  [OK] Total queries: {stats['total_queries']}")
    print(f"  [OK] Successful: {stats['successful_queries']}")
    print(f"  [OK] Avg score: {stats['avg_confidence_score']:.2f}/10")

    print("\n" + "="*80 + "\n")


if __name__ == "__main__":
    """Test KB manager"""
    import asyncio

    asyncio.run(test_kb_manager())
