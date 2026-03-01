"""
Populate Gmail Integration Knowledge Base

This script adds initial knowledge examples to teach the agent how to:
1. Handle summary requests (count, statistics)
2. Use format=metadata to avoid large responses
3. Use small max_results for overview queries
"""

import sys
import os

# Add project root to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from integrations.registry import GMAIL
from integrations.kb_manager import IntegrationKBManager


def populate_gmail_knowledge():
    """Populate initial Gmail knowledge with summary-focused examples."""

    kb_manager = IntegrationKBManager(GMAIL)

    knowledge_entries = [
        {
            "action": "GMAIL_GET_EMAIL_STATS",
            "use_case": "get total number of emails in inbox",
            "params": {"label_ids": ["INBOX"]},
            "result_summary": "Retrieved total email count without fetching full content",
            "categories": ["count", "stats", "summary"],
            "notes": "Use GMAIL_GET_EMAIL_STATS for counts - it doesn't fetch full email bodies"
        },
        {
            "action": "GMAIL_GET_EMAIL_STATS",
            "use_case": "count unread emails",
            "params": {"q": "is:unread"},
            "result_summary": "Got count of unread emails efficiently",
            "categories": ["count", "stats", "unread"],
            "notes": "For 'how many' or 'count' queries, use stats action not fetch"
        },
        {
            "action": "GMAIL_FETCH_EMAILS",
            "use_case": "get email summary without full bodies",
            "params": {
                "max_results": 10,
                "format": "metadata"
            },
            "result_summary": "Fetched 10 email headers (subject, from, date) without bodies",
            "categories": ["summary", "metadata", "overview"],
            "notes": "CRITICAL: For summaries, use format=metadata and small max_results (5-10) to avoid context overflow"
        },
        {
            "action": "GMAIL_FETCH_EMAILS",
            "use_case": "fetch latest emails for overview",
            "params": {
                "max_results": 5,
                "format": "metadata",
                "label_ids": ["INBOX"]
            },
            "result_summary": "Retrieved 5 recent inbox emails with metadata only",
            "categories": ["latest", "recent", "inbox"],
            "notes": "When user wants overview/summary/latest, ALWAYS use small max_results and format=metadata"
        },
        {
            "action": "GMAIL_FETCH_EMAILS",
            "use_case": "get unread email summary",
            "params": {
                "q": "is:unread",
                "max_results": 10,
                "format": "metadata"
            },
            "result_summary": "Fetched unread email headers without full content",
            "categories": ["unread", "summary"],
            "notes": "Combine Gmail query syntax with format=metadata for efficient summaries"
        },
        {
            "action": "GMAIL_FETCH_EMAILS",
            "use_case": "fetch emails from specific sender summary",
            "params": {
                "q": "from:example@gmail.com",
                "max_results": 10,
                "format": "metadata"
            },
            "result_summary": "Got email list from sender with subject/date only",
            "categories": ["search", "sender", "summary"],
            "notes": "Use Gmail search operators (from:, to:, subject:) with format=metadata"
        },
        {
            "action": "GMAIL_GET_EMAIL_STATS",
            "use_case": "get sent email count",
            "params": {"label_ids": ["SENT"]},
            "result_summary": "Retrieved count of sent emails",
            "categories": ["sent", "count", "stats"],
            "notes": "For sent email statistics, use SENT label"
        },
        {
            "action": "GMAIL_FETCH_EMAILS",
            "use_case": "show inbox summary with sender names",
            "params": {
                "label_ids": ["INBOX"],
                "max_results": 10,
                "format": "metadata"
            },
            "result_summary": "Listed inbox emails showing only sender, subject, and date",
            "categories": ["inbox", "list", "overview"],
            "notes": "When user wants to see/list/show emails, use metadata format to prevent context overflow"
        },
        {
            "action": "GMAIL_READ_EMAIL",
            "use_case": "read specific email full content after seeing summary",
            "params": {
                "message_id": "18c1a2b3d4e5f6g7",
                "format": "full"
            },
            "result_summary": "Retrieved full email content including body",
            "categories": ["read", "detail"],
            "notes": "Use format=full only when user explicitly asks to read a specific email"
        },
        {
            "action": "GMAIL_GET_EMAIL_STATS",
            "use_case": "summary of total emails",
            "params": {},
            "result_summary": "Got overall email statistics across all labels",
            "categories": ["summary", "total", "stats"],
            "notes": "For 'summary of total emails', use GMAIL_GET_EMAIL_STATS with no filters to get all counts"
        }
    ]

    print("=" * 60)
    print("Populating Gmail Knowledge Base")
    print("=" * 60)

    for i, entry in enumerate(knowledge_entries, 1):
        print(f"\n[{i}/{len(knowledge_entries)}] Adding: {entry['use_case']}")
        try:
            kb_manager.save_action(
                action=entry["action"],
                use_case=entry["use_case"],
                params=entry["params"],
                result_summary=entry.get("result_summary", ""),
                categories=entry.get("categories", []),
                notes=entry.get("notes", ""),
                user_id="system-setup"
            )
            print(f"    ✓ Success")
        except Exception as e:
            print(f"    ✗ Error: {str(e)}")

    print("\n" + "=" * 60)
    print(f"✓ Added {len(knowledge_entries)} Gmail knowledge examples")
    print("=" * 60)

    # Verify examples were added
    print("\n[Verification] Searching for 'email summary'...")
    results = kb_manager.search("email summary", limit=3)
    print(f"✓ Found {len(results)} relevant examples")
    for r in results:
        print(f"  - {r['use_case']} ({r['action']})")


if __name__ == "__main__":
    populate_gmail_knowledge()
