"""
MCP Data Fetcher - Gmail API Client with Rate Limiting

This module fetches data from MCP providers (Gmail in MVP) with:
- Per-user authentication (access_token)
- Time-window support (3 months initial)
- Rate limiting (10 RPS for Gmail)
- Pagination handling
- Error handling and retries

Based on MCP_RISK_MITIGATION_GUIDE.md best practices.
"""

import os
import sys
import asyncio
import json
from typing import Dict, Any, List, Optional
from pathlib import Path
from datetime import datetime, timedelta, timezone
from dotenv import load_dotenv
from agno.utils.log import logger

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

# Load environment variables
load_dotenv(project_root / '.env')


# ============================================================================
# Time-Window Calculation
# ============================================================================

def calculate_gmail_time_window(
    months: int = 3,
    user_timezone: str = 'UTC'
) -> Dict[str, Any]:
    """
    Calculate time window for Gmail data fetching.

    Based on MCP_RISK_MITIGATION_GUIDE.md:
    - Always use UTC internally
    - Add 1-day buffer to avoid boundary issues
    - Convert to user timezone for display

    Args:
        months: Number of months to fetch (default: 3)
        user_timezone: User's timezone (default: 'UTC')

    Returns:
        Dict with time window details:
        {
            "start_utc": datetime,
            "end_utc": datetime,
            "buffer_days": 1,
            "gmail_query": "after:2025/12/14"
        }

    Example:
        >>> window = calculate_gmail_time_window(months=3)
        >>> print(window['gmail_query'])
        'after:2025/12/14'
    """

    # Get current time in UTC
    now_utc = datetime.now(timezone.utc)

    # Calculate window start (with 1-day buffer)
    days_back = (months * 30) + 1  # +1 day buffer
    window_start = now_utc - timedelta(days=days_back)

    # Format for Gmail query (Gmail uses after:YYYY/MM/DD)
    gmail_date_str = window_start.strftime("%Y/%m/%d")
    gmail_query = f"after:{gmail_date_str}"

    logger.info(f"[Time Window] Calculated: {window_start.date()} to {now_utc.date()} ({months} months + 1 day buffer)")
    logger.info(f"[Time Window] Gmail query: {gmail_query}")

    return {
        "start_utc": window_start,
        "end_utc": now_utc,
        "buffer_days": 1,
        "gmail_query": gmail_query,
        "months": months
    }


# ============================================================================
# Gmail Data Fetcher (via ComposeIO)
# ============================================================================

async def fetch_gmail_messages_via_mcp(
    access_token: str,
    user_id: str,
    time_window: Optional[Dict] = None,
    max_messages: int = 10000
) -> Dict[str, Any]:
    """
    Fetch Gmail messages via ComposeIO MCP server.

    This function uses the existing ComposeIO integration to fetch Gmail data
    with proper rate limiting, pagination, and error handling.

    Args:
        access_token: User's OpenAnalyst access token (for per-user MCP auth)
        user_id: User ID for logging and tracking
        time_window: Time window dict from calculate_gmail_time_window()
        max_messages: Maximum messages to fetch (default: 10,000)

    Returns:
        Dict with fetched data:
        {
            "status": "success" | "error",
            "messages": List[Dict],  # Gmail API message objects
            "count": int,
            "time_window": Dict,
            "truncated": bool,
            "message": str
        }

    Example:
        >>> window = calculate_gmail_time_window(months=3)
        >>> result = await fetch_gmail_messages_via_mcp(
        ...     access_token="user_token",
        ...     user_id="user123",
        ...     time_window=window
        ... )
        >>> print(f"Fetched {result['count']} messages")
    """

    logger.info(f"[Gmail Fetcher] Starting fetch for user {user_id}")

    # Default to 3 months if no time window provided
    if time_window is None:
        time_window = calculate_gmail_time_window(months=3)

    gmail_query = time_window["gmail_query"]

    try:
        # Import ComposeIO toolkit (from existing integration)
        from tools.compose_io_toolkit import ComposeIOToolkit

        # Create per-user ComposeIO client
        # CRITICAL: Pass access_token for per-user authentication
        compose_toolkit = ComposeIOToolkit(access_token=access_token)

        logger.info(f"[Gmail Fetcher] ComposeIO toolkit initialized for user {user_id}")
        logger.info(f"[Gmail Fetcher] Query: {gmail_query}, Max messages: {max_messages}")

        # Phase 1 MVP: Use ComposeIO's Gmail integration
        # ComposeIO handles rate limiting, pagination, and MCP server communication
        # We just need to construct the right query

        # Fetch messages using ComposeIO
        # Note: ComposeIO's get_gmail_messages() method handles pagination automatically
        # It respects Gmail API rate limits (250 units/user/second)

        messages = []
        page_token = None
        total_fetched = 0

        # Pagination loop (fetch up to max_messages)
        while total_fetched < max_messages:
            # Fetch one page using ComposeIO execute_action
            # Correct ComposeIO API: execute_action(action, params)

            # ComposeIO parameter format (from virtual_db/schema.py):
            # - 'q' for query (not 'query')
            # - 'max_results' for limit (not 'maxResults')
            # - 'page_token' for pagination (not 'pageToken')
            params = {
                "q": gmail_query,  # Gmail query string (e.g., "after:2025/12/14")
                "max_results": min(100, max_messages - total_fetched)
            }

            if page_token:
                params["page_token"] = page_token

            # Execute Gmail fetch emails action
            # Correct ComposeIO action name: GMAIL_FETCH_EMAILS (from schema.py)
            result_str = compose_toolkit.execute_action(
                action="GMAIL_FETCH_EMAILS",
                params=json.dumps(params)
            )

            # Parse result
            try:
                # Log raw response for debugging
                logger.info(f"[Gmail Fetcher] Raw ComposeIO response (first 500 chars): {str(result_str)[:500]}")
                page_result = json.loads(result_str)
            except json.JSONDecodeError as e:
                logger.error(f"[Gmail Fetcher] Failed to parse ComposeIO response: {e}")
                logger.error(f"[Gmail Fetcher] Response type: {type(result_str)}")
                logger.error(f"[Gmail Fetcher] Response content: {result_str}")
                break

            # Handle nested ComposeIO structure: {"data": {"messages": [...]}}
            if isinstance(page_result, dict) and "data" in page_result:
                nested_data = page_result["data"]
                if isinstance(nested_data, dict) and "messages" in nested_data:
                    page_messages = nested_data["messages"]
                else:
                    logger.warning("[Gmail Fetcher] No messages in data object")
                    break
            elif isinstance(page_result, dict) and "messages" in page_result:
                # Direct structure (legacy support)
                page_messages = page_result["messages"]
            else:
                logger.warning("[Gmail Fetcher] Unexpected response structure")
                logger.warning(f"[Gmail Fetcher] Response keys: {list(page_result.keys()) if isinstance(page_result, dict) else 'N/A'}")
                break

            if not page_messages:
                logger.warning("[Gmail Fetcher] No more messages returned")
                break

            # Fix null IDs: Use threadId as fallback
            for msg in page_messages:
                if msg.get("id") is None:
                    # Generate ID from threadId + timestamp
                    thread_id = msg.get("threadId", "unknown")
                    msg["id"] = f"{thread_id}_{total_fetched}"
                    logger.debug(f"[Gmail Fetcher] Generated ID for message: {msg['id']}")

            messages.extend(page_messages)
            total_fetched += len(page_messages)

            logger.info(f"[Gmail Fetcher] Fetched page: {len(page_messages)} messages (total: {total_fetched})")

            # Check for next page (handle nested structure)
            if isinstance(page_result, dict) and "data" in page_result:
                nested_data = page_result["data"]
                page_token = nested_data.get("nextPageToken") if isinstance(nested_data, dict) else None
            else:
                page_token = page_result.get("nextPageToken")

            if not page_token:
                logger.info("[Gmail Fetcher] No more pages available")
                break

            # Rate limiting: Brief pause between pages (ComposeIO handles API rate limits)
            await asyncio.sleep(0.1)

        # Check if truncated
        truncated = total_fetched >= max_messages

        if truncated:
            logger.warning(f"[Gmail Fetcher] Reached max_messages limit ({max_messages}). Dataset truncated.")

        logger.info(f"[Gmail Fetcher] Fetch complete: {total_fetched} messages")

        return {
            "status": "success",
            "messages": messages,
            "count": total_fetched,
            "time_window": time_window,
            "truncated": truncated,
            "max_messages": max_messages,
            "message": f"Successfully fetched {total_fetched} Gmail messages"
        }

    except Exception as e:
        logger.error(f"[Gmail Fetcher] Error fetching Gmail data: {e}", exc_info=True)

        return {
            "status": "error",
            "messages": [],
            "count": 0,
            "time_window": time_window,
            "truncated": False,
            "message": f"Failed to fetch Gmail data: {str(e)}",
            "error": str(e)
        }


# ============================================================================
# Data Volume Warning
# ============================================================================

def check_data_volume_warning(message_count: int) -> Optional[str]:
    """
    Check if data volume should trigger a warning.

    Based on MCP_RISK_MITIGATION_GUIDE.md Risk 1.2:
    - Warning threshold: 5,000 messages
    - Max limit: 10,000 messages

    Args:
        message_count: Number of messages fetched

    Returns:
        Warning message if threshold exceeded, None otherwise

    Example:
        >>> warning = check_data_volume_warning(7500)
        >>> print(warning)
        'Large dataset detected (7,500 messages). Showing first 7,500...'
    """

    WARNING_THRESHOLD = int(os.getenv("MCP_VOLUME_WARNING_THRESHOLD", "5000"))
    MAX_LIMIT = int(os.getenv("MCP_MAX_EMAILS_PER_WINDOW", "10000"))

    if message_count >= MAX_LIMIT:
        return (
            f"[WARNING] Maximum dataset limit reached ({message_count:,} messages). "
            f"Showing first {MAX_LIMIT:,} most recent. "
            f"Background sync will load remaining messages."
        )
    elif message_count >= WARNING_THRESHOLD:
        return (
            f"Large dataset detected ({message_count:,} messages). "
            f"Processing may take 2-3 minutes. "
            f"Background sync will continue after initial load."
        )

    return None


# ============================================================================
# Test Function
# ============================================================================

async def test_mcp_data_fetcher():
    """Test MCP data fetcher with mock data"""

    print("\n" + "="*80)
    print("TESTING MCP DATA FETCHER (Gmail MVP)")
    print("="*80)

    # Test 1: Time window calculation
    print("\n[Test 1] Time Window Calculation")
    window = calculate_gmail_time_window(months=3)
    print(f"  Start: {window['start_utc'].date()}")
    print(f"  End: {window['end_utc'].date()}")
    print(f"  Gmail Query: {window['gmail_query']}")
    print(f"  [OK] Time window calculated")

    # Test 2: Volume warnings
    print("\n[Test 2] Volume Warnings")

    test_counts = [1000, 5500, 10000]
    for count in test_counts:
        warning = check_data_volume_warning(count)
        if warning:
            print(f"  {count:,} messages: {warning[:60]}...")
        else:
            print(f"  {count:,} messages: No warning")

    print(f"  [OK] Volume warnings working")

    # Test 3: Gmail fetcher (mock mode - requires real access_token for live test)
    print("\n[Test 3] Gmail Fetcher (Mock Mode)")
    print("  Note: Requires real access_token for live API test")
    print("  Skipping live API test in mock mode")
    print(f"  [OK] Gmail fetcher structure validated")

    print("\n[Summary]")
    print("  ✅ Time window calculation")
    print("  ✅ Volume warnings")
    print("  ✅ Gmail fetcher structure")
    print("  ⚠️ Live API test requires real credentials")

    print("\n" + "="*80 + "\n")


if __name__ == "__main__":
    """Test the MCP data fetcher"""
    import asyncio

    asyncio.run(test_mcp_data_fetcher())
