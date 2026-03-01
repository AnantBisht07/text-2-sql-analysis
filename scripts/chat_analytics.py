#!/usr/bin/env python3
"""
Interactive Analytics Chat Interface
=====================================

Use Agno's SQL Agent to query API analytics data interactively.

Usage:
    python scripts/chat_analytics.py
"""

import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from agents.sql.multi_dataset_agent import create_multi_dataset_agent


def main():
    """Run interactive analytics chat."""

    print("=" * 80)
    print("OpenAnalyst Analytics - Interactive Chat")
    print("=" * 80)
    print()
    print("Initializing SQL Agent with Analytics dataset...")

    # Create agent with analytics as default
    agent = create_multi_dataset_agent(
        initial_dataset="analytics",  # Start with analytics
        ask_for_dataset=False  # Don't ask, use analytics directly
    )

    print("✅ Agent ready! You can now ask analytics questions.")
    print()
    print("Example questions:")
    print("  - Show me the last 7 days of usage")
    print("  - Which API keys cost the most?")
    print("  - Who are my top 5 power users?")
    print("  - Calculate 7-day moving average")
    print("  - Compare test vs genuine users")
    print()
    print("Type 'exit' or 'quit' to stop.")
    print("=" * 80)
    print()

    # Interactive loop
    while True:
        try:
            # Get user input
            user_input = input("You: ").strip()

            # Exit commands
            if user_input.lower() in ['exit', 'quit', 'q']:
                print("\n👋 Goodbye!")
                break

            # Skip empty input
            if not user_input:
                continue

            # Process query
            print()
            agent.print_response(user_input, stream=True)
            print()

        except KeyboardInterrupt:
            print("\n\n👋 Goodbye!")
            break
        except Exception as e:
            print(f"\n❌ Error: {e}\n")
            continue


if __name__ == '__main__':
    main()
