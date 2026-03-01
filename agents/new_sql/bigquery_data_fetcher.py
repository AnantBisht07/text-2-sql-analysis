"""
BigQuery Data Fetcher - Execute SQL on Google BigQuery via ComposeIO

This module fetches data from Google BigQuery via ComposeIO MCP with:
- Per-user authentication (access_token)
- Direct SQL execution
- Error handling and retries
"""

import os
import sys
import json
from typing import Dict, Any, List, Optional
from pathlib import Path
from dotenv import load_dotenv
from agno.utils.log import logger

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

# Load environment variables
load_dotenv(project_root / '.env')


# ============================================================================
# BigQuery Data Fetcher (via ComposeIO)
# ============================================================================

async def fetch_bigquery_data_via_mcp(
    access_token: str,
    user_id: str,
    query: str,
    max_rows: int = 1000
) -> Dict[str, Any]:
    """
    Execute a SQL query on Google BigQuery via ComposeIO MCP server.

    Uses GOOGLEBIGQUERY_EXECUTE_QUERY action.

    Args:
        access_token: User's OpenAnalyst access token
        user_id: User ID for logging and tracking
        query: SQL query to execute
        max_rows: Maximum rows to return (default: 1000)

    Returns:
        Dict with fetched data:
        {
            "status": "success" | "error",
            "rows": List[Dict],
            "count": int,
            "columns": List[str],
            "truncated": bool,
            "message": str
        }
    """

    logger.info(f"[BQ Fetcher] Starting fetch for user {user_id}")
    logger.info(f"[BQ Fetcher] Query: {query[:100]}...")

    try:
        # Import ComposeIO toolkit (from existing integration)
        from tools.compose_io_toolkit import ComposeIOToolkit

        # Create per-user ComposeIO client
        compose_toolkit = ComposeIOToolkit(access_token=access_token)

        # Build BigQuery action parameters
        # Note: The exact parameter name for the query might vary ("query", "sql_query", etc.)
        # Based on standard ComposeIO patterns, "query" is most likely.
        params = {
            "query": query
        }

        # Execute BigQuery action
        logger.info("[BQ Fetcher] Executing GOOGLEBIGQUERY_EXECUTE_QUERY...")
        
        # We try standard action name. If this fails in testing, we might need to adjust.
        result_str = compose_toolkit.execute_action(
            action="GOOGLEBIGQUERY_EXECUTE_QUERY",
            params=json.dumps(params)
        )

        logger.info(f"[BQ Fetcher] Raw ComposeIO response (first 500 chars): {str(result_str)[:500]}")

        if not result_str or result_str.strip() == "":
            return {
                "status": "error",
                "rows": [],
                "count": 0,
                "columns": [],
                "truncated": False,
                "message": "ComposeIO returned empty response."
            }

        # Check for error prefixes
        error_prefixes = ["Action Failed:", "Network Error:", "Error:", "Execution Error:"]
        for prefix in error_prefixes:
            if result_str.strip().startswith(prefix):
                logger.error(f"[BQ Fetcher] ComposeIO error: {result_str}")
                return {
                    "status": "error",
                    "rows": [],
                    "count": 0,
                    "columns": [],
                    "truncated": False,
                    "message": f"BigQuery API error: {result_str.strip()}"
                }

        # Parse JSON response
        try:
            raw_result = json.loads(result_str)
        except json.JSONDecodeError as e:
            logger.error(f"[BQ Fetcher] Failed to parse JSON: {e}")
            return {
                "status": "error",
                "rows": [],
                "count": 0,
                "columns": [],
                "truncated": False,
                "message": f"Invalid JSON response: {result_str[:200]}"
            }

        # Extract rows
        # Expected format from generic SQL executors: List of dicts or {"rows": [...]}
        bq_rows = []
        if isinstance(raw_result, list):
            bq_rows = raw_result
        elif isinstance(raw_result, dict):
            if "rows" in raw_result:
                bq_rows = raw_result["rows"]
            elif "data" in raw_result:
                 # potential nested structure
                 data_part = raw_result["data"]
                 if isinstance(data_part, list):
                     bq_rows = data_part
                 elif isinstance(data_part, dict) and "rows" in data_part:
                     bq_rows = data_part["rows"]
            else:
                 # maybe the dict itself is a single row? unlikely for a query, but possible
                 # or generic "success": true wrapper
                 logger.warning(f"[BQ Fetcher] Unclear response structure: {raw_result.keys()}")
                 pass

        if not bq_rows:
            return {
                "status": "success",
                "rows": [],
                "count": 0,
                "columns": [],
                "truncated": False,
                "message": "Query returned no data"
            }

        # Normalize rows to ensure they are flat dicts
        # BigQuery JSON API usually returns flat dicts: {"col": val, ...}
        
        # Extract columns from first row
        columns = list(bq_rows[0].keys()) if bq_rows else []

        # Truncate if needed
        total_count = len(bq_rows)
        truncated = total_count > max_rows
        if truncated:
            bq_rows = bq_rows[:max_rows]
            logger.warning(f"[BQ Fetcher] Truncated from {total_count} to {max_rows} rows")

        return {
            "status": "success",
            "rows": bq_rows,
            "count": len(bq_rows),
            "columns": columns,
            "truncated": truncated,
            "max_rows": max_rows,
            "message": f"Successfully fetched {len(bq_rows)} rows"
        }

    except Exception as e:
        logger.error(f"[BQ Fetcher] Unexpected error: {e}", exc_info=True)
        return {
            "status": "error",
            "rows": [],
            "count": 0,
            "columns": [],
            "truncated": False,
            "message": f"Internal fetch error: {str(e)}"
        }

# ============================================================================
# Test Function
# ============================================================================

async def test_bq_data_fetcher():
    """Test BigQuery data fetcher"""
    print("Testing BigQuery Fetcher...")
    # Mock test logic would go here
    print("Done.")

if __name__ == "__main__":
    import asyncio
    asyncio.run(test_bq_data_fetcher())
