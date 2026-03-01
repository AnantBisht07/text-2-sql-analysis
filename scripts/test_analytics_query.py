#!/usr/bin/env python3
"""
Test Analytics Queries (Non-Interactive)
==========================================

Quick test of analytics queries without interactive mode.

Usage:
    python scripts/test_analytics_query.py
"""

import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from agents.sql.multi_dataset_agent import create_multi_dataset_agent


def test_query(agent, question):
    """Test a single analytics query."""
    print("=" * 80)
    print(f"Question: {question}")
    print("=" * 80)
    agent.print_response(question, stream=False)
    print("\n")


def main():
    """Run test analytics queries."""

    print("\n")
    print("=" * 80)
    print("OpenAnalyst Analytics - Query Test")
    print("=" * 80)
    print("Initializing SQL Agent with Analytics dataset...\n")

    # Create agent with analytics dataset
    agent = create_multi_dataset_agent(
        initial_dataset="analytics",
        ask_for_dataset=False
    )

    print("✅ Agent ready!\n")

    # Test queries
    queries = [
        "Show me the last 5 days of daily usage",
        "Which API keys have the highest cost?",
        "List the top 3 users by requests",
    ]

    for query in queries:
        test_query(agent, query)

    print("=" * 80)
    print("✅ All test queries completed!")
    print("=" * 80)


if __name__ == '__main__':
    main()
