#!/usr/bin/env python3
"""
Populate Gmail Knowledge Base with Sample Data

This script adds sample knowledge base entries to demonstrate the KB system.
Run this after fixing the volume path and restarting containers.

Usage:
    python populate_kb_sample_data.py
"""

import os
import sys
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

# Add app directory to path
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from integrations.registry import get_integration
from integrations.kb_manager import IntegrationKBManager


def populate_gmail_kb():
    """Populate Gmail integration knowledge base with sample entries."""

    # Get Gmail integration config
    gmail_integration = get_integration("gmail")
    if not gmail_integration:
        print("❌ Error: Gmail integration not found in registry")
        return False

    # Create KB manager
    kb_manager = IntegrationKBManager(gmail_integration)

    print(f"📚 Populating knowledge base: {gmail_integration.get_kb_qualified_name()}")
    print("="*80)

    # Sample entries to populate
    sample_entries = [
        {
            "action": "GMAIL_GET_EMAIL_STATS",
            "use_case": "get total number of emails in inbox",
            "params": {"label_ids": ["INBOX"]},
            "result_summary": "Retrieved count of inbox emails",
            "categories": ["count", "stats", "summary"],
            "notes": "Quick way to check inbox size"
        },
        {
            "action": "GMAIL_GET_EMAIL_STATS",
            "use_case": "count unread emails",
            "params": {"label_ids": ["UNREAD"]},
            "result_summary": "Retrieved count of unread emails",
            "categories": ["count", "stats", "unread"],
            "notes": "Useful for checking pending emails"
        },
        {
            "action": "GMAIL_FETCH_EMAILS",
            "use_case": "get email summary without full bodies",
            "params": {"format": "metadata", "max_results": 10},
            "result_summary": "Retrieved metadata for 10 recent emails",
            "categories": ["summary", "metadata", "overview"],
            "notes": "Lightweight way to see inbox overview"
        },
        {
            "action": "GMAIL_FETCH_EMAILS",
            "use_case": "fetch latest emails for overview",
            "params": {"format": "metadata", "max_results": 5},
            "result_summary": "Retrieved 5 recent inbox emails with metadata",
            "categories": ["latest", "recent", "inbox"],
            "notes": "Default query for checking new emails"
        },
        {
            "action": "GMAIL_FETCH_EMAILS",
            "use_case": "get unread email summary",
            "params": {"format": "metadata", "label_ids": ["UNREAD"], "max_results": 10},
            "result_summary": "Retrieved unread emails with metadata",
            "categories": ["unread", "summary"],
            "notes": "Shows pending emails that need attention"
        },
        {
            "action": "GMAIL_FETCH_EMAILS",
            "use_case": "fetch emails from specific sender summary",
            "params": {"format": "metadata", "from": "noreply@example.com", "max_results": 5},
            "result_summary": "Retrieved emails from specific sender",
            "categories": ["search", "sender", "summary"],
            "notes": "Filter emails by sender address"
        },
        {
            "action": "GMAIL_GET_EMAIL_STATS",
            "use_case": "get sent email count",
            "params": {"label_ids": ["SENT"]},
            "result_summary": "Retrieved count of sent emails",
            "categories": ["sent", "count", "stats"],
            "notes": "Check how many emails you've sent"
        },
        {
            "action": "GMAIL_FETCH_EMAILS",
            "use_case": "show inbox summary with sender names",
            "params": {"format": "metadata", "max_results": 20},
            "result_summary": "Retrieved inbox emails with sender details",
            "categories": ["inbox", "list", "overview"],
            "notes": "Comprehensive inbox view"
        },
        {
            "action": "GMAIL_READ_EMAIL",
            "use_case": "read specific email full content after seeing summary",
            "params": {"message_id": "example_id", "format": "full"},
            "result_summary": "Retrieved full email content with body",
            "categories": ["read", "detail"],
            "notes": "Used after selecting email from list"
        },
        {
            "action": "GMAIL_GET_EMAIL_STATS",
            "use_case": "summary of total emails",
            "params": {},
            "result_summary": "Retrieved total email statistics",
            "categories": ["summary", "total", "stats"],
            "notes": "Overall account statistics"
        },
        {
            "action": "GMAIL_FETCH_EMAILS",
            "use_case": "fetch sent emails",
            "params": {"format": "metadata", "label_ids": ["SENT"], "max_results": 10},
            "result_summary": "Retrieved sent emails using SENT label",
            "categories": ["sent", "fetch"],
            "notes": "View recently sent emails"
        },
        {
            "action": "GMAIL_FETCH_EMAILS",
            "use_case": "fetch latest emails summary",
            "params": {"format": "metadata", "max_results": 5},
            "result_summary": "Retrieved 5 recent inbox emails with metadata including subject, sender, date, and labels",
            "categories": ["latest", "inbox", "metadata"],
            "notes": "Most common query pattern - quick inbox check"
        }
    ]

    # Insert entries
    success_count = 0
    for i, entry in enumerate(sample_entries, 1):
        print(f"\n[{i}/{len(sample_entries)}] Saving: {entry['use_case'][:50]}...")

        try:
            result = kb_manager.save_action(
                action=entry["action"],
                use_case=entry["use_case"],
                params=entry["params"],
                result_summary=entry["result_summary"],
                response_time_ms=1000 + (i * 100),  # Mock response times
                categories=entry["categories"],
                notes=entry.get("notes")
            )

            if result:
                print(f"  ✅ Success")
                success_count += 1
            else:
                print(f"  ⚠️  Failed (check logs)")

        except Exception as e:
            print(f"  ❌ Error: {e}")

    print("\n" + "="*80)
    print(f"✅ Completed: {success_count}/{len(sample_entries)} entries saved")
    print(f"📊 Knowledge base: {gmail_integration.get_kb_qualified_name()}")

    return success_count == len(sample_entries)


def main():
    print("\n" + "="*80)
    print("Gmail Knowledge Base - Sample Data Populator")
    print("="*80 + "\n")

    try:
        success = populate_gmail_kb()

        if success:
            print("\n🎉 All sample entries populated successfully!")
            print("\nYou can now:")
            print("1. Run: python view_kb_entries.py")
            print("2. Query the SQL Agent: 'fetch my latest 2 emails'")
            print("3. The agent will use these KB entries for better results")
            return 0
        else:
            print("\n⚠️  Some entries failed to save. Check the logs above.")
            return 1

    except Exception as e:
        print(f"\n❌ Fatal error: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    exit(main())
