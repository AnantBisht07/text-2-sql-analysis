#!/usr/bin/env python3
"""
View Gmail Knowledge Base Entries

This script displays all entries from the ai.gmail_integration_knowledge table
in a readable format and optionally exports them to JSON.

Usage:
    python view_kb_entries.py                # Display all entries
    python view_kb_entries.py --export      # Export to gmail_kb_export.json
    python view_kb_entries.py --action GMAIL_FETCH_EMAILS  # Filter by action
"""

import json
import argparse
from datetime import datetime
from sqlalchemy import create_engine, text
from tabulate import tabulate


import os
from dotenv import load_dotenv

# Load env vars
load_dotenv()

def get_db_connection():
    """Create database connection."""
    # Use connection string from environment or default
    user = os.getenv("DB_USER", "ai")
    password = os.getenv("DB_PASSWORD", "ai")
    host = os.getenv("DB_HOST", "localhost")
    port = os.getenv("DB_PORT", "5432")
    dbname = os.getenv("DB_NAME", "ai")
    
    # Force IPv4 if localhost
    if host == "localhost":
        host = "127.0.0.1"

    print(f"Connecting to: {user}@{host}:{port}/{dbname}")
    
    db_url = f"postgresql://{user}:{password}@{host}:{port}/{dbname}"
    return create_engine(db_url)


def fetch_entries(action_filter=None):
    """Fetch all KB entries."""
    engine = get_db_connection()

    sql = """
    SELECT
        id,
        action,
        use_case,
        params,
        result_summary,
        success_count,
        failure_count,
        avg_response_time_ms,
        last_success_at,
        categories,
        notes,
        created_at,
        updated_at
    FROM ai.gmail_integration_knowledge
    """

    if action_filter:
        sql += " WHERE action = :action_filter"

    sql += " ORDER BY id"

    with engine.connect() as conn:
        if action_filter:
            result = conn.execute(text(sql), {"action_filter": action_filter})
        else:
            result = conn.execute(text(sql))

        rows = result.fetchall()

        entries = []
        for row in rows:
            entries.append({
                "id": row[0],
                "action": row[1],
                "use_case": row[2],
                "params": row[3],
                "result_summary": row[4],
                "success_count": row[5],
                "failure_count": row[6],
                "avg_response_time_ms": row[7],
                "last_success_at": row[8].isoformat() if row[8] else None,
                "categories": row[9],
                "notes": row[10],
                "created_at": row[11].isoformat() if row[11] else None,
                "updated_at": row[12].isoformat() if row[12] else None,
            })

        return entries


def display_entries(entries):
    """Display entries in a readable table format."""
    print(f"\n{'='*100}")
    print(f"Gmail Knowledge Base - {len(entries)} Entries")
    print(f"{'='*100}\n")

    # Summary table
    table_data = []
    for entry in entries:
        table_data.append([
            entry["id"],
            entry["action"],
            entry["use_case"][:50] + "..." if len(entry["use_case"]) > 50 else entry["use_case"],
            entry["success_count"],
            ", ".join(entry["categories"] or [])[:30]
        ])

    print(tabulate(
        table_data,
        headers=["ID", "Action", "Use Case", "Success Count", "Categories"],
        tablefmt="grid"
    ))

    # Detailed view
    print(f"\n{'='*100}")
    print("Detailed View")
    print(f"{'='*100}\n")

    for entry in entries:
        print(f"ID: {entry['id']}")
        print(f"Action: {entry['action']}")
        print(f"Use Case: {entry['use_case']}")
        print(f"Parameters: {json.dumps(entry['params'], indent=2)}")
        print(f"Result: {entry['result_summary']}")
        print(f"Success: {entry['success_count']} | Failures: {entry['failure_count']}")
        print(f"Categories: {', '.join(entry['categories'] or [])}")
        print(f"Created: {entry['created_at']}")
        if entry['notes']:
            print(f"Notes: {entry['notes']}")
        print(f"{'-'*100}\n")


def export_entries(entries, filename="gmail_kb_export.json"):
    """Export entries to JSON file."""
    with open(filename, 'w') as f:
        json.dump(entries, f, indent=2, default=str)

    print(f"\n✅ Exported {len(entries)} entries to: {filename}")


def main():
    parser = argparse.ArgumentParser(description="View Gmail Knowledge Base Entries")
    parser.add_argument("--export", action="store_true", help="Export to JSON file")
    parser.add_argument("--action", type=str, help="Filter by action name")
    parser.add_argument("--output", type=str, default="gmail_kb_export.json", help="Output filename for export")

    args = parser.parse_args()

    try:
        # Fetch entries
        print("Fetching entries from database...")
        entries = fetch_entries(action_filter=args.action)

        # Display
        display_entries(entries)

        # Export if requested
        if args.export:
            export_entries(entries, args.output)

    except Exception as e:
        print(f"\n❌ Error: {e}")
        print("\nMake sure:")
        print("1. Docker containers are running (docker compose up)")
        print("2. Database is accessible on localhost:5432")
        print("3. You have tabulate installed (pip install tabulate)")
        return 1

    return 0


if __name__ == "__main__":
    exit(main())
