"""
Populate Google Analytics 4 Integration Knowledge Base

This script adds initial knowledge entries for Google Analytics 4 integration.
Run this after creating the KB tables.

Usage:
    python -m integrations.populate_ga4_kb
"""

import sys
import os
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from integrations.registry import GOOGLE_ANALYTICS_4
from integrations.kb_manager import IntegrationKBManager
from agno.utils.log import logger


def populate_ga4_knowledge():
    """Populate initial Google Analytics 4 knowledge."""

    logger.info("=" * 60)
    logger.info("Populating Google Analytics 4 Knowledge Base")
    logger.info("=" * 60)

    try:
        # Initialize KB manager for GA4
        kb_manager = IntegrationKBManager(GOOGLE_ANALYTICS_4)

        # Initial knowledge entries
        knowledge_entries = [
            {
                "action": "GA4_GET_REALTIME_DATA",
                "use_case": "get current active users on website",
                "params": {"metrics": "activeUsers"},
                "result_summary": "Successfully retrieved real-time active user count",
                "categories": ["analytics", "realtime", "users"],
                "notes": "Use 'activeUsers' metric for current live users"
            },
            {
                "action": "GA4_GET_REALTIME_DATA",
                "use_case": "get real-time pageviews by country",
                "params": {"metrics": "screenPageViews", "dimensions": "country"},
                "result_summary": "Retrieved real-time pageviews broken down by country",
                "categories": ["analytics", "realtime", "geo"],
                "notes": "Combine metrics with dimensions for detailed breakdown"
            },
            {
                "action": "GA4_GENERATE_CUSTOM_REPORT",
                "use_case": "generate last 7 days traffic report",
                "params": {
                    "start_date": "7daysAgo",
                    "end_date": "today",
                    "metrics": "activeUsers,sessions,screenPageViews",
                    "dimensions": "date"
                },
                "result_summary": "Generated 7-day traffic report with users, sessions, and pageviews",
                "categories": ["analytics", "reporting", "traffic"],
                "notes": "Use relative dates like '7daysAgo', '30daysAgo' for dynamic reports"
            },
            {
                "action": "GA4_GENERATE_CUSTOM_REPORT",
                "use_case": "get traffic by device category last 30 days",
                "params": {
                    "start_date": "30daysAgo",
                    "end_date": "yesterday",
                    "metrics": "activeUsers,sessions",
                    "dimensions": "deviceCategory"
                },
                "result_summary": "Retrieved traffic breakdown by mobile, desktop, tablet",
                "categories": ["analytics", "reporting", "devices"],
                "notes": "deviceCategory shows: mobile, desktop, tablet"
            },
            {
                "action": "GA4_GENERATE_CUSTOM_REPORT",
                "use_case": "get top countries by traffic this month",
                "params": {
                    "start_date": "30daysAgo",
                    "end_date": "today",
                    "metrics": "activeUsers,sessions",
                    "dimensions": "country",
                    "limit": 10,
                    "order_by": "activeUsers desc"
                },
                "result_summary": "Retrieved top 10 countries by user traffic",
                "categories": ["analytics", "reporting", "geo"],
                "notes": "Use order_by with 'desc' for descending order"
            },
            {
                "action": "GA4_TRACK_EVENT",
                "use_case": "track button click event",
                "params": {
                    "event_name": "button_click",
                    "event_params": {"button_id": "signup", "page": "homepage"}
                },
                "result_summary": "Successfully tracked custom button click event",
                "categories": ["analytics", "tracking", "events"],
                "notes": "Use event_params to add context to custom events"
            },
            {
                "action": "GA4_SET_USER_PROPERTY",
                "use_case": "set user type property for segmentation",
                "params": {
                    "property_name": "user_type",
                    "property_value": "premium"
                },
                "result_summary": "Set user_type property to premium for user segmentation",
                "categories": ["analytics", "users", "segmentation"],
                "notes": "User properties help segment users in reports"
            },
            {
                "action": "GA4_GENERATE_CUSTOM_REPORT",
                "use_case": "get conversion rate for specific date range",
                "params": {
                    "start_date": "2024-01-01",
                    "end_date": "2024-01-31",
                    "metrics": "conversions,sessions",
                    "dimensions": "date"
                },
                "result_summary": "Retrieved conversions and sessions for January 2024",
                "categories": ["analytics", "conversions", "reporting"],
                "notes": "Can use specific dates in YYYY-MM-DD format"
            },
        ]

        # Save each entry
        saved = 0
        skipped = 0
        failed = 0

        for entry in knowledge_entries:
            logger.info(f"Saving: {entry['action']} - {entry['use_case'][:50]}...")

            success = kb_manager.save_action(
                action=entry["action"],
                use_case=entry["use_case"],
                params=entry["params"],
                result_summary=entry.get("result_summary", ""),
                categories=entry.get("categories", []),
                notes=entry.get("notes", ""),
                user_id="system-setup"
            )

            if success:
                saved += 1
                logger.info(f"  ✓ Saved")
            else:
                failed += 1
                logger.warning(f"  ✗ Failed")

        # Print summary
        logger.info("")
        logger.info("=" * 60)
        logger.info("Google Analytics 4 KB Population Complete!")
        logger.info("=" * 60)
        logger.info(f"Total entries: {len(knowledge_entries)}")
        logger.info(f"✓ Saved: {saved}")
        logger.info(f"✗ Failed: {failed}")
        logger.info("=" * 60)

        return saved, failed

    except Exception as e:
        logger.error(f"Failed to populate GA4 knowledge: {e}")
        import traceback
        traceback.print_exc()
        return 0, len(knowledge_entries)


if __name__ == "__main__":
    saved, failed = populate_ga4_knowledge()
    sys.exit(0 if failed == 0 else 1)
