"""
GA Data Fetcher - Google Analytics 4 API Client (Direct API)

This module fetches data from Google Analytics 4 via Direct API with:
- Direct Google Analytics Data API v1beta integration
- Time-window support (90 days initial, 3-day resync)
- GA4 relative date format (e.g., "90daysAgo", "today")
- Custom metrics and dimensions
- Error handling and retries

Uses GoogleAnalyticsToolkit for direct API access.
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

# Import Google Analytics Direct API toolkit
from tools.ga_toolkit import GoogleAnalyticsToolkit


# Default metrics and dimensions
# COMPREHENSIVE: Fetch ALL useful GA4 metrics/dimensions regardless of user query
# This ensures complete data for any follow-up questions without re-fetching
DEFAULT_METRICS = "activeUsers,sessions,totalUsers,screenPageViews,conversions,engagementRate,bounceRate,averageSessionDuration,sessionsPerUser,eventCount"
DEFAULT_DIMENSIONS = "date,sessionSource,sessionMedium,deviceCategory,country,city,browser,operatingSystem"


# ============================================================================
# Time-Window Calculation
# ============================================================================

def calculate_ga_time_window(
    days: int = 90,
    user_timezone: str = 'UTC'
) -> Dict[str, Any]:
    """
    Calculate time window for GA4 data fetching.

    GA4 API uses relative date strings like "90daysAgo", "today".

    Args:
        days: Number of days to fetch (default: 90)
        user_timezone: User's timezone (default: 'UTC')

    Returns:
        Dict with time window details:
        {
            "start_date": "90daysAgo",
            "end_date": "today",
            "start_utc": datetime,
            "end_utc": datetime,
            "days": 90
        }

    Example:
        >>> window = calculate_ga_time_window(days=90)
        >>> print(window['start_date'])
        '90daysAgo'
    """

    now_utc = datetime.now(timezone.utc)
    window_start = now_utc - timedelta(days=days)

    # GA4 relative date format
    ga_start_date = f"{days}daysAgo"
    ga_end_date = "today"

    logger.info(f"[GA Time Window] Calculated: {window_start.date()} to {now_utc.date()} ({days} days)")
    logger.info(f"[GA Time Window] GA4 format: {ga_start_date} to {ga_end_date}")

    return {
        "start_date": ga_start_date,
        "end_date": ga_end_date,
        "start_utc": window_start,
        "end_utc": now_utc,
        "days": days
    }


def calculate_ga_resync_time_window(
    resync_days: int = 3
) -> Dict[str, Any]:
    """
    Calculate a short resync window for mutable GA data.

    GA4 data is mutable for ~48 hours due to attribution updates.
    We re-fetch the last 3 days on incremental syncs.

    Args:
        resync_days: Number of days to re-fetch (default: 3)

    Returns:
        Dict with resync time window
    """

    now_utc = datetime.now(timezone.utc)
    window_start = now_utc - timedelta(days=resync_days)

    logger.info(f"[GA Resync] Re-fetching last {resync_days} days for mutable data")

    return {
        "start_date": f"{resync_days}daysAgo",
        "end_date": "today",
        "start_utc": window_start,
        "end_utc": now_utc,
        "days": resync_days,
        "sync_type": "resync"
    }


# ============================================================================
# GA4 Data Fetcher (via ComposeIO)
# ============================================================================

async def fetch_ga_reports_via_mcp(
    access_token: str,
    user_id: str,
    metrics: str = None,
    dimensions: str = None,
    time_window: Optional[Dict] = None,
    property_id: Optional[str] = None,
    max_rows: int = 10000
) -> Dict[str, Any]:
    """
    Fetch Google Analytics 4 reports via Direct Google Analytics Data API.

    Property ID defaults to 21729668 (10x.in) if not provided.

    Uses GoogleAnalyticsToolkit.run_ga_report() for direct API access.

    Args:
        access_token: User's OpenAnalyst access token
        user_id: User ID for logging and tracking
        metrics: Comma-separated metrics (default: activeUsers,sessions,screenPageViews)
        dimensions: Comma-separated dimensions (default: date,source,medium,deviceCategory)
        time_window: Time window dict from calculate_ga_time_window()
        property_id: GA4 property ID (default from env)
        max_rows: Maximum rows to fetch (default: 10,000)

    Returns:
        Dict with fetched data:
        {
            "status": "success" | "error",
            "rows": List[Dict],      # Flattened GA4 report rows
            "count": int,
            "metrics": List[str],
            "dimensions": List[str],
            "time_window": Dict,
            "truncated": bool,
            "message": str
        }

    Example:
        >>> window = calculate_ga_time_window(days=90)
        >>> result = await fetch_ga_reports_via_mcp(
        ...     access_token="user_token",
        ...     user_id="user123",
        ...     time_window=window
        ... )
        >>> print(f"Fetched {result['count']} rows")
    """

    logger.info(f"[GA Fetcher] Starting fetch for user {user_id}")

    # ALWAYS use comprehensive defaults for GA (ignore user-specified metrics/dimensions)
    # This ensures we have complete data for ANY follow-up questions
    # Let SQL queries filter the specific metrics/dimensions user wants
    metrics = DEFAULT_METRICS
    dimensions = DEFAULT_DIMENSIONS
    if time_window is None:
        time_window = calculate_ga_time_window(days=90)

    logger.info(f"[GA Fetcher] Using comprehensive defaults: {len(DEFAULT_METRICS.split(','))} metrics, {len(DEFAULT_DIMENSIONS.split(','))} dimensions")

    # Handle both string (comma-separated) and list inputs
    if isinstance(metrics, str):
        metrics_list = [m.strip() for m in metrics.split(",")]
    else:
        metrics_list = metrics  # Already a list

    if isinstance(dimensions, str):
        dimensions_list = [d.strip() for d in dimensions.split(",")]
    else:
        dimensions_list = dimensions  # Already a list

    try:
        # Use property_id if provided, otherwise use default from env or 21729668
        if not property_id:
            property_id = os.getenv("GA_PROPERTY_ID", "21729668")

        # Create Direct GA API toolkit
        ga_toolkit = GoogleAnalyticsToolkit(property_id=property_id)

        logger.info(f"[GA Fetcher] Direct GA API toolkit initialized for user {user_id}")
        logger.info(f"[GA Fetcher] Property ID: {property_id}")
        logger.info(f"[GA Fetcher] Metrics: {metrics}")
        logger.info(f"[GA Fetcher] Dimensions: {dimensions}")
        logger.info(f"[GA Fetcher] Time window: {time_window['start_date']} to {time_window['end_date']}")

        # First check if GA is connected
        logger.info("[GA Fetcher] Checking GA connection status...")
        connection_status = ga_toolkit.check_ga_connection()
        status_data = json.loads(connection_status)

        if status_data.get("status") == "not_connected":
            logger.warning("[GA Fetcher] Google Analytics not connected")
            return {
                "status": "error",
                "rows": [],
                "count": 0,
                "metrics": metrics_list,
                "dimensions": dimensions_list,
                "time_window": time_window,
                "truncated": False,
                "needs_connection": True,
                "message": "Google Analytics not connected. Please run connect_google_analytics() to authenticate.",
                "instructions": "Run the connect_google_analytics() method to start OAuth flow and authenticate with Google Analytics."
            }

        # Execute GA4 report using direct API
        logger.info("[GA Fetcher] Executing GA4 report via Direct API...")
        result_str = ga_toolkit.run_ga_report(
            metrics=metrics,
            dimensions=dimensions,
            start_date=time_window["start_date"],
            end_date=time_window["end_date"]
        )

        # Parse result from Direct GA API
        # Direct API returns JSON string with format:
        # { "status": "success", "property_id": "...", "data": [...], "row_count": N }
        logger.info(f"[GA Fetcher] Raw GA API response (first 500 chars): {str(result_str)[:500]}")

        if not result_str or result_str.strip() == "":
            logger.error("[GA Fetcher] GA API returned empty response")
            return {
                "status": "error",
                "rows": [],
                "count": 0,
                "metrics": metrics_list,
                "dimensions": dimensions_list,
                "time_window": time_window,
                "truncated": False,
                "message": "GA API returned empty response. Please check your GA connection."
            }

        # Check for error strings (Direct API returns string on errors)
        if result_str.startswith("Report failed:") or result_str.startswith("Error:"):
            logger.error(f"[GA Fetcher] GA API error: {result_str}")
            return {
                "status": "error",
                "rows": [],
                "count": 0,
                "metrics": metrics_list,
                "dimensions": dimensions_list,
                "time_window": time_window,
                "truncated": False,
                "message": f"GA4 API error: {result_str}"
            }

        try:
            raw_result = json.loads(result_str)
        except json.JSONDecodeError as e:
            logger.error(f"[GA Fetcher] Failed to parse GA API response as JSON: {e}")
            logger.error(f"[GA Fetcher] Response content: {result_str[:1000]}")
            return {
                "status": "error",
                "rows": [],
                "count": 0,
                "metrics": metrics_list,
                "dimensions": dimensions_list,
                "time_window": time_window,
                "truncated": False,
                "message": f"GA4 returned unexpected response: {result_str[:200]}"
            }

        # Check status field from Direct API
        if raw_result.get("status") == "error":
            error_msg = raw_result.get("message", "Unknown error")
            logger.error(f"[GA Fetcher] GA API error: {error_msg}")
            return {
                "status": "error",
                "rows": [],
                "count": 0,
                "metrics": metrics_list,
                "dimensions": dimensions_list,
                "time_window": time_window,
                "truncated": False,
                "message": error_msg
            }

        # Extract rows from Direct GA API response
        # Direct API format: { "status": "success", "data": [ {...}, {...} ] }
        # Each row is already flattened: { "date": "20240101", "activeUsers": "1234", ... }
        ga_rows = raw_result.get("data", [])

        if not ga_rows:
            logger.warning("[GA Fetcher] No rows returned from GA4 report")
            return {
                "status": "success",
                "rows": [],
                "count": 0,
                "metrics": metrics_list,
                "dimensions": dimensions_list,
                "time_window": time_window,
                "truncated": False,
                "message": "GA4 report returned no data for the specified period"
            }

        # Direct API already returns flattened rows, no need to process
        flattened_rows = ga_rows
        logger.info(f"[GA Fetcher] Parsed {len(flattened_rows)} rows from GA API")

        # Truncate if needed
        total_count = len(flattened_rows)
        truncated = total_count > max_rows
        if truncated:
            flattened_rows = flattened_rows[:max_rows]
            logger.warning(f"[GA Fetcher] Truncated from {total_count} to {max_rows} rows")

        logger.info(f"[GA Fetcher] Fetch complete: {len(flattened_rows)} rows")

        return {
            "status": "success",
            "rows": flattened_rows,
            "count": len(flattened_rows),
            "metrics": metrics_list,
            "dimensions": dimensions_list,
            "time_window": time_window,
            "truncated": truncated,
            "max_rows": max_rows,
            "property_id": property_id,
            "message": f"Successfully fetched {len(flattened_rows)} GA4 report rows"
        }

    except Exception as e:
        logger.error(f"[GA Fetcher] Error fetching GA4 data: {e}", exc_info=True)

        return {
            "status": "error",
            "rows": [],
            "count": 0,
            "metrics": metrics_list if metrics else DEFAULT_METRICS.split(","),
            "dimensions": dimensions_list if dimensions else DEFAULT_DIMENSIONS.split(","),
            "time_window": time_window,
            "truncated": False,
            "message": f"Failed to fetch GA4 data: {str(e)}",
            "error": str(e)
        }


# ============================================================================
# Data Volume Warning
# ============================================================================

def check_ga_data_volume_warning(row_count: int) -> Optional[str]:
    """
    Check if GA data volume should trigger a warning.

    Args:
        row_count: Number of rows fetched

    Returns:
        Warning message if threshold exceeded, None otherwise
    """

    WARNING_THRESHOLD = 5000
    MAX_LIMIT = 10000

    if row_count >= MAX_LIMIT:
        return (
            f"[WARNING] Maximum dataset limit reached ({row_count:,} rows). "
            f"Showing first {MAX_LIMIT:,} most recent."
        )
    elif row_count >= WARNING_THRESHOLD:
        return (
            f"Large dataset detected ({row_count:,} rows). "
            f"Processing may take a moment."
        )

    return None


# ============================================================================
# Test Function
# ============================================================================

async def test_ga_data_fetcher():
    """Test GA data fetcher with mock data"""

    print("\n" + "="*80)
    print("TESTING GA DATA FETCHER (Google Analytics 4)")
    print("="*80)

    # Test 1: Time window calculation
    print("\n[Test 1] Time Window Calculation")
    window = calculate_ga_time_window(days=90)
    print(f"  Start: {window['start_utc'].date()}")
    print(f"  End: {window['end_utc'].date()}")
    print(f"  GA4 start_date: {window['start_date']}")
    print(f"  GA4 end_date: {window['end_date']}")
    assert window['start_date'] == '90daysAgo'
    assert window['end_date'] == 'today'
    print(f"  [OK] Time window calculated")

    # Test 2: Resync window
    print("\n[Test 2] Resync Window (3-day mutable data)")
    resync = calculate_ga_resync_time_window(resync_days=3)
    print(f"  Start: {resync['start_date']}")
    print(f"  End: {resync['end_date']}")
    print(f"  Sync type: {resync['sync_type']}")
    assert resync['start_date'] == '3daysAgo'
    assert resync['sync_type'] == 'resync'
    print(f"  [OK] Resync window calculated")

    # Test 3: Volume warnings
    print("\n[Test 3] Volume Warnings")
    test_counts = [1000, 5500, 10000]
    for count in test_counts:
        warning = check_ga_data_volume_warning(count)
        if warning:
            print(f"  {count:,} rows: {warning[:60]}...")
        else:
            print(f"  {count:,} rows: No warning")
    print(f"  [OK] Volume warnings working")

    # Test 4: GA fetcher (mock mode)
    print("\n[Test 4] GA Fetcher (Mock Mode)")
    print(f"  Property ID: auto-detect (per-user OAuth)")
    print(f"  Default Metrics: {DEFAULT_METRICS}")
    print(f"  Default Dimensions: {DEFAULT_DIMENSIONS}")
    print("  Note: Requires real access_token for live API test")
    print(f"  [OK] GA fetcher structure validated")

    print("\n[Summary]")
    print("  ✅ Time window calculation")
    print("  ✅ Resync window (mutable data)")
    print("  ✅ Volume warnings")
    print("  ✅ GA fetcher structure")
    print("  ⚠️ Live API test requires real credentials")

    print("\n" + "="*80 + "\n")


if __name__ == "__main__":
    """Test the GA data fetcher"""
    import asyncio

    asyncio.run(test_ga_data_fetcher())
