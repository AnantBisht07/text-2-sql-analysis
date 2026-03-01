#!/usr/bin/env python3
"""
Test Single Analytics Query
Quick test of one analytics question.
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from agents.sql.multi_dataset_agent import create_multi_dataset_agent

def main():
    print("\nInitializing agent...")
    agent = create_multi_dataset_agent(
        initial_dataset="analytics",
        ask_for_dataset=False
    )

    question = "Which API keys have the highest cost?"
    print(f"\nQuestion: {question}\n")
    print("=" * 80)

    agent.print_response(question, stream=False)

    print("\n" + "=" * 80)
    print("✅ Query completed!")

if __name__ == '__main__':
    main()
