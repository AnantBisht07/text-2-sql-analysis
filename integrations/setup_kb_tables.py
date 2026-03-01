"""
Setup Integration Knowledge Base Tables

This script creates the integration knowledge base tables in PostgreSQL
and populates them with initial knowledge.

Phase 2: Integration KB System

Usage:
    python -m integrations.setup_kb_tables
    python -m integrations.setup_kb_tables --reset  # Drop and recreate tables
"""

import sys
import os
from dotenv import load_dotenv

# Load env vars
load_dotenv()

from pathlib import Path
from sqlalchemy import text
from agno.utils.log import logger


def create_kb_tables(reset: bool = False):
    """Create integration KB tables from SQL file."""
    logger.info("Creating integration KB tables...")

    # Lazy import database
    from db.demo_db import demo_db

    # Read SQL file
    sql_file = Path(__file__).parent / "create_kb_tables.sql"
    if not sql_file.exists():
        logger.error(f"SQL file not found: {sql_file}")
        return False

    with open(sql_file, 'r', encoding='utf-8') as f:
        sql_content = f.read()

    # Execute SQL
    try:
        with demo_db.Session() as session:
            # Create schema if it doesn't exist
            session.execute(text("CREATE SCHEMA IF NOT EXISTS ai"))
            session.commit()

            # Set search path to ai for this session
            session.execute(text("SET search_path TO ai"))

            # Drop tables if reset requested
            if reset:
                logger.warning("Resetting integration KB tables (dropping existing data)...")
                session.execute(text("DROP VIEW IF EXISTS all_integration_knowledge CASCADE"))
                session.execute(text("DROP TABLE IF EXISTS gmail_integration_knowledge CASCADE"))
                session.execute(text("DROP TABLE IF EXISTS slack_integration_knowledge CASCADE"))
                session.execute(text("DROP TABLE IF EXISTS googledocs_integration_knowledge CASCADE"))
                session.execute(text("DROP TABLE IF EXISTS google_analytics_4_integration_knowledge CASCADE"))
                session.commit()
                logger.info("Dropped existing integration KB tables")

            # Create tables (split by semicolon and execute separately)
            # We need to ensure search path is set for each execution if execute resets it,
            # but usually session state persists.
            
            statements = [stmt.strip() for stmt in sql_content.split(';') if stmt.strip()]
            for statement in statements:
                if statement and not statement.startswith('--'):
                    try:
                        session.execute(text(statement))
                    except Exception as e:
                        # Some statements may fail if objects already exist - that's ok
                        if 'already exists' not in str(e).lower():
                            logger.warning(f"Statement failed (may be expected): {str(e)[:100]}")

            session.commit()
            logger.info("✓ Integration KB tables created successfully in 'ai' schema")
            return True

    except Exception as e:
        logger.error(f"Failed to create integration KB tables: {e}")
        import traceback
        traceback.print_exc()
        return False


def populate_initial_knowledge():
    """Populate tables with initial knowledge examples."""
    logger.info("Populating initial integration knowledge...")

    from integrations.kb_manager import IntegrationKBManager
    from integrations.registry import GMAIL

    kb_manager = IntegrationKBManager(GMAIL)

    # Gmail: Initial knowledge examples
    initial_gmail_knowledge = [
        {
            "action": "GMAIL_FETCH_EMAILS",
            "use_case": "Fetch latest sent email",
            "params": {"q": "in:sent", "max_results": 1},
            "result_summary": "Returns the most recent email sent by the user",
            "categories": ["read", "sent"],
            "notes": "Use 'in:sent' to filter sent emails only"
        },
        {
            "action": "GMAIL_FETCH_EMAILS",
            "use_case": "Fetch unread emails",
            "params": {"q": "is:unread", "max_results": 10},
            "result_summary": "Returns up to 10 unread emails from inbox",
            "categories": ["read", "unread", "inbox"],
            "notes": "Use 'is:unread' to filter unread emails"
        },
        {
            "action": "GMAIL_FETCH_EMAILS",
            "use_case": "Fetch emails from specific sender",
            "params": {"q": "from:sender@example.com", "max_results": 5},
            "result_summary": "Returns emails from a specific email address",
            "categories": ["read", "search", "filter"],
            "notes": "Replace sender@example.com with actual email address"
        },
        {
            "action": "GMAIL_FETCH_EMAILS",
            "use_case": "Fetch recent emails after a specific date",
            "params": {"q": "after:2024/01/01", "max_results": 10},
            "result_summary": "Returns emails received after the specified date",
            "categories": ["read", "search", "date"],
            "notes": "Date format is YYYY/MM/DD"
        },
        {
            "action": "GMAIL_FETCH_EMAILS",
            "use_case": "Fetch emails with specific subject",
            "params": {"q": "subject:meeting", "max_results": 10},
            "result_summary": "Returns emails containing 'meeting' in the subject",
            "categories": ["read", "search", "subject"],
            "notes": "Subject search is case-insensitive"
        },
        {
            "action": "GMAIL_SEND_EMAIL",
            "use_case": "Send a simple email",
            "params": {
                "to": "recipient@example.com",
                "subject": "Test Email",
                "body": "This is a test email."
            },
            "result_summary": "Sends an email to the specified recipient",
            "categories": ["write", "send"],
            "notes": "Replace recipient@example.com with actual email address"
        },
        {
            "action": "GMAIL_SEND_EMAIL",
            "use_case": "Send email with CC and BCC",
            "params": {
                "to": "recipient@example.com",
                "subject": "Important Update",
                "body": "Please review this update.",
                "cc": "manager@example.com",
                "bcc": "archive@example.com"
            },
            "result_summary": "Sends email with carbon copy and blind carbon copy",
            "categories": ["write", "send", "cc"],
            "notes": "CC and BCC are optional but useful for group communication"
        },
    ]

    try:
        for example in initial_gmail_knowledge:
            kb_manager.save_action(
                action=example["action"],
                use_case=example["use_case"],
                params=example["params"],
                result_summary=example.get("result_summary"),
                categories=example.get("categories", []),
                notes=example.get("notes"),
                user_id="system_initial"
            )

        logger.info(f"✓ Added {len(initial_gmail_knowledge)} Gmail knowledge examples")
        return True

    except Exception as e:
        logger.error(f"Failed to populate initial knowledge: {e}")
        import traceback
        traceback.print_exc()
        return False


def verify_tables():
    """Verify that tables were created correctly."""
    logger.info("Verifying integration KB tables...")

    # Lazy import database
    from db.demo_db import demo_db

    try:
        with demo_db.session() as session:
            # Check Gmail table
            result = session.execute(text(
                "SELECT COUNT(*) FROM gmail_integration_knowledge"
            ))
            gmail_count = result.scalar()
            logger.info(f"✓ Gmail KB: {gmail_count} entries")

            # Check Slack table
            result = session.execute(text(
                "SELECT COUNT(*) FROM slack_integration_knowledge"
            ))
            slack_count = result.scalar()
            logger.info(f"✓ Slack KB: {slack_count} entries")

            # Check Google Docs table
            result = session.execute(text(
                "SELECT COUNT(*) FROM googledocs_integration_knowledge"
            ))
            docs_count = result.scalar()
            logger.info(f"✓ Google Docs KB: {docs_count} entries")

            # Check view
            result = session.execute(text(
                "SELECT COUNT(*) FROM all_integration_knowledge"
            ))
            total_count = result.scalar()
            logger.info(f"✓ Total KB entries: {total_count}")

            return True

    except Exception as e:
        logger.error(f"Failed to verify tables: {e}")
        return False


def main():
    """Main setup function."""
    import argparse

    parser = argparse.ArgumentParser(description="Setup Integration KB Tables")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Drop and recreate tables (WARNING: deletes existing data)"
    )
    args = parser.parse_args()

    logger.info("=" * 60)
    logger.info("Integration KB Tables Setup")
    logger.info("=" * 60)

    # Step 1: Create tables
    if not create_kb_tables(reset=args.reset):
        logger.error("Failed to create tables")
        sys.exit(1)

    # Step 2: Verify tables
    if not verify_tables():
        logger.error("Failed to verify tables")
        sys.exit(1)

    # Step 3: Populate initial knowledge (only if reset or tables are empty)
    if args.reset:
        logger.info("\nPopulating initial knowledge (reset mode)...")
        if not populate_initial_knowledge():
            logger.error("Failed to populate initial knowledge")
            sys.exit(1)
    else:
        logger.info("\nSkipping initial knowledge population (use --reset to populate)")

    logger.info("\n" + "=" * 60)
    logger.info("✓ Integration KB Tables Setup Complete!")
    logger.info("=" * 60)
    logger.info("\nNext steps:")
    logger.info("1. Use IntegrationKBManager to add more knowledge")
    logger.info("2. Update MCP agent to use search_integration_knowledge tool")
    logger.info("3. Test with queries like 'fetch latest sent email'")


if __name__ == "__main__":
    main()
